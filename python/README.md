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

### Atajos de teclado

- `Ctrl+Enter`: análisis sintáctico (incluye el léxico).
- `Ctrl+Shift+Enter` o `F5`: análisis léxico.
- `Ctrl+A`: seleccionar todo el código.
- `Enter`: nueva línea con auto-indentado según el bloque (`INICIAR`, `BUCLE`,
  `SI`, `AL_*`, etc.); tras un `FIN` desindenta un nivel.
- `Tab` / `Shift+Tab`: indentar o desindentar la línea o la selección.

## Estructura

```
python/
├── main.py                     # Punto de entrada
├── edulex/                     # Paquete del analizador léxico
│   ├── __init__.py             # Re-exporta la API pública
│   ├── interfaz.py             # Interfaz gráfica (Tkinter)
│   ├── tokenizador.py          # Analizador léxico
│   ├── token.py                # Clase Token
│   ├── tipo_token.py           # Enumeración TipoToken
│   ├── tabla_simbolos.py       # Palabras reservadas, operadores y delimitadores
│   ├── tabla_errores.py        # Errores y sugerencias (Levenshtein)
│   └── error_info.py           # Clase ErrorInfo y TipoError
└── edusyn/                     # Paquete del analizador sintáctico
    ├── __init__.py             # API pública y función analizar()
    ├── nodo_ast.py             # NodoAST (árbol de sintaxis)
    └── parser.py               # Parser por descenso recursivo
```

## Lenguaje EduGame (sintaxis actualizada)

El lenguaje es **sensible a mayúsculas para las palabras reservadas**: solo se
reconocen escritas en MAYÚSCULAS. `JUEGO` es una palabra reservada, pero
`juego` o `Juego` son identificadores.

Categorías principales de tokens:

- **Delimitadores de bloque** (no llevan `;`): `JUEGO`, `ESCENA`, `INICIAR`,
  `BUCLE`, `DIBUJAR`, `SI`, `SINO`, `REPETIR`, `MIENTRAS`, `AL_PRESIONAR`,
  `AL_PULSAR` (sinónimo de `AL_PRESIONAR`), `AL_SOLTAR`, `AL_CLICK`,
  `AL_TOCAR`, `FIN`.
- **Tipos de datos específicos del lenguaje** (declaraciones, terminan en `;`):
  `PERSONAJE`, `OBJETO`, `FONDO`, `SONIDO`. Se declaran con un nombre y,
  opcionalmente, se inicializan: `PERSONAJE jugador;` o
  `PERSONAJE jugador IMAGEN "heroe.png" EN 100, 300;`.
- **Instrucciones** (siempre terminan en `;`): `MOVER`, `MOSTRAR`, `VISIBLE`,
  `INVISIBLE`, `ALTERNAR`, `OCULTAR`, `REPRODUCIR`, `DETENER`, `GUARDAR`.
- **Modificadores y tipos**: `IMAGEN`, `EN`, `ARCHIVO`, `DERECHA`, `IZQUIERDA`,
  `ARRIBA`, `ABAJO`, `VECES`, `NUMERO`, `TEXTO`.
- **Operadores lógicos**: `Y`, `O`, `NO`.
- **Literales lógicos**: `VERDADERO`, `FALSO`.
- **Identificadores** (solo ASCII): `[a-zA-Z_][a-zA-Z0-9_]*`. El carácter `_`
  por sí solo **no** es un identificador válido (`_x` o `__` sí lo son).
- **Literales**: `NUMERO_ENTERO` (`42`), `NUMERO_DECIMAL` (`3.14`),
  `CADENA` (`"hola"`, solo comillas dobles, en una línea) y `TECLA` (`$A`,
  `$MAYUSCULAS`, `$ESCAPE`, `$F1`; ver más abajo). Un número seguido
  inmediatamente por un identificador (`1e5`, `123abc`) es un error léxico.
- **Operadores**: `+ - * / = > < >= <= == !=`. La multiplicación se escribe con
  `*` (`ENTERO * ENTERO`).
- **Delimitadores**: `; ( ) , :`, y `DIMENSION_SEP` (`x` minúscula entre dos
  números en la cabecera `JUEGO`).
- **Especiales**: `//` (comentario de línea, ignorado), `/* ... */` (comentario
  de bloque, ignorado, puede abarcar varias líneas) y `EOF`.

Cualquier carácter no reconocido (incluidos `ñ`, `Ñ`, letras acentuadas fuera de
cadenas y comentarios, y un `!` que no vaya seguido de `=`) produce un token
`DESCONOCIDO` y un error léxico con línea y columna; el análisis continúa. Un
`$` que no vaya seguido inmediatamente por una letra ASCII, o cuyo nombre no
sea una tecla válida, también produce un error léxico (`Tecla no válida`).

### Teclas literales (`$...`)

Los eventos de teclado ya **no** usan la palabra reservada `TECLA` ni una
dirección como argumento. La tecla se escribe como un literal que empieza por
`$` seguido de una letra ASCII:

```text
AL_PULSAR $A
    MOVER jugador DERECHA 5;
FIN
```

