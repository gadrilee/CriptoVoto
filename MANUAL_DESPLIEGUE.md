# Requisitos

Este manual explica cómo instalar, usar, probar y desplegar CriptoVoto. Todos los comandos se probaron en Linux, y se dan equivalentes para Windows PowerShell.

- Python 3.11 o superior y pip.
- Git, para clonar el repositorio.
- Opcional, para regenerar la documentación: Node.js con npx, Google Chrome o Chromium, y LibreOffice.
- Opcional, para el despliegue: Docker con Docker Compose, y un servidor Linux con puertos 80 y 443 abiertos.

# Instalación

## Linux y Mac

```
git clone URL_DEL_REPOSITORIO CriptoVoto
cd CriptoVoto
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Windows PowerShell

```
git clone URL_DEL_REPOSITORIO CriptoVoto
cd CriptoVoto
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell bloquea la activación, ejecute una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

# Variables de configuración

Todas se leen del entorno. En Linux y Mac se definen con `export NOMBRE=valor`, y en PowerShell con `$env:NOMBRE = "valor"`. Docker las toma del archivo `.env`.

| Variable | Valor por defecto | Para qué sirve |
|---|---|---|
| EVOTE_KEY_BITS | 1024 | Tamaño de n en las claves Paillier de la elección |
| EVOTE_RSA_BITS | 1024 | Tamaño de las claves RSA de los votantes |
| EVOTE_SECRET | se genera en data/.secret | Secreto para firmar la cookie de sesión con HMAC |
| EVOTE_PBKDF2_ITERATIONS | 3000 | Iteraciones de PBKDF2 para las contraseñas |
| EVOTE_DB | data/evote.db | Ruta de la base de datos SQLite |
| EVOTE_DATA_DIR | data | Carpeta de datos y de claves privadas |
| EVOTE_HOST | 127.0.0.1 | Dirección del servidor de desarrollo |
| EVOTE_PORT | 5000 | Puerto del servidor de desarrollo |
| EVOTE_COOKIE_SECURE | 0 | Con 1 la cookie solo viaja por HTTPS |
| EVOTE_BEHIND_PROXY | 0 | Con 1 confía en las cabeceras del proxy inverso |
| EVOTE_AUTOSEED | 0 | Solo en Docker, con 1 siembra datos de demostración al primer arranque |

# Correr la demostración web

```
python scripts/seed_demo.py
python -m evote.web.app
```

El primer comando genera las claves y tarda unos 20 segundos con 1024 bits. Imprime las contraseñas de la autoridad y de los ocho votantes, y las guarda en `data/demo_credenciales.txt`. El segundo comando levanta el servidor en http://127.0.0.1:5000.

Para una demostración rápida durante el desarrollo se pueden reducir los tamaños, por ejemplo `EVOTE_KEY_BITS=512` y `EVOTE_RSA_BITS=512`, antes de sembrar.

# Guía de usuario

## Votante

1. Ingrese con su usuario y contraseña.
2. En Votar, elija una tarjeta de candidato y pulse Continuar.
3. Revise su elección. Se cifrará en su dispositivo antes de enviarse.
4. Pulse Cifrar y enviar. Verá el inspector criptográfico, con el vector en claro, las celdas cifradas, el hash de la papeleta, la firma y su recibo. Guarde el recibo, porque el inspector solo se muestra una vez.
5. En Transparencia puede pegar su recibo para comprobar que su papeleta está en la cadena.

## Autoridad

1. Ingrese como autoridad. El panel muestra el estado de la elección y el número de papeletas recibidas, sin ningún contenido.
2. Si la elección está CONFIGURADA, pulse Abrir elección.
3. Cuando termine la votación, pulse Cerrar elección. Esta acción no se puede deshacer.
4. Pulse Escrutar. El panel muestra los pasos: verificación de la cadena, producto cifrado por candidato, descifrado de los totales y consistencia.

## Público

Cualquier persona puede abrir Transparencia para verificar la cadena de hashes y Resultados para ver el conteo cuando la elección fue escrutada. El Laboratorio permite experimentar con el homomorfismo de Paillier y con la firma RSA sin tocar ninguna elección real.

# Correr la línea de comandos

La misma lógica funciona sin web.

```
python -m evote.cli estado
python -m evote.cli votar --usuario votante1 --clave CLAVE --candidato 2
python -m evote.cli verificar
python -m evote.cli cerrar --clave CLAVE_AUTORIDAD
python -m evote.cli escrutar --clave CLAVE_AUTORIDAD
python -m evote.cli resultados
```

# Reiniciar la elección

Para empezar de cero se borra la carpeta de datos y se vuelve a sembrar. Esto destruye las claves privadas anteriores.

```
python scripts/seed_demo.py --reset
```

# Pruebas y benchmark

```
pytest
python scripts/benchmark.py
```

El benchmark mide 512, 1024 y 2048 bits, tarda unos minutos y guarda sus resultados en `docs/informe/figuras`. Para una prueba rápida del script use `python scripts/benchmark.py --rapido`.

# Regenerar diagramas e informe

```
python scripts/render_diagrams.py
python scripts/build_report.py
python scripts/build_report.py --manual
```

El primer comando exporta los diagramas Mermaid a PNG y SVG, y necesita Node.js y Chrome o Chromium. El segundo genera el informe en Word y en PDF, y el tercero genera este manual en PDF. Los textos del informe están en `docs/informe/secciones` en formato Markdown, y los datos de carátula en `docs/meta.json`. Después de completar nombres, carrera y docente en `meta.json`, vuelva a ejecutar el segundo comando.

