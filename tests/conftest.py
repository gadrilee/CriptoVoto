"""configuración compartida de los tests

qué hace: ofrece una configuración temporal con claves pequeñas y una elección sembrada
matemática: paillier de 256 bits y rsa de 512 bits para que los tests sean rápidos
cómo se prueba: lo usan test_core_flow, test_attacks y test_web
qué decir en la defensa: los tamaños de clave son pequeños solo en los tests, la demo usa 1024 bits
"""
import pytest

from evote.config import Config
from evote.core import demo_data
from evote.db.repository import Repository

CLAVE_DEMO = "clave-de-prueba"


def hacer_config(carpeta):
    """configuración con rutas temporales y valores pequeños"""
    return Config(
        key_bits=256,
        rsa_bits=512,
        pbkdf2_iterations=5,
        data_dir=carpeta,
        db_path=carpeta / "evote.db",
        secret="secreto-de-prueba-para-hmac",
    )


@pytest.fixture
def config(tmp_path):
    """configuración nueva por cada test"""
    return hacer_config(tmp_path)


@pytest.fixture
def entorno(config):
    """base sembrada con autoridad, 8 votantes y una elección abierta"""
    passwords = {"autoridad": CLAVE_DEMO}
    passwords.update({"votante%d" % i: CLAVE_DEMO for i in range(1, 9)})
    resultado = demo_data.seed(config, num_voters=8, passwords=passwords)
    repo = Repository(config.db_path)
    yield {
        "config": config,
        "repo": repo,
        "election_id": resultado["election_id"],
        "autoridad": repo.get_user_by_username("autoridad"),
    }
    repo.close()


def usuario(entorno, nombre):
    """busca un usuario sembrado por nombre"""
    return entorno["repo"].get_user_by_username(nombre)

