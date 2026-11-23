# Arquitectura del sistema y diagramas de flujo

## Arquitectura en capas y patrón MVC

El sistema se organiza en tres capas con dependencias en una sola dirección. La capa `crypto` contiene la matemática pura y no importa nada del resto. La capa `core` implementa la lógica de la elección y solo importa de `crypto` y del acceso a datos. La capa `web` recibe formularios y llama a `core`, sin lógica criptográfica en sus controladores. El patrón Modelo, Vista y Controlador se aplica únicamente dentro de `web`: el Modelo es el conjunto de `core` y `db`, la Vista son las plantillas y el Controlador son los módulos de `web/controllers`. No se refactorizó a MVC puro porque el núcleo criptográfico no es parte de la web y debe poder usarse desde la línea de comandos y desde las pruebas.

![Figura: Arquitectura en capas y mapeo MVC](docs/diagramas/png/04_arquitectura_capas.png)

Nota: las flechas indican quién puede llamar a quién. La base de datos pertenece al Modelo pero no depende de la matemática.

La Figura 4 resume la regla central: una capa inferior nunca conoce a la superior. Gracias a eso, la misma lógica de votación se prueba con pytest sin levantar ningún servidor, y la interfaz web podría reemplazarse sin tocar un solo archivo de `crypto`.

## Componentes y dependencias

Cada módulo tiene una responsabilidad única. La Figura 5 muestra cómo se relacionan.

![Figura: Componentes y dependencias entre módulos](docs/diagramas/png/05_componentes.png)

Nota: las flechas van del módulo que importa al módulo importado.

En `crypto`, `primes` y `sha256` dependen de `math_utils`, mientras que `paillier` y `rsa` se apoyan en los anteriores. En `core`, `ledger` y `serialization` son los módulos más compartidos: el dispositivo del votante, la urna y el escrutinio usan los mismos bytes canónicos de la papeleta, y eso garantiza que quien firma y quien verifica hablen del mismo mensaje. El módulo `repository` es el único que ejecuta SQL.

## Actores y claves

La Tabla 1 resume quién posee cada clave, para qué se usa y qué puede ver cada actor. La confidencialidad del voto depende de que la clave privada de Paillier solo se use sobre totales.

Tabla: Actores, claves y visibilidad

| Actor | Claves que posee | Para qué las usa | Qué puede ver |
|---|---|---|---|
| Votante | Par RSA propio, clave pública Paillier de la elección | Firma su papeleta y cifra sus celdas | Su propio voto y su recibo |
| Urna | Claves públicas RSA de los votantes y clave pública Paillier | Verifica firmas y valida cifrados | Quién envió cada papeleta cifrada, nunca su contenido |
| Autoridad | Clave privada Paillier de la elección | Descifra solo los productos por candidato | Los totales, nunca una papeleta individual |
| Público | Ninguna | Verifica la cadena de hashes | Recibos, cifrados truncados y resultados |

Nota: la Autoridad sigue siendo un punto único de confianza para el secreto, una limitación que se discute en las conclusiones.

## Secuencia completa del voto

El flujo de un voto atraviesa todas las capas. La Figura 6 muestra la secuencia, desde el inicio de sesión hasta el recibo.

![Figura: Secuencia del voto, del login al recibo](docs/diagramas/png/06_secuencia_voto.png)

Nota: el dispositivo del votante se simula en el servidor, en un sistema real correría en el teléfono o computador del votante.

Primero el votante inicia sesión, y el servidor responde con una cookie firmada con HMAC. Al elegir candidato, el dispositivo arma un vector con un uno cifrado en la posición elegida y ceros cifrados en las demás, cada celda con su propio aleatorio r, y firma los bytes canónicos de la papeleta. La urna valida en orden que la elección esté abierta, que haya una celda por candidato, que cada celda sea un cifrado válido y que la firma verifique con la clave del usuario autenticado. Después, dentro de una transacción, comprueba que no haya votado antes, guarda la papeleta y la encadena en el tablón. El votante recibe el hash de su papeleta como recibo.

## Flujo del escrutinio

El conteo es el único momento en que se usa la clave privada de Paillier. La Figura 7 detalla los pasos.

![Figura: Flujo del escrutinio](docs/diagramas/png/07_flujo_escrutinio.png)

Nota: si la cadena está corrupta el escrutinio aborta antes de cargar la clave privada.

Antes de contar se verifica la cadena de hashes, de modo que una papeleta alterada en la base de datos impide el escrutinio. Luego se multiplican las celdas columna por columna módulo n², se carga la clave privada y se descifra cada producto. Con los totales se revisa la consistencia: cada papeleta válida suma exactamente un voto, así que la suma de totales debe ser igual a la cantidad de papeletas y cada total debe estar entre cero y esa cantidad. Si no ocurre, se marca una posible papeleta inválida, aunque el sistema no puede decir cuál.

## Estados de la elección

La elección avanza solo hacia adelante y solo por acción de la Autoridad, como muestra la Figura 8.

![Figura: Estados de la elección](docs/diagramas/png/08_estados.png)

Nota: la clave privada solo puede cargarse en el estado CERRADA, y la urna solo acepta papeletas en el estado ABIERTA.

Las transiciones inválidas, como saltar de CONFIGURADA a CERRADA o volver a abrir una elección cerrada, se rechazan con un error. Esto impide que la Autoridad cuente antes de cerrar o que acepte votos después del escrutinio.

## Modelo de datos

La persistencia usa SQLite con SQL plano y claves foráneas activadas. La Figura 9 se genera automáticamente a partir del archivo `schema.sql`, así que no puede quedar desactualizada.

![Figura: Modelo entidad relación de la base de datos](docs/diagramas/png/09_er_bd.png)

Nota: la restricción única sobre elección y usuario en la tabla de papeletas impide el doble voto a nivel de base de datos.

La tabla `ballots` guarda las celdas en hexadecimal, la firma, el hash de la papeleta y el eslabón de la cadena. La restricción `UNIQUE(election_id, user_id)` actúa como registro de voto: aunque dos peticiones simultáneas intentaran votar, la base de datos admitiría solo una.

## Autenticación, sesión y despliegue

El acceso usa usuario y contraseña. La contraseña se guarda con una sal aleatoria de 16 bytes y PBKDF2 propio, y tras cinco intentos fallidos el usuario queda bloqueado treinta segundos, con un mensaje de error siempre genérico. La sesión es un token con el usuario, el rol, el vencimiento y un valor anti-CSRF, firmado con HMAC-SHA256 propio y entregado en una cookie con las banderas HttpOnly y SameSite Strict. No se usa la sesión integrada de Flask, para que todo el mecanismo sea explicable con las primitivas implementadas. Cada formulario lleva un token CSRF y el servidor responde 400 si falta, y 403 si el rol no corresponde.

El despliegue se muestra en la Figura 10.

![Figura: Despliegue con proxy HTTPS, gunicorn y volumen persistente](docs/diagramas/png/10_despliegue.png)

Nota: el volumen persistente conserva la base de datos y las claves privadas entre reinicios del contenedor.

El navegador llega por HTTPS a un proxy inverso, que reenvía a gunicorn dentro de un contenedor con usuario sin privilegios. La base de datos SQLite y la carpeta `data/keys` viven en un volumen, y un chequeo de salud consulta la ruta `/salud`.
