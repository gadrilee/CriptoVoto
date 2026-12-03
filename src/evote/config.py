"""parámetros del sistema leídos desde variables de entorno

qué hace: centraliza tamaños de clave, iteraciones de pbkdf2, rutas de datos y de los logos
matemática: ninguna, solo valores como los bits de n y las iteraciones de pbkdf2
cómo se prueba: tests/test_core_flow.py arma una configuración propia con rutas temporales
qué decir en la defensa: cambiar EVOTE_KEY_BITS cambia el tamaño de n y por tanto la seguridad y la velocidad
"""
import os
from dataclasses import dataclass
from pathlib import Path

# raíz del repositorio, tres niveles arriba de este archivo
RAIZ = Path(__file__).resolve().parents[2]

# logos y modelo de carátula, no se mueven ni se renombran
RECURSOS = RAIZ / "Resources"
LOGO_FICCT = RECURSOS / "Escudo_FICCT.png"
LOGO_UAGRM = RECURSOS / "Logo_UAGRM.jpeg"
MODELO_PORTADA = RECURSOS / "Formato_Portadada.png"


@dataclass
class Config:
    """agrupa todos los parámetros de ejecución en un solo objeto"""

    key_bits: int
    rsa_bits: int
    pbkdf2_iterations: int
    data_dir: Path
    db_path: Path
    secret: str
    session_minutes: int = 30
    max_failed_attempts: int = 5
    lock_seconds: int = 30

    @property
    def keys_dir(self) -> Path:
        """carpeta donde viven las claves privadas"""
        return self.data_dir / "keys"

    @property
    def voters_dir(self) -> Path:
        """carpeta de claves rsa de los votantes"""
        return self.keys_dir / "voters"

    @property
    def photos_dir(self) -> Path:
        """carpeta donde se guardan las fotos de los candidatos"""
        return self.data_dir / "fotos"


def load_config() -> Config:
    """lee las variables de entorno y devuelve la configuración
    si falta una variable usa el valor por defecto de la demo"""
    data_dir = Path(os.environ.get("EVOTE_DATA_DIR", str(RAIZ / "data")))
    db_path = Path(os.environ.get("EVOTE_DB", str(data_dir / "evote.db")))
    return Config(
        key_bits=int(os.environ.get("EVOTE_KEY_BITS", "1024")),
        rsa_bits=int(os.environ.get("EVOTE_RSA_BITS", "1024")),
        pbkdf2_iterations=int(os.environ.get("EVOTE_PBKDF2_ITERATIONS", "3000")),
        data_dir=data_dir,
        db_path=db_path,
        secret=os.environ.get("EVOTE_SECRET", ""),
    )


def restrict_permissions(path: Path) -> None:
    """deja el archivo legible solo por su dueño, en windows es mejor esfuerzo"""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
