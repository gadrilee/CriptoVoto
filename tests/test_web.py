"""pruebas de la capa web con el cliente de pruebas de flask

qué hace: recorre login, votar, recibo, cierre, escrutinio y resultados, y prueba los ataques web
matemática: ninguna propia, solo verifica respuestas http, cookies y tokens
cómo se prueba: cliente de pruebas con una base temporal sembrada con claves pequeñas
qué decir en la defensa: un votante no entra al panel, un post sin csrf falla, y un token alterado o vencido no sirve
"""
import io
import re

import pytest

from conftest import CLAVE_DEMO, hacer_config
from evote.core import demo_data, session_token
from evote.web.app import create_app


@pytest.fixture
def app(tmp_path):
    """aplicación con base sembrada y elección abierta"""
    config = hacer_config(tmp_path)
    claves = {"autoridad": CLAVE_DEMO}
    claves.update({"votante%d" % i: CLAVE_DEMO for i in range(1, 9)})
    demo_data.seed(config, num_voters=8, passwords=claves)
    return create_app(config)


@pytest.fixture
def client(app):
    """cliente nuevo sin sesión"""
    return app.test_client()


def sacar_csrf(respuesta):
    """extrae el token csrf del meta de la página"""
    return re.search(r'name="csrf-token" content="([0-9a-f]+)"', respuesta.get_data(as_text=True)).group(1)


def entrar(client, usuario, clave=CLAVE_DEMO):
    """inicia sesión usando el token csrf anónimo de la cookie"""
    pagina = client.get("/login")
    return client.post("/login", data={"usuario": usuario, "clave": clave, "csrf_token": sacar_csrf(pagina)})


def post(client, ruta, **campos):
    """post con el csrf de la sesión actual"""
    campos["csrf_token"] = sacar_csrf(client.get("/"))
    return client.post(ruta, data=campos)


def test_salud_y_portada(client):
    """el healthcheck y la portada responden"""
    assert client.get("/salud").get_json() == {"estado": "ok"}
    pagina = client.get("/")
    assert pagina.status_code == 200
    assert "Presidenciales" in pagina.get_data(as_text=True)
    assert "Content-Security-Policy" in pagina.headers


def test_login_incorrecto(client):
    """clave mala da 401 y un mensaje genérico"""
    respuesta = entrar(client, "votante1", "mala")
    assert respuesta.status_code == 401
    assert "Usuario o contraseña incorrectos" in respuesta.get_data(as_text=True)


def test_cookie_de_sesion_segura(client):
    """la cookie es httponly y samesite strict"""
    respuesta = entrar(client, "votante1")
    assert respuesta.status_code == 302
    cookie = [c for c in respuesta.headers.getlist("Set-Cookie") if c.startswith("evote_session")][0]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie


def test_recorrido_completo(client, app):
    """login, votar, recibo, cierre, escrutinio y resultados"""
    entrar(client, "votante1")
    pagina = client.get("/votar")
    assert pagina.status_code == 200 and "UN" in pagina.get_data(as_text=True)
    revision = post(client, "/votar/revisar", candidato="1")
    assert "LIBRE" in revision.get_data(as_text=True)
    envio = post(client, "/votar/enviar", candidato="1")
    texto = envio.get_data(as_text=True)
    assert envio.status_code == 200 and "Inspector criptográfico" in texto
    recibo = re.search(r'data-full="([0-9a-f]{64})"', texto).group(1)
    assert client.get("/recibo/" + recibo).status_code == 200
    # un segundo voto se rechaza
    assert post(client, "/votar/enviar", candidato="0").status_code == 400
    assert "Ya votaste" in client.get("/votar").get_data(as_text=True)
    client.post("/logout", data={"csrf_token": sacar_csrf(client.get("/"))})
    # votante2 también vota por el mismo candidato
    entrar(client, "votante2")
    post(client, "/votar/enviar", candidato="1")
    client.post("/logout", data={"csrf_token": sacar_csrf(client.get("/"))})
    # transparencia pública
    assert recibo in client.get("/transparencia").get_data(as_text=True)
    verificada = client.post("/transparencia/verificar", data={"csrf_token": sacar_csrf(client.get("/transparencia")), "recibo": recibo})
    assert "Cadena íntegra" in verificada.get_data(as_text=True)
    assert "Recibo encontrado en la posición 1" in verificada.get_data(as_text=True)
    assert "Aún no hay resultados" in client.get("/resultados").get_data(as_text=True)
    # la autoridad cierra y escruta
    entrar(client, "autoridad")
    assert post(client, "/admin/escrutar").status_code == 400
    assert "cerrada" in post(client, "/admin/cerrar").get_data(as_text=True)
    escrutinio = post(client, "/admin/escrutar").get_data(as_text=True)
    assert "Escrutinio paso a paso" in escrutinio
    resultados = client.get("/resultados").get_data(as_text=True)
    assert "2 votos" in resultados and "Cadena de papeletas íntegra" in resultados


