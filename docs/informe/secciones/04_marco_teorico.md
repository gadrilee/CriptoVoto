# Marco teórico y aritmética criptográfica

## Aritmética modular y el grupo Z_n*

Dos enteros a y b son congruentes módulo n cuando n divide a su diferencia. El conjunto de residuos módulo n se escribe Z_n, y dentro de él los elementos que tienen inverso multiplicativo forman el grupo Z_n*, formado por los residuos coprimos con n. Su tamaño lo da la función φ de Euler. Para n = p·q, con p y q primos distintos, se cumple la ecuación (1).

$$\varphi(n) = (p-1)(q-1)$$

Por ejemplo, en Z_15* = {1, 2, 4, 7, 8, 11, 13, 14} hay ocho elementos, y en efecto φ(15) = (3-1)(5-1) = 8. Un resultado clave es el teorema de Euler: si a es coprimo con n, entonces se cumple la ecuación (2).

$$a^{\varphi(n)} \equiv 1 \;\; (\mathrm{mod}\; n)$$

Las dos propiedades que más se usan en este proyecto son que los productos de residuos siguen siendo residuos, y que cada elemento coprimo tiene un inverso. Con ellas se construyen tanto Paillier como RSA.

## Algoritmo de Euclides extendido e inverso modular

El algoritmo de Euclides calcula el máximo común divisor mediante divisiones sucesivas: el mcd de a y b es el mismo que el de b y el resto de dividir a entre b. La versión extendida, que implementa `egcd`, conserva en cada paso los coeficientes que expresan el resto actual como combinación de a y b, y entrega los coeficientes de Bézout de la ecuación (3).

$$a\,x + b\,y = \mathrm{mcd}(a, b)$$

Ejemplo con a = 240 y b = 46. Las divisiones son 240 = 5·46 + 10, 46 = 4·10 + 6, 10 = 1·6 + 4, 6 = 1·4 + 2 y 4 = 2·2 + 0, de modo que el mcd es 2. Retrocediendo se obtiene 2 = 240·(-9) + 46·47, porque -2160 + 2162 = 2. Cuando el mcd es 1, la ecuación (3) dice que a·x ≡ 1 módulo b, es decir que x es el inverso de a. Por ejemplo, el inverso de 3 módulo 11 es 4, porque 3·4 = 12 ≡ 1. Si el mcd no es 1, el inverso no existe, y `mod_inverse` lanza un error.

## Exponenciación modular rápida

Calcular a^e mod m multiplicando e veces es inviable cuando e tiene cientos de bits. El método de cuadrado y multiplicación recorre los bits del exponente y solo necesita unas log₂(e) operaciones. Para 5^13 mod 23, el exponente 13 se escribe 1101 en binario. Los cuadrados sucesivos de 5 son 5, 2, 4 y 16, y el resultado multiplica los correspondientes a los bits en 1: 16·4·5 = 320, que módulo 23 da 21. Esta operación es la base de todo el sistema, y su costo explica la mayoría de los tiempos medidos en el benchmark.

## Teorema chino del resto

Si m₁ y m₂ son coprimos, un sistema de congruencias x ≡ a₁ (mod m₁) y x ≡ a₂ (mod m₂) tiene una única solución módulo m₁·m₂. En RSA, esto permite firmar con exponentes más cortos: en lugar de calcular c^d módulo n, se calculan dos potencias pequeñas, una módulo p y otra módulo q, y se recombinan con la fórmula de Garner de la ecuación (4).

$$m = m_2 + q \cdot \left( q_{inv}\,(m_1 - m_2) \;\mathrm{mod}\; p \right)$$

Ejemplo con p = 11, q = 13, n = 143, e = 7 y d = 43. Para el mensaje 42 el cifrado es 81. Se calculan dp = 43 mod 10 = 3, dq = 43 mod 12 = 7 y qinv = 6, porque 13·6 = 78 ≡ 1 módulo 11. Entonces m₁ = 81^3 mod 11 = 4^3 mod 11 = 9 y m₂ = 81^7 mod 13 = 3^7 mod 13 = 3. El coeficiente es h = 6·(9 - 3) mod 11 = 3, y el resultado es 3 + 3·13 = 42, el mensaje original. El cálculo con CRT es unas cuatro veces más rápido que con d directo.

## Generación de primos y prueba de Miller-Rabin

