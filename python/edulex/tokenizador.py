"""Analizador léxico del lenguaje EduGame.

Implementa los autómatas finitos deterministas descritos en la Fase 4 del
documento EduGame, aplicando la regla de coincidencia más larga (Maximal
Munch) y la prioridad de reconocimiento de la Fase 3.

Características del lenguaje:
  * Case-insensitive para palabras reservadas (los lexemas se normalizan a
    mayúsculas para su clasificación).
  * Identificadores solo ASCII: [a-zA-Z_][a-zA-Z0-9_]*.
  * Números enteros y decimales (dígito+ [ "." dígito+ ]).
  * Cadenas delimitadas por comillas dobles en una sola línea.
  * Comentarios de línea iniciados con ``//`` (se ignoran).
  * Cualquier carácter no reconocido genera un token DESCONOCIDO y un error
    léxico con línea y columna, y el análisis continúa.
"""

from typing import List, Optional

from . import tabla_errores, tabla_simbolos
from .error_info import TipoError
from .tipo_token import TipoToken
from .token import Token


class Tokenizador:
    def __init__(self, entrada: str):
        self.entrada = entrada
        self.posicion = 0
        self.fila = 1
        self.columna = 1
        self.tokens: List[Token] = []

    # ==================== BUCLE PRINCIPAL ====================

    def tokenizar(self) -> List[Token]:
        while self.posicion < len(self.entrada):
            actual = self.entrada[self.posicion]

            # 1. Espacios en blanco -> ignorar.
            if actual in " \t\r\n":
                self._consumir()
                continue

            # 2. Comentarios de línea (// ...) -> ignorar.
            if actual == "/" and self._peek(1) == "/":
                self._extraer_comentario()
                continue

            # 3. Cadenas ("...") -> CADENA.
            if actual == '"':
                self._extraer_cadena()
                continue

            # 4. Números -> NUMERO_ENTERO o NUMERO_DECIMAL.
            if self._es_digito(actual):
                self._extraer_numero()
                continue

            # 5. Identificadores y palabras reservadas (solo ASCII).
            if self._es_inicio_identificador(actual):
                self._extraer_palabra()
                continue

            # 6. Operadores de dos caracteres (==, !=, >=, <=) antes que
            #    los de un carácter.
            dos_chars = self.entrada[self.posicion:self.posicion + 2]
            if dos_chars in tabla_simbolos.OPERADORES_DOBLES:
                self._extraer_operador(dos_chars)
                continue

            # 7. Operadores y delimitadores simples.
            if actual in tabla_simbolos.OPERADORES or actual in tabla_simbolos.DELIMITADORES:
                self._extraer_operador(actual)
                continue

            # 8. Cualquier otro carácter -> DESCONOCIDO + error léxico.
            self._extraer_desconocido()

        # Fin de archivo: último token de la secuencia.
        self.tokens.append(Token(TipoToken.EOF, "", self.fila, self.columna))
        return self.tokens

    # ==================== LECTURA DE CARACTERES ====================

    def _actual(self) -> Optional[str]:
        """Carácter en la posición actual, o ``None`` si se agotó la entrada."""
        if self.posicion < len(self.entrada):
            return self.entrada[self.posicion]
        return None

    def _peek(self, desplazamiento: int = 1) -> Optional[str]:
        """Carácter situado `desplazamiento` posiciones adelante (sin avanzar)."""
        indice = self.posicion + desplazamiento
        if indice < len(self.entrada):
            return self.entrada[indice]
        return None

    def _consumir(self) -> str:
        """Consume el carácter actual y avanza posición/fila/columna."""
        caracter = self.entrada[self.posicion]
        self.posicion += 1
        if caracter == "\n":
            self.fila += 1
            self.columna = 1
        else:
            self.columna += 1
        return caracter

    # ==================== CLASIFICACIÓN DE CARACTERES (solo ASCII) ====================

    @staticmethod
    def _es_letra(caracter: str) -> bool:
        return "a" <= caracter <= "z" or "A" <= caracter <= "Z"

    @staticmethod
    def _es_digito(caracter: str) -> bool:
        return "0" <= caracter <= "9"

    def _es_inicio_identificador(self, caracter: str) -> bool:
        return self._es_letra(caracter) or caracter == "_"

    def _es_caracter_identificador(self, caracter: str) -> bool:
        return self._es_letra(caracter) or self._es_digito(caracter) or caracter == "_"

    # ==================== EXTRACTORES ====================

    def _extraer_comentario(self) -> None:
        # Consume "//" y todo hasta el fin de línea (o fin de entrada).
        self._consumir()  # /
        self._consumir()  # /
        while self._actual() is not None and self._actual() != "\n":
            self._consumir()

    def _extraer_cadena(self) -> None:
        col_inicio = self.columna
        fila_inicio = self.fila
        self._consumir()  # comilla de apertura

        contenido: List[str] = []
        while self._actual() is not None and self._actual() != '"' and self._actual() != "\n":
            contenido.append(self._consumir())

        if self._actual() == '"':
            self._consumir()  # comilla de cierre
            self.tokens.append(
                Token(TipoToken.CADENA, "".join(contenido), fila_inicio, col_inicio)
            )
        else:
            # Cadena no cerrada (salto de línea o fin de archivo).
            tabla_errores.agregar_error(
                TipoError.LEXICO,
                "Cadena no cerrada (falta comilla doble de cierre)",
                fila_inicio,
                col_inicio,
            )
            self.tokens.append(
                Token(
                    TipoToken.DESCONOCIDO,
                    '"' + "".join(contenido),
                    fila_inicio,
                    col_inicio,
                )
            )

    def _extraer_numero(self) -> None:
        col_inicio = self.columna
        lexema: List[str] = []

        while self._actual() is not None and self._es_digito(self._actual()):
            lexema.append(self._consumir())

        # ¿Número decimal? Requiere al menos un dígito después del punto.
        if self._actual() == "." and self._es_digito(self._peek(1)):
            lexema.append(self._consumir())  # el punto
            while self._actual() is not None and self._es_digito(self._actual()):
                lexema.append(self._consumir())
            self.tokens.append(
                Token(TipoToken.NUMERO_DECIMAL, "".join(lexema), self.fila, col_inicio)
            )
            return

        self.tokens.append(
            Token(TipoToken.NUMERO_ENTERO, "".join(lexema), self.fila, col_inicio)
        )

        # Separador de dimensiones contextual (x/X entre dos números), p. ej.
        # en la cabecera "JUEGO MiJuego 800x600". Solo se reconoce si al
        # entero le sigue una x/X y a continuación un dígito; en cualquier
        # otro caso la x forma parte de un identificador.
        if self._actual() in ("x", "X") and self._es_digito(self._peek(1)):
            col_x = self.columna
            separador = self._consumir()
            self.tokens.append(
                Token(TipoToken.DIMENSION_SEP, separador, self.fila, col_x)
            )

    def _extraer_palabra(self) -> None:
        col_inicio = self.columna
        lexema: List[str] = []

        while self._actual() is not None and self._es_caracter_identificador(self._actual()):
            lexema.append(self._consumir())

        palabra = "".join(lexema)
        normalizada = palabra.upper()

        tipo = tabla_simbolos.PALABRAS_RESERVADAS.get(normalizada)
        if tipo is not None:
            # Palabra reservada: el lexema se normaliza a mayúsculas.
            self.tokens.append(Token(tipo, normalizada, self.fila, col_inicio))
        else:
            # Identificador: se conserva el caso original.
            self.tokens.append(
                Token(TipoToken.IDENTIFICADOR, palabra, self.fila, col_inicio)
            )

    def _extraer_operador(self, lexema: str) -> None:
        col_inicio = self.columna
        for _ in lexema:
            self._consumir()

        tipo = tabla_simbolos.OPERADORES.get(lexema) or tabla_simbolos.DELIMITADORES.get(lexema)
        if tipo is None:  # no debería ocurrir; por robustez
            tipo = TipoToken.DESCONOCIDO
        self.tokens.append(Token(tipo, lexema, self.fila, col_inicio))

    def _extraer_desconocido(self) -> None:
        col_inicio = self.columna
        fila_inicio = self.fila
        caracter = self._consumir()
        tabla_errores.agregar_error(
            TipoError.LEXICO,
            f"Carácter no reconocido: '{caracter}'",
            fila_inicio,
            col_inicio,
        )
        self.tokens.append(
            Token(TipoToken.DESCONOCIDO, caracter, fila_inicio, col_inicio)
        )
