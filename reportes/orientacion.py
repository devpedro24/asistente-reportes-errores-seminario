"""Orientación local para pedir solamente la información todavía necesaria."""

from dataclasses import dataclass
import re

from .contexto import OPERACION_PENDIENTE, _buscar_hechos, analizar_contexto
from .priorizacion import _es_contexto_de_acceso, _normalizar
from .registro import Reporte


_ACCESO_BLOQUEADO = re.compile(
    r"\b(?:no (?:puedo|puede[n]?|pude|podemos)|nadie puede) "
    r"(?:iniciar sesion|entrar|acceder)\b"
)
_ACCESO_ALTERNATIVO = re.compile(
    r"\b(?:puedo|puede[n]?|pude|podemos) (?:entrar|acceder|iniciar sesion)"
    r" (?:por|desde|en|mediante)\b"
)


@dataclass(frozen=True)
class Orientacion:
    """Observación basada en el reporte y preguntas que aclaran su impacto."""

    observacion: str
    preguntas: tuple[str, ...]


def orientar_reporte(reporte: Reporte) -> Orientacion:
    """Proponer qué información agregar cuando todavía falta estimar el impacto."""
    analisis = analizar_contexto(reporte)
    if analisis.sugerencia is not None:
        return Orientacion(analisis.impacto, ())

    hechos = _buscar_hechos(reporte.descripcion)
    operacion = analisis.operacion
    es_acceso = operacion in {
        "Recuperación de contraseña",
        "Recuperación de cuenta",
        "Inicio de sesión",
    } or (operacion == OPERACION_PENDIENTE and _es_contexto_de_acceso(reporte))
    if es_acceso:
        texto = _normalizar(reporte.descripcion)
        preguntas = []
        if not _ACCESO_BLOQUEADO.search(texto):
            preguntas.append("¿El fallo te impide iniciar sesión por completo?")
        if hechos.alcance is None:
            preguntas.append("¿También les pasa a otras personas?")
        if hechos.sin_alternativa is None and not _ACCESO_ALTERNATIVO.search(texto):
            preguntas.append("¿Puedes entrar o recuperar la cuenta por otra vía?")
        observacion = (
            "El reporte menciona la recuperación de la contraseña."
            if operacion == "Recuperación de contraseña"
            else "El reporte describe un incidente relacionado con el acceso."
        )
        return Orientacion(observacion, tuple(preguntas))

    if (
        hechos.alcance is not None
        and hechos.alternativa is None
        and hechos.sin_alternativa is None
    ):
        pregunta = "¿La persona puede seguir trabajando por otra vía?"
    elif hechos.alcance is None and operacion != OPERACION_PENDIENTE:
        pregunta = "¿La falla afecta a una sola persona o a varias?"
    elif operacion != OPERACION_PENDIENTE:
        pregunta = "¿Qué parte del trabajo quedó interrumpida?"
    else:
        pregunta = "¿Qué tarea quedó interrumpida por la falla?"
    observacion = (
        f"Actividad identificada: {operacion}."
        if operacion != OPERACION_PENDIENTE
        else "Falta identificar el impacto del incidente."
    )
    return Orientacion(observacion, (pregunta,))