El autómata reconoce `$` + letra y, por coincidencia más larga, continúa con
letras, dígitos o `_`, pero luego **valida** el nombre contra el catálogo de
teclas permitidas. No cualquier texto es aceptado: `$AJASDJD` es inválido y
genera un error léxico.

Son válidas (todas en español):

- Una sola letra ASCII de la `A` a la `Z`: `$A`, `$W`, `$z`.
- Teclas especiales: `$ESCAPE`, `$TABULADOR`, `$ESPACIO`, `$INTRO`,
  `$RETROCESO`, `$SUPRIMIR`, `$INSERTAR`, `$INICIO`, `$FINAL`,
  `$PAGINA_ARRIBA`, `$PAGINA_ABAJO`, `$MAYUSCULAS`, `$CONTROL`, `$ALT`, y las
  flechas `$ARRIBA`, `$ABAJO`, `$IZQUIERDA`, `$DERECHA`.
- Teclas de función: `$F1` a `$F12`.

La comparación de teclas es **case-insensitive**: `$espacio`, `$Espacio` y
`$ESPACIO` son la misma tecla. El token `TECLA` conserva el `$` y normaliza el
nombre a mayúsculas, por lo que los tres ejemplos producen el lexema
`$ESPACIO`. El parser acepta ese token como argumento de `AL_PRESIONAR`,
`AL_PULSAR` y `AL_SOLTAR`.

> **Cambio respecto a la especificación original:** la tabla de la Fase 2
> definía `KW_TECLA` (`TECLA`) como palabra reservada. Ese lexema se elimina
> del inventario porque el literal `$...` lo reemplaza; `TECLA` ya no se
> reconoce como palabra reservada. `AL_PULSAR` se admite como sinónimo de
> `AL_PRESIONAR`. Las teclas especiales usan nombres en español en lugar de los
> nombres en inglés de la especificación.

### Estructura del programa y bloques

Solo `SI`, `SINO`, `SINO SI`, `REPETIR` y `MIENTRAS` abren su cuerpo con `:`.
Los demás bloques (`JUEGO`, `ESCENA`, `INICIAR`, `BUCLE`, `DIBUJAR` y los
eventos) **no** llevan `:`.

```text
JUEGO <nombre> <ancho>x<alto>          (números enteros, sin ':')
  declaraciones…                       PERSONAJE/OBJETO/SONIDO/FONDO
  NUMERO/TEXTO variables…              variables globales
  ESCENA <nombre>                      (sin ':')
    INICIAR … FIN
    BUCLE … FIN
    DIBUJAR … FIN
  FIN
FIN
```

Reglas estructurales:

- Puede haber **un solo** `INICIAR`, `BUCLE` y `DIBUJAR` por escena.
- Los eventos (`AL_PRESIONAR`, `AL_PULSAR`, `AL_SOLTAR`, `AL_CLICK`,
  `AL_TOCAR`) son sintácticamente válidos en cualquier bloque; su ubicación
  permitida es una cuestión semántica que el parser no valida.
- Las dimensiones de `JUEGO`, la velocidad de `MOVER` y el número de
  repeticiones de `REPETIR` son números **enteros**.
- Tras el `FIN` que cierra `JUEGO` se exige el fin de la entrada (`EOF`): el
  contenido posterior se reporta como error.

Sentencias: asignación (`x = expr;`), declaración de variable
(`NUMERO/TEXTO x [= expr];`), declaraciones de tipos de datos
(`PERSONAJE/OBJETO/SONIDO`, con inicialización opcional, y `FONDO`), `MOVER`,
`MOSTRAR` (cadena o identificador, p. ej. una variable `TEXTO`), `VISIBLE`,
`INVISIBLE`, `ALTERNAR`, `OCULTAR`, `REPRODUCIR`, `DETENER`, `GUARDAR`,
`SI…SINO…FIN`, `REPETIR n VECES…FIN` y `MIENTRAS cond…FIN`. Las posiciones se
escriben `EN x, y` (con coma) y las entidades de `AL_TOCAR` también:
`AL_TOCAR a, b`.

### Ejemplo completo

```text
JUEGO Aventura 800x600
  NUMERO puntos = 0;
  TEXTO nombre = "Ana";
  PERSONAJE jugador IMAGEN "img/jugador.png" EN 100, 200;
  OBJETO moneda IMAGEN "img/moneda.png" EN 400, 300;
  SONIDO salto ARCHIVO "snd/salto.wav";

  ESCENA nivel1
    INICIAR
      VISIBLE jugador;
      MOSTRAR "Bienvenido" EN 200, 50;
    FIN

    BUCLE
      AL_PULSAR $ESPACIO
        MOVER jugador ARRIBA 5;
        REPRODUCIR salto;
      FIN
      AL_CLICK
        INVISIBLE moneda;
      FIN
      AL_TOCAR jugador, moneda
        puntos = puntos + 10;
      FIN
    FIN

    DIBUJAR
      SI puntos >= 100:
        MOSTRAR "Ganaste";
      SINO SI puntos > 50:
        MOSTRAR "Vas bien";
      SINO:
        MOSTRAR "Sigue intentando";
      FIN
    FIN
  FIN
FIN
```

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

