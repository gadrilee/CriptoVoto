"""sesión, csrf y control de roles de la capa web

qué hace: carga la sesión desde la cookie, valida csrf en cada post y protege rutas por rol
matemática: usa el token firmado con hmac-sha256 de core/session_token
cómo se prueba: tests/test_web.py prueba 403, csrf faltante, token alterado y token vencido
qué decir en la defensa: sin flask.session, la cookie es nuestro token firmado y se valida en cada petición
"""
import secrets
from functools import wraps

from flask import abort, current_app, g, redirect, request, url_for

from evote.core import session_token

COOKIE_SESION = "evote_session"
COOKIE_CSRF = "evote_csrf"


def cargar_sesion():
    """lee la cookie de sesión, la verifica y deja g.session y g.user
    también prepara el token csrf, el de la sesión o uno anónimo en cookie"""
    g.session = None
    g.user = None
    g.nuevo_csrf_anonimo = None
    token = request.cookies.get(COOKIE_SESION)
    if token:
        contenido = session_token.verify_token(current_app.config["EVOTE_SECRET"], token)
        usuario = g.repo.get_user(contenido["user_id"]) if contenido else None
        # el rol del token debe seguir siendo el de la base de datos
        if usuario is not None and usuario.role == contenido["role"]:
            g.session = contenido
            g.user = usuario
    if g.session:
        g.csrf = g.session["csrf"]
    else:
        g.csrf = request.cookies.get(COOKIE_CSRF) or secrets.token_hex(16)
        if COOKIE_CSRF not in request.cookies:
            g.nuevo_csrf_anonimo = g.csrf


def exigir_csrf():
    """todo post debe traer el token csrf en el campo oculto o en la cabecera, si no responde 400"""
    if request.method != "POST":
        return
    enviado = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    esperado = g.session["csrf"] if g.session else request.cookies.get(COOKIE_CSRF, "")
    if not esperado or not secrets.compare_digest(enviado.encode(), esperado.encode()):
        abort(400, "token csrf inválido o ausente")


def requires_role(rol):
    """decorador, sin sesión redirige al login y con otro rol responde 403"""

    def decorador(vista):
        """envuelve la vista con la comprobación de rol"""

        @wraps(vista)
        def envoltura(*args, **kwargs):
            """redirige sin sesión, responde 403 con otro rol y si no ejecuta la vista"""
            if g.user is None:
                return redirect(url_for("auth.login", siguiente=request.path))
            if g.user.role != rol:
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador


def poner_cookie_sesion(respuesta, token):
    """guarda el token en una cookie httponly y samesite strict"""
    respuesta.set_cookie(
        COOKIE_SESION, token, httponly=True, samesite="Strict",
        secure=current_app.config["EVOTE_COOKIE_SECURE"], max_age=current_app.config["EVOTE"].session_minutes * 60,
    )


def agregar_cabeceras(respuesta):
    """cabeceras de seguridad y cookie csrf anónima si hace falta"""
    if g.get("nuevo_csrf_anonimo"):
        respuesta.set_cookie(
            COOKIE_CSRF, g.nuevo_csrf_anonimo, httponly=True, samesite="Strict",
            secure=current_app.config["EVOTE_COOKIE_SECURE"],
        )
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    respuesta.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; script-src 'self'; frame-ancestors 'none'"
    )
    return respuesta
