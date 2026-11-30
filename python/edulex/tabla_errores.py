"""Registro de errores con sugerencias basadas en distancia de Levenshtein.

Equivalente a ``TablaErrores.java``, adaptado al inventario de tokens de la
especificación EduGame (las palabras reservadas se comparan normalizadas a
mayúsculas).
"""

from typing import List, Optional

from . import tabla_simbolos
from .error_info import ErrorInfo, TipoError

errores: List[ErrorInfo] = []


# ==================== REGISTRAR ERRORES ====================

def agregar_error(
    tipo: TipoError,
    mensaje: str,
    fila: int,
    columna: int,
    sugerencia: Optional[str] = None,
) -> None:
    errores.append(ErrorInfo(tipo, mensaje, fila, columna, sugerencia))


# ==================== SUGERENCIAS ====================

def buscar_sugerencia(palabra: str) -> Optional[str]:
    """Sugiere la palabra reservada más cercana a `palabra` (normalizada)."""
    palabra = palabra.upper()
    mejor: Optional[str] = None
    mejor_distancia = float("inf")

    for lexema in tabla_simbolos.PALABRAS_RESERVADAS:
        dist = levenshtein(palabra, lexema)
        if dist < mejor_distancia and dist <= 3:
            mejor_distancia = dist
            mejor = lexema

    return mejor


# ==================== DISTANCIA DE LEVENSHTEIN ====================

def levenshtein(s1: str, s2: str) -> int:
    len1, len2 = len(s1), len(s2)
    dp = [[0] * (len2 + 1) for _ in range(len1 + 1)]

    for i in range(len1 + 1):
        dp[i][0] = i
    for j in range(len2 + 1):
        dp[0][j] = j

    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            costo = 0 if s1[i - 1] == s2[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,          # eliminar
                dp[i][j - 1] + 1,          # insertar
                dp[i - 1][j - 1] + costo,  # reemplazar
            )

    return dp[len1][len2]


# ==================== CONSULTAS ====================

def obtener_errores() -> List[ErrorInfo]:
    return list(errores)


def obtener_errores_por_tipo(tipo: TipoError) -> List[ErrorInfo]:
    return [e for e in errores if e.tipo == tipo]


def cantidad_errores() -> int:
    return len(errores)


def cantidad_advertencias() -> int:
    return sum(1 for e in errores if e.tipo == TipoError.ADVERTENCIA)


def tiene_errores() -> bool:
    return any(e.tipo != TipoError.ADVERTENCIA for e in errores)


def limpiar() -> None:
    errores.clear()