La gramática (forma de Backus-Naur extendida):

```
programa          := KW_JUEGO IDENT entero 'x' entero
                     (declaracion | declaracion_var | evento)* escena* KW_FIN EOF

escena            := KW_ESCENA IDENT bloque* KW_FIN
bloque            := bloque_iniciar | bloque_bucle | bloque_dibujar
                     | evento | declaracion

bloque_iniciar    := KW_INICIAR sentencia* KW_FIN
bloque_bucle      := KW_BUCLE sentencia* KW_FIN
bloque_dibujar    := KW_DIBUJAR sentencia* KW_FIN

evento            := KW_AL_PRESIONAR TECLA sentencia* KW_FIN
                   | KW_AL_PULSAR   TECLA sentencia* KW_FIN
                   | KW_AL_SOLTAR   TECLA sentencia* KW_FIN
                   | KW_AL_CLICK    sentencia* KW_FIN
                   | KW_AL_TOCAR    IDENT ',' IDENT sentencia* KW_FIN

declaracion       := KW_PERSONAJE IDENT [KW_IMAGEN CADENA [KW_EN numero ',' numero]] ;
                   | KW_OBJETO   IDENT [KW_IMAGEN CADENA [KW_EN numero ',' numero]] ;
                   | KW_FONDO    [KW_IMAGEN] CADENA ;
                   | KW_SONIDO   IDENT [KW_ARCHIVO CADENA] ;

declaracion_var   := (KW_NUMERO | KW_TEXTO) IDENT ["=" expresion] ;

sentencia         := declaracion | declaracion_var | asignacion
                   | mover | mostrar | visible | invisible | alternar
                   | ocultar | reproducir | detener | guardar
                   | bloque_si | bloque_repetir | bloque_mientras
                   | evento

asignacion        := IDENT "=" expresion ;
mover             := KW_MOVER IDENT direccion [entero] ;
mostrar           := KW_MOSTRAR (CADENA | IDENT) [KW_EN numero ',' numero] ;
visible           := KW_VISIBLE IDENT ;
invisible         := KW_INVISIBLE IDENT ;
alternar          := KW_ALTERNAR IDENT ;
ocultar           := KW_OCULTAR IDENT ;
reproducir        := KW_REPRODUCIR IDENT ;
detener           := KW_DETENER IDENT ;
guardar           := KW_GUARDAR ;

bloque_si         := KW_SI expresion ':' sentencia*
                     (KW_SINO KW_SI expresion ':' sentencia*)*
                     [KW_SINO ':' sentencia*] KW_FIN
bloque_repetir    := KW_REPETIR entero KW_VECES ':' sentencia* KW_FIN
bloque_mientras   := KW_MIENTRAS expresion ':' sentencia* KW_FIN

direccion         := KW_DERECHA | KW_IZQUIERDA | KW_ARRIBA | KW_ABAJO
entero            := NUMERO_ENTERO
numero            := NUMERO_ENTERO | NUMERO_DECIMAL

expresion         := or
or                := and (OP_O and)*
and               := relacional (OP_Y relacional)*
relacional        := suma (OP_IGUAL | OP_DIFERENTE | OP_MAYOR | OP_MENOR
                         | OP_MAYOR_IGUAL | OP_MENOR_IGUAL) suma )?
suma              := mult ((OP_SUMA | OP_RESTA) mult)*
mult              := unario ((OP_MULT | OP_DIV) unario)*
unario            := (OP_NO | OP_RESTA)* primario
primario          := numero | CADENA | LIT_VERDADERO | LIT_FALSO
                   | IDENT | PARENTESIS_ABRE expresion PARENTESIS_CIERRA
```

### Recuperación y presentación de errores

Ante un error sintáctico el parser aplica recuperación en modo pánico: descarta
el token problemático y avanza hasta el siguiente `;`, `FIN` o palabra que
inicia una sentencia/bloque. Esos límites **no** se consumen, de modo que un
error no elimina las sentencias posteriores ni sus diagnósticos. Además, se
suprime el error en cascada que aparecería al volver a fallar justo en un
límite ya alcanzado, por lo que se reporta **un error por construcción
defectuosa** y se siguen mostrando los errores de las construcciones
siguientes.

En la interfaz, el log agrupa los diagnósticos por fase del compilador (léxica,
sintáctica, semántica y advertencias), muestra el conteo de cada fase y un
resumen final.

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

## Análisis semántico

De momento solo se realizan el análisis **léxico** y el **sintáctico**. No hay
fase semántica: el analizador no comprueba tipos, no valida que las variables
estén declaradas antes de usarse, ni verifica que las entidades referidas
existan. Esas comprobaciones quedan fuera del alcance actual.

## Notas

- El token `EOF` se añade como último token de la secuencia, de acuerdo con la
  especificación.
- Los comentarios (`//` y `/* ... */`) y los espacios en blanco se ignoran y no
  aparecen en la lista de tokens.
