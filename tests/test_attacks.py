"""ataques contra la urna y el escrutinio, cada caso debe ser rechazado o detectado

qué hace: intenta alterar, repetir, falsificar y forzar papeletas y accesos
matemática: la firma rsa protege el contenido, el ledger protege el historial, la suma de totales delata Enc de 5
cómo se prueba: cada test arma el ataque y espera un error específico
qué decir en la defensa: cada defensa tiene su ataque aquí, el caso 7 es una limitación conocida que solo se detecta en agregado
"""
import json

import pytest

from conftest import CLAVE_DEMO
from evote.core import auth, authority, ballot_box, ledger, tally
from evote.core.serialization import (
    canonical_ballot_bytes,
    cells_to_hex,
    paillier_public_from_n_hex,
    rsa_private_from_json,
)
from evote.core.voter_device import VoterDevice
from evote.crypto import paillier, rsa


def _papeleta(entorno, nombre, candidato):
    """arma una papeleta honesta del votante nombrado"""
    eleccion = entorno["repo"].get_election(entorno["election_id"])
    payload, _ = VoterDevice(nombre, entorno["config"]).cast(eleccion, candidato)
    return payload


def _enviar(entorno, nombre, payload):
    """envía el payload usando la sesión del usuario nombrado"""
    user = entorno["repo"].get_user_by_username(nombre)
    return ballot_box.submit(entorno["repo"], user, entorno["election_id"], payload)


def test_1_voltear_un_bit_de_una_celda(entorno):
    """cambiar un bit de una celda invalida la firma"""
    payload = _papeleta(entorno, "votante1", 0)
    celda = int(payload["cells"][0], 16) ^ 1
    payload["cells"][0] = format(celda, "x")
    with pytest.raises(ballot_box.BallotError, match="firma inválida"):
        _enviar(entorno, "votante1", payload)


def test_2_reenviar_papeleta_de_otro_votante(entorno):
    """la papeleta de votante1 enviada con la sesión de votante2 no verifica"""
    payload = _papeleta(entorno, "votante1", 0)
    with pytest.raises(ballot_box.BallotError, match="firma inválida"):
        _enviar(entorno, "votante2", payload)


def test_3_segundo_voto_del_mismo_usuario(entorno):
    """el segundo voto se rechaza aunque sea otra papeleta válida"""
    _enviar(entorno, "votante1", _papeleta(entorno, "votante1", 0))
    with pytest.raises(ballot_box.BallotError, match="ya votó"):
        _enviar(entorno, "votante1", _papeleta(entorno, "votante1", 1))
    assert entorno["repo"].count_ballots(entorno["election_id"]) == 1


def test_4_votar_con_eleccion_cerrada_o_configurada(entorno):
    """solo se vota con la elección abierta"""
    repo, eid, actor = entorno["repo"], entorno["election_id"], entorno["autoridad"]
    payload = _papeleta(entorno, "votante1", 0)
    authority.close_election(repo, actor, eid)
    with pytest.raises(ballot_box.BallotError, match="no está abierta"):
        _enviar(entorno, "votante1", payload)
    nueva = authority.create_election(repo, entorno["config"], actor, "otra", ["a", "b"])
    user = repo.get_user_by_username("votante1")
    with pytest.raises(ballot_box.BallotError, match="no está abierta"):
        ballot_box.submit(repo, user, nueva, payload)


def test_5a_cantidad_de_celdas_incorrecta(entorno):
    """una celda de menos se rechaza"""
    payload = _papeleta(entorno, "votante1", 0)
    payload["cells"] = payload["cells"][:2]
    with pytest.raises(ballot_box.BallotError, match="cantidad de celdas"):
        _enviar(entorno, "votante1", payload)


def test_5b_celda_mayor_o_igual_a_n2(entorno):
    """una celda fuera de rango se rechaza antes de mirar la firma"""
    payload = _papeleta(entorno, "votante1", 0)
    eleccion = entorno["repo"].get_election(entorno["election_id"])
    pk = paillier_public_from_n_hex(eleccion.paillier_n_hex)
    payload["cells"][1] = format(pk.n2 + 3, "x")
    with pytest.raises(ballot_box.BallotError, match="cifrado válido"):
        _enviar(entorno, "votante1", payload)


