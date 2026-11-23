"""pruebas del laboratorio didáctico

qué hace: verifica la demo del homomorfismo y la demo de la firma con un bit alterado
matemática: dec(enc(a) * enc(b)) = a + b y la verificación rsa falla si cambia un bit
cómo se prueba: llama directo a core/lab con claves de demostración
qué decir en la defensa: es la prueba más corta del homomorfismo, con números que se pueden sumar de cabeza
"""
import pytest

from evote.core import lab


@pytest.fixture(scope="module")
def llaves():
    """claves del laboratorio, se generan una vez"""
    return lab.create_lab_keys()


def test_paillier_demo_suma(llaves):
    """el descifrado del producto es la suma"""
    resultado = lab.paillier_demo(llaves, 7, 5)
    assert resultado["descifrado"] == 12 and resultado["suma"] == 12 and resultado["coincide"]


def test_paillier_demo_acepta_texto(llaves):
    """los números pueden llegar como texto desde el formulario"""
    assert lab.paillier_demo(llaves, "40", "2")["descifrado"] == 42


def test_paillier_demo_rechaza_fuera_de_rango(llaves):
    """negativos, enormes o no numéricos lanzan error"""
    for a, b in ((-1, 2), (10 ** 12, 1), ("x", 1), (None, 1)):
        with pytest.raises((ValueError, TypeError)):
            lab.paillier_demo(llaves, a, b)


def test_rsa_demo_bit_alterado(llaves):
    """la firma original verifica y la del mensaje alterado no"""
    for bit in (0, 7, 100):
        resultado = lab.rsa_demo(llaves, "mi voto", bit)
        assert resultado["verifica_original"] is True
        assert resultado["verifica_alterado"] is False
        assert resultado["mensaje_original_hex"] != resultado["mensaje_alterado_hex"]


def test_rsa_demo_bit_fuera_de_rango_da_la_vuelta(llaves):
    """un bit mayor al tamaño del mensaje se reduce con módulo"""
    assert lab.rsa_demo(llaves, "a", 9)["bit"] == 1


def test_rsa_demo_mensaje_invalido(llaves):
    """mensaje vacío o demasiado largo lanza error"""
    with pytest.raises(ValueError):
        lab.rsa_demo(llaves, "", 0)
    with pytest.raises(ValueError):
        lab.rsa_demo(llaves, "x" * 500, 0)
