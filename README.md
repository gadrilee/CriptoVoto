# CriptoVoto

Plataforma de votación electrónica del Proyecto 2 de ELC107 Criptografía y Seguridad, UAGRM, FICCT.

Cada votante cifra su papeleta con **Paillier** y la firma con **RSA** (SHA-256 y relleno PKCS#1 v1.5). La urna solo guarda cifrados. El conteo **multiplica los cifrados** de cada candidato, lo que suma los votos sin abrirlos, y la Autoridad descifra **únicamente los totales**. Toda la criptografía central, desde `mod_pow` hasta SHA-256, HMAC, PBKDF2, Miller-Rabin, Paillier y RSA, está implementada desde cero en `src/evote/crypto`.

> Captura de pantalla pendiente: agregue aquí una imagen de la portada, por ejemplo `docs/informe/figuras/portada.png`.

## Requisitos

- Python 3.11 o superior
- Para regenerar documentación: Node.js, Google Chrome o Chromium, y LibreOffice

## Instalación rápida

Linux o Mac:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/seed_demo.py
python -m evote.web.app
```

Windows PowerShell:

```
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/seed_demo.py
python -m evote.web.app
```

Después abra http://127.0.0.1:5000 en el navegador. Las pruebas se ejecutan con `pytest`.

El script `seed_demo.py` tarda unos 20 segundos porque genera claves de 1024 bits con código propio, e imprime las contraseñas de demostración una sola vez. También las guarda en `data/demo_credenciales.txt`, una carpeta que git ignora. Para empezar de cero use `python scripts/seed_demo.py --reset`.

## Usuarios de demostración

| Usuario | Rol | Contraseña |
|---|---|---|
| `autoridad` | Autoridad | impresa por el seed |
| `votante1` a `votante8` | Votante | impresa por el seed |

## Qué hacer en la demo

1. Ingrese como `votante1`, elija un candidato, revise, envíe y observe el inspector criptográfico y el recibo.
2. Intente votar de nuevo: el sistema lo rechaza.
3. Vote con otros votantes.
4. Ingrese como `autoridad`, cierre la elección y escrute.
5. Abra `/resultados` y `/transparencia`, y pruebe `/laboratorio`.

También hay una versión sin web:

```
python -m evote.cli estado
python -m evote.cli votar --usuario votante1 --clave SU_CLAVE --candidato 2
python -m evote.cli cerrar --clave CLAVE_AUTORIDAD
python -m evote.cli escrutar --clave CLAVE_AUTORIDAD
```

## Docker

```
cp .env.example .env
docker compose up -d
```

La primera vez, con `EVOTE_AUTOSEED=1` en `.env`, el contenedor siembra los datos y muestra las credenciales con `docker compose logs`. Compruebe que funciona con `curl http://localhost:8000/salud`.

## Estructura de carpetas

```
CriptoVoto/
├── src/evote/
│   ├── crypto/        matemática pura: math_utils, primes, sha256, hmac_kdf, paillier, rsa
│   ├── core/          lógica de la elección: authority, voter_device, ballot_box, tally, ledger, auth
│   ├── db/            schema.sql y repository.py, el único que ejecuta SQL
│   ├── web/           controladores, plantillas, css y js
│   └── cli.py         demo por línea de comandos
├── scripts/           seed, benchmark, diagramas, informe y zip
├── tests/             pruebas unitarias, de ataques y web
├── docs/              plan, decisiones, arquitectura, guiones e informe
├── deploy/            nginx.conf y evote.service
├── Dockerfile  docker-compose.yml  .env.example
└── Resources/         logos y modelo de carátula
```

## Arquitectura

Tres capas con dependencias en una sola dirección, y MVC solo dentro de la web.

```mermaid
flowchart TB
    subgraph WEB["Capa 3: web (MVC solo aquí)"]
        direction LR
        VISTA["Vista: templates, css, js"]
        CONTROL["Controlador: controllers"]
        VISTA <--> CONTROL
    end
    subgraph MODELO["Capa 2: Modelo = core + db"]
        direction LR
        CORE["core: authority, voter_device, ballot_box, tally, ledger"]
        DB["db: repository y schema.sql"]
        CORE --> DB
    end
    subgraph CRYPTO["Capa 1: crypto, matemática pura"]
        direction LR
        MU["math_utils y primes"]
        HASH["sha256 y hmac_kdf"]
        ALG["paillier y rsa"]
    end
    CONTROL -->|"solo llama a"| CORE
    CORE -->|"importa"| CRYPTO
```

### Secuencia del voto

```mermaid
sequenceDiagram
    autonumber
    actor V as Votante
    participant W as Web
    participant D as VoterDevice
    participant U as Urna
    participant L as Ledger
    participant B as Base de datos
    V->>W: login
    W-->>V: cookie firmada con HMAC
    V->>W: elige candidato
    W->>D: cast
    D->>D: Enc(1) en el elegido, Enc(0) en el resto, y firma RSA
    D-->>W: papeleta firmada
    W->>U: submit
    U->>U: valida estado, celdas y firma
    U->>B: transacción, no votó antes
    U->>L: encadena el hash
    U-->>V: recibo
```

### Despliegue

```mermaid
flowchart LR
    N(["Navegador"]) -->|"HTTPS 443"| P["nginx o Caddy"]
    P -->|"HTTP 8000"| G["gunicorn con Flask"]
    G --> S[("SQLite")]
    G --> K[("data/keys")]
```

## Documentación

- [Arquitectura](docs/ARQUITECTURA.md)
- [Manual de despliegue](MANUAL_DESPLIEGUE.md)
- [Decisiones técnicas](docs/DECISIONES.md)
- [Plan por fases](docs/PLAN.md)
- [Guion del video](docs/GUION_VIDEO.md) y [guion de defensa](docs/GUION_DEFENSA.md)
- [Reparto del trabajo](docs/REPARTO.md)

## Reglas del proyecto

En `src/` no se usan `pow` con tres argumentos, `hashlib`, `hmac`, `random`, `cryptography` ni ninguna biblioteca criptográfica. Las pruebas sí las usan como referencia independiente. `tests/test_rules.py` verifica esto automáticamente.

## Limitaciones

Sin prueba de rango, con la Autoridad como punto único de confianza y con una urna que conoce quién envió cada papeleta cifrada. Se detallan en el informe y en `docs/DECISIONES.md`. Es un proyecto académico, no un sistema electoral certificado.