def test_5c_celda_con_mcd_distinto_de_uno(entorno):
    """una celda que comparte factor con n se rechaza"""
    payload = _papeleta(entorno, "votante1", 0)
    eleccion = entorno["repo"].get_election(entorno["election_id"])
    pk = paillier_public_from_n_hex(eleccion.paillier_n_hex)
    payload["cells"][2] = format(pk.n, "x")
    with pytest.raises(ballot_box.BallotError, match="cifrado válido"):
        _enviar(entorno, "votante1", payload)


def test_6_papeleta_alterada_en_la_base(entorno):
    """cambiar una papeleta guardada rompe la cadena y el escrutinio aborta"""
    repo, eid, actor = entorno["repo"], entorno["election_id"], entorno["autoridad"]
    for i, nombre in enumerate(("votante1", "votante2", "votante3")):
        _enviar(entorno, nombre, _papeleta(entorno, nombre, i))
    assert ledger.verify_chain(repo, eid).ok
    # se reemplaza la celda 0 de la segunda papeleta por otro cifrado válido
    segunda = repo.list_ballots(eid)[1]
    pk = paillier_public_from_n_hex(repo.get_election(eid).paillier_n_hex)
    cells = cells_to_hex([paillier.encrypt(pk, 1)] + segunda.cells[1:])
    repo.execute_raw("UPDATE ballots SET cells_json = ? WHERE id = ?", (json.dumps(cells), segunda.id))
    estado = ledger.verify_chain(repo, eid)
    assert not estado.ok and estado.first_bad_seq == 2
    authority.close_election(repo, actor, eid)
    with pytest.raises(tally.TallyError, match="cadena corrupta"):
        authority.run_tally(repo, entorno["config"], actor, eid)


def test_7_papeleta_con_enc_de_5(entorno):
    """un votante malicioso cifra un 5, la urna lo acepta pero el escrutinio marca inconsistencia"""
    repo, eid, actor = entorno["repo"], entorno["election_id"], entorno["autoridad"]
    eleccion = repo.get_election(eid)
    pk = paillier_public_from_n_hex(eleccion.paillier_n_hex)
    celdas = [paillier.encrypt(pk, 5), paillier.encrypt(pk, 0), paillier.encrypt(pk, 0)]
    clave_rsa = rsa_private_from_json(
        (entorno["config"].voters_dir / "votante1_rsa.json").read_text()
    )
    firma = rsa.sign(clave_rsa, canonical_ballot_bytes(eid, celdas))
    _enviar(entorno, "votante1", {"cells": cells_to_hex(celdas), "signature": firma.hex()})
    _enviar(entorno, "votante2", _papeleta(entorno, "votante2", 1))
    authority.close_election(repo, actor, eid)
    resultado = authority.run_tally(repo, entorno["config"], actor, eid)
    assert resultado.totals == [5, 1, 0]
    assert not resultado.consistent


def test_9_fuerza_bruta_de_login(entorno):
    """tras 5 fallos queda bloqueado y rechaza incluso la clave correcta"""
    config, repo = entorno["config"], entorno["repo"]
    ahora = 1_000_000
    for _ in range(5):
        with pytest.raises(auth.AuthError):
            auth.login(repo, config, "votante1", "mala", ahora=ahora)
    with pytest.raises(auth.AuthError):
        auth.login(repo, config, "votante1", CLAVE_DEMO, ahora=ahora + 5)
    # pasado el bloqueo de 30 segundos vuelve a funcionar
    assert auth.login(repo, config, "votante1", CLAVE_DEMO, ahora=ahora + 31).username == "votante1"


def test_9b_mensaje_generico(entorno):
    """usuario inexistente y clave mala dan el mismo mensaje"""
    config, repo = entorno["config"], entorno["repo"]
    mensajes = set()
    for nombre, clave in (("votante1", "mala"), ("noexiste", "mala")):
        with pytest.raises(auth.AuthError) as error:
            auth.login(repo, config, nombre, clave)
        mensajes.add(str(error.value))
    assert len(mensajes) == 1


def test_autoridad_no_puede_votar(entorno):
    """un usuario con rol de autoridad no puede enviar papeletas"""
    payload = _papeleta(entorno, "votante1", 0)
    with pytest.raises(ballot_box.BallotError, match="solo los votantes"):
        _enviar(entorno, "autoridad", payload)
