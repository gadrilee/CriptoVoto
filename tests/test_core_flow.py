"""flujo completo del núcleo, de la creación al escrutinio

qué hace: simula 20 votantes, cierra, escruta y compara el resultado cifrado con el conteo en claro
matemática: el producto de cifrados por columna descifra a los votos de cada candidato
cómo se prueba: 2, 3 y 5 candidatos con claves paillier de 256 y rsa de 512
qué decir en la defensa: el resultado sale solo de cifrados, y coincide con contar a mano
"""
import random

import pytest

from conftest import CLAVE_DEMO, hacer_config
from evote.cli import main as cli_main
from evote.core import auth, authority, ballot_box, demo_data, ledger, session_token
from evote.core.models import ABIERTA, CERRADA, CONFIGURADA, ESCRUTADA, ROL_VOTANTE
from evote.core.serialization import canonical_ballot_bytes
from evote.core.voter_device import VoterDevice
from evote.db.repository import Repository


def _sembrar(config, num_votantes, candidatos):
    """siembra una elección con una contraseña conocida para todos"""
    claves = {"autoridad": CLAVE_DEMO}
    claves.update({"votante%d" % i: CLAVE_DEMO for i in range(1, num_votantes + 1)})
    resultado = demo_data.seed(config, num_voters=num_votantes, candidates=candidatos, passwords=claves)
    return Repository(config.db_path), resultado["election_id"]


@pytest.mark.parametrize("num_candidatos", [2, 3, 5])
def test_flujo_completo_con_20_votantes(tmp_path, num_candidatos):
    """el conteo cifrado es igual al conteo en claro"""
    config = hacer_config(tmp_path)
    nombres = ["candidato %d" % i for i in range(num_candidatos)]
    repo, election_id = _sembrar(config, 20, nombres)
    azar = random.Random(num_candidatos)
    votos_en_claro = [0] * num_candidatos
    eleccion = repo.get_election(election_id)
    for i in range(1, 21):
        usuario = repo.get_user_by_username("votante%d" % i)
        eleccion_elegida = azar.randrange(num_candidatos)
        votos_en_claro[eleccion_elegida] += 1
        payload, _ = VoterDevice(usuario.username, config).cast(eleccion, eleccion_elegida)
        ballot_box.submit(repo, usuario, election_id, payload)
    actor = repo.get_user_by_username("autoridad")
    authority.close_election(repo, actor, election_id)
    resultado = authority.run_tally(repo, config, actor, election_id)
    assert resultado.totals == votos_en_claro
    assert resultado.consistent
    assert repo.get_election(election_id).state == ESCRUTADA
    assert ledger.verify_chain(repo, election_id).ok
    repo.close()


def test_estados_solo_hacia_adelante(entorno):
    """no se puede saltar ni retroceder y solo la autoridad cambia el estado"""
    repo, eid, actor = entorno["repo"], entorno["election_id"], entorno["autoridad"]
    votante = repo.get_user_by_username("votante1")
    assert repo.get_election(eid).state == ABIERTA
    with pytest.raises(authority.AuthorityError):
        authority.open_election(repo, actor, eid)
    with pytest.raises(authority.AuthorityError):
        authority.close_election(repo, votante, eid)
    with pytest.raises(authority.AuthorityError):
        authority.run_tally(repo, entorno["config"], actor, eid)
    authority.close_election(repo, actor, eid)
    assert repo.get_election(eid).state == CERRADA


def test_clave_privada_solo_con_eleccion_cerrada(entorno):
    """descifrar totales con la elección abierta se rechaza"""
    with pytest.raises(authority.AuthorityError):
        authority.decrypt_totals(entorno["repo"], entorno["config"], entorno["election_id"], [1, 1, 1])


def test_eleccion_sin_votos(entorno):
    """sin papeletas todos los totales son cero y es consistente"""
    repo, eid, actor = entorno["repo"], entorno["election_id"], entorno["autoridad"]
    authority.close_election(repo, actor, eid)
    resultado = authority.run_tally(repo, entorno["config"], actor, eid)
    assert resultado.totals == [0, 0, 0]
    assert resultado.consistent


