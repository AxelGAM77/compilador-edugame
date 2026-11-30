"""Analizador sintáctico (parser) del lenguaje EduGame.

Implementa un parser por descenso recursivo que construye un árbol de sintaxis
(NodoAST) y reporta errores sintácticos con línea y columna (registrados en la
tabla de errores compartida con el analizador léxico).

Gramática implementada (forma de Backus-Naur extendida)::

    programa          := KW_JUEGO IDENT numero DIMENSION_SEP numero
                         declaracion* escena* KW_FIN EOF

    escena            := KW_ESCENA IDENT bloque* KW_FIN
    bloque            := bloque_iniciar | bloque_bucle | bloque_dibujar
                         | evento | declaracion

    bloque_iniciar    := KW_INICIAR sentencia* KW_FIN
    bloque_bucle      := KW_BUCLE (evento | sentencia)* KW_FIN
    bloque_dibujar    := KW_DIBUJAR sentencia* KW_FIN

    evento            := KW_AL_PRESIONAR KW_TECLA direccion sentencia* KW_FIN
                       | KW_AL_SOLTAR   KW_TECLA direccion sentencia* KW_FIN
                       | KW_AL_CLICK    sentencia* KW_FIN
                       | KW_AL_TOCAR    IDENT IDENT sentencia* KW_FIN

    declaracion       := KW_PERSONAJE IDENT KW_IMAGEN CADENA [KW_EN numero numero] ;
                       | KW_OBJETO   IDENT KW_IMAGEN CADENA [KW_EN numero numero] ;
                       | KW_FONDO    [KW_IMAGEN] CADENA ;
                       | KW_SONIDO   IDENT KW_ARCHIVO CADENA ;

    declaracion_var   := (KW_NUMERO | KW_TEXTO) IDENT ["=" expresion] ;

    sentencia         := declaracion | declaracion_var | asignacion
                       | mover | mostrar | ocultar | reproducir | detener
                       | guardar | bloque_si | bloque_repetir | bloque_mientras

    asignacion        := IDENT "=" expresion ;
    mover             := KW_MOVER IDENT direccion [numero] ;
    mostrar           := KW_MOSTRAR (CADENA | IDENT) [KW_EN numero numero] ;
    ocultar           := KW_OCULTAR IDENT ;
    reproducir        := KW_REPRODUCIR IDENT ;
    detener           := KW_DETENER IDENT ;
    guardar           := KW_GUARDAR ;

    bloque_si         := KW_SI expresion sentencia* [KW_SINO sentencia*] KW_FIN
    bloque_repetir    := KW_REPETIR numero KW_VECES sentencia* KW_FIN
    bloque_mientras   := KW_MIENTRAS expresion sentencia* KW_FIN

    direccion         := KW_DERECHA | KW_IZQUIERDA | KW_ARRIBA | KW_ABAJO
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

Notas:
  * Los tokens DESCONOCIDO (errores léxicos ya reportados) se ignoran durante
    el análisis sintáctico.
  * El token EOF se trata como fin de la entrada.
  * Ante un error se registra el diagnóstico y se aplica recuperación en modo
    pánico: se descartan tokens hasta el siguiente ``;``, ``FIN`` o palabra que
    inicia un bloque, y se continúa el análisis.
"""

from typing import List, Optional

from edulex import tabla_errores
from edulex.error_info import TipoError
from edulex.tipo_token import TipoToken
from edulex.token import Token

from .nodo_ast import NodoAST

# Conjuntos de tokens útiles para el análisis.
_TIPOS_NUMERO = frozenset({TipoToken.NUMERO_ENTERO, TipoToken.NUMERO_DECIMAL})
_DIRECCIONES = frozenset({
    TipoToken.KW_DERECHA,
    TipoToken.KW_IZQUIERDA,
    TipoToken.KW_ARRIBA,
    TipoToken.KW_ABAJO,
})
_COMPARACIONES = frozenset({
    TipoToken.OP_IGUAL,
    TipoToken.OP_DIFERENTE,
    TipoToken.OP_MAYOR,
    TipoToken.OP_MENOR,
    TipoToken.OP_MAYOR_IGUAL,
    TipoToken.OP_MENOR_IGUAL,
})

