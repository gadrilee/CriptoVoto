"""token de sesión firmado con hmac-sha256 propio y token csrf

qué hace: crea y valida el contenido de la cookie de sesión sin usar flask.session
matemática: token = base64url(json) . base64url(hmac-sha256(secreto, json))
cómo se prueba: tests/test_web.py altera el token y lo vence, y tests/test_attacks.py lo repite
qué decir en la defensa: sin el secreto nadie puede fabricar ni modificar un token, y la firma se compara en tiempo constante
"""
import base64
import json
import os
import secrets
import time

from evote.config import restrict_permissions
from evote.crypto.hmac_kdf import constant_time_equal, hmac_sha256


def _b64_codificar(datos):
    """base64 seguro para url y sin relleno"""
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _b64_decodificar(texto):
    """inverso de _b64_codificar, repone el relleno"""
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def get_secret(config):
    """secreto de firma, sale de EVOTE_SECRET y si falta se crea en data/.secret"""
    if config.secret:
        return config.secret.encode()
    ruta = config.data_dir / ".secret"
    config.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        # creación exclusiva, si dos procesos arrancan a la vez solo uno escribe el secreto
        descriptor = os.open(str(ruta), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as archivo:
            archivo.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    restrict_permissions(ruta)
    return ruta.read_text().strip().encode()


def make_token(secret, user_id, role, minutes=30, ahora=None):
    """arma el token con usuario, rol, vencimiento y csrf, y lo firma"""
    ahora = int(time.time()) if ahora is None else ahora
    contenido = {"user_id": user_id, "role": role, "exp": ahora + minutes * 60, "csrf": secrets.token_hex(16)}
    cuerpo = json.dumps(contenido, separators=(",", ":")).encode()
    firma = hmac_sha256(secret, cuerpo)
    return _b64_codificar(cuerpo) + "." + _b64_codificar(firma)


def verify_token(secret, token, ahora=None):
    """devuelve el contenido si la firma es válida y no venció, si no devuelve None"""
    ahora = int(time.time()) if ahora is None else ahora
    try:
        cuerpo_b64, firma_b64 = token.split(".")
        cuerpo = _b64_decodificar(cuerpo_b64)
        firma = _b64_decodificar(firma_b64)
        # se recalcula la firma y se compara sin cortocircuito
        if not constant_time_equal(firma, hmac_sha256(secret, cuerpo)):
            return None
        contenido = json.loads(cuerpo)
    except (ValueError, TypeError, AttributeError):
        return None
    if contenido.get("exp", 0) <= ahora:
        return None
    return contenido
