"""Orientación local para pedir solamente la información todavía necesaria."""

from dataclasses import dataclass
import re

from .contexto import (
    OPERACION_PENDIENTE,
    AnalisisContextual,
    _BLOQUEO_GENERAL,
    _buscar_hechos,
    _cita,
    analizar_contexto,
)
from .priorizacion import Severidad, _es_contexto_de_acceso, _normalizar
from .registro import Reporte


_ACCESO_BLOQUEADO = re.compile(
    r"\b(?:no (?:puedo|puede[n]?|pude|podemos)|nadie puede) "
    r"(?:iniciar sesion|entrar|acceder)\b"
)
_ACCESO_ALTERNATIVO = re.compile(
    r"(?<!no )(?<!tampoco )\b(?:puedo|puede[n]?|pude|podemos) "
    r"(?:entrar|acceder|iniciar sesion)"
    r" (?:por|desde|en|mediante)\b"
)


@dataclass(frozen=True)
class Orientacion:
    """Observación basada en el reporte y preguntas que aclaran su impacto."""

    observacion: str
    preguntas: tuple[str, ...]
    evidencia: str = ""
    siguiente_paso: str = ""
    prioridad_provisional: Severidad | None = None


_PASOS_POR_PRIORIDAD = {
    Severidad.ALTA: (
        "Escala el incidente a soporte con la operación bloqueada y el mensaje "
        "de error que aparezca."
    ),
    Severidad.MEDIA: (
        "Sigue por la vía disponible si está autorizada y comparte con soporte "
        "qué parte del trabajo sigue afectada."
    ),
    Severidad.BAJA: (
        "Documenta cómo reproducir la falla y adjunta una captura sin datos personales."
    ),
}


def orientar_reporte(
    reporte: Reporte,
    analisis: AnalisisContextual | None = None,
    *,
    prioridad_vigente: Severidad | None = None,
) -> Orientacion:
    """Presentar el impacto, el próximo paso y cualquier pregunta abierta."""
    if analisis is None:
        analisis = analizar_contexto(reporte)
    operacion = analisis.operacion
    sugerencia = analisis.sugerencia
    if sugerencia is not None:
        return Orientacion(
            analisis.impacto or sugerencia.frase,
            (),
            evidencia=sugerencia.frase,
            siguiente_paso=_PASOS_POR_PRIORIDAD[
                prioridad_vigente or sugerencia.severidad
            ],
        )

    descripcion = reporte.descripcion
    hechos = _buscar_hechos(descripcion)
    evidencia = (
        hechos.fallo[0].strip()
        if hechos.fallo is not None
        else descripcion[:180].strip()
    )
    if (
        hechos.bloqueo_general is not None
        and hechos.alternativa is None
        and hechos.sin_alternativa is None
    ):
        bloqueo = hechos.bloqueo_general
        detalle = _BLOQUEO_GENERAL.search(_normalizar(bloqueo[0]))
        grupo = detalle["grupo"] if detalle is not None else None
        return Orientacion(
            f"La operación está bloqueada para {grupo or 'varias personas'}.",
            ("¿Pueden completar las operaciones afectadas por otra vía?",),
            evidencia=_cita(descripcion, hechos.fallo or bloqueo, bloqueo),
            siguiente_paso=(
                "Escala el bloqueo a soporte con el mensaje de error. Confirma si hay "
                "un canal autorizado para continuar mientras se corrige la falla."
            ),
            prioridad_provisional=Severidad.ALTA,
        )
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
        return Orientacion(
            observacion,
            tuple(preguntas),
            evidencia=evidencia,
            siguiente_paso=(
                "Comparte con soporte el paso y el mensaje de error que aparezca."
            ),
        )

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
    return Orientacion(
        observacion,
        (pregunta,),
        evidencia=evidencia,
        siguiente_paso=(
            "Anota cuándo ocurrió y el mensaje de error que aparezca para "
            "que soporte pueda reproducir la falla."
        ),
    )
