"""registro, inicio de sesión, contraseñas con pbkdf2 y bloqueo por intentos

qué hace: guarda contraseñas con sal y pbkdf2, valida el acceso y bloquea tras varios fallos
matemática: hash = pbkdf2-hmac-sha256 de la contraseña con sal aleatoria de 16 bytes
cómo se prueba: tests/test_attacks.py fuerza bruta y tests/test_core_flow.py acceso normal
qué decir en la defensa: la sal evita tablas precalculadas y las iteraciones encarecen cada intento
"""
import secrets
import time

from evote.crypto.hmac_kdf import constant_time_equal, pbkdf2_hmac_sha256

MENSAJE_GENERICO = "Usuario o contraseña incorrectos"


class AuthError(Exception):
    """error de acceso, el mensaje es siempre genérico para no revelar si el usuario existe"""


def hash_password(password, iterations):
    """genera una sal de 16 bytes y devuelve sal e hash en hexadecimal
    el hash sale de pbkdf2 con las iteraciones configuradas"""
    sal = secrets.token_bytes(16)
    derivado = pbkdf2_hmac_sha256(password.encode("utf-8"), sal, iterations)
    return sal.hex(), derivado.hex()


def verify_password(password, salt_hex, hash_hex, iterations):
    """recalcula pbkdf2 con la sal guardada y compara en tiempo constante"""
    derivado = pbkdf2_hmac_sha256(password.encode("utf-8"), bytes.fromhex(salt_hex), iterations)
    return constant_time_equal(derivado, bytes.fromhex(hash_hex))


def register_user(repo, config, username, password, role, rsa_public):
    """crea un usuario con su contraseña protegida y su clave pública rsa"""
    sal, derivado = hash_password(password, config.pbkdf2_iterations)
    return repo.create_user(
        username, role, sal, derivado, config.pbkdf2_iterations, format(rsa_public.n, "x"), rsa_public.e
    )


def _registrar_fallo(repo, config, user, ahora):
    """suma un intento fallido y bloquea al llegar al máximo, el bloqueo queda en la base de datos"""
    fallos = user.failed_attempts + 1
    if fallos >= config.max_failed_attempts:
        repo.set_login_state(user.id, 0, ahora + config.lock_seconds)
    else:
        repo.set_login_state(user.id, fallos, user.locked_until)


def login(repo, config, username, password, ahora=None):
    """valida usuario y contraseña, devuelve el usuario o lanza AuthError genérico
    si el usuario no existe igual se calcula un pbkdf2 para no filtrar por tiempo"""
    ahora = int(time.time()) if ahora is None else ahora
    user = repo.get_user_by_username(username)
    if user is None:
        # trabajo falso para que existir o no tarde lo mismo
        pbkdf2_hmac_sha256(password.encode("utf-8"), b"\x00" * 16, config.pbkdf2_iterations)
        raise AuthError(MENSAJE_GENERICO)
    # durante el bloqueo se rechaza incluso la contraseña correcta
    if user.locked_until > ahora:
        raise AuthError(MENSAJE_GENERICO)
    if not verify_password(password, user.pw_salt, user.pw_hash, user.pw_iterations):
        _registrar_fallo(repo, config, user, ahora)
        raise AuthError(MENSAJE_GENERICO)
    repo.set_login_state(user.id, 0, 0)
    return user