# Palabras que inician un bloque (útil para la recuperación en modo pánico).
_INICIO_BLOQUE = frozenset({
    TipoToken.KW_JUEGO,
    TipoToken.KW_ESCENA,
    TipoToken.KW_INICIAR,
    TipoToken.KW_BUCLE,
    TipoToken.KW_DIBUJAR,
    TipoToken.KW_SI,
    TipoToken.KW_SINO,
    TipoToken.KW_REPETIR,
    TipoToken.KW_MIENTRAS,
    TipoToken.KW_AL_PRESIONAR,
    TipoToken.KW_AL_SOLTAR,
    TipoToken.KW_AL_CLICK,
    TipoToken.KW_AL_TOCAR,
})

# Palabras que inician una sentencia (instrucción o declaración).
_INICIO_SENTENCIA = frozenset({
    TipoToken.KW_PERSONAJE,
    TipoToken.KW_OBJETO,
    TipoToken.KW_FONDO,
    TipoToken.KW_SONIDO,
    TipoToken.KW_NUMERO,
    TipoToken.KW_TEXTO,
    TipoToken.KW_MOVER,
    TipoToken.KW_MOSTRAR,
    TipoToken.KW_OCULTAR,
    TipoToken.KW_REPRODUCIR,
    TipoToken.KW_DETENER,
    TipoToken.KW_GUARDAR,
    TipoToken.KW_SI,
    TipoToken.KW_REPETIR,
    TipoToken.KW_MIENTRAS,
})


