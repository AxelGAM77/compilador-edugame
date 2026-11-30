"""Interfaz gráfica del analizador léxico EduGame (equivalente a Main.java).

Usa Tkinter (biblioteca estándar de Python) en lugar de Swing.
"""

import tkinter as tk
from tkinter import ttk

from . import tabla_errores, tabla_simbolos
from .error_info import TipoError
from .tabla_simbolos import (
    obtener_delimitador_id,
    obtener_lexema_id,
    obtener_operador_id,
)
from .tipo_token import TipoToken
from .tokenizador import Tokenizador

from edusyn import ParserSintactico

# Ejemplo de código fuente en la sintaxis actualizada de EduGame (documento
# de especificación, sección 1.4).
CODIGO_EJEMPLO = (
    "JUEGO MiJuego 800x600\n"
    "\n"
    "PERSONAJE jugador IMAGEN \"heroe.png\" EN 100 300;\n"
    "OBJETO moneda IMAGEN \"moneda.png\" EN 400 200;\n"
    "SONIDO recoger ARCHIVO \"coin.wav\";\n"
    "\n"
    "ESCENA principal\n"
    "\n"
    "INICIAR\n"
    "puntos = 0;\n"
    "MOSTRAR \"¡Comienza el juego!\" EN 200 50;\n"
    "FIN\n"
    "\n"
    "BUCLE\n"
    "\n"
    "AL_PRESIONAR TECLA DERECHA\n"
    "MOVER jugador DERECHA 5;\n"
    "FIN\n"
    "\n"
    "AL_PRESIONAR TECLA IZQUIERDA\n"
    "MOVER jugador IZQUIERDA 5;\n"
    "FIN\n"
    "\n"
    "AL_TOCAR jugador moneda\n"
    "SI puntos >= 10\n"
    "MOSTRAR \"¡Nivel completado!\";\n"
    "SINO\n"
    "REPRODUCIR recoger;\n"
    "OCULTAR moneda;\n"
    "puntos = puntos + 1;\n"
    "FIN\n"
    "FIN\n"
    "\n"
    "FIN\n"
    "FIN\n"
    "FIN"
)

# Tipos de token que cuentan como delimitadores en el resumen.
_DELIMITADORES = frozenset(
    {
        TipoToken.PUNTO_COMA,
        TipoToken.PARENTESIS_ABRE,
        TipoToken.PARENTESIS_CIERRA,
        TipoToken.COMA,
        TipoToken.DOS_PUNTOS,
        TipoToken.DIMENSION_SEP,
    }
)