La seguridad de RSA y de Paillier descansa en que factorizar n = p·q sea inviable, por lo que hacen falta primos grandes y aleatorios. Se genera un candidato impar con los dos bits más altos en 1, para que el producto de dos primos de k bits tenga exactamente 2k bits, y se prueba su primalidad. La prueba de Miller-Rabin (Miller, 1976; Rabin, 1980) escribe n - 1 = 2^s·d con d impar y, para una base a, comprueba que se cumpla una de las condiciones de la ecuación (5).

$$a^{d} \equiv 1 \;\; \mathrm{o} \;\; a^{2^{r} d} \equiv -1 \;\; (\mathrm{mod}\; n) \;\; \; \mathrm{para\; algun}\; r \;\mathrm{con}\; 0 \leq r < s$$

Si ninguna se cumple, la base es un testigo de que n es compuesto. Un compuesto engaña a lo sumo a una cuarta parte de las bases, así que con k bases independientes la probabilidad de aceptar un compuesto es a lo sumo 4^-k. Con las 40 rondas del proyecto, es menor que 2^-80. Ejemplo con n = 561, un número de Carmichael: 560 = 2^4·35, y para la base 2 se obtiene 2^35 mod 561 = 263. Al elevar al cuadrado sucesivamente aparecen 166, 67 y 1, y nunca 560, por lo que 561 es compuesto aunque supere la prueba de Fermat. Para números menores a 3,3·10^24 basta con las doce primeras bases primas, y el código las usa de forma determinista.

![Figura: Generación de claves de Paillier y RSA con Miller-Rabin](docs/diagramas/png/02_keygen.png)

Nota: ambos esquemas comparten la generación de primos. Cada primo candidato supera primero la división por primos pequeños y después las rondas de Miller-Rabin.

La Figura 2 muestra el ciclo completo. Los dos primos se buscan por separado con el mismo bucle, y después cada esquema impone sus propias condiciones: Paillier exige que n sea coprimo con φ(n), y RSA exige que el exponente público sea coprimo con p - 1 y con q - 1.

## El criptosistema de Paillier

### Generación de claves, cifrado y descifrado

La clave pública es el módulo n = p·q y la privada es λ = mcm(p - 1, q - 1) junto con μ. Con el generador g = n + 1, cifrar un mensaje m con 0 ≤ m < n y un aleatorio r coprimo con n da la ecuación (6).

$$c = g^{m}\, r^{n} \;\mathrm{mod}\; n^{2}$$

Como g = n + 1, el binomio de Newton da (1 + n)^m ≡ 1 + m·n módulo n², porque los demás términos contienen n². Así g^m se calcula sin exponenciar. El descifrado es la ecuación (7), con la función L(u) = (u - 1)/n.

$$m = L\!\left(c^{\lambda} \;\mathrm{mod}\; n^{2}\right) \cdot \mu \;\mathrm{mod}\; n \qquad \mu = \lambda^{-1} \;\mathrm{mod}\; n$$

### Por qué el descifrado funciona con g = n + 1

Elevar el cifrado a λ da c^λ = (1 + n)^(mλ) · r^(nλ) módulo n². El primer factor es 1 + m·λ·n por el binomio. El segundo vale 1: el orden del grupo Z_n²* es n·φ(n), y λ es el exponente del grupo, de modo que r^(nλ) ≡ 1 módulo n². Por tanto c^λ ≡ 1 + m·λ·n módulo n². Restar 1 y dividir entre n, que es exacto, da m·λ módulo n, y multiplicar por μ = λ^-1 elimina λ y deja m. Esa es la demostración completa, y explica por qué se elige g = n + 1: con esa elección L(g^λ mod n²) = λ mod n, así que μ es simplemente el inverso de λ módulo n.

Ejemplo numérico con p = 5, q = 7, n = 35, n² = 1225, λ = 12 y μ = 3, porque 12·3 = 36 ≡ 1 módulo 35. El cifrado de 1 con r = 3 es 1027, y c^12 mod 1225 = 421, de modo que L(421) = 420/35 = 12 y 12·3 mod 35 = 1.

### Propiedad homomórfica

Multiplicar dos cifrados da la ecuación (8), que es el cifrado de la suma con aleatorio r₁·r₂.

$$\mathrm{Enc}(m_1)\cdot \mathrm{Enc}(m_2) = g^{m_1+m_2}\,(r_1 r_2)^{n} \;\mathrm{mod}\; n^{2}$$

