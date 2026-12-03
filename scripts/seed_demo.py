"""crea la elección demo, la autoridad y los votantes con sus claves

qué hace: reinicia opcionalmente la carpeta data y siembra usuarios, claves y elección
matemática: genera claves paillier y rsa con el código propio, puede tardar unos segundos
cómo se prueba: se ejecuta en el readme y los tests llaman a la misma función del núcleo
qué decir en la defensa: las contraseñas se imprimen una sola vez, en la base solo queda el hash pbkdf2
"""
import argparse
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from evote.config import load_config  # noqa: E402
from evote.core import demo_data  # noqa: E402


def _leer_credenciales(ruta):
    """lee usuario y contraseña si ya existía demo_credenciales.txt"""
    if not ruta.exists():
        return {}
    claves = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        partes = linea.strip().split(None, 1)
        if len(partes) == 2:
            claves[partes[0]] = partes[1]
    return claves


def main():
    """lee las opciones, siembra y guarda las credenciales en data/demo_credenciales.txt"""
    parser = argparse.ArgumentParser(description="siembra datos de demostración")
    parser.add_argument("--reset", action="store_true", help="borra data/ antes de sembrar")
    parser.add_argument("--votantes", type=int, default=8)
    parser.add_argument("--configurada", action="store_true", help="deja la elección sin abrir")
    parser.add_argument("--con-eleccion", action="store_true", help="crea también la elección demo")
    parser.add_argument("--nuevas-claves", action="store_true", help="genera contraseñas nuevas")
    args = parser.parse_args()
    config = load_config()
    ruta_cred = config.data_dir / "demo_credenciales.txt"
    claves_previas = {} if args.nuevas_claves else _leer_credenciales(ruta_cred)
    if args.reset and config.data_dir.exists():
        shutil.rmtree(config.data_dir)
    if config.db_path.exists():
        sys.exit("ya existe %s, use --reset para empezar de cero" % config.db_path)
    resultado = demo_data.seed(
        config,
        num_voters=args.votantes,
        abrir=not args.configurada,
        passwords=claves_previas or None,
        crear_eleccion=args.con_eleccion,
    )
    demo_data.copy_logos(RAIZ / "src" / "evote" / "web" / "static" / "img")
    lineas = ["%s %s" % (u, c) for u, c in resultado["credentials"].items()]
    (config.data_dir / "demo_credenciales.txt").write_text("\n".join(lineas) + "\n")
    if resultado["election_id"] is not None:
        print("elección demo creada con id %d" % resultado["election_id"])
    else:
        print("usuarios sembrados sin elección inicial, cree una desde /admin")
    print("credenciales de demostración, usuario y contraseña:")
    print("\n".join("  " + linea for linea in lineas))


if __name__ == "__main__":
    main()