def test_8a_votante_no_entra_al_admin(client):
    """un votante recibe 403 en el panel y en sus acciones"""
    entrar(client, "votante1")
    assert client.get("/admin").status_code == 403
    assert post(client, "/admin/cerrar").status_code == 403


def test_8b_post_sin_csrf(client):
    """sin token csrf el post responde 400"""
    entrar(client, "autoridad")
    assert client.post("/admin/cerrar").status_code == 400
    assert client.post("/admin/cerrar", data={"csrf_token": "malo"}).status_code == 400
    # también el login anónimo exige csrf
    assert client.post("/login", data={"usuario": "x", "clave": "y"}).status_code == 400


def test_8c_token_alterado(app, client):
    """un token con la firma cambiada no sirve y se vuelve al login"""
    entrar(client, "votante1")
    cookie = client.get_cookie("evote_session").value
    cuerpo, firma = cookie.split(".")
    alterado = cuerpo + "." + firma[:-2] + ("AA" if not firma.endswith("AA") else "BB")
    client.set_cookie("evote_session", alterado)
    respuesta = client.get("/votar")
    assert respuesta.status_code == 302 and "/login" in respuesta.headers["Location"]


def test_8d_token_vencido(app, client):
    """un token vencido hace caer la sesión"""
    config = app.config["EVOTE"]
    secreto = app.config["EVOTE_SECRET"]
    usuario = demo_data.Repository(config.db_path).get_user_by_username("votante1")
    viejo = session_token.make_token(secreto, usuario.id, "votante", minutes=30, ahora=1000)
    client.set_cookie("evote_session", viejo)
    respuesta = client.get("/votar")
    assert respuesta.status_code == 302 and "/login" in respuesta.headers["Location"]


def test_8e_rol_falsificado_en_token(app, client):
    """un token firmado con otro secreto no sirve"""
    config = app.config["EVOTE"]
    usuario = demo_data.Repository(config.db_path).get_user_by_username("votante1")
    falso = session_token.make_token(b"otro-secreto", usuario.id, "autoridad")
    client.set_cookie("evote_session", falso)
    assert client.get("/admin").status_code == 302


def test_resultados_antes_de_escrutar_no_filtran(client):
    """sin escrutinio no se muestra ningún total"""
    texto = client.get("/resultados").get_data(as_text=True)
    assert "votos ·" not in texto


def test_laboratorio_apis(client):
    """paillier suma y rsa detecta el bit alterado"""
    token = sacar_csrf(client.get("/laboratorio"))
    cabecera = {"X-CSRF-Token": token}
    suma = client.post("/api/lab/paillier", json={"a": 7, "b": 5}, headers=cabecera).get_json()
    assert suma["descifrado"] == 12 and suma["coincide"]
    firma = client.post("/api/lab/rsa", json={"mensaje": "hola", "bit": 3}, headers=cabecera).get_json()
    assert firma["verifica_original"] is True and firma["verifica_alterado"] is False
    assert client.post("/api/lab/paillier", json={"a": -1, "b": 5}, headers=cabecera).status_code == 400
    assert client.post("/api/lab/paillier", json={"a": 1, "b": 2}).status_code == 400


def test_pagina_inexistente(client):
    """404 con el diseño del sitio"""
    assert client.get("/no-existe").status_code == 404