Con el mismo ejemplo, los cifrados 1027, 18 y 639 corresponden a los votos 1, 0 y 1. Su producto módulo 1225 es 1104, que descifra a 2, la suma de los tres. La Figura 3 ilustra el mismo mecanismo con papeletas.

![Figura: Homomorfismo aditivo de Paillier aplicado a papeletas](docs/diagramas/png/03_homomorfismo.png)

Nota: el producto de cifrados en la urna se corresponde con la suma de los mensajes. Solo la clave privada puede abrir el resultado.

## RSA y firma con relleno PKCS#1 v1.5

En RSA (Rivest et al., 1978) la clave pública es n y e, y la privada es d con e·d ≡ 1 módulo mcm(p - 1, q - 1). Firmar es elevar a d y verificar es elevar a e. Si se firmara directamente el mensaje, la firma sería maleable: el producto de dos firmas es la firma del producto de los mensajes. Para evitarlo se firma un bloque con estructura fija, definido en el estándar PKCS #1 (Moriarty et al., 2016), que se muestra en la ecuación (9).

$$EM = \mathrm{0x00}\,\Vert\,\mathrm{0x01}\,\Vert\,\mathrm{FF}\cdots\mathrm{FF}\,\Vert\,\mathrm{0x00}\,\Vert\,\mathrm{DigestInfo}\,\Vert\,H(m)$$

El relleno de bytes FF hace que el bloque ocupe todo el módulo, DigestInfo identifica el algoritmo de hash y H(m) es el SHA-256 del mensaje. Con un módulo de 512 bits, es decir 64 bytes, el bloque lleva 10 bytes FF, porque 64 - 3 - 19 - 32 = 10. El verificador recupera EM elevando la firma a e, lo recalcula desde el mensaje y compara ambos en tiempo constante. Cambiar un solo bit del mensaje cambia H(m) por completo, y por eso la firma deja de verificar.

## SHA-256

SHA-256 (National Institute of Standards and Technology [NIST], 2015) sigue la construcción de Merkle-Damgård. El mensaje se rellena con un bit 1, ceros y su longitud en bits como entero de 64 bits, hasta completar bloques de 512 bits. Un estado de ocho palabras de 32 bits se actualiza con cada bloque en 64 rondas. Cada ronda usa las funciones de la ecuación (10), donde las rotaciones y las sumas son módulo 2^32.

$$\mathrm{Ch}(e,f,g) = (e \wedge f) \oplus (\neg e \wedge g) \qquad \mathrm{Maj}(a,b,c) = (a \wedge b) \oplus (a \wedge c) \oplus (b \wedge c)$$

Para el mensaje abc, que mide 24 bits, el relleno completa un único bloque y el resumen es ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad, el primer vector oficial que verifican las pruebas. Al final de cada bloque el estado nuevo se suma al anterior, y esa suma es lo que vuelve irreversible la compresión.

## HMAC y PBKDF2

HMAC (Krawczyk et al., 1997) autentica un mensaje con una clave secreta k combinando dos pasadas de hash, según la ecuación (11), donde ipad es el byte 0x36 repetido y opad el byte 0x5C repetido.

$$\mathrm{HMAC}(k, m) = H\left((k \oplus \mathrm{opad}) \Vert H\left((k \oplus \mathrm{ipad}) \Vert m\right)\right)$$

La implementación respeta los vectores de Nystrom (2005): con la clave Jefe y el dato what do ya want for nothing? el resultado es 5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843. El sistema lo usa para firmar la cookie de sesión. Para guardar contraseñas se usa PBKDF2 (Moriarty et al., 2017), que aplica HMAC repetidamente y acumula los resultados con xor, como indica la ecuación (12) para el primer bloque de la salida. Con la contraseña password, la sal salt y una sola iteración se obtiene 120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b, y con dos iteraciones ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43.

$$U_1 = \mathrm{HMAC}(p, s \Vert 1) \qquad U_i = \mathrm{HMAC}(p, U_{i-1}) \qquad T_1 = U_1 \oplus U_2 \oplus \cdots \oplus U_c$$

La sal s evita tablas precalculadas y el número de iteraciones c encarece cada intento de adivinar la contraseña. Los fundamentos de todos estos esquemas se pueden profundizar en Menezes et al. (1996) y en Katz y Lindell (2020).
