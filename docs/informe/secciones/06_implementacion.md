# Guía de implementación y código relevante

Esta sección presenta los fragmentos más importantes del código, extraídos automáticamente del fuente real. Todo el código sigue las mismas convenciones: funciones cortas con un docstring que explica la lógica, comentarios en minúscula antes de cada paso difícil y nombres que coinciden con la notación matemática.

## Exponenciación modular

La función `mod_pow` reemplaza a la exponenciación modular nativa de Python, que el código del sistema no puede usar.

{{codigo:src/evote/crypto/math_utils.py:mod_pow}}

El bucle recorre el exponente bit a bit. Cuando el bit es 1, el acumulado se multiplica por la base actual, y en cada vuelta la base se eleva al cuadrado. Así el número de multiplicaciones es proporcional a la cantidad de bits del exponente y no a su valor.

## Prueba de primalidad

La función `is_probable_prime` combina la división por primos pequeños con Miller-Rabin.

{{codigo:src/evote/crypto/primes.py:is_probable_prime}}

Los primos menores a 1000 descartan rápido la mayoría de los compuestos. Para números menores a 3,3·10^24 se usan doce bases fijas, que hacen la prueba determinista, y para el resto se usan bases aleatorias con `secrets`, con error de a lo sumo 4^-40.

## Cifrado y descifrado de Paillier

El cifrado aprovecha g = n + 1 para evitar una exponenciación.

{{codigo:src/evote/crypto/paillier.py:encrypt}}

El término 1 + m·n es g^m módulo n², y el término r^n es el que oculta el mensaje. Sin el aleatorio, cifrar 0 y 1 daría siempre el mismo valor y la urna podría adivinar el voto.

{{codigo:src/evote/crypto/paillier.py:decrypt}}

El descifrado eleva el cifrado a λ, lo que elimina el aleatorio y deja 1 + m·λ·n, y la división exacta entre n junto con la multiplicación por μ despeja m.

## Suma homomórfica

{{codigo:src/evote/crypto/paillier.py:add}}

Sumar votos es multiplicar cifrados módulo n². Esa única línea es el corazón del conteo, y no necesita ninguna clave.

## Firma y verificación RSA

{{codigo:src/evote/crypto/rsa.py:sign}}

La firma construye el bloque con el relleno PKCS#1 v1.5, lo convierte en entero y lo eleva a d, usando CRT por defecto para ir más rápido.

{{codigo:src/evote/crypto/rsa.py:verify}}

La verificación nunca lanza excepciones: cualquier firma de largo incorrecto, mayor que n o con un bloque distinto del esperado devuelve falso. La comparación final se hace en tiempo constante.

## Agregación de la urna

{{codigo:src/evote/core/tally.py:aggregate}}

El producto de cada columna empieza en 1, que equivale a un cifrado de cero con r igual a 1. Cada papeleta multiplica su celda correspondiente, y al terminar cada columna contiene el cifrado de los votos de un candidato.

## Cadena de transparencia

{{codigo:src/evote/core/ledger.py:next_chain_hash}}

Cada eslabón depende del anterior y del hash de la papeleta, de modo que cambiar una papeleta cambia todos los eslabones posteriores. El eslabón inicial, o génesis, depende de la elección y de su clave pública.

## Cómo reproducir el sistema

Para correr la demostración se instalan las dependencias, se siembran los datos y se arranca el servidor web. Los comandos exactos están en el README del repositorio y en el manual de despliegue. Las claves de la demostración tienen 1024 bits por defecto y se pueden cambiar con las variables de entorno EVOTE_KEY_BITS y EVOTE_RSA_BITS.
