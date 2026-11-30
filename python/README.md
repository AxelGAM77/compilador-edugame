# Compilador EduGame (Python) — Análisis léxico y sintáctico

Reescritura en Python del analizador léxico original escrito en Java (Swing),
actualizada para cumplir con la especificación del documento **EduGame.pdf**
(inventario de tokens, patrones y autómatas finitos de las Fases 2 a 4), más un
**analizador sintáctico** por descenso recursivo que construye el árbol de
sintaxis y reporta errores sintácticos.

## Requisitos

- Python 3.8 o superior.
- Tkinter (viene incluido con la instalación estándar de Python en Windows/macOS;
  en Debian/Ubuntu puede instalarse con `sudo apt install python3-tk`).

No se requieren dependencias externas.

## Ejecutar

```bash
cd python
python main.py
```

## Estructura

```
python/
├── main.py                     # Punto de entrada (equivalente a Main.java)
├── edulex/                     # Paquete del analizador léxico
│   ├── __init__.py             # Re-exporta la API pública
│   ├── interfaz.py             # Interfaz gráfica (Tkinter) — Main.java
│   ├── tokenizador.py          # Analizador léxico — Tokenizador.java
│   ├── token.py                # Clase Token — Token.java
│   ├── tipo_token.py           # Enumeración TipoToken — TipoToken.java
│   ├── tabla_simbolos.py       # Palabras reservadas, operadores y delimitadores
│   ├── tabla_errores.py        # Errores y sugerencias (Levenshtein)
│   └── error_info.py           # Clase ErrorInfo y TipoError
└── edusyn/                     # Paquete del analizador sintáctico
    ├── __init__.py             # API pública y función analizar()
    ├── nodo_ast.py             # NodoAST (árbol de sintaxis)
    └── parser.py               # Parser por descenso recursivo
```

## Lenguaje EduGame (sintaxis actualizada)

El lenguaje es **case-insensitive para palabras reservadas**: `juego`, `Juego` y
`JUEGO` se reconocen como la misma palabra reservada, y el lexema se normaliza a
mayúsculas durante la clasificación.

Categorías principales de tokens:

- **Delimitadores de bloque** (no llevan `;`): `JUEGO`, `ESCENA`, `INICIAR`,
  `BUCLE`, `DIBUJAR`, `SI`, `SINO`, `REPETIR`, `MIENTRAS`, `AL_PRESIONAR`,
  `AL_SOLTAR`, `AL_CLICK`, `AL_TOCAR`, `FIN`.
- **Instrucciones** (siempre terminan en `;`): `PERSONAJE`, `OBJETO`, `FONDO`,
  `SONIDO`, `MOVER`, `MOSTRAR`, `OCULTAR`, `REPRODUCIR`, `DETENER`, `GUARDAR`.
- **Modificadores y tipos**: `IMAGEN`, `EN`, `ARCHIVO`, `DERECHA`, `IZQUIERDA`,
  `ARRIBA`, `ABAJO`, `TECLA`, `VECES`, `NUMERO`, `TEXTO`.
- **Operadores lógicos**: `Y`, `O`, `NO`.
- **Literales lógicos**: `VERDADERO`, `FALSO`.
- **Identificadores** (solo ASCII): `[a-zA-Z_][a-zA-Z0-9_]*`.
- **Literales**: `NUMERO_ENTERO` (`42`), `NUMERO_DECIMAL` (`3.14`),
  `CADENA` (`"hola"`, solo comillas dobles, en una línea).
- **Operadores**: `+ - * / = > < >= <= == !=`.
- **Delimitadores**: `; ( ) , :`, y `DIMENSION_SEP` (`x`/`X` entre dos números en la
  cabecera `JUEGO`).
- **Especiales**: `//` (comentario de línea, ignorado) y `EOF`.

