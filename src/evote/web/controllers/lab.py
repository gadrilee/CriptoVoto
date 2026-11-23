"""controlador del laboratorio didáctico

qué hace: sirve la pantalla del laboratorio y dos apis json que llaman a core/lab
matemática: ninguna en el controlador, la demo del homomorfismo y de la firma vive en core/lab
cómo se prueba: tests/test_web.py llama a las dos apis
qué decir en la defensa: el laboratorio usa claves efímeras de 256 y 512 bits, nunca las de la elección
"""
from flask import Blueprint, current_app, jsonify, render_template, request

from evote.core import lab

bp = Blueprint("lab", __name__)


@bp.route("/laboratorio")
def laboratorio():
    """pantalla del laboratorio"""
    return render_template("lab.html")


@bp.route("/api/lab/paillier", methods=["POST"])
def api_paillier():
    """cifra dos números, multiplica los cifrados y descifra"""
    datos = request.get_json(silent=True) or {}
    try:
        return jsonify(lab.paillier_demo(current_app.config["EVOTE_LAB"], datos.get("a"), datos.get("b")))
    except (TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400


@bp.route("/api/lab/rsa", methods=["POST"])
def api_rsa():
    """firma un mensaje y prueba la firma contra una copia con un bit alterado"""
    datos = request.get_json(silent=True) or {}
    try:
        return jsonify(lab.rsa_demo(current_app.config["EVOTE_LAB"], datos.get("mensaje", ""), datos.get("bit", 0)))
    except (TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400