class InterfazAnalizador:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Analizador Léxico y Sintáctico - EduGame")
        self._centrar(root, 1000, 700)

        self.area_codigo = None
        self.tabla_tokens = None
        self.etiqueta_estado = None
        self.area_log = None
        self._tags_color = {}

        self._construir_interfaz()

    # ==================== CONSTRUCCIÓN DE LA INTERFAZ ====================

    def _centrar(self, ventana: tk.Tk, ancho: int, alto: int) -> None:
        ventana.update_idletasks()
        x = (ventana.winfo_screenwidth() - ancho) // 2
        y = (ventana.winfo_screenheight() - alto) // 2
        ventana.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")

    def _construir_interfaz(self) -> None:
        panel_principal = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        panel_principal.pack(fill=tk.BOTH, expand=True)

        panel_principal.add(self._crear_panel_superior(), weight=3)
        panel_principal.add(self._crear_panel_inferior(), weight=7)

    def _crear_panel_superior(self) -> ttk.Frame:
        panel = ttk.Frame(self.root)

        panel_codigo = ttk.LabelFrame(panel, text="Código Fuente", padding=6)
        panel_codigo.pack(fill=tk.BOTH, expand=True, padx=6, pady=(6, 3))

        self.area_codigo = tk.Text(
            panel_codigo,
            wrap=tk.WORD,
            font=("Courier New", 12),
            undo=True,
        )
        scroll_codigo = ttk.Scrollbar(
            panel_codigo, orient=tk.VERTICAL, command=self.area_codigo.yview
        )
        self.area_codigo.configure(yscrollcommand=scroll_codigo.set)
        scroll_codigo.pack(side=tk.RIGHT, fill=tk.Y)
        self.area_codigo.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.area_codigo.insert("1.0", CODIGO_EJEMPLO)

        panel_botones = ttk.LabelFrame(panel, text="Control", padding=6)
        panel_botones.pack(fill=tk.X, padx=6, pady=(3, 6))

        self.btn_analizar = ttk.Button(
            panel_botones, text="Analizar léxicamente", command=self.analizar
        )
        self.btn_analizar.pack(side=tk.LEFT, padx=(10, 10), pady=5)

        self.btn_analizar_sintactico = ttk.Button(
            panel_botones,
            text="Analizar sintácticamente",
            command=self.analizar_sintactico,
        )
        self.btn_analizar_sintactico.pack(side=tk.LEFT, padx=(0, 20), pady=5)

        self.etiqueta_estado = ttk.Label(panel_botones, text="Listo", font=("Arial", 11))
        self.etiqueta_estado.pack(side=tk.LEFT, padx=10, pady=5)

        return panel

    def _crear_panel_inferior(self) -> ttk.Frame:
        panel = ttk.Frame(self.root)

        split_central = ttk.PanedWindow(panel, orient=tk.HORIZONTAL)
        split_central.pack(fill=tk.BOTH, expand=True)

        panel_tokens = ttk.LabelFrame(split_central, text="Tokens", padding=6)
        panel_log = ttk.LabelFrame(split_central, text="Log", padding=6)

        split_central.add(panel_tokens, weight=65)
        split_central.add(panel_log, weight=35)

        self._construir_tabla_tokens(panel_tokens)
        self._construir_log(panel_log)

        return panel

    def _construir_tabla_tokens(self, panel: ttk.LabelFrame) -> None:
        columnas = ("Id", "Tipo", "Lexema", "LexId", "Fila", "Col")
        self.tabla_tokens = ttk.Treeview(panel, columns=columnas, show="headings")

        anchos = {"Id": 40, "Tipo": 150, "Lexema": 180, "LexId": 50, "Fila": 40, "Col": 40}
        for col in columnas:
            self.tabla_tokens.heading(col, text=col)
            self.tabla_tokens.column(col, width=anchos[col], anchor=tk.CENTER)

        scroll_tokens = ttk.Scrollbar(
            panel, orient=tk.VERTICAL, command=self.tabla_tokens.yview
        )
        self.tabla_tokens.configure(yscrollcommand=scroll_tokens.set)
        scroll_tokens.pack(side=tk.RIGHT, fill=tk.Y)
        self.tabla_tokens.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _construir_log(self, panel: ttk.LabelFrame) -> None:
        self.area_log = tk.Text(
            panel,
            state=tk.DISABLED,
            wrap=tk.WORD,
            font=("Courier New", 11),
            bg="#1e1e1e",
            fg="#00c800",
        )
        scroll_log = ttk.Scrollbar(panel, orient=tk.VERTICAL, command=self.area_log.yview)
        self.area_log.configure(yscrollcommand=scroll_log.set)
        scroll_log.pack(side=tk.RIGHT, fill=tk.Y)
        self.area_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # ==================== ANÁLISIS ====================

    def analizar(self) -> None:
        codigo = self.area_codigo.get("1.0", "end-1c")
        self._limpiar_log()
        self._limpiar_tabla()
        tabla_errores.limpiar()

        if not codigo.strip():
            self.log("No hay código para analizar", "#c89600")
            self._establecer_estado("Sin código", "#966400")
            return

        self.log("═══ ANÁLISIS LÉXICO ═══", "#0096ff")
        try:
            tokenizador = Tokenizador(codigo)
            tokens = tokenizador.tokenizar()

            for i, token in enumerate(tokens):
                lexema_id = self._obtener_lexema_id(token)
                self.tabla_tokens.insert(
                    "",
                    tk.END,
                    values=(
                        i,
                        token.tipo.value,
                        token.lexema,
                        lexema_id,
                        token.fila,
                        token.columna,
                    ),
                )

            self.log(f"Tokens generados: {len(tokens)}", "#00c800")
            self.log(f"  Tipos: {self._contar_tipos(tokens)}", "#00b400")

            self._mostrar_errores()

            if tabla_errores.tiene_errores():
                self._establecer_estado("✗ Análisis léxico con errores", "#c80000")
            else:
                self._establecer_estado(
                    f"✓ Análisis léxico completado: {len(tokens)} tokens", "#006400"
                )

        except Exception as ex:
            self.log(f"✗ Error léxico: {ex}", "#ff3c3c")
            self._mostrar_errores()
            self._establecer_estado("✗ Error léxico", "#c80000")

    def analizar_sintactico(self) -> None:
        """Ejecuta el análisis léxico y, a continuación, el sintáctico.

        Muestra los tokens, el árbol de sintaxis (AST) y los errores léxicos y
        sintácticos con línea y columna.
        """
        codigo = self.area_codigo.get("1.0", "end-1c")
        self._limpiar_log()
        self._limpiar_tabla()
        tabla_errores.limpiar()

        if not codigo.strip():
            self.log("No hay código para analizar", "#c89600")
            self._establecer_estado("Sin código", "#966400")
            return

        self.log("═══ ANÁLISIS LÉXICO ═══", "#0096ff")
        try:
            tokens = Tokenizador(codigo).tokenizar()

            for i, token in enumerate(tokens):
                lexema_id = self._obtener_lexema_id(token)
                self.tabla_tokens.insert(
                    "",
                    tk.END,
                    values=(
                        i,
                        token.tipo.value,
                        token.lexema,
                        lexema_id,
                        token.fila,
                        token.columna,
                    ),
                )

            self.log(f"Tokens generados: {len(tokens)}", "#00c800")
            self.log(f"  Tipos: {self._contar_tipos(tokens)}", "#00b400")

            self.log("", "#ffffff")
            self.log("═══ ANÁLISIS SINTÁCTICO ═══", "#0096ff")

            ast = ParserSintactico(tokens).parsear()

            errores_sintacticos = tabla_errores.obtener_errores_por_tipo(
                TipoError.SINTACTICO
            )
            if errores_sintacticos:
                self.log(
                    f"✗ {len(errores_sintacticos)} error(es) sintáctico(s)", "#ff5050"
                )
            else:
                self.log("✓ Análisis sintáctico sin errores", "#00c800")

            self.log("", "#ffffff")
            self.log("Árbol de sintaxis (AST):", "#00c800")
            for linea in str(ast).splitlines():
                self.log(linea, "#8fc78f")

            self._mostrar_errores()

            if tabla_errores.tiene_errores():
                self._establecer_estado("✗ Análisis con errores", "#c80000")
            else:
                self._establecer_estado(
                    "✓ Análisis léxico y sintáctico completados", "#006400"
                )

        except Exception as ex:
            self.log(f"✗ Error de análisis: {ex}", "#ff3c3c")
            self._mostrar_errores()
            self._establecer_estado("✗ Error de análisis", "#c80000")

    def _mostrar_errores(self) -> None:
        errores = tabla_errores.obtener_errores()
        if not errores:
            return

        self.log("", "#ffffff")
        self.log("═══ DIAGNÓSTICOS ═══", "#ffb400")
        for err in errores:
            color = "#ffc800" if err.tipo == TipoError.ADVERTENCIA else "#ff5050"
            self.log(
                f"[{err.tipo.value}] Línea {err.fila}, Col {err.columna}: {err.mensaje}",
                color,
            )
            if err.tiene_sugerencia():
                self.log(f"  → {err.sugerencia}", "#ffb400")
        self.log("", "#ffffff")

        advertencias = tabla_errores.cantidad_advertencias()
        errs = tabla_errores.cantidad_errores() - advertencias
        self.log(
            f"Total: {errs} error(es), {advertencias} advertencia(s)",
            "#c8c8c8",
        )

    # ==================== UTILIDADES ====================

    def log(self, mensaje: str, color: str) -> None:
        tag = self._tags_color.get(color)
        if tag is None:
            tag = f"color_{len(self._tags_color)}"
            self._tags_color[color] = tag
            self.area_log.tag_configure(tag, foreground=color)

        self.area_log.configure(state=tk.NORMAL)
        self.area_log.insert(tk.END, mensaje + "\n", tag)
        self.area_log.see(tk.END)
        self.area_log.configure(state=tk.DISABLED)

    def _limpiar_log(self) -> None:
        self.area_log.configure(state=tk.NORMAL)
        self.area_log.delete("1.0", tk.END)
        self.area_log.configure(state=tk.DISABLED)

    def _limpiar_tabla(self) -> None:
        for item in self.tabla_tokens.get_children():
            self.tabla_tokens.delete(item)

    def _establecer_estado(self, texto: str, color: str) -> None:
        self.etiqueta_estado.configure(text=texto, foreground=color)

    def _contar_tipos(self, tokens) -> str:
        reservadas = 0
        identificadores = 0
        numeros = 0
        cadenas = 0
        literales = 0
        operadores = 0
        delimitadores = 0
        desconocidos = 0
        eof = 0

        for token in tokens:
            tipo = token.tipo
            if tipo.value.startswith("KW_"):
                reservadas += 1
            elif tipo == TipoToken.IDENTIFICADOR:
                identificadores += 1
            elif tipo in (TipoToken.NUMERO_ENTERO, TipoToken.NUMERO_DECIMAL):
                numeros += 1
            elif tipo == TipoToken.CADENA:
                cadenas += 1
            elif tipo in (TipoToken.LIT_VERDADERO, TipoToken.LIT_FALSO):
                literales += 1
            elif tipo.value.startswith("OP_"):
                operadores += 1
            elif tipo in _DELIMITADORES:
                delimitadores += 1
            elif tipo == TipoToken.DESCONOCIDO:
                desconocidos += 1
            elif tipo == TipoToken.EOF:
                eof += 1

        partes = []
        if reservadas:
            partes.append(f"{reservadas} reservadas")
        if identificadores:
            partes.append(f"{identificadores} identificadores")
        if numeros:
            partes.append(f"{numeros} números")
        if cadenas:
            partes.append(f"{cadenas} cadenas")
        if literales:
            partes.append(f"{literales} literales")
        if operadores:
            partes.append(f"{operadores} operadores")
        if delimitadores:
            partes.append(f"{delimitadores} delimitadores")
        if desconocidos:
            partes.append(f"{desconocidos} desconocidos")
        if eof:
            partes.append(f"{eof} eof")

        return ", ".join(partes) if partes else "—"

    def _obtener_lexema_id(self, token) -> str:
        lexema = token.lexema
        if lexema.upper() in tabla_simbolos.PALABRAS_RESERVADAS:
            idx = obtener_lexema_id(lexema)
            return str(idx) if idx >= 0 else "N/A"
        if lexema in tabla_simbolos.OPERADORES:
            idx = obtener_operador_id(lexema)
            return str(idx) if idx >= 0 else "N/A"
        if lexema in tabla_simbolos.DELIMITADORES:
            idx = obtener_delimitador_id(lexema)
            return str(idx) if idx >= 0 else "N/A"
        return "-"