Cualquier carácter no reconocido (incluidos `ñ`, `Ñ`, letras acentuadas fuera de
cadenas y comentarios, y un `!` que no vaya seguido de `=`) produce un token
`DESCONOCIDO` y un error léxico con línea y columna; el análisis continúa.

## Uso como librería

```python
from edulex import Tokenizador

tokens = Tokenizador("JUEGO MiJuego 800x600\nFIN").tokenizar()
for t in tokens:
    print(t.tipo.value, repr(t.lexema), t.fila, t.columna)

# KW_JUEGO 'JUEGO' 1 1
# IDENTIFICADOR 'MiJuego' 1 7
# NUMERO_ENTERO '800' 1 15
# DIMENSION_SEP 'x' 1 18
# NUMERO_ENTERO '600' 1 19
# KW_FIN 'FIN' 2 1
# EOF '' 2 4
```

## Analizador sintáctico (`edusyn`)

El paquete `edusyn` implementa un parser por descenso recursivo que consume la
secuencia de tokens del analizador léxico y construye un árbol de sintaxis
(`NodoAST`), reportando los errores sintácticos (con línea/columna y sugerencia)
en la tabla de errores compartida.

La gramática cubre el programa completo (bloques, eventos, declaraciones,
sentencias y expresiones con precedencia). Resumen:

```
JUEGO <nombre> <ancho>x<alto>
  declaraciones…            PERSONAJE/OBJETO/SONIDO/FONDO
  ESCENA <nombre>
    INICIAR … FIN
    BUCLE … FIN             con eventos AL_PRESIONAR/AL_SOLTAR/AL_CLICK/AL_TOCAR
    DIBUJAR … FIN
  FIN
FIN
```

Sentencias: asignación (`x = expr;`), declaración de variable (`NUMERO/TEXTO x;`),
`MOVER`, `MOSTRAR`, `OCULTAR`, `REPRODUCIR`, `DETENER`, `GUARDAR`, `SI…SINO…FIN`,
`REPETIR n VECES…FIN` y `MIENTRAS cond…FIN`. Expresiones con operadores
aritméticos (`+ - * /`), relacionales (`== != > < >= <=`) y lógicos (`Y O NO`),
literales numéricos/cadena/`VERDADERO`/`FALSO` y paréntesis.

### Uso

```python
from edusyn import analizar

codigo = "JUEGO MiJuego 800x600\nFIN"
ast, errores = analizar(codigo)

print(ast)      # árbol de sintaxis en texto
for e in errores:
    print(e.tipo.value, e.mensaje, e.fila, e.columna)
```

También puede usarse el parser directamente sobre los tokens del léxico:

```python
from edulex import Tokenizador
from edusyn import ParserSintactico

tokens = Tokenizador(codigo).tokenizar()
ast = ParserSintactico(tokens).parsear()
```

## Modelo de nombres y tipado (decisión de diseño)

EduGame distingue dos categorías de nombres:

- **Variables** (`puntos`, `nivel`): se usan en asignaciones y expresiones. Por
  decisión de diseño, deben **declararse explícitamente con un tipo** antes de
  usarse: `NUMERO puntos;` o `TEXTO nombre;`.
- **Entidades y recursos** (`PERSONAJE`, `OBJETO`, `SONIDO`, `FONDO`): declaran
  elementos del juego con estructura fija (imagen/posición, archivo, etc.) y no
  son variables; su "tipo" es la propia palabra que los introduce.

> El ejemplo de la sección 1.4 del documento asigna `puntos = 0;` sin declarar
> la variable. Esa declaración implícita **no** forma parte del modelo elegido:
> la validación semántica (fase futura) exigirá `NUMERO puntos;` antes de usar
> la variable. Mientras esa fase no se implemente, el analizador solo realiza el
> análisis léxico y sintáctico, y **no** rechaza variables sin declarar.

## Notas

- El token `EOF` se añade como último token de la secuencia, de acuerdo con la
  especificación.
- Los comentarios y los espacios en blanco se ignoran y no aparecen en la lista
  de tokens.
