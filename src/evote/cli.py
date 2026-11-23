"""interfaz de línea de comandos para la demo sin web

qué hace: permite crear una elección, abrirla, votar, cerrarla, escrutar y verificar desde la terminal
matemática: ninguna propia, llama al núcleo
cómo se prueba: tests/test_core_flow.py ejecuta main con argumentos
qué decir en la defensa: la cli muestra que la lógica electoral no depende de la web
"""
import argparse
import sys

from evote.config import load_config
from evote.core import auth, authority, ballot_box, ledger
from evote.core.voter_device import VoterDevice
from evote.db.repository import Repository


def _construir_parser():
    """define los subcomandos y sus argumentos"""
    parser = argparse.ArgumentParser(prog="python -m evote.cli", description="demo de votación sin web")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("estado", help="muestra el estado de la última elección")
    for nombre in ("abrir", "cerrar", "escrutar"):
        p = sub.add_parser(nombre, help="acción de la autoridad")
        p.add_argument("--usuario", default="autoridad")
        p.add_argument("--clave", required=True)
    crear = sub.add_parser("crear", help="crea una elección nueva")
    crear.add_argument("--nombre", required=True)
    crear.add_argument("--candidatos", required=True, help="nombres separados por coma")
    crear.add_argument("--usuario", default="autoridad")
    crear.add_argument("--clave", required=True)
    votar = sub.add_parser("votar", help="emite un voto")
    votar.add_argument("--usuario", required=True)
    votar.add_argument("--clave", required=True)
    votar.add_argument("--candidato", type=int, required=True, help="número de candidato desde 1")
    sub.add_parser("verificar", help="verifica la cadena del ledger")
    sub.add_parser("resultados", help="muestra los resultados")
    return parser


def _estado(repo, eleccion):
    """imprime estado, candidatos y papeletas"""
    print("elección %d: %s, estado %s" % (eleccion.id, eleccion.name, eleccion.state))
    for c in eleccion.candidates:
        print("  %d. %s" % (c.position + 1, c.name))
    print("papeletas recibidas: %d" % repo.count_ballots(eleccion.id))


def _resultados(repo, eleccion):
    """imprime los totales si ya se escrutó"""
    resultado = repo.get_tally(eleccion.id)
    if resultado is None:
        print("aún no hay resultados, la elección está %s" % eleccion.state)
        return
    for candidato, total in zip(eleccion.candidates, resultado.totals):
        print("  %s: %d" % (candidato.name, total))
    print("consistente: %s" % ("sí" if resultado.consistent else "no"))


def _ejecutar(args, config, repo):
    """despacha el comando recibido"""
    if args.comando == "crear":
        actor = auth.login(repo, config, args.usuario, args.clave)
        nombres = [n.strip() for n in args.candidatos.split(",") if n.strip()]
        print("elección creada con id %d" % authority.create_election(repo, config, actor, args.nombre, nombres))
        return
    eleccion = repo.latest_election()
    if eleccion is None:
        raise SystemExit("no hay elecciones, ejecute scripts/seed_demo.py o el comando crear")
    if args.comando == "estado":
        _estado(repo, eleccion)
    elif args.comando in ("abrir", "cerrar"):
        actor = auth.login(repo, config, args.usuario, args.clave)
        accion = authority.open_election if args.comando == "abrir" else authority.close_election
        accion(repo, actor, eleccion.id)
        print("elección %s correctamente" % ("abierta" if args.comando == "abrir" else "cerrada"))
    elif args.comando == "escrutar":
        actor = auth.login(repo, config, args.usuario, args.clave)
        authority.run_tally(repo, config, actor, eleccion.id)
        _resultados(repo, eleccion)
    elif args.comando == "votar":
        user = auth.login(repo, config, args.usuario, args.clave)
        payload, _ = VoterDevice(user.username, config).cast(eleccion, args.candidato - 1)
        recibo = ballot_box.submit(repo, user, eleccion.id, payload)
        print("voto recibido, recibo %s" % recibo["ballot_hash"])
    elif args.comando == "verificar":
        estado = ledger.verify_chain(repo, eleccion.id)
        print("cadena íntegra" if estado.ok else "cadena corrupta en la posición %s" % estado.first_bad_seq)
    elif args.comando == "resultados":
        _resultados(repo, eleccion)


def main(argv=None):
    """punto de entrada, interpreta los argumentos y muestra errores sin traza larga"""
    args = _construir_parser().parse_args(argv)
    config = load_config()
    repo = Repository(config.db_path)
    try:
        _ejecutar(args, config, repo)
    except (auth.AuthError, authority.AuthorityError, ballot_box.BallotError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    finally:
        repo.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
