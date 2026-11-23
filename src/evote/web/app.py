"""fábrica de la aplicación flask

qué hace: crea la app, conecta la base de datos por petición, registra controladores y manejadores de error
matemática: ninguna, no hay lógica criptográfica en la web
cómo se prueba: tests/test_web.py crea la app con create_app y un cliente de pruebas
qué decir en la defensa: la web solo recibe formularios y llama al núcleo, el mvc vive aquí con vistas en templates
"""
import os
from pathlib import Path

from flask import Flask, g, render_template

from evote.config import load_config
from evote.core import demo_data, lab, session_token
from evote.db.repository import Repository
from evote.web import security
from evote.web.controllers import admin, auth, lab as lab_controller, public, voter

CARPETA_WEB = Path(__file__).resolve().parent


def _registrar_manejadores_de_error(app):
    """páginas de error con el mismo diseño que el resto del sitio"""
    titulos = {400: "Petición inválida", 403: "Acceso denegado", 404: "No encontrado", 500: "Error interno"}

    def mostrar(error):
        """dibuja la página de error con su código http"""
        codigo = getattr(error, "code", 500)
        detalle = getattr(error, "description", "") if codigo != 500 else "algo salió mal en el servidor"
        return render_template("error.html", codigo=codigo, titulo=titulos.get(codigo, "Error"), detalle=detalle), codigo

    for codigo in titulos:
        app.register_error_handler(codigo, mostrar)


def _acortar_en_medio(texto, extremo=10):
    """filtro de plantilla, deja el inicio y el final de un hexadecimal largo con puntos suspensivos"""
    texto = str(texto)
    if len(texto) <= extremo * 2 + 1:
        return texto
    return texto[:extremo] + "…" + texto[-extremo:]


def _configurar(app, config):
    """guarda en app.config la configuración, el secreto y las claves del laboratorio, y activa el proxy si se pide"""
    app.config["EVOTE"] = config
    app.config["EVOTE_SECRET"] = session_token.get_secret(config)
    app.config["EVOTE_COOKIE_SECURE"] = os.environ.get("EVOTE_COOKIE_SECURE", "0") == "1"
    app.config["EVOTE_LAB"] = lab.create_lab_keys()
    if os.environ.get("EVOTE_BEHIND_PROXY", "0") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


def _registrar_ciclo_de_peticion(app, config):
    """conecta la base de datos y la sesión a cada petición y la cierra al terminar"""

    @app.before_request
    def antes_de_cada_peticion():
        """abre la base de datos, carga la sesión y valida csrf"""
        g.repo = Repository(config.db_path, crear_tablas=False)
        security.cargar_sesion()
        security.exigir_csrf()

    @app.teardown_request
    def cerrar_base(_error):
        """cierra la conexión al terminar la petición"""
        repo = g.pop("repo", None)
        if repo is not None:
            repo.close()

    @app.context_processor
    def variables_de_plantilla():
        """datos disponibles en todas las plantillas, sin claves privadas"""
        static_img = CARPETA_WEB / "static" / "img"
        return {
            "usuario": g.get("user"),
            "csrf_token": g.get("csrf", ""),
            "logos": (static_img / "ficct.png").exists() and (static_img / "uagrm.jpeg").exists(),
        }


def create_app(config=None):
    """arma la aplicación con la configuración recibida o la del entorno"""
    config = config or load_config()
    app = Flask(__name__, template_folder=str(CARPETA_WEB / "templates"), static_folder=str(CARPETA_WEB / "static"))
    _configurar(app, config)
    # se crean las tablas una sola vez, y los logos se copian si faltan
    Repository(config.db_path).close()
    demo_data.copy_logos(CARPETA_WEB / "static" / "img")
    _registrar_ciclo_de_peticion(app, config)
    app.add_template_filter(_acortar_en_medio, "corto")
    app.after_request(security.agregar_cabeceras)
    for modulo in (public, auth, voter, admin, lab_controller):
        app.register_blueprint(modulo.bp)
    _registrar_manejadores_de_error(app)
    return app


def main():
    """arranca el servidor de desarrollo en el puerto 5000, para producción se usa gunicorn"""
    app = create_app()
    app.run(host=os.environ.get("EVOTE_HOST", "127.0.0.1"), port=int(os.environ.get("EVOTE_PORT", "5000")))


if __name__ == "__main__":
    main()
