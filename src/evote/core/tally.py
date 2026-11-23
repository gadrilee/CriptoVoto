"""agregación homomórfica de las papeletas y verificación de consistencia

qué hace: multiplica los cifrados por candidato y comprueba que los totales sean coherentes
matemática: el producto de las celdas de un candidato es un cifrado de la suma de sus votos
cómo se prueba: tests/test_core_flow.py compara contra el conteo en claro y tests/test_attacks.py prueba Enc de 5
qué decir en la defensa: la consistencia detecta que algo está mal pero no puede decir cuál papeleta es la inválida
"""
from evote.core import ledger
from evote.core.serialization import paillier_public_from_n_hex


class TallyError(Exception):
    """error al contar, por ejemplo una cadena corrupta"""


def aggregate(pk, ballots, num_candidates):
    """multiplica por columna módulo n^2, empezando en 1 que es Enc de 0 con r igual a 1
    cada papeleta es una lista de celdas, una por candidato"""
    n2 = pk.n2
    productos = [1] * num_candidates
    for celdas in ballots:
        for j in range(num_candidates):
            # el producto de cifrados suma los mensajes en la columna j
            productos[j] = productos[j] * celdas[j] % n2
    return productos


def check_consistency(totals, num_ballots):
    """cada papeleta válida aporta exactamente un voto, así la suma debe ser el número de papeletas
    devuelve si es consistente y un mensaje legible"""
    if any(t < 0 or t > num_ballots for t in totals):
        return False, "un total queda fuera del rango, posible papeleta inválida"
    if sum(totals) != num_ballots:
        return False, "la suma de totales no coincide con las papeletas, posible papeleta inválida"
    return True, "la suma de totales es igual a la cantidad de papeletas"


def compute_products(repo, election_id):
    """verifica la cadena y calcula los productos cifrados de la elección
    si la cadena está corrupta aborta sin contar nada"""
    estado = ledger.verify_chain(repo, election_id)
    if not estado.ok:
        raise TallyError(
            "cadena corrupta en la papeleta %s, %s" % (estado.first_bad_seq, estado.reason)
        )
    eleccion = repo.get_election(election_id)
    pk = paillier_public_from_n_hex(eleccion.paillier_n_hex)
    papeletas = [b.cells for b in repo.list_ballots(election_id)]
    return aggregate(pk, papeletas, len(eleccion.candidates))
