"""la autoridad electoral, crea la elección, cambia su estado y descifra solo los totales

qué hace: genera la clave paillier, guarda la privada en data/keys y descifra únicamente los productos agregados
matemática: la clave privada lam y mu descifra el producto de cada columna, nunca una papeleta individual
cómo se prueba: tests/test_core_flow.py recorre todos los estados y tests/test_attacks.py intenta saltarlos
qué decir en la defensa: la clave privada se carga solo al escrutar, con la elección cerrada, y se suelta enseguida
"""
from datetime import datetime

from evote.core import tally
from evote.core.models import ABIERTA, CERRADA, CONFIGURADA, ESCRUTADA, ESTADOS, ROL_AUTORIDAD
from evote.core.serialization import paillier_private_from_json, paillier_private_to_json
from evote.config import restrict_permissions
from evote.crypto import paillier


class AuthorityError(Exception):
    """error de la autoridad, por ejemplo una transición de estado no permitida"""


def _exigir_autoridad(actor):
    """solo un usuario con rol de autoridad puede ejecutar estas acciones"""
    if actor is None or actor.role != ROL_AUTORIDAD:
        raise AuthorityError("solo la autoridad puede hacer esto")


def _ruta_clave(config, election_id):
    """ruta del archivo con la clave privada de la elección"""
    return config.keys_dir / ("election_%d_paillier.json" % election_id)


def create_election(repo, config, actor, name, candidates, key_bits=None, candidate_photos=None):
    """crea la elección, genera el par paillier, guarda la pública en la base y la privada en un archivo
    la elección nace en estado CONFIGURADA"""
    _exigir_autoridad(actor)
    if len(candidates) < 2:
        raise AuthorityError("se necesitan al menos dos candidatos")
    pk, sk = paillier.keygen(key_bits or config.key_bits)
    election_id = repo.create_election(
        name, CONFIGURADA, format(pk.n, "x"), pk.n.bit_length(), datetime.now().isoformat(timespec="seconds")
    )
    fotos = candidate_photos or []
    for posicion, nombre in enumerate(candidates):
        ruta_foto = ""
        if posicion < len(fotos) and fotos[posicion] is not None:
            datos_foto, ext = fotos[posicion]
            config.photos_dir.mkdir(parents=True, exist_ok=True)
            nombre_archivo = "election_%d_cand_%d.%s" % (election_id, posicion, ext)
            (config.photos_dir / nombre_archivo).write_bytes(datos_foto)
            ruta_foto = nombre_archivo
        repo.add_candidate(election_id, nombre, posicion, ruta_foto)
    config.keys_dir.mkdir(parents=True, exist_ok=True)
    ruta = _ruta_clave(config, election_id)
    ruta.write_text(paillier_private_to_json(sk))
    restrict_permissions(ruta)
    return election_id


def advance_state(repo, actor, election_id, new_state):
    """mueve la elección un paso hacia adelante, nunca se salta ni retrocede"""
    _exigir_autoridad(actor)
    eleccion = repo.get_election(election_id)
    if eleccion is None:
        raise AuthorityError("la elección no existe")
    siguiente = ESTADOS.index(eleccion.state) + 1
    if siguiente >= len(ESTADOS) or ESTADOS[siguiente] != new_state:
        raise AuthorityError("transición no permitida de %s a %s" % (eleccion.state, new_state))
    repo.set_election_state(election_id, new_state)


def open_election(repo, actor, election_id):
    """pasa de CONFIGURADA a ABIERTA"""
    advance_state(repo, actor, election_id, ABIERTA)


def close_election(repo, actor, election_id):
    """pasa de ABIERTA a CERRADA"""
    advance_state(repo, actor, election_id, CERRADA)


def decrypt_totals(repo, config, election_id, products):
    """único lugar donde se carga la clave privada, y solo con la elección cerrada
    descifra cada producto, suelta la clave y devuelve los totales"""
    eleccion = repo.get_election(election_id)
    if eleccion.state != CERRADA:
        raise AuthorityError("la clave privada solo se usa con la elección cerrada")
    sk = paillier_private_from_json(_ruta_clave(config, election_id).read_text())
    totales = [paillier.decrypt(sk, producto) for producto in products]
    # se suelta la referencia, python no garantiza borrar el entero de la memoria
    del sk
    return totales


def run_tally(repo, config, actor, election_id):
    """escrutinio completo, verifica la cadena, multiplica por columna, descifra y revisa consistencia
    guarda el resultado y pasa la elección a ESCRUTADA"""
    _exigir_autoridad(actor)
    eleccion = repo.get_election(election_id)
    if eleccion.state != CERRADA:
        raise AuthorityError("la elección debe estar CERRADA para escrutar")
    productos = tally.compute_products(repo, election_id)
    totales = decrypt_totals(repo, config, election_id, productos)
    consistente, mensaje = tally.check_consistency(totales, repo.count_ballots(election_id))
    ahora = datetime.now().isoformat(timespec="seconds")
    repo.save_tally(election_id, productos, totales, consistente, ahora)
    repo.set_election_state(election_id, ESCRUTADA)
    resultado = repo.get_tally(election_id)
    resultado.message = mensaje
    return resultado
