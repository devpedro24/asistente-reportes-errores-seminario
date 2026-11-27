"""Sugerencias locales de severidad con evidencia del propio reporte."""

from dataclasses import dataclass
from enum import StrEnum
import re
import unicodedata

from .registro import Reporte


class Severidad(StrEnum):
    """Valores visibles de la escala de priorización."""

    ALTA = "Alta"
    MEDIA = "Media"
    BAJA = "Baja"


@dataclass(frozen=True)
class Sugerencia:
    """Resultado propuesto y frase original que lo sustenta."""

    severidad: Severidad
    regla: str
    frase: str


_FRASES = re.compile(r"[^.!?;\n]+[.!?;]?")
_OPERACION_ESENCIAL = re.compile(
    r"(?:pagar|pago|confirmar|confirmacion|cobrar|cobro)(?: de (?:un |los )?pedidos?)?"
)
_BLOQUEO_ESENCIAL = re.compile(
    r"\b(?:"
    r"no (?:se )?(?:puede|puedo|podemos|pudo|deja|permite) (?:confirmar|pagar|cobrar)"
    r"|no se (?:confirma|paga|cobra)"
    r"|impide (?:confirmar|pagar|cobrar)"
    r"|(?:pago|confirmacion|cobro) (?:no funciona|falla|esta bloquead[oa])"
    r"|falla al (?:confirmar|pagar|cobrar)"
    r")\b"
)
_BLOQUEO_GENERICO = re.compile(
    r"(?:no funciona|(?:la operacion )?falla|"
    r"(?:la operacion )?(?:se queda|esta) bloquead[oa])"
)
_FAMILIA_OPERACION = re.compile(
    r"\b(?P<confirmacion>confirm(?:a|ar|acion))\b|"
    r"\b(?P<pago>pag(?:a|ar|o)|cobr(?:a|ar|o))\b"
)
_ALTERNATIVA = re.compile(
    r"\b(?:se (?:puede|pudo|logro)|es posible|logramos|podemos|puedo)"
    r"\s+(?:aun\s+)?(?P<accion>completar|terminar|confirmar|pagar|cobrar|"
    r"finalizar|procesar)\b"
    r"(?:\s+(?:(?:el|la|los|las|un|una)\s+)?(?P<objeto>pedidos?|compra|pago|cobro))?"
    r"\s+(?:por|desde|mediante|usando|en)\s+"
    r"(?:(?:la|el|una|un)\s+)?(?:otra via|otro medio|otro canal|"
    r"telefono|correo(?: electronico)?|web|navegador|sucursal|otro dispositivo)\b"
)
_EFECTO_VISUAL = re.compile(
    r"\b(?:problema visual|desalinead[oa]s?|pixelad[oa]s?|superpuest[oa]s?|"
    r"(?:se ve|se ven|queda|quedan)\s+(?:mal|cortad[oa]s?|borros[oa]s?))\b"
)
_EXPOSICION = re.compile(
    r"\b(?:se exponen|se filtran|quedan expuest[oa]s)\s+(?:los\s+|las\s+)?"
    r"(?:datos personales|datos de clientes|datos de usuarios|credenciales)\b"
)
_CONTEXTO_NEGADO_O_DUDOSO = re.compile(
    r"\b(?:no(?: (?:hay|hubo)(?: un(?:a)?)?)?|nunca|tampoco|quizas?|tal vez|"
    r"no (?:se sabe|sabemos|sabia|esta claro) si|"
    r"no es cierto que|no hay evidencia de que)(?:\s+(?:el|la|los|las))?\s*$"
)


def _normalizar(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    sin_tildes = "".join(
        caracter for caracter in descompuesto if not unicodedata.combining(caracter)
    )
    return " ".join(sin_tildes.split())


def _senales_afirmadas(patron: re.Pattern[str], texto: str) -> list[re.Match[str]]:
    """Encontrar señales que el texto afirma, sin negaciones o dudas explícitas."""
    return [
        coincidencia
        for coincidencia in patron.finditer(texto)
        if not _CONTEXTO_NEGADO_O_DUDOSO.search(texto[: coincidencia.start()])
    ]


def _familia_operacion(texto: str) -> str | None:
    coincidencia = _FAMILIA_OPERACION.search(texto)
    return coincidencia.lastgroup if coincidencia else None


def sugerir_severidad(reporte: Reporte) -> Sugerencia | None:
    """Aplicar las reglas locales y devolver una cita literal o abstenerse."""
    frases = [
        (frase[0].strip(), _normalizar(frase[0]))
        for frase in _FRASES.finditer(reporte.descripcion)
    ]
    for frase, normalizada in frases:
        if _senales_afirmadas(_EXPOSICION, normalizada):
            return Sugerencia(Severidad.ALTA, "exposición de datos", frase)

    operacion = _normalizar(reporte.operacion)
    contexto = (
        _familia_operacion(operacion)
        if _OPERACION_ESENCIAL.fullmatch(operacion)
        else None
    )
    bloqueos = []
    for frase, normalizada in frases:
        for bloqueo in _senales_afirmadas(_BLOQUEO_ESENCIAL, normalizada):
            bloqueos.append((frase, _familia_operacion(bloqueo[0])))
        if contexto and _BLOQUEO_GENERICO.fullmatch(normalizada.rstrip(".!?;")):
            bloqueos.append((frase, contexto))

    operaciones = {familia for _, familia in bloqueos if familia}
    if not operaciones and contexto:
        operaciones.add(contexto)
    for frase, normalizada in frases:
        for alternativa in _senales_afirmadas(_ALTERNATIVA, normalizada):
            familia = _familia_operacion(
                alternativa["accion"] + " " + (alternativa["objeto"] or "")
            )
            if familia is None or not operaciones or operaciones == {familia}:
                return Sugerencia(
                    Severidad.MEDIA, "alternativa operativa disponible", frase
                )

    if bloqueos:
        return Sugerencia(
            Severidad.ALTA, "operación esencial bloqueada", bloqueos[0][0]
        )
    for frase, normalizada in frases:
        if _senales_afirmadas(_EFECTO_VISUAL, normalizada):
            return Sugerencia(Severidad.BAJA, "impacto solo visual", frase)
    return None
