"""controlador público, portada, transparencia, resultados y salud

qué hace: muestra páginas que no exigen sesión y llama a ledger para verificar la cadena
matemática: ninguna en el controlador, la cadena de hashes se verifica en core/ledger
cómo se prueba: tests/test_web.py recorre estas rutas
qué decir en la defensa: cualquiera puede auditar la cadena y buscar su recibo, pero nadie ve votos en claro
"""
from flask import Blueprint, abort, current_app, g, jsonify, render_template, request, send_from_directory

from evote.core import ledger
from evote.core.models import ESCRUTADA, ESTADOS

bp = Blueprint("public", __name__)


def _eleccion_actual():
    """la elección más reciente o 404 si aún no hay ninguna"""
    eleccion = g.repo.latest_election()
    if eleccion is None:
        abort(404, "todavía no hay una elección creada")
    return eleccion


def _filas_transparencia(eleccion):
    """papeletas con celda y eslabón truncados para la tabla pública"""
    filas = []
    for papeleta in g.repo.list_ballots(eleccion.id):
        filas.append({
            "seq": papeleta.seq,
            "recibo": papeleta.ballot_hash,
            "eslabon": papeleta.chain_hash,
            "celdas": [format(c, "x") for c in papeleta.cells],
        })
    return filas


@bp.route("/")
def index():
    """portada con las cuatro fases del sistema"""
    return render_template("index.html", eleccion=g.repo.latest_election(), estados=ESTADOS)


@bp.route("/transparencia")
def transparencia():
    """tablón de papeletas cifradas"""
    eleccion = _eleccion_actual()
    return render_template("transparency.html", eleccion=eleccion, filas=_filas_transparencia(eleccion), estado=None, busqueda=None)


@bp.route("/transparencia/verificar", methods=["POST"])
def transparencia_verificar():
    """verifica la cadena completa y busca un recibo si el usuario lo escribió"""
    eleccion = _eleccion_actual()
    estado = ledger.verify_chain(g.repo, eleccion.id)
    recibo = request.form.get("recibo", "").strip().lower()
    busqueda = None
    if recibo:
        encontrada = g.repo.get_ballot_by_hash(eleccion.id, recibo)
        busqueda = {"recibo": recibo, "seq": encontrada.seq if encontrada else None}
    return render_template("transparency.html", eleccion=eleccion, filas=_filas_transparencia(eleccion), estado=estado, busqueda=busqueda)


@bp.route("/resultados")
def resultados():
    """resultados, solo cuando la elección fue escrutada"""
    eleccion = _eleccion_actual()
    if eleccion.state != ESCRUTADA:
        return render_template("results.html", eleccion=eleccion, resultado=None, estado=None, filas=[]), 200
    resultado = g.repo.get_tally(eleccion.id)
    estado = ledger.verify_chain(g.repo, eleccion.id)
    total = sum(resultado.totals) or 1
    filas = [
        {
            "candidato": c,
            "nombre": c.name,
            "votos": v,
            "porcentaje": round(100 * v / total),
            "producto": format(p, "x"),
        }
        for c, v, p in zip(eleccion.candidates, resultado.totals, resultado.products)
    ]
    return render_template(
        "results.html", eleccion=eleccion, resultado=resultado, estado=estado, filas=filas,
        papeletas=g.repo.count_ballots(eleccion.id),
    )


@bp.route("/candidatos/<int:candidate_id>/foto")
def foto_candidato(candidate_id):
    """sirve la foto subida para un candidato"""
    candidato = g.repo.get_candidate(candidate_id)
    if candidato is None or not candidato.photo_path:
        abort(404)
    return send_from_directory(current_app.config["EVOTE"].photos_dir, candidato.photo_path)


@bp.route("/salud")
def salud():
    """healthcheck del contenedor"""
    return jsonify({"estado": "ok"})
