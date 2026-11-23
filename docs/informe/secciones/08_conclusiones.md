# Conclusiones y recomendaciones

## Seguridad lograda

El sistema cumple los objetivos criptográficos que se propuso. El secreto del voto se apoya en Paillier: la urna solo guarda cifrados probabilísticos, y dos cifrados del mismo mensaje son distintos, de modo que no pueden compararse. La integridad se apoya en las firmas RSA con relleno PKCS#1 v1.5 y en la cadena de hashes, que detecta cualquier alteración posterior de una papeleta. La verificabilidad se logra con el tablón de transparencia público y con el recibo que recibe cada votante. La suma homomórfica permitió descifrar solo totales, y las pruebas demostraron que el conteo cifrado coincide con el conteo en claro en elecciones de 2, 3 y 5 candidatos.

Además, el trabajo permitió comprobar que es viable implementar desde cero toda la pila criptográfica con un costo razonable: con claves de 1024 bits, cifrar una celda toma unos 17 ms y firmar unos 3 ms, tiempos compatibles con una demostración interactiva.

## Limitaciones honestas

Ningún sistema real debería desplegarse sin resolver las siguientes limitaciones, que se declaran abiertamente.

- **Sin prueba de rango.** Un votante malicioso puede cifrar un 5 en lugar de un 1. La urna lo acepta porque no puede abrir la celda, y solo el escrutinio lo detecta de forma agregada, porque la suma de totales no coincide con las papeletas. No se puede saber cuál papeleta es inválida. La mejora es una prueba de conocimiento cero de que cada celda cifra un 0 o un 1, y de que la suma de celdas cifra un 1, por ejemplo con el método de Fiat y Shamir.
- **La Autoridad es un punto único de confianza.** Quien tenga la clave privada de Paillier podría descifrar papeletas individuales si las obtuviera. La mejora es Paillier con umbral, donde la clave se reparte entre varias autoridades y se necesita la cooperación de varias para descifrar.
- **La urna conoce a cada votante.** La urna sabe quién envió cada papeleta cifrada, aunque no su contenido. El sistema garantiza confidencialidad, no anonimato frente a la urna. La mejora son las firmas ciegas, que permiten autenticar sin vincular la papeleta con la identidad.
- **PBKDF2 con pocas iteraciones.** Como SHA-256 en Python puro es lento, el valor por defecto es de 3000 iteraciones, muy por debajo de lo recomendado hoy. Es un compromiso de demostración.
- **Los enteros no se pueden borrar de la memoria.** Python no ofrece una forma de sobrescribir un entero, así que soltar la referencia a la clave privada no garantiza que desaparezca de la memoria. La mitigación es cargarla solo en el momento del escrutinio y sin referencias persistentes, y la mejora sería implementar la parte sensible en un lenguaje con control de memoria.
- **Claves RSA de 1024 bits en la demostración.** Se eligió ese tamaño por velocidad. Una elección real debería usar 2048 bits o más.
- **El dispositivo del votante se simula en el servidor.** Por eso el servidor guarda las claves RSA de los votantes de la demostración. En un sistema real esas claves vivirían solo en el dispositivo del votante.

![Figura: Ciclo de vida de las claves](docs/diagramas/png/11_ciclo_claves.png)

Nota: la fase de descarte depende de la recolección de basura de Python, que no garantiza el borrado de la memoria.

El diagrama anterior resume cómo nacen, se guardan, se usan y se destruyen las claves. Las claves privadas viven en archivos con permisos restringidos, la de Paillier solo se carga con la elección cerrada, y el reinicio de la elección o el borrado de la carpeta de datos las destruyen.

## Recomendaciones

Como trabajo futuro se recomienda, en orden de impacto: incorporar la prueba de rango para eliminar el caso de la papeleta con Enc(5), repartir la clave de Paillier entre varias autoridades, reemplazar la identificación por firmas ciegas para lograr anonimato, y aumentar los tamaños de clave y las iteraciones de PBKDF2 con una implementación más rápida. También sería valioso someter el diseño a una revisión independiente, porque implementar criptografía propia es útil para aprender pero peligroso para producción.
