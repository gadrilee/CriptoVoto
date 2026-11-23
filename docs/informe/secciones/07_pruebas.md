# Casos de prueba y resultados experimentales

## Estrategia de pruebas

Cada módulo criptográfico se valida contra una referencia independiente. La aritmética modular se compara con las funciones nativas de Python en 2000 casos aleatorios. SHA-256, HMAC y PBKDF2 se comparan con la biblioteca estándar, con longitudes de 0 a 300 bytes y con vectores oficiales. Paillier se prueba con ida y vuelta, homomorfismo y una suma de 200 papeletas simuladas. Estas comparaciones usan la biblioteca estándar solo en las pruebas, nunca en el código del sistema.

{{pytest}}

La tabla anterior se genera ejecutando pytest en el momento de construir este informe, de modo que sus cifras siempre son las reales. Las siguientes secciones detallan las pruebas más relevantes.

## Casos de prueba por módulo

Tabla: Casos de prueba representativos

| Qué se prueba | Entrada | Resultado esperado | Resultado obtenido |
|---|---|---|---|
| mod_pow contra pow nativo | 2000 ternas aleatorias de hasta 200 bits | Igualdad en todos los casos | Pasa |
| mod_inverse contra pow con exponente -1 | 2000 pares con mcd igual a 1 | Igualdad, y error si el mcd no es 1 | Pasa |
| Números de Carmichael | 561, 1105, 1729, 2465, 2821, 6601, 8911 | Todos rechazados por Miller-Rabin | Pasa |
| Primo de 256 bits | generate_prime(256) | 256 bits exactos y primo según un segundo Miller-Rabin | Pasa |
| Paillier ida y vuelta | 100 mensajes con claves de 256 bits | Dec(Enc(m)) = m | Pasa |
| Homomorfismo aditivo | 50 pares de mensajes | Dec(Enc(a)·Enc(b)) = a + b | Pasa |
| Suma de papeletas | 200 papeletas simuladas de 4 candidatos | Conteo cifrado igual al conteo en claro | Pasa |
| Firma RSA y un bit alterado | Mensaje con 1 bit cambiado | La verificación falla | Pasa |
| CRT contra d directo | Firma del mismo mensaje por ambos caminos | Firmas idénticas | Pasa |
| Flujo con 20 votantes | 2, 3 y 5 candidatos | Totales cifrados igual a totales en claro | Pasa |

Nota: la lista completa está en la carpeta de pruebas del repositorio, cada archivo tiene un docstring que explica qué valida.

## Vectores oficiales

Tabla: Vectores oficiales verificados

| Algoritmo | Entrada | Salida esperada | Resultado |
|---|---|---|---|
| SHA-256 | cadena vacía | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | Coincide |
| SHA-256 | abc | ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad | Coincide |
| SHA-256 | 56 bytes de abcdbcdecdef... | 248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1 | Coincide |
| HMAC-SHA256 | RFC 4231, caso 1 | b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7 | Coincide |
| HMAC-SHA256 | RFC 4231, caso 2 | 5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843 | Coincide |
| PBKDF2-HMAC-SHA256 | password, salt, 1 iteración | 120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b | Coincide |
| PBKDF2-HMAC-SHA256 | password, salt, 2 iteraciones | ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43 | Coincide |

Nota: los vectores de HMAC provienen de Nystrom (2005) y los de SHA-256 de la especificación del NIST.

## Ataques simulados

El archivo de pruebas de ataques demuestra que cada defensa funciona. Cada caso arma el ataque y exige un rechazo específico.

Tabla: Ataques y su resultado

| N.º | Ataque | Defensa que lo detiene | Resultado |
|---|---|---|---|
| 1 | Voltear un bit de una celda | La firma RSA deja de verificar | Rechazado |
| 2 | Reenviar la papeleta de otro votante con la sesión propia | La firma no corresponde a la clave del usuario | Rechazado |
| 3 | Segundo voto del mismo usuario | Restricción única y verificación previa | Rechazado |
| 4 | Votar con la elección cerrada o configurada | Control de estado de la urna | Rechazado |
| 5 | Celdas de más o de menos, valor mayor o igual a n² o mcd distinto de 1 | Validación de cifrados | Rechazado |
| 6 | Alterar una papeleta guardada en la base de datos | La cadena de hashes falla y el escrutinio aborta | Detectado |
| 7 | Papeleta con Enc(5) firmada por un votante malicioso | La suma de totales no coincide con las papeletas | Detectado en agregado |
| 8 | Votante en el panel, post sin CSRF, token alterado o vencido | Roles, token CSRF y firma HMAC de la sesión | Rechazado |
| 9 | Fuerza bruta de contraseña | Bloqueo tras 5 intentos | Rechazado |

Nota: el ataque 7 es una limitación documentada. El sistema detecta que algo está mal, pero sin una prueba de rango no puede decir qué papeleta es la inválida.

## Resultados del benchmark

El benchmark mide la mediana de cinco corridas, y de tres para la generación de claves, en tres tamaños de clave.

{{tabla:benchmark}}

El costo crece con rapidez al duplicar los bits. Cifrar con Paillier de 2048 bits cuesta casi diez veces más que con 1024, porque la exponenciación opera módulo n² y el exponente también crece. En cambio, sumar dos cifrados es una sola multiplicación y sigue por debajo de un milisegundo. La verificación RSA es la operación más barata porque su exponente público es pequeño.

{{figura:bench_keygen}}

{{figura:bench_ops}}

El SHA-256 propio es mucho más lento que el de la biblioteca estándar, que está escrito en C, y esa es la razón de que el sistema use pocas iteraciones de PBKDF2.

## Capturas de la ejecución

Las siguientes capturas deben tomarse de la propia ejecución del sistema y reemplazar los recuadros grises.

{{captura:pantalla de inicio de sesión}}

{{captura:papeleta cifrada con el inspector criptográfico}}

{{captura:intento de doble voto rechazado}}

{{captura:verificación de firma inválida en el laboratorio}}

{{captura:panel de la Autoridad durante el escrutinio}}

{{captura:página de resultados con la verificación}}

{{captura:tablón de transparencia con la cadena verificada}}

{{captura:laboratorio del homomorfismo de Paillier}}

{{captura:ejecución de pytest en verde}}