def test_autoridad_crea_nueva_eleccion_tras_escrutar(client):
    """no deja crear mientras está abierta, pero sí tras escrutar y permite subir fotos"""
    entrar(client, "votante1")
    assert post(client, "/admin/nueva", nombre="Otra", candidato_nombre=["A", "B"]).status_code == 403
    client.post("/logout", data={"csrf_token": sacar_csrf(client.get("/"))})

    entrar(client, "autoridad")
    assert "Crear una nueva elección" not in client.get("/admin").get_data(as_text=True)
    assert post(client, "/admin/nueva", nombre="Otra", candidato_nombre=["A", "B"]).status_code == 400
    post(client, "/admin/cerrar")
    post(client, "/admin/escrutar")
    assert "Crear una nueva elección" in client.get("/admin").get_data(as_text=True)

    assert post(client, "/admin/nueva", nombre=" ", candidato_nombre=["A", "B"]).status_code == 400
    assert post(client, "/admin/nueva", nombre="Nueva", candidato_nombre=["SoloUno"]).status_code == 400
    assert post(client, "/admin/nueva", nombre="Nueva", candidato_nombre=["A", "A"]).status_code == 400
    assert post(
        client,
        "/admin/nueva",
        nombre="Nueva",
        candidato_nombre=["A", "B"],
        candidato_foto=[(io.BytesIO(b"no-es-imagen"), "malo.txt"), (io.BytesIO(b""), "")],
    ).status_code == 400

    png_minimo = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    creada = client.post(
        "/admin/nueva",
        data={
            "csrf_token": sacar_csrf(client.get("/")),
            "nombre": "Elección 2026",
            "candidato_nombre": ["Lista Roja", "Lista Azul"],
            "candidato_foto": [(io.BytesIO(png_minimo), "roja.png"), (io.BytesIO(b""), "")],
        },
        content_type="multipart/form-data",
    )
    assert creada.status_code == 200
    assert "Elección 2026" in creada.get_data(as_text=True)
    assert "Abrir elección" in creada.get_data(as_text=True)
    post(client, "/admin/abrir")
    client.post("/logout", data={"csrf_token": sacar_csrf(client.get("/"))})

    entrar(client, "votante1")
    votar = client.get("/votar").get_data(as_text=True)
    assert "Lista Roja" in votar and "Lista Azul" in votar
    foto_match = re.search(r'src="(/candidatos/\d+/foto)"', votar)
    assert foto_match is not None
    assert client.get(foto_match.group(1)).status_code == 200
    assert post(client, "/votar/enviar", candidato="0").status_code == 200


def test_login_acceso_rapido_si_hay_credenciales(app, client):
    """muestra el acceso rápido solo cuando existe demo_credenciales.txt"""
    assert "data-demo-usuario" not in client.get("/login").get_data(as_text=True)
    ruta = app.config["EVOTE"].data_dir / "demo_credenciales.txt"
    ruta.write_text("autoridad " + CLAVE_DEMO + "\nvotante1 " + CLAVE_DEMO + "\n", encoding="utf-8")
    html = client.get("/login").get_data(as_text=True)
    assert 'data-demo-usuario="autoridad"' in html
    assert 'data-demo-usuario="votante1"' in html


def test_arranque_en_cero_sin_eleccion(tmp_path):
    """permite sembrar solo usuarios y crear la primera elección desde el panel"""
    config = hacer_config(tmp_path)
    demo_data.seed(config, num_voters=2, passwords={"autoridad": CLAVE_DEMO, "votante1": CLAVE_DEMO}, crear_eleccion=False)
    app = create_app(config)
    c = app.test_client()
    assert "Aún no hay una elección creada" in c.get("/").get_data(as_text=True)
    entrar(c, "votante1")
    assert "Todavía no hay una elección creada" in c.get("/votar").get_data(as_text=True)
    c.post("/logout", data={"csrf_token": sacar_csrf(c.get("/"))})
    entrar(c, "autoridad")
    assert "Crear una nueva elección" in c.get("/admin").get_data(as_text=True)
    creada = post(c, "/admin/nueva", nombre="Primera", candidato_nombre=["Uno", "Dos"])
    assert creada.status_code == 200
    assert "Primera" in creada.get_data(as_text=True)
