"""controlador de la autoridad, panel y transiciones de estado

qué hace: muestra el estado de la elección y ejecuta abrir, cerrar y escrutar llamando a core/authority
matemática: ninguna en el controlador, el producto cifrado y el descifrado viven en core
cómo se prueba: tests/test_web.py cierra, escruta y comprueba que un votante recibe 403
qué decir en la defensa: solo el rol autoridad entra aquí, y el panel nunca muestra votos individuales
"""
from flask import Blueprint, abort, current_app, g, render_template, request

from evote.core import authority, ledger, tally
from evote.core.models import ESCRUTADA, ESTADOS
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


def _parsear_candidatos(texto):
    """extrae nombres de candidatos no vacíos uno por línea"""
    return [linea.strip() for linea in texto.splitlines() if linea.strip()]


@bp.route("/nueva", methods=["POST"])
@requires_role("autoridad")
def nueva():
    """crea una nueva elección cuando no hay una activa sin escrutar"""
    actual = g.repo.latest_election()
    if actual is not None and actual.state != ESCRUTADA:
        return _mostrar(error="Solo se puede crear una nueva elección cuando la actual haya sido escrutada"), 400
    nombre = (request.form.get("nombre") or "").strip()
    if not nombre or len(nombre) > 120:
        return _mostrar(error="El nombre de la elección es obligatorio (máximo 120 caracteres)"), 400
    candidatos = _parsear_candidatos(request.form.get("candidatos") or "")
    if len(candidatos) < 2:
        return _mostrar(error="Debes ingresar al menos 2 candidatos (uno por línea)"), 400
    if len(set(candidatos)) != len(candidatos):
        return _mostrar(error="No puede haber candidatos repetidos"), 400
    try:
        authority.create_election(g.repo, current_app.config["EVOTE"], g.user, nombre, candidatos)
    except authority.AuthorityError as error:
        return _mostrar(error=str(error)), 400
    return _mostrar(mensaje="Nueva elección creada. Ábrela cuando estés listo para recibir votos.")
