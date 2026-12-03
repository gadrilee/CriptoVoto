"""datos de demostración, autoridad, votantes con claves y una elección

qué hace: crea usuarios con contraseña y clave rsa, una elección con claves paillier y copia los logos
matemática: ninguna propia, reutiliza keygen de rsa y de paillier
cómo se prueba: tests/test_core_flow.py y tests/test_web.py siembran una base temporal con esta función
qué decir en la defensa: aquí nacen las claves privadas de cada votante y de la elección, siempre en data/keys
"""
import secrets
import shutil
from pathlib import Path

from evote import config as cfg
from evote.core import auth, authority
from evote.core.models import ROL_AUTORIDAD, ROL_VOTANTE
from evote.core.voter_device import create_voter_keys
from evote.db.repository import Repository

CANDIDATOS_DEMO = ["UN", "LIBRE", "PDC"]
FOTOS_DEMO = {"UN": "demo_un.jpg", "LIBRE": "demo_libre.jpg", "PDC": "demo_pdc.jpg"}
ALFABETO = "abcdefghijkmnpqrstuvwxyz23456789"


def _contrasena_aleatoria(largo=10):
    """contraseña de demostración legible, sin letras que se confunden"""
    return "".join(secrets.choice(ALFABETO) for _ in range(largo))


def copy_logos(static_img_dir):
    """copia los logos de Resources a static/img con nombres cortos, si faltan se omite sin error"""
    destino = Path(static_img_dir)
    destino.mkdir(parents=True, exist_ok=True)
    pares = [(cfg.LOGO_FICCT, destino / "ficct.png"), (cfg.LOGO_UAGRM, destino / "uagrm.jpeg")]
    for origen, copia in pares:
        if origen.exists():
            shutil.copyfile(origen, copia)


def seed(config, num_voters=8, candidates=None, abrir=True, passwords=None, crear_eleccion=True):
    """crea autoridad, votantes y opcionalmente una elección demo
    devuelve las credenciales en claro, es la única vez que existen fuera de la base"""
    repo = Repository(config.db_path)
    passwords = dict(passwords or {})
    usuarios = [("autoridad", ROL_AUTORIDAD)] + [
        ("votante%d" % i, ROL_VOTANTE) for i in range(1, num_voters + 1)
    ]
    credenciales = {}
    for nombre, rol in usuarios:
        clave = passwords.get(nombre) or _contrasena_aleatoria()
        auth.register_user(repo, config, nombre, clave, rol, create_voter_keys(config, nombre))
        credenciales[nombre] = clave
    election_id = None
    if crear_eleccion:
        actor = repo.get_user_by_username("autoridad")
        lista_candidatos = candidates or CANDIDATOS_DEMO
        carpeta_img = Path(__file__).resolve().parents[1] / "web" / "static" / "img"
        fotos = []
        for nombre in lista_candidatos:
            archivo = FOTOS_DEMO.get(nombre)
            ruta = carpeta_img / archivo if archivo else None
            fotos.append((ruta.read_bytes(), "jpg") if ruta and ruta.exists() else None)
        election_id = authority.create_election(
            repo, config, actor, "Presidenciales", lista_candidatos, candidate_photos=fotos,
        )
        if abrir:
            authority.open_election(repo, actor, election_id)
    repo.close()
    return {"credentials": credenciales, "election_id": election_id}
