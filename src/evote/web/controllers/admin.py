"""controlador de la autoridad, panel y transiciones de estado

qué hace: muestra el estado de la elección y ejecuta abrir, cerrar y escrutar llamando a core/authority
matemática: ninguna en el controlador, el producto cifrado y el descifrado viven en core
cómo se prueba: tests/test_web.py cierra, escruta y comprueba que un votante recibe 403
qué decir en la defensa: solo el rol autoridad entra aquí, y el panel nunca muestra votos individuales
"""
from flask import Blueprint, abort, current_app, g, render_template

from evote.core import authority, ledger, tally
from evote.core.models import ESTADOS
from evote.web.security import requires_role

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _mostrar(mensaje=None, error=None, pasos=None):
    """dibuja el panel con la información actual de la elección"""
    eleccion = g.repo.latest_election()
    papeletas = g.repo.count_ballots(eleccion.id) if eleccion else 0
    return render_template(
        "admin.html", eleccion=eleccion, estados=ESTADOS, papeletas=papeletas, mensaje=mensaje, error=error, pasos=pasos,
    )


def _eleccion_o_404():
    """la elección actual o 404"""
    eleccion = g.repo.latest_election()
    if eleccion is None:
        abort(404, "no hay elección")
    return eleccion


@bp.route("")
@requires_role("autoridad")
def panel():
    """panel de control"""
    return _mostrar()


@bp.route("/abrir", methods=["POST"])
@requires_role("autoridad")
def abrir():
    """pasa la elección a ABIERTA"""
    try:
        authority.open_election(g.repo, g.user, _eleccion_o_404().id)
    except authority.AuthorityError as error:
        return _mostrar(error=str(error)), 400
    return _mostrar(mensaje="La elección está abierta")


@bp.route("/cerrar", methods=["POST"])
@requires_role("autoridad")
def cerrar():
    """pasa la elección a CERRADA"""
    try:
        authority.close_election(g.repo, g.user, _eleccion_o_404().id)
    except authority.AuthorityError as error:
        return _mostrar(error=str(error)), 400
    return _mostrar(mensaje="La elección está cerrada")


@bp.route("/escrutar", methods=["POST"])
@requires_role("autoridad")
def escrutar():
    """ejecuta el escrutinio y muestra los pasos para animarlos en pantalla"""
    eleccion = _eleccion_o_404()
    try:
        resultado = authority.run_tally(g.repo, current_app.config["EVOTE"], g.user, eleccion.id)
    except (authority.AuthorityError, tally.TallyError) as error:
        return _mostrar(error=str(error)), 400
    estado = ledger.verify_chain(g.repo, eleccion.id)
    pasos = {
        "cadena": estado.ok,
        "productos": [format(p, "x") for p in resultado.products],
        "totales": resultado.totals,
        "candidatos": [c.name for c in eleccion.candidates],
        "consistente": resultado.consistent,
        "mensaje": resultado.message,
    }
    return _mostrar(mensaje="Escrutinio terminado", pasos=pasos)
