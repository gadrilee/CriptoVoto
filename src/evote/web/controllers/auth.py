"""controlador de acceso, login y logout

qué hace: recibe usuario y contraseña, llama a core/auth y entrega la cookie de sesión firmada
matemática: ninguna en el controlador, pbkdf2 y hmac viven en core y crypto
cómo se prueba: tests/test_web.py inicia y cierra sesión y prueba el bloqueo
qué decir en la defensa: el mensaje de error es siempre el mismo, exista o no el usuario
"""
from flask import Blueprint, current_app, g, make_response, redirect, render_template, request, url_for

from evote.core import auth, session_token
from evote.web import security

bp = Blueprint("auth", __name__)


def _destino_por_rol(user):
    """cada rol aterriza en su pantalla"""
    return url_for("admin.panel") if user.role == "autoridad" else url_for("voter.votar")


@bp.route("/login", methods=["GET", "POST"])
def login():
    """formulario de acceso, en post valida y entrega la cookie"""
    if request.method == "GET":
        return render_template("login.html", error=None)
    config = current_app.config["EVOTE"]
    try:
        user = auth.login(g.repo, config, request.form.get("usuario", "").strip(), request.form.get("clave", ""))
    except auth.AuthError as error:
        return render_template("login.html", error=str(error)), 401
    token = session_token.make_token(current_app.config["EVOTE_SECRET"], user.id, user.role, config.session_minutes)
    respuesta = make_response(redirect(_destino_por_rol(user)))
    security.poner_cookie_sesion(respuesta, token)
    return respuesta


@bp.route("/logout", methods=["POST"])
def logout():
    """borra la cookie de sesión y vuelve a la portada"""
    respuesta = make_response(redirect(url_for("public.index")))
    respuesta.delete_cookie(security.COOKIE_SESION)
    return respuesta