class ParserSintactico:
    """Analizador sintáctico por descenso recursivo.

    Recibe la secuencia de tokens producida por el analizador léxico
    (:class:`edulex.Tokenizador`) y construye el árbol de sintaxis.
    """

    def __init__(self, tokens: List[Token]):
        # Se descartan los tokens DESCONOCIDO: ya fueron reportados por el
        # analizador léxico y no aportan estructura sintáctica.
        self.tokens = [t for t in tokens if t.tipo != TipoToken.DESCONOCIDO]
        self.posicion = 0

    # ==================== API PÚBLICA ====================

    def parsear(self) -> NodoAST:
        """Analiza la entrada y devuelve la raíz del árbol de sintaxis."""
        return self._parsear_programa()

    # ==================== UTILIDADES DE LECTURA ====================

    def _actual(self) -> Token:
        if self.posicion < len(self.tokens):
            return self.tokens[self.posicion]
        # Fin de entrada: se devuelve un token EOF sintético.
        return Token(TipoToken.EOF, "", 0, 0)

    def _peek(self, desplazamiento: int = 1) -> Token:
        indice = self.posicion + desplazamiento
        if indice < len(self.tokens):
            return self.tokens[indice]
        return Token(TipoToken.EOF, "", 0, 0)

    def _consumir(self) -> Token:
        tok = self._actual()
        if self.posicion < len(self.tokens):
            self.posicion += 1
        return tok

    def _coincidir(self, tipo: TipoToken, lexema: Optional[str] = None) -> bool:
        tok = self._actual()
        if tok.tipo != tipo:
            return False
        return lexema is None or tok.lexema == lexema

    def _consumir_si(self, tipo: TipoToken, lexema: Optional[str] = None) -> Optional[Token]:
        if self._coincidir(tipo, lexema):
            return self._consumir()
        return None

    def _esperar(self, tipo: TipoToken, mensaje: str, lexema: Optional[str] = None) -> Token:
        """Consume un token del tipo esperado o registra un error sintáctico.

        En caso de error se devuelve un token sintético del tipo esperado (con
        lexema vacío) para que el árbol pueda construirse de forma tolerante.
        """
        tok = self._actual()
        if tok.tipo == tipo and (lexema is None or tok.lexema == lexema):
            return self._consumir()
        self._error(mensaje, tok)
        return Token(tipo, "", tok.fila, tok.columna)

    def _error(self, mensaje: str, token: Optional[Token] = None) -> None:
        tok = token or self._actual()
        fila = tok.fila if tok else 0
        columna = tok.columna if tok else 0

        sugerencia: Optional[str] = None
        if tok is not None and tok.tipo == TipoToken.IDENTIFICADOR:
            sugerida = tabla_errores.buscar_sugerencia(tok.lexema)
            if sugerida is not None:
                sugerencia = f"¿Quisiste decir '{sugerida}'?"

        tabla_errores.agregar_error(
            TipoError.SINTACTICO, mensaje, fila, columna, sugerencia=sugerencia
        )
        self._sincronizar()

    def _sincronizar(self) -> None:
        """Recuperación en modo pánico: descarta tokens hasta un punto seguro.

        Garantiza progreso descartando siempre al menos el token problemático
        (salvo que sea ``FIN`` o ``EOF``), y luego salta hasta el siguiente
        ``;``, ``FIN`` o palabra que inicia un bloque/sentencia.
        """
        if self._actual().tipo in (TipoToken.EOF, TipoToken.KW_FIN):
            return
        # Descarta el token problemático (evita bucles infinitos).
        self._consumir()

        while True:
            tok = self._actual()
            if tok.tipo in (TipoToken.EOF, TipoToken.KW_FIN):
                return
            if tok.tipo == TipoToken.PUNTO_COMA:
                self._consumir()
                return
            if tok.tipo in _INICIO_BLOQUE or tok.tipo in _INICIO_SENTENCIA:
                return
            self._consumir()

    # ==================== PREDICADOS ====================

    @staticmethod
    def _es_numero(tok: Token) -> bool:
        return tok.tipo in _TIPOS_NUMERO

    def _es_inicio_declaracion(self) -> bool:
        return self._actual().tipo in (
            TipoToken.KW_PERSONAJE,
            TipoToken.KW_OBJETO,
            TipoToken.KW_FONDO,
            TipoToken.KW_SONIDO,
        )

    def _es_inicio_sentencia(self) -> bool:
        tok = self._actual()
        if tok.tipo in _INICIO_SENTENCIA:
            return True
        # Asignación: IDENT = ...
        if tok.tipo == TipoToken.IDENTIFICADOR:
            return self._peek(1).tipo == TipoToken.OP_ASIGNACION
        return False

    # ==================== PROGRAMA ====================

    def _parsear_programa(self) -> NodoAST:
        programa = NodoAST("Programa")

        self._esperar(TipoToken.KW_JUEGO, "Se esperaba 'JUEGO' al inicio del programa")

        cabecera = NodoAST("Cabecera")
        nombre = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el nombre del juego después de 'JUEGO'")
        cabecera.agregar_hijo(NodoAST("Nombre", nombre.lexema))
        ancho = self._esperar_numero("Se esperaba el ancho de la ventana (número)")
        cabecera.agregar_hijo(NodoAST("Ancho", ancho.lexema))
        self._esperar(TipoToken.DIMENSION_SEP, "Se esperaba 'x' entre el ancho y el alto")
        alto = self._esperar_numero("Se esperaba el alto de la ventana (número)")
        cabecera.agregar_hijo(NodoAST("Alto", alto.lexema))
        programa.agregar_hijo(cabecera)

        # Declaraciones globales y escenas, en cualquier orden.
        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            if self._es_inicio_declaracion():
                programa.agregar_hijo(self._parsear_declaracion())
            elif self._actual().tipo == TipoToken.KW_ESCENA:
                programa.agregar_hijo(self._parsear_escena())
            else:
                self._error(
                    f"Se esperaba una declaración o 'ESCENA', se encontró '{self._actual().lexema}'"
                )

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar el bloque JUEGO")
        return programa

    # ==================== ESCENA ====================

    def _parsear_escena(self) -> NodoAST:
        escena = NodoAST("Escena")
        self._esperar(TipoToken.KW_ESCENA, "Se esperaba 'ESCENA'")
        nombre = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el nombre de la escena después de 'ESCENA'")
        escena.agregar_hijo(NodoAST("Nombre", nombre.lexema))

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            escena.agregar_hijo(self._parsear_bloque())

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar la ESCENA")
        return escena

    def _parsear_bloque(self) -> NodoAST:
        tok = self._actual()
        if tok.tipo == TipoToken.KW_INICIAR:
            return self._parsear_bloque_simple("Iniciar", TipoToken.KW_INICIAR)
        if tok.tipo == TipoToken.KW_BUCLE:
            return self._parsear_bloque_bucle()
        if tok.tipo == TipoToken.KW_DIBUJAR:
            return self._parsear_bloque_simple("Dibujar", TipoToken.KW_DIBUJAR)
        if tok.tipo in (
            TipoToken.KW_AL_PRESIONAR,
            TipoToken.KW_AL_SOLTAR,
            TipoToken.KW_AL_CLICK,
            TipoToken.KW_AL_TOCAR,
        ):
            return self._parsear_evento()
        if self._es_inicio_declaracion():
            return self._parsear_declaracion()
        self._error(f"Token inesperado en la escena: '{tok.lexema}'")
        return NodoAST("Error")

    # ==================== BLOQUES ====================

    def _parsear_bloque_simple(self, nombre: str, tipo: TipoToken) -> NodoAST:
        bloque = NodoAST(nombre)
        self._consumir()  # palabra que abre el bloque

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            bloque.agregar_hijo(self._parsear_sentencia())

        self._esperar(TipoToken.KW_FIN, f"Se esperaba 'FIN' para cerrar {nombre}")
        return bloque

    def _parsear_bloque_bucle(self) -> NodoAST:
        bloque = NodoAST("Bucle")
        self._consumir()  # BUCLE

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            tok = self._actual()
            if tok.tipo in (
                TipoToken.KW_AL_PRESIONAR,
                TipoToken.KW_AL_SOLTAR,
                TipoToken.KW_AL_CLICK,
                TipoToken.KW_AL_TOCAR,
            ):
                bloque.agregar_hijo(self._parsear_evento())
            else:
                bloque.agregar_hijo(self._parsear_sentencia())

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar BUCLE")
        return bloque

    # ==================== EVENTOS ====================

    def _parsear_evento(self) -> NodoAST:
        tok = self._actual()
        evento = NodoAST("Evento", tok.lexema)
        self._consumir()  # AL_PRESIONAR | AL_SOLTAR | AL_CLICK | AL_TOCAR

        if tok.tipo in (TipoToken.KW_AL_PRESIONAR, TipoToken.KW_AL_SOLTAR):
            self._esperar(TipoToken.KW_TECLA, "Se esperaba 'TECLA' en el evento")
            direccion = self._esperar_direccion("Se esperaba una dirección (DERECHA, IZQUIERDA, ARRIBA o ABAJO)")
            evento.agregar_hijo(NodoAST("Tecla", direccion))
        elif tok.tipo == TipoToken.KW_AL_TOCAR:
            entidad1 = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba la primera entidad en AL_TOCAR")
            entidad2 = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba la segunda entidad en AL_TOCAR")
            evento.agregar_hijo(NodoAST("Entidad", entidad1.lexema))
            evento.agregar_hijo(NodoAST("Entidad", entidad2.lexema))
        # AL_CLICK no lleva argumentos.

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            evento.agregar_hijo(self._parsear_sentencia())

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar el evento")
        return evento

    def _esperar_direccion(self, mensaje: str) -> str:
        tok = self._actual()
        if tok.tipo in _DIRECCIONES:
            self._consumir()
            return tok.lexema
        self._error(mensaje, tok)
        return ""

    # ==================== DECLARACIONES ====================

    def _parsear_declaracion(self) -> NodoAST:
        tok = self._actual()
        declaracion = NodoAST("Declaracion", tok.lexema)
        self._consumir()  # PERSONAJE | OBJETO | FONDO | SONIDO

        if tok.tipo in (TipoToken.KW_PERSONAJE, TipoToken.KW_OBJETO):
            nombre = self._esperar(TipoToken.IDENTIFICADOR, f"Se esperaba el nombre del {tok.lexema.lower()}")
            declaracion.agregar_hijo(NodoAST("Identificador", nombre.lexema))
            self._esperar(TipoToken.KW_IMAGEN, "Se esperaba 'IMAGEN'")
            imagen = self._esperar(TipoToken.CADENA, "Se esperaba la ruta de la imagen (cadena)")
            declaracion.agregar_hijo(NodoAST("Imagen", imagen.lexema))
            if self._coincidir(TipoToken.KW_EN):
                self._consumir()
                posicion = NodoAST("Posicion")
                posicion.agregar_hijo(NodoAST("Numero", self._esperar_numero("Se esperaba la coordenada X").lexema))
                posicion.agregar_hijo(NodoAST("Numero", self._esperar_numero("Se esperaba la coordenada Y").lexema))
                declaracion.agregar_hijo(posicion)
        elif tok.tipo == TipoToken.KW_SONIDO:
            nombre = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el nombre del sonido")
            declaracion.agregar_hijo(NodoAST("Identificador", nombre.lexema))
            self._esperar(TipoToken.KW_ARCHIVO, "Se esperaba 'ARCHIVO'")
            archivo = self._esperar(TipoToken.CADENA, "Se esperaba la ruta del archivo de sonido (cadena)")
            declaracion.agregar_hijo(NodoAST("Archivo", archivo.lexema))
        elif tok.tipo == TipoToken.KW_FONDO:
            # FONDO [IMAGEN] cadena ;
            self._consumir_si(TipoToken.KW_IMAGEN)
            fondo = self._esperar(TipoToken.CADENA, "Se esperaba la ruta del fondo (cadena)")
            declaracion.agregar_hijo(NodoAST("Cadena", fondo.lexema))

        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de la declaración")
        return declaracion

    # ==================== SENTENCIAS ====================

    def _parsear_sentencia(self) -> NodoAST:
        tok = self._actual()

        if tok.tipo in (
            TipoToken.KW_PERSONAJE,
            TipoToken.KW_OBJETO,
            TipoToken.KW_FONDO,
            TipoToken.KW_SONIDO,
        ):
            return self._parsear_declaracion()
        if tok.tipo in (TipoToken.KW_NUMERO, TipoToken.KW_TEXTO):
            return self._parsear_declaracion_variable()
        if tok.tipo == TipoToken.IDENTIFICADOR:
            return self._parsear_asignacion()
        if tok.tipo == TipoToken.KW_MOVER:
            return self._parsear_mover()
        if tok.tipo == TipoToken.KW_MOSTRAR:
            return self._parsear_mostrar()
        if tok.tipo == TipoToken.KW_OCULTAR:
            return self._parsear_ocultar()
        if tok.tipo == TipoToken.KW_REPRODUCIR:
            return self._parsear_reproducir()
        if tok.tipo == TipoToken.KW_DETENER:
            return self._parsear_detener()
        if tok.tipo == TipoToken.KW_GUARDAR:
            return self._parsear_guardar()
        if tok.tipo == TipoToken.KW_SI:
            return self._parsear_bloque_si()
        if tok.tipo == TipoToken.KW_REPETIR:
            return self._parsear_bloque_repetir()
        if tok.tipo == TipoToken.KW_MIENTRAS:
            return self._parsear_bloque_mientras()

        self._error(f"Sentencia no reconocida: '{tok.lexema}'")
        return NodoAST("Error")

    def _parsear_declaracion_variable(self) -> NodoAST:
        tipo = self._consumir()  # NUMERO | TEXTO
        declaracion = NodoAST("DeclaracionVariable", tipo.lexema)

        nombre = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el nombre de la variable")
        declaracion.agregar_hijo(NodoAST("Identificador", nombre.lexema))

        if self._coincidir(TipoToken.OP_ASIGNACION):
            self._consumir()
            declaracion.agregar_hijo(self._parsear_expresion())

        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de la declaración de variable")
        return declaracion

    def _parsear_asignacion(self) -> NodoAST:
        asignacion = NodoAST("Asignacion")
        nombre = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba un identificador en la asignación")
        asignacion.agregar_hijo(NodoAST("Identificador", nombre.lexema))

        self._esperar(TipoToken.OP_ASIGNACION, "Se esperaba '=' en la asignación")
        asignacion.agregar_hijo(self._parsear_expresion())

        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de la asignación")
        return asignacion

    def _parsear_mover(self) -> NodoAST:
        mover = NodoAST("Mover")
        self._consumir()  # MOVER

        entidad = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba la entidad a mover después de 'MOVER'")
        mover.agregar_hijo(NodoAST("Entidad", entidad.lexema))

        direccion = self._esperar_direccion("Se esperaba una dirección después de la entidad")
        mover.agregar_hijo(NodoAST("Direccion", direccion))

        if self._es_numero(self._actual()):
            velocidad = self._consumir()
            mover.agregar_hijo(NodoAST("Velocidad", velocidad.lexema))

        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de MOVER")
        return mover

    def _parsear_mostrar(self) -> NodoAST:
        mostrar = NodoAST("Mostrar")
        self._consumir()  # MOSTRAR

        tok = self._actual()
        if tok.tipo == TipoToken.CADENA:
            self._consumir()
            mostrar.agregar_hijo(NodoAST("Cadena", tok.lexema))
        elif tok.tipo == TipoToken.IDENTIFICADOR:
            self._consumir()
            mostrar.agregar_hijo(NodoAST("Identificador", tok.lexema))
        else:
            self._error("Se esperaba una cadena o un identificador después de 'MOSTRAR'")

        if self._coincidir(TipoToken.KW_EN):
            self._consumir()
            posicion = NodoAST("Posicion")
            posicion.agregar_hijo(NodoAST("Numero", self._esperar_numero("Se esperaba la coordenada X").lexema))
            posicion.agregar_hijo(NodoAST("Numero", self._esperar_numero("Se esperaba la coordenada Y").lexema))
            mostrar.agregar_hijo(posicion)

        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de MOSTRAR")
        return mostrar

    def _parsear_ocultar(self) -> NodoAST:
        ocultar = NodoAST("Ocultar")
        self._consumir()  # OCULTAR
        entidad = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba la entidad a ocultar después de 'OCULTAR'")
        ocultar.agregar_hijo(NodoAST("Entidad", entidad.lexema))
        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de OCULTAR")
        return ocultar

    def _parsear_reproducir(self) -> NodoAST:
        reproducir = NodoAST("Reproducir")
        self._consumir()  # REPRODUCIR
        sonido = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el sonido a reproducir después de 'REPRODUCIR'")
        reproducir.agregar_hijo(NodoAST("Sonido", sonido.lexema))
        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de REPRODUCIR")
        return reproducir

    def _parsear_detener(self) -> NodoAST:
        detener = NodoAST("Detener")
        self._consumir()  # DETENER
        sonido = self._esperar(TipoToken.IDENTIFICADOR, "Se esperaba el sonido a detener después de 'DETENER'")
        detener.agregar_hijo(NodoAST("Sonido", sonido.lexema))
        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de DETENER")
        return detener

    def _parsear_guardar(self) -> NodoAST:
        guardar = NodoAST("Guardar")
        self._consumir()  # GUARDAR
        self._esperar(TipoToken.PUNTO_COMA, "Se esperaba ';' al final de GUARDAR")
        return guardar

    # ==================== ESTRUCTURAS DE CONTROL ====================

    def _parsear_bloque_si(self) -> NodoAST:
        si = NodoAST("Si")
        self._consumir()  # SI

        condicion = NodoAST("Condicion")
        condicion.agregar_hijo(self._parsear_expresion())
        si.agregar_hijo(condicion)

        while self._actual().tipo not in (TipoToken.KW_SINO, TipoToken.KW_FIN, TipoToken.EOF):
            si.agregar_hijo(self._parsear_sentencia())

        if self._coincidir(TipoToken.KW_SINO):
            self._consumir()
            sino = NodoAST("Sino")
            while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
                sino.agregar_hijo(self._parsear_sentencia())
            si.agregar_hijo(sino)

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar SI")
        return si

    def _parsear_bloque_repetir(self) -> NodoAST:
        repetir = NodoAST("Repetir")
        self._consumir()  # REPETIR

        veces = self._esperar_numero("Se esperaba el número de repeticiones después de 'REPETIR'")
        repetir.agregar_hijo(NodoAST("Veces", veces.lexema))
        self._esperar(TipoToken.KW_VECES, "Se esperaba 'VECES' después del número de repeticiones")

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            repetir.agregar_hijo(self._parsear_sentencia())

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar REPETIR")
        return repetir

    def _parsear_bloque_mientras(self) -> NodoAST:
        mientras = NodoAST("Mientras")
        self._consumir()  # MIENTRAS

        condicion = NodoAST("Condicion")
        condicion.agregar_hijo(self._parsear_expresion())
        mientras.agregar_hijo(condicion)

        while self._actual().tipo not in (TipoToken.KW_FIN, TipoToken.EOF):
            mientras.agregar_hijo(self._parsear_sentencia())

        self._esperar(TipoToken.KW_FIN, "Se esperaba 'FIN' para cerrar MIENTRAS")
        return mientras

    # ==================== EXPRESIONES ====================

    def _parsear_expresion(self) -> NodoAST:
        return self._parsear_o()

    def _parsear_o(self) -> NodoAST:
        nodo = self._parsear_y()
        while self._coincidir(TipoToken.OP_O):
            operador = self._consumir()
            derecha = self._parsear_y()
            nodo = self._nodo_binario(operador.lexema, nodo, derecha)
        return nodo

    def _parsear_y(self) -> NodoAST:
        nodo = self._parsear_relacional()
        while self._coincidir(TipoToken.OP_Y):
            operador = self._consumir()
            derecha = self._parsear_relacional()
            nodo = self._nodo_binario(operador.lexema, nodo, derecha)
        return nodo

    def _parsear_relacional(self) -> NodoAST:
        nodo = self._parsear_suma()
        if self._actual().tipo in _COMPARACIONES:
            operador = self._consumir()
            derecha = self._parsear_suma()
            nodo = self._nodo_binario(operador.lexema, nodo, derecha)
        return nodo

    def _parsear_suma(self) -> NodoAST:
        nodo = self._parsear_mult()
        while self._actual().tipo in (TipoToken.OP_SUMA, TipoToken.OP_RESTA):
            operador = self._consumir()
            derecha = self._parsear_mult()
            nodo = self._nodo_binario(operador.lexema, nodo, derecha)
        return nodo

    def _parsear_mult(self) -> NodoAST:
        nodo = self._parsear_unario()
        while self._actual().tipo in (TipoToken.OP_MULT, TipoToken.OP_DIV):
            operador = self._consumir()
            derecha = self._parsear_unario()
            nodo = self._nodo_binario(operador.lexema, nodo, derecha)
        return nodo

    def _parsear_unario(self) -> NodoAST:
        if self._actual().tipo == TipoToken.OP_NO:
            self._consumir()
            nodo = NodoAST("Operacion", "NO")
            return nodo.agregar_hijo(self._parsear_unario())
        if self._actual().tipo == TipoToken.OP_RESTA:
            self._consumir()
            nodo = NodoAST("Operacion", "-")
            return nodo.agregar_hijo(self._parsear_unario())
        return self._parsear_primario()

    def _parsear_primario(self) -> NodoAST:
        tok = self._actual()

        if tok.tipo in _TIPOS_NUMERO:
            self._consumir()
            return NodoAST("Numero", tok.lexema)
        if tok.tipo == TipoToken.CADENA:
            self._consumir()
            return NodoAST("Cadena", tok.lexema)
        if tok.tipo == TipoToken.LIT_VERDADERO:
            self._consumir()
            return NodoAST("Verdadero")
        if tok.tipo == TipoToken.LIT_FALSO:
            self._consumir()
            return NodoAST("Falso")
        if tok.tipo == TipoToken.IDENTIFICADOR:
            self._consumir()
            return NodoAST("Identificador", tok.lexema)
        if tok.tipo == TipoToken.PARENTESIS_ABRE:
            self._consumir()
            expresion = self._parsear_expresion()
            self._esperar(TipoToken.PARENTESIS_CIERRA, "Se esperaba ')' para cerrar la expresión")
            return expresion

        self._error(f"Se esperaba una expresión, se encontró '{tok.lexema}'")
        return NodoAST("Error")

    # ==================== AYUDA ====================

    def _esperar_numero(self, mensaje: str) -> Token:
        tok = self._actual()
        if tok.tipo in _TIPOS_NUMERO:
            return self._consumir()
        self._error(mensaje, tok)
        return Token(TipoToken.NUMERO_ENTERO, "", tok.fila, tok.columna)

    def _nodo_binario(self, operador: str, izquierda: NodoAST, derecha: NodoAST) -> NodoAST:
        nodo = NodoAST("Operacion", operador)
        nodo.agregar_hijo(izquierda)
        nodo.agregar_hijo(derecha)
        return nodo