## Actualizar el índice en Word

Si prefiere trabajar en Word, abra el archivo `.docx` de `docs/informe/salida`. Word preguntará si desea actualizar los campos, y debe aceptar. Si no lo hace, haga clic derecho sobre cada índice y elija Actualizar campo, luego Actualizar toda la tabla. Al terminar use Guardar como PDF.

# Empaquetar el ZIP de entrega

```
python scripts/package_zip.py
```

Genera `PROYECTO2_GrupoXX.zip` con el código, las pruebas, la documentación, los logos, los archivos de despliegue y los dos PDF. Falla si falta algún PDF. Excluye los datos, las claves, las bases de datos y el archivo `.env`.

# Despliegue con Docker

```
cp .env.example .env
docker compose up -d
```

Edite `.env` antes de arrancar: ponga un valor largo y aleatorio en `EVOTE_SECRET` y, si quiere datos de demostración, `EVOTE_AUTOSEED=1`. En el primer arranque el contenedor siembra los datos y muestra las credenciales.

```
docker compose logs evote
curl http://localhost:8000/salud
```

La respuesta esperada es `{"estado":"ok"}`. Los datos y las claves viven en el volumen `evote_data`, que sobrevive a los reinicios. Para detener use `docker compose down`, y para borrar también los datos use `docker compose down -v`.

# Despliegue en un VPS Linux

Ejemplo con una máquina Ubuntu en Oracle Cloud, aunque sirve cualquier VPS.

1. En el panel de la nube, abra los puertos 80 y 443 en la lista de seguridad de la red. En Ubuntu también puede ser necesario abrirlos en el firewall local con `sudo ufw allow 80,443/tcp`.
2. Instale Docker con `curl -fsSL https://get.docker.com | sudo sh` y agregue su usuario al grupo con `sudo usermod -aG docker $USER`, luego cierre y abra la sesión.
3. Clone el repositorio con `git clone URL_DEL_REPOSITORIO` y entre a la carpeta.
4. Cree el archivo `.env` con `cp .env.example .env`, y edítelo: un `EVOTE_SECRET` aleatorio, por ejemplo la salida de `openssl rand -hex 32`, `EVOTE_COOKIE_SECURE=1` y `EVOTE_BEHIND_PROXY=1`.
5. Levante el servicio con `docker compose up -d`. El contenedor escucha solo en el puerto 8000.
6. Instale nginx con `sudo apt-get install -y nginx certbot python3-certbot-nginx`.
7. Copie `deploy/nginx.conf` a `/etc/nginx/sites-available/criptovoto`, reemplace `tu-dominio.example` por su dominio, active el sitio con un enlace en `sites-enabled` y recargue con `sudo nginx -t && sudo systemctl reload nginx`.
8. Obtenga el certificado con `sudo certbot --nginx -d tu-dominio.example`.
9. Abra https://tu-dominio.example/salud para comprobar el servicio.

También existe `deploy/evote.service`, una unidad de systemd para ejecutar gunicorn directamente, sin Docker, desde `/opt/criptovoto`.

# Alternativa en Render o Railway

Ambos servicios pueden construir el `Dockerfile` del repositorio. Cree un servicio web desde el repositorio, defina las variables de `.env.example` en el panel, con un `EVOTE_SECRET` propio, y exponga el puerto 8000. **Es imprescindible adjuntar un disco persistente montado en `/app/data`**, porque sin él la base de datos y las claves privadas se pierden en cada despliegue. Con `EVOTE_AUTOSEED=1` las credenciales aparecen en los registros del primer arranque. Estos servicios ya terminan el HTTPS por ustedes, así que no necesita nginx.

# Respaldo de data

La carpeta `data` contiene la base de datos y las claves privadas, y es lo único que hay que respaldar. Con Docker:

```
docker run --rm -v criptovoto_evote_data:/data -v $(pwd):/respaldo alpine tar czf /respaldo/data-respaldo.tgz -C /data .
```

El nombre del volumen puede cambiar según la carpeta del proyecto, compruébelo con `docker volume ls`. Guarde el respaldo en un lugar protegido, porque incluye las claves privadas.

# Problemas comunes

| Problema | Causa probable | Solución |
|---|---|---|
| No module named evote | Faltó instalar con pip | Ejecute `pip install -r requirements.txt` con el entorno activado |
| El seed tarda mucho | Las claves de 1024 bits se generan en Python puro | Espere unos 20 segundos, o use 512 bits para pruebas |
| ya existe data/evote.db | El seed no sobrescribe datos | Use `python scripts/seed_demo.py --reset` |
| Usuario o contraseña incorrectos tras varios intentos | El usuario quedó bloqueado 30 segundos | Espere y vuelva a intentar |
| Error 400 al enviar un formulario | La sesión venció o falta el token CSRF | Recargue la página e ingrese de nuevo |
| La sesión se pierde al reiniciar | No hay EVOTE_SECRET y se borró data | Defina EVOTE_SECRET en el entorno |
| Los diagramas no se generan | Falta Node.js o Chrome | Instale ambos, o defina PUPPETEER_EXECUTABLE_PATH |
| El PDF no se genera | Falta LibreOffice | Instálelo con `sudo apt-get install -y libreoffice-writer` |
| El contenedor aparece como unhealthy | El arranque con siembra tarda | Espere un par de minutos y revise `docker compose logs` |
| Cookie no se guarda en producción | EVOTE_COOKIE_SECURE=1 sin HTTPS | Acceda por HTTPS o ponga el valor en 0 en pruebas locales |