def test_eleccion_configurada_al_crear(config):
    """una elección recién creada está CONFIGURADA y la clave privada queda en un archivo 600"""
    repo, election_id = _sembrar(config, 2, ["a", "b"])
    actor = repo.get_user_by_username("autoridad")
    nueva = authority.create_election(repo, config, actor, "otra", ["x", "y"])
    assert repo.get_election(nueva).state == CONFIGURADA
    archivo = config.keys_dir / ("election_%d_paillier.json" % nueva)
    assert archivo.exists()
    assert oct(archivo.stat().st_mode & 0o777) == "0o600"
    assert "\"p\"" not in archivo.read_text()
    repo.close()


def test_recibo_y_cadena(entorno):
    """cada papeleta recibe su recibo, posición y eslabón distinto"""
    repo, eid, config = entorno["repo"], entorno["election_id"], entorno["config"]
    eleccion = repo.get_election(eid)
    recibos = []
    for i in (1, 2, 3):
        usuario = repo.get_user_by_username("votante%d" % i)
        payload, trace = VoterDevice(usuario.username, config).cast(eleccion, i % 3)
        recibo = ballot_box.submit(repo, usuario, eid, payload)
        assert recibo["ballot_hash"] == trace["hash"]
        assert recibo["seq"] == i
        recibos.append(recibo)
    assert len({r["chain_hash"] for r in recibos}) == 3
    guardada = repo.get_ballot_by_hash(eid, recibos[0]["ballot_hash"])
    assert guardada.seq == 1


def test_trace_no_se_guarda(entorno):
    """el vector en claro no aparece en ninguna columna de la base"""
    repo, eid, config = entorno["repo"], entorno["election_id"], entorno["config"]
    usuario = repo.get_user_by_username("votante1")
    payload, trace = VoterDevice("votante1", config).cast(repo.get_election(eid), 1)
    ballot_box.submit(repo, usuario, eid, payload)
    assert trace["vector"] == [0, 1, 0]
    fila = repo.execute_raw("SELECT * FROM ballots").fetchone()
    assert "vector" not in str(dict(fila))


def test_login_y_token(entorno):
    """acceso correcto devuelve el usuario y el token se firma y se verifica"""
    config, repo = entorno["config"], entorno["repo"]
    user = auth.login(repo, config, "votante1", CLAVE_DEMO)
    assert user.role == ROL_VOTANTE
    secreto = session_token.get_secret(config)
    token = session_token.make_token(secreto, user.id, user.role)
    assert session_token.verify_token(secreto, token)["user_id"] == user.id


def test_serializacion_canonica():
    """los bytes canónicos empiezan con EVOTE y llevan las celdas en hexadecimal"""
    assert canonical_ballot_bytes(7, [255, 16]) == b"EVOTE|7|ff|10"


def test_cli_recorrido(tmp_path, monkeypatch, capsys):
    """votar, cerrar, escrutar y ver resultados desde la cli"""
    config = hacer_config(tmp_path)
    _sembrar(config, 3, ["a", "b", "c"])
    monkeypatch.setenv("EVOTE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("EVOTE_PBKDF2_ITERATIONS", "5")
    monkeypatch.setenv("EVOTE_SECRET", "x")
    assert cli_main(["estado"]) == 0
    assert cli_main(["votar", "--usuario", "votante1", "--clave", CLAVE_DEMO, "--candidato", "2"]) == 0
    assert cli_main(["votar", "--usuario", "votante1", "--clave", CLAVE_DEMO, "--candidato", "2"]) == 1
    assert cli_main(["verificar"]) == 0
    assert cli_main(["cerrar", "--clave", CLAVE_DEMO]) == 0
    assert cli_main(["escrutar", "--clave", CLAVE_DEMO]) == 0
    salida = capsys.readouterr().out
    assert "b: 1" in salida
    assert "cadena íntegra" in salida
