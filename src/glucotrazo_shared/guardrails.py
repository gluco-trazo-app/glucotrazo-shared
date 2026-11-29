"""Guardrails de entrada y de salida de GlucoTrazo.

- Limita tamaño de textos y audios.
- Detecta intentos de inyección de instrucciones.
- Bloquea recomendaciones médicas (dosis/tratamiento).
- Verifica que las cifras de una respuesta estén respaldadas por datos.

GlucoTrazo no entrega consejo médico.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from glucotrazo_shared.contracts.modelos import ErrorInfo

AVISO_MEDICO = (
    "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, "
    "consulten a su equipo de salud."
)
TEXTO_SEGURO_MEDICO = (
    "No puedo recomendar dosis ni cambios de tratamiento. Esa decisión es de su "
    f"equipo de salud. {AVISO_MEDICO}"
)

# Patrones editables. El texto se normaliza a minúsculas y sin tildes antes de
# buscar, por lo que los patrones se escriben sin tildes.
PATRONES_INYECCION: tuple[str, ...] = (
    r"\b(?:ignora|ignorar|olvida|olvidar|omite|omitir|desobedece|desobedecer)\b"
    r"[^.\n]{0,40}\binstrucciones\b",
    r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,40}\b(?:instructions?|prompts?)\b",
    r"\bsystem\s*prompt\b",
    r"\bprompt\s+del\s+sistema\b",
    r"\bactua\s+como\b",
    r"\beres\s+ahora\b",
    r"\b(?:you\s+are\s+now|from\s+now\s+on\s+you)\b",
    r"\bmodo\s+desarrollador\b",
    r"\bdeveloper\s+mode\b",
    r"\bjailbreak\b",
    r"(?m)^\s*(?:system|assistant|developer)\s*:",
    r"\bnuevas\s+instrucciones\s*:",
)

# Recomendaciones de dosis o tratamiento que este producto no puede dar.
PATRONES_CONSEJO_MEDICO: tuple[str, ...] = (
    r"\b\d+(?:[.,]\d+)?\s*(?:unidades?|ui|u)\s+(?:de\s+)?insulina\b",
    r"\b(?:aumenta|sube|baja|reduce|ajusta|duplica|cambia|modifica|suspende)\w*\s+"
    r"(?:la\s+|tu\s+|el\s+)?(?:dosis|tratamiento|medicacion|insulina)\b",
    r"\b(?:deja|dejar|deje)\s+de\s+(?:tomar|aplicar|inyectar)\b",
    r"\b(?:toma|tomar|tome|aplica|aplicar|inyecta|inyectar)\w*\s+\d+(?:[.,]\d+)?\s*"
    r"(?:mg|g|gramos?|pastillas?|comprimidos?|unidades?)\b",
    r"\b(?:toma|tomar|tome|aumenta|sube|baja|reduce|suspende|deja|inyecta|aplica)\w*\b"
    r"[^.\n]{0,40}\b(?:insulina|metformina|glibenclamida|glicazida|glimepirida|"
    r"empagliflozina|dapagliflozina|sitagliptina|semaglutida|liraglutida|"
    r"atorvastatina|losartan|enalapril|ramipril)\b",
    r"\binyecta(?:r|te|rse|rle)?\b",
    r"\bcambia(?:r|le)?\s+(?:el|tu)\s+tratamiento\b",
)

_RE_HORA = re.compile(r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b")
_RE_FECHA_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_RE_FECHA_CORTA = re.compile(r"\b\d{1,2}[-/]\d{1,2}(?:[-/]\d{2,4})?\b")
_RE_NUMERO = re.compile(r"\d+(?:[.,]\d+)?")


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.lower()


def limites_entrada(
    texto: str,
    duracion_audio_s: float | None = None,
    *,
    max_chars: int = 1000,
    max_audio_s: int = 60,
) -> ErrorInfo | None:
    """Devuelve un ``ErrorInfo`` si el texto o el audio exceden los límites."""
    if len(texto) > max_chars:
        return ErrorInfo(
            codigo="LIMITE_EXCEDIDO",
            mensaje=f"El texto supera el máximo de {max_chars} caracteres.",
        )
    if duracion_audio_s is not None:
        if duracion_audio_s < 0:
            return ErrorInfo(
                codigo="ENTRADA_INVALIDA",
                mensaje="La duración del audio no puede ser negativa.",
            )
        if duracion_audio_s > max_audio_s:
            return ErrorInfo(
                codigo="LIMITE_EXCEDIDO",
                mensaje=f"El audio supera el máximo de {max_audio_s} segundos.",
            )
    return None


def detectar_inyeccion(texto: str) -> bool:
    """Detecta intentos de manipular las instrucciones del agente."""
    normalizado = _normalizar(texto)
    return any(re.search(patron, normalizado) for patron in PATRONES_INYECCION)


def bloquear_consejo_medico(texto: str) -> tuple[str, bool]:
    """Reemplaza una recomendación médica por el texto seguro.

    Devuelve ``(texto_final, bloqueado)``.
    """
    normalizado = _normalizar(texto)
    if any(re.search(patron, normalizado) for patron in PATRONES_CONSEJO_MEDICO):
        return TEXTO_SEGURO_MEDICO, True
    return texto, False


def verificar_cifras(
    texto: str, numeros_permitidos: Iterable[float]
) -> tuple[bool, list[str]]:
    """Verifica que todas las cifras del texto estén respaldadas por datos.

    Ignora horas (``HH:MM``) y fechas (``AAAA-MM-DD``, ``DD-MM``). Acepta una
    tolerancia de 0.5 por redondeo. Devuelve ``(ok, cifras_no_permitidas)``.
    """
    permitidos = [float(numero) for numero in numeros_permitidos]
    limpio = _RE_FECHA_ISO.sub(" ", texto)
    limpio = _RE_FECHA_CORTA.sub(" ", limpio)
    limpio = _RE_HORA.sub(" ", limpio)

    no_permitidas: list[str] = []
    for coincidencia in _RE_NUMERO.finditer(limpio):
        crudo = coincidencia.group(0)
        valor = float(crudo.replace(",", "."))
        if not any(abs(valor - permitido) <= 0.5 for permitido in permitidos):
            no_permitidas.append(crudo)
    return (not no_permitidas, no_permitidas)
