"""controlador del votante, elegir, revisar, enviar y recibo

qué hace: lleva al votante por tres pasos y entrega la papeleta a la urna a través del dispositivo simulado
matemática: ninguna en el controlador, el cifrado y la firma ocurren en core/voter_device
cómo se prueba: tests/test_web.py vota de principio a fin y reintenta votar
qué decir en la defensa: el inspector criptográfico se muestra una sola vez y no se guarda, luego solo queda el recibo
"""
from flask import Blueprint, abort, current_app, g, render_template, request

from evote.core import ballot_box
from evote.core.models import ABIERTA
from evote.core.voter_device import VoterDevice
from evote.web.security import requires_role

bp = Blueprint("voter", __name__)


def _contexto_eleccion():
    """elección actual y la papeleta del usuario si ya votó"""
    eleccion = g.repo.latest_election()
    if eleccion is None:
        abort(404, "todavía no hay una elección creada")
    papeleta = g.repo.get_ballot_of_user(eleccion.id, g.user.id)
    return eleccion, papeleta


def _indice_candidato(eleccion):
    """lee el candidato del formulario, 400 si no es válido"""
    try:
        indice = int(request.form.get("candidato", ""))
    except ValueError:
        abort(400, "debe elegir un candidato")
    if not 0 <= indice < len(eleccion.candidates):
        abort(400, "candidato inexistente")
    return indice


@bp.route("/votar")
@requires_role("votante")
def votar():
    """paso 1, elegir candidato, o aviso si no se puede votar"""
    eleccion = g.repo.latest_election()
    if eleccion is None:
        return render_template("vote_select.html", eleccion=None, papeleta=None, abierta=False)
    papeleta = g.repo.get_ballot_of_user(eleccion.id, g.user.id)
    return render_template("vote_select.html", eleccion=eleccion, papeleta=papeleta, abierta=eleccion.state == ABIERTA)


@bp.route("/votar/revisar", methods=["POST"])
@requires_role("votante")
def revisar():
    """paso 2, mostrar qué se va a cifrar antes de enviar"""
    eleccion, papeleta = _contexto_eleccion()
    if papeleta is not None or eleccion.state != ABIERTA:
        return render_template("vote_select.html", eleccion=eleccion, papeleta=papeleta, abierta=eleccion.state == ABIERTA)
    indice = _indice_candidato(eleccion)
    return render_template("vote_review.html", eleccion=eleccion, indice=indice, candidato=eleccion.candidates[indice])


@bp.route("/votar/enviar", methods=["POST"])
@requires_role("votante")
def enviar():
    """paso 3, cifrar y firmar en el dispositivo simulado y entregar a la urna"""
    eleccion, _ = _contexto_eleccion()
    indice = _indice_candidato(eleccion)
    config = current_app.config["EVOTE"]
    try:
        payload, trace = VoterDevice(g.user.username, config).cast(eleccion, indice)
        recibo = ballot_box.submit(g.repo, g.user, eleccion.id, payload)
    except ballot_box.BallotError as error:
        return render_template("vote_review.html", eleccion=eleccion, indice=indice, candidato=eleccion.candidates[indice], error=str(error)), 400
    return render_template("receipt.html", eleccion=eleccion, recibo=recibo, trace=trace, candidatos=eleccion.candidates)


@bp.route("/recibo/<ballot_hash>")
@requires_role("votante")
def recibo(ballot_hash):
    """recibo sin inspector, solo el hash y la posición en el ledger, y solo para su dueño"""
    eleccion = g.repo.latest_election()
    papeleta = g.repo.get_ballot_by_hash(eleccion.id, ballot_hash) if eleccion else None
    if papeleta is None or papeleta.user_id != g.user.id:
        abort(404, "no se encontró ese recibo")
    datos = {"ballot_hash": papeleta.ballot_hash, "seq": papeleta.seq, "chain_hash": papeleta.chain_hash}
    return render_template("receipt.html", eleccion=eleccion, recibo=datos, trace=None, candidatos=eleccion.candidates)
