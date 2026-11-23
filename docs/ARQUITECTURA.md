# arquitectura de criptovoto

este documento resume el diseño, los diagramas completos están en `docs/diagramas` y se exportan a png y svg con `python scripts/render_diagrams.py`

## capas y mvc

tres capas con dependencias en una sola dirección: `crypto` no importa nada, `core` solo importa de `crypto` y del acceso a datos, y `web` solo llama a `core`. el patrón mvc se aplica únicamente dentro de `web`: el modelo es `core` más `db`, la vista son las plantillas y el controlador son los módulos de `web/controllers`. no se refactorizó a mvc puro porque el núcleo criptográfico no forma parte de la web y se usa también desde la cli y los tests

```mermaid
flowchart TB
    subgraph WEB["Capa 3: web, MVC solo aquí"]
        direction LR
        VISTA["Vista<br/>templates, css, js"]
        CONTROL["Controlador<br/>controllers: public, auth, voter, admin, lab"]
        VISTA <--> CONTROL
    end
    subgraph MODELO["Capa 2: Modelo = core + db"]
        direction LR
        CORE["core<br/>authority, voter_device, ballot_box, tally, ledger, auth, session_token"]
        DB["db<br/>repository y schema.sql"]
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

## componentes

```mermaid
flowchart LR
    subgraph crypto
        math_utils
        primes
        sha256
        hmac_kdf
        paillier
        rsa
    end
    subgraph core
        serialization
        ledger
        tally
        authority
        voter_device
        ballot_box
        auth
        session_token
    end
    subgraph db
        repository
    end
    subgraph web
        app
        controllers
    end
    primes --> math_utils
    sha256 --> math_utils
    hmac_kdf --> sha256
    paillier --> primes
    rsa --> primes
    rsa --> sha256
    serialization --> paillier
    serialization --> rsa
    ledger --> sha256
    tally --> ledger
    authority --> tally
    voter_device --> rsa
    ballot_box --> ledger
    auth --> hmac_kdf
    session_token --> hmac_kdf
    controllers --> authority
    controllers --> ballot_box
    controllers --> voter_device
    controllers --> repository
    app --> controllers
```

## despliegue

```mermaid
flowchart LR
    N(["Navegador del votante"]) -->|"HTTPS 443"| P["Proxy inverso<br/>nginx o Caddy con TLS"]
    P -->|"HTTP 8000 interno"| G["gunicorn con 2 workers<br/>Flask evote.web.app"]
    subgraph C["Contenedor Docker, usuario no root"]
        G --> A["Código Python: crypto, core y web"]
    end
    A --> S[("SQLite evote.db")]
    A --> K[("data/keys<br/>claves privadas, permisos 600")]
    subgraph VOL["Volumen persistente evote_data"]
        S
        K
    end
    H["HEALTHCHECK a /salud"] -.-> G
```

## quién posee cada clave

| actor | claves | qué puede ver |
|---|---|---|
| votante | par rsa propio y clave pública paillier | su propio voto y su recibo |
| urna | claves públicas rsa de los votantes y clave pública paillier | quién envió cada papeleta cifrada, nunca su contenido |
| autoridad | clave privada paillier | solo los totales |
| público | ninguna | recibos, cifrados truncados y resultados |

## flujo de datos de un voto

1. el votante inicia sesión y recibe una cookie firmada con hmac-sha256 propio
2. el dispositivo del votante arma una celda paillier por candidato, enc(1) en el elegido y enc(0) en el resto
3. se firman con rsa los bytes canónicos `EVOTE|id|celda0|celda1|...`
4. la urna valida estado, celdas, firma y doble voto, y guarda en una transacción
5. el ledger encadena `sha256(chain anterior || hash de la papeleta)`
6. al escrutar se verifica la cadena, se multiplica por columna y se descifran solo los totales

## decisiones y límites

las decisiones están en `docs/DECISIONES.md` y los límites del diseño en la sección de conclusiones del informe
