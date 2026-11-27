"""Orientación local para pedir solamente la información todavía necesaria."""

from dataclasses import dataclass
import re

from .contexto import (
    OPERACION_PENDIENTE,
    AnalisisContextual,
    _BLOQUEO_GENERAL,
    _Hechos,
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
    mientras_se_revisa: str = ""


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


_FACTURACION = re.compile(r"\b(?:factur\w*|ventas?)\b")
_PAGO = re.compile(r"\b(?:pag(?:o|os|ar)|cobr(?:o|os|ar))\b")
_CELULAR = re.compile(r"\b(?:celular|movil|dispositivo)\b")
_VENTAS_PENDIENTES = (
    "Deja las ventas pendientes según el procedimiento interno e informa al cliente "
    "de la demora."
)
_VERIFICAR_VENTAS = "Verifica si alguna venta ya quedó registrada antes de reintentar"


def _continuidad_facturacion(alternativa: str, sin_via: bool) -> str:
    if sin_via:
        return f"{_VENTAS_PENDIENTES} {_VERIFICAR_VENTAS}."
    if "sistema de respaldo autorizado" in alternativa:
        accion = (
            "Usa el sistema de respaldo autorizado y registra cada venta una sola vez."
        )
    elif "otro sistema autorizado" in alternativa:
        accion = (
            "Usa el otro sistema autorizado indicado y registra "
            "cada venta una sola vez."
        )
    elif alternativa:
        via = "la vía indicada"
        if "otro sistema" in alternativa:
            via = "el otro sistema indicado"
        elif "sistema de respaldo" in alternativa:
            via = "el sistema de respaldo indicado"
        accion = (
            f"Si puedes registrar ventas por {via} y su uso está autorizado, registra "
            "cada venta una sola vez. Hasta confirmarlo, deja las ventas pendientes "
            "y avisa al cliente de la demora."
        )
    else:
        accion = (
            "Si hay un canal autorizado para registrar ventas, úsalo y registra cada "
            "venta una sola vez. Si falta confirmar el canal o no hay uno autorizado, "
            "deja las ventas pendientes "
            "según el procedimiento interno e informa al cliente de la demora."
        )
    return f"{_VERIFICAR_VENTAS} o usar otro canal. {accion}"


def _contingencia(
    analisis: AnalisisContextual,
    hechos: _Hechos,
    descripcion: str,
    *,
    es_acceso: bool,
) -> str:
    operacion = _normalizar(
        descripcion if analisis.operacion == OPERACION_PENDIENTE else analisis.operacion
    )
    sugerencia = analisis.sugerencia
    sin_via = hechos.sin_alternativa is not None
    alternativa = _normalizar(hechos.alternativa[0]) if hechos.alternativa else ""
    if (
        not alternativa
        and sugerencia is not None
        and sugerencia.severidad is Severidad.MEDIA
        and "alternativa" in sugerencia.regla
    ):
        alternativa = _normalizar(sugerencia.frase)

    if sugerencia and sugerencia.severidad is Severidad.BAJA:
        return (
            "Continúa la operación normal si puedes completarla y verificar los datos. "
            "Usa otra vista autorizada si el problema dificulta leer información."
        )
    if _FACTURACION.search(operacion):
        return _continuidad_facturacion(alternativa, sin_via)
    if _PAGO.search(operacion):
        comprobar = "Verifica el estado del cobro antes de reintentar."
        if sin_via:
            return (
                "Mantén el pedido pendiente e informa al cliente de la demora. "
                f"{comprobar}"
            )
        if "por telefono" in alternativa:
            return (
                "Si el canal telefónico indicado está autorizado, completa allí el "
                f"pedido y usa un medio de pago aprobado. {comprobar}"
            )
        return (
            "Si hay un canal y un medio de pago aprobados, úsalos para continuar el "
            f"pedido. Mientras se confirman, mantén el pedido pendiente. {comprobar}"
        )
    if es_acceso:
        if sin_via:
            return (
                "Continúa solo las tareas que puedas realizar sin esa cuenta. "
                "Deja pendientes las que requieren acceso hasta que se restablezca."
            )
        return (
            "Usa un método de recuperación oficial desde un equipo permitido si está "
            "disponible. Mientras recuperas el acceso, adelanta las tareas que no "
            "requieren esa cuenta."
        )
    if _CELULAR.search(operacion):
        equipo = (
            "el computador indicado" if "computador" in alternativa else "otro equipo"
        )
        if not sin_via:
            return (
                f"Si {equipo} está autorizado, úsalo para las tareas disponibles. "
                "Deja pendientes las que dependen del dispositivo."
            )
        return (
            "Adelanta las tareas que no requieren el dispositivo y avisa de cualquier "
            "demora en las que sigan bloqueadas."
        )
    if sin_via:
        return (
            "Mantén pendientes las tareas bloqueadas y avisa a quienes "
            "esperan el resultado."
        )
    if alternativa:
        return (
            "Continúa por la vía indicada si está autorizada. Da seguimiento a las "
            "tareas que siguen bloqueadas."
        )
    return (
        "Si se confirma una alternativa autorizada, úsala para las tareas que pueda "
        "cubrir. Mientras tanto, deja pendientes las tareas bloqueadas y avisa "
        "si se demoran."
    )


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
    descripcion = reporte.descripcion
    hechos = _buscar_hechos(descripcion)
    es_acceso = operacion in {
        "Recuperación de contraseña",
        "Recuperación de cuenta",
        "Inicio de sesión",
    } or (operacion == OPERACION_PENDIENTE and _es_contexto_de_acceso(reporte))
    contingencia = _contingencia(analisis, hechos, descripcion, es_acceso=es_acceso)
    if sugerencia is not None:
        return Orientacion(
            analisis.impacto or sugerencia.frase,
            (),
            evidencia=sugerencia.frase,
            siguiente_paso=_PASOS_POR_PRIORIDAD[
                prioridad_vigente or sugerencia.severidad
            ],
            mientras_se_revisa=contingencia,
        )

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
                "Escala el bloqueo a soporte. Si aparece un mensaje de error, "
                "adjúntalo al reporte."
            ),
            prioridad_provisional=Severidad.ALTA,
            mientras_se_revisa=contingencia,
        )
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
            mientras_se_revisa=contingencia,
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
        mientras_se_revisa=contingencia,
    )
