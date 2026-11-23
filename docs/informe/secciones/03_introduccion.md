# Introducción y justificación criptográfica

## El problema de la votación electrónica

Una elección en papel resuelve tres problemas a la vez con un mecanismo físico: la cabina garantiza el secreto, la urna sellada protege la integridad y la observación pública del recuento da verificabilidad. Al trasladar la votación a un sistema informático, esos tres mecanismos físicos desaparecen y deben reemplazarse por propiedades matemáticas. Las tres propiedades centrales son las siguientes.

- **Secreto.** Ninguna persona, incluidos los administradores del sistema, debe poder leer el contenido de una papeleta individual.
- **Integridad.** Una papeleta enviada no puede modificarse, y nadie puede votar en nombre de otro ni votar dos veces.
- **Verificabilidad.** Cualquier persona debe poder comprobar que las papeletas registradas son las que se contaron y que el resultado publicado es correcto.

El desafío es que el secreto y la verificabilidad parecen oponerse: contar exige operar sobre los votos, pero operar sobre los votos parece exigir leerlos. La criptografía de clave pública ofrece una salida, porque existen esquemas que permiten calcular sobre datos cifrados. Los casos de uso del sistema se resumen en la Figura 1, donde tres actores interactúan con la plataforma: el votante, la Autoridad electoral y el público que audita.

![Figura: Casos de uso de CriptoVoto](docs/diagramas/png/01_casos_uso.png)

Nota: el votante inicia sesión, cifra y firma su papeleta y consulta su recibo. La Autoridad crea, abre, cierra y escruta la elección. Cualquier persona puede verificar la cadena de transparencia y ver resultados.

El diagrama de la Figura 1 deja claro el reparto de responsabilidades. El votante solo interactúa con su propia papeleta, la Autoridad es la única que puede cambiar el estado de la elección y descifrar, y el público no necesita ninguna credencial para auditar. Esta separación de papeles es la base de las decisiones criptográficas que se justifican a continuación.

## Por qué Paillier

Para sumar votos sin abrirlos se necesita un esquema de cifrado homomórfico aditivo. Paillier (1999) propuso un criptosistema de clave pública probabilístico en el que el producto de dos cifrados es el cifrado de la suma de los mensajes. Esa propiedad permite que cada papeleta sea un vector de cifrados, un cero o un uno por candidato, y que el escrutinio sea simplemente multiplicar columna por columna. Solo el resultado final se descifra.

Se evaluaron tres alternativas, que se descartaron por las razones siguientes.

- **ElGamal exponencial.** Cifra el mensaje en el exponente, de modo que el producto de cifrados también suma votos (Cramer et al., 1997). Sin embargo, para recuperar el total hay que resolver un logaritmo discreto, que solo es viable con totales pequeños, y exige una búsqueda exhaustiva. Paillier descifra el total directamente.
- **RSA multiplicativo.** El RSA sin relleno cumple que el producto de dos cifrados es el cifrado del producto de los mensajes (Rivest et al., 1978). Es una propiedad multiplicativa, inadecuada para sumar votos, y además delata un defecto: el RSA de libro es maleable. Por eso no se implementó un supuesto RSA homomórfico para el conteo.
- **Mezcla de papeletas.** Las redes de mezcla barajan y re-cifran las papeletas para romper la relación entre votante y voto, y luego descifran cada una. Ofrecen anonimato, pero requieren pruebas de barajado complejas, y descifran papeletas individuales, lo que contradice el objetivo de descifrar solo totales.

Paillier tiene además una ventaja práctica: con el parámetro g = n + 1 el cifrado necesita una sola exponenciación modular, y el descifrado se reduce a una exponenciación y una división exacta.

## Por qué RSA para firmar

Cifrar protege el secreto, pero no autentica a quien envía. Si la urna aceptara cualquier cifrado válido, cualquiera podría inyectar papeletas o reenviar la de otro. Cada papeleta se firma entonces con la clave privada RSA del votante, y la urna la verifica con la clave pública registrada. Se eligió RSA porque comparte aritmética con Paillier, de modo que el mismo módulo de enteros grandes sirve para ambos, y porque su verificación es muy rápida con exponente público pequeño. La firma no usa RSA de libro: aplica SHA-256 al mensaje canónico y el relleno PKCS#1 v1.5, descrito en el estándar de Moriarty et al. (2016), para evitar falsificaciones por maleabilidad.

## Alcance y contribución

El proyecto implementa desde cero la aritmética modular, la generación de primos, SHA-256, HMAC, PBKDF2, Paillier y RSA, y los integra en un sistema completo con base de datos, interfaz web y despliegue. Se evita deliberadamente el uso de bibliotecas criptográficas en el código del sistema, y se emplean las bibliotecas estándar únicamente en las pruebas, como referencia independiente. El objetivo no es producir un sistema electoral certificado, sino un laboratorio completo y comprensible donde cada decisión criptográfica puede explicarse, probarse y atacarse.
