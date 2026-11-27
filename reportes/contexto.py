"""Inferir operaciones y priorizar incidentes mediante hechos del reporte."""

from dataclasses import dataclass, replace
import re

from .priorizacion import (
    Severidad,
    Sugerencia,
    _FRASES,
    _normalizar,
    _senales_afirmadas,
    sugerir_severidad,
)
from .registro import Reporte


OPERACION_PENDIENTE = "Por identificar"
_ACCION = re.compile(
    r"\b(?:al(?: intentar| tratar de)?|al momento de|intento|intent[eé]|intentamos|"
    r"no (?:se )?(?:puedo|pude|puede|podemos|deja|permite|logro|logra))\s+"
    r"(?P<operacion>[^\W\d_]+(?:ar|er|ir)(?:\s+[^.!?;,:\n]+)?)",
    re.IGNORECASE,
)
_FIN_OPERACION = re.compile(
    r"\s+(?:(?:y|e)\s+)?(?:debido a|porque|pero|aunque|desde hace|(?:me )?sale|"
    r"aparece|muestra|falla|se bloquea)\b",
    re.IGNORECASE,
)
_OPERACIONES = (
    (
        r"\breinici\w* (?:el |mi |su )?(?:celular|movil|telefono)\b"
        r"|\b(?:celular|movil|telefono)\b.{0,65}\breinici\w*\b",
        "Reinicio del celular",
    ),
    (r"\bpag(?:o|ar)\b", "Pago"),
    (r"\bconfirm(?:acion|ar)\b", "Confirmación"),
    (r"\bcobr(?:o|ar)\b", "Cobro"),
    (
        r"\b(?:recuper|restablec|resete)\w* (?:de )?"
        r"(?:(?:la|mi|su|una) )?contrasena\b",
        "Recuperación de contraseña",
    ),
    (
        r"\b(?:recuper|restablec)\w* (?:de )?(?:mi |la |su )?cuenta\b",
        "Recuperación de cuenta",
    ),
    (r"\b(?:iniciar|inicio de) sesion\b", "Inicio de sesión"),
    (r"\bimpres(?:ora|ion)\b|\bimprimir\b", "Impresión"),
    (r"\b(?:internet|wifi|wi-fi)\b", "Conexión a internet"),
    (r"\b(?:celular|movil|telefono)\b", "Uso del celular"),
)
_OPERACIONES = tuple((re.compile(patron), valor) for patron, valor in _OPERACIONES)
_FALLO = re.compile(
    r"\b(?:falla(?:n|ron)?|fallo|error(?:es)?|bloquead[oa]s?|se (?:cierra|cerro)|"
    r"congelad[oa]s?|dejo de responder|dejaron de responder|"
    r"no (?:se )?(?:pued\w+|pud\w+|tiene|tienen|funciona|responde|respondio|"
    r"logran?|permite)|impide)\b"
)
_NOMBRE_VIA = r"(?:alternativa|(?:otra )?(?:forma|via|manera|opcion)|(?:otro )?canal)"
_TAREA_DE_LA_VIA = (
    r"(?:continuar|trabajar|operar|realizar la tarea|"
    r"completar (?:la tarea|el trabajo|las transacciones)|"
    r"registrar (?:las |nuevas )?ventas)"
)
_AUTORIZADA = r"(?:autorizad[oa]|aprobad[oa])"
_ALTERNATIVA = re.compile(
    r"\b(?:pued[oe]n?|podemos|pud[eo]|pudieron|se logro|es posible)\s+"
    r"(?:aun\s+|todavia\s+)?"
    r"(?:seguir|continuar|hacer|terminar|completar|realizar|gestionar|registrar|trabajar)\b"
    r"[^.!?;]*(?:parcialmente|manualmente|"
    r"\b(?:desde|por|mediante|en|usando|con) (?:un |una |el |la )?"
    r"(?:computador\w*|equipo alternativo|otra (?:via|manera|forma|herramienta)|"
    r"otro (?:medio|canal|dispositivo|equipo|puesto|sistema)|"
    r"(?:sistema|caja|canal|equipo) de (?:respaldo|contingencia)|"
    r"telefono|correo|web|navegador|planilla|hoja de calculo))\b"
    rf"|\b(?:hay|existe|contamos con|disponemos de) (?:un(?:a)? )?{_NOMBRE_VIA}"
    rf" {_AUTORIZADA} (?:de|para) {_TAREA_DE_LA_VIA}\b"
)
_DUDA = re.compile(
    r"\b(?:quiz(?:a|as)|tal vez|probablemente|posiblemente|si llega a|"
    r"en caso de que|si (?:dos|tres|varias|varios|todos|todas|nadie|el equipo)|"
    r"si (?:hay|existe|contamos con|disponemos de)\b[^.!?;]*[,;]|"
    r"si (?:le[s]? |se )?(?:asignan|otorgan|permiten|autorizan|aprueban)|"
    r"(?:aunque|pero) (?:ya |ahora )?no(?:[.!?;]|$))"
)
_NO_HAY_VIA = re.compile(
    r"\bno (?:hay|existe|tenemos|tienen|contamos con) "
    rf"(?:(?:ningun[ao]|un[ao]?) )?{_NOMBRE_VIA}(?: {_AUTORIZADA})?"
    rf"(?:\s+(?:de|para) {_TAREA_DE_LA_VIA}\b|\s*[.!?;]?$)"
)
_GRUPO_AFECTADO = (
    r"(?:dos|tres|cuatro|cinco|[2-9][0-9]*|1[0-9]+|varios|varias|todas las|todos los)"
    r"\s+(?:empleados?|empleadas?|personas?|usuarios?|usuarias?|operadores?)"
)
_BLOQUEO_GENERAL = re.compile(
    rf"\b(?:nadie (?:puede|logra)|(?:(?:el equipo entero|todo el (?:equipo|personal))|"
    rf"(?P<grupo>{_GRUPO_AFECTADO}))(?:(?:,?\s+quienes|\s+que))?"
    r"\s+(?:ya )?no (?:pueden?|logran?))"
    r"\s+(?:trabajar|operar|continuar|hacer|completar|terminar|realizar|emitir|"
    r"registrar|atender|procesar)\b"
)
_ALCANCE = re.compile(
    r"\b(?:(?:afecta(?: directamente)? a )?(?:un(?:a)?|solo un(?:a)?|dos|tres|"
    r"varios|varias|algunas|todas? las|todos? los) "
    r"(?:empleados?|empleadas?|personas?|usuarios?|usuarias?|operadores?)|"
    r"nadie|todo el (?:equipo|departamento)|solo (?:a mi|me pasa)|"
    r"afecta(?: directamente)? al (?:equipo|personal|area)|"
    r"no afecta a (?:nadie mas|otras personas))\b"
)


@dataclass(frozen=True)
class AnalisisContextual:
    """Operación inferida, sugerencia respaldada e impacto para presentar."""

    operacion: str
    sugerencia: Sugerencia | None
    impacto: str = ""


@dataclass(frozen=True)
class _Hechos:
    fallo: re.Match[str] | None
    alcance: re.Match[str] | None
    alternativa: re.Match[str] | None
    sin_alternativa: re.Match[str] | None
    bloqueo_general: re.Match[str] | None


def _nombre_operacion(texto: str, *, desde_inicio: bool = False) -> str | None:
    coincidencias = []
    for patron, nombre in _OPERACIONES:
        coincidencia = patron.match(texto) if desde_inicio else patron.search(texto)
        if coincidencia is not None:
            coincidencias.append((coincidencia.start(), nombre))
    return (
        min(coincidencias, key=lambda candidata: candidata[0])[1]
        if coincidencias
        else None
    )


def inferir_operacion(descripcion: str) -> str:
    """Extraer la acción que falló antes de usar menciones secundarias."""
    for fragmento in _FRASES.finditer(descripcion):
        frase = fragmento[0].strip()
        coincidencia = _ACCION.search(frase)
        if coincidencia is not None:
            accion = _FIN_OPERACION.split(coincidencia["operacion"], maxsplit=1)[0]
            nombre = _nombre_operacion(_normalizar(accion), desde_inicio=True)
            if nombre is not None:
                return nombre
            palabras = accion.strip().split()[:8]
            etiqueta = " ".join(palabras)[:80].rstrip()
            return etiqueta[:1].upper() + etiqueta[1:]
        normalizada = _normalizar(frase)
        if _senales_afirmadas(_FALLO, normalizada):
            nombre = _nombre_operacion(normalizada)
            if nombre is not None:
                return nombre
    return OPERACION_PENDIENTE


def _buscar_hechos(descripcion: str) -> _Hechos:
    frases = [(frase, _normalizar(frase[0])) for frase in _FRASES.finditer(descripcion)]

    def primera(
        patron: re.Pattern[str], *, descartar_duda: bool = False
    ) -> re.Match[str] | None:
        return next(
            (
                frase
                for frase, normalizada in frases
                if not (descartar_duda and _DUDA.search(normalizada))
                and _senales_afirmadas(patron, normalizada)
            ),
            None,
        )

    return _Hechos(
        fallo=primera(_FALLO),
        alcance=primera(_ALCANCE),
        alternativa=primera(_ALTERNATIVA, descartar_duda=True),
        sin_alternativa=primera(_NO_HAY_VIA, descartar_duda=True),
        bloqueo_general=primera(_BLOQUEO_GENERAL, descartar_duda=True),
    )


def _cita(descripcion: str, primera: re.Match[str], segunda: re.Match[str]) -> str:
    inicio = min(primera.start(), segunda.start())
    fin = max(primera.end(), segunda.end())
    return descripcion[inicio:fin].strip()


def analizar_contexto(reporte: Reporte) -> AnalisisContextual:
    """Determinar prioridad y explicar su efecto con apoyo de texto verificable."""
    descripcion = reporte.descripcion
    operacion = inferir_operacion(descripcion)
    reporte_para_reglas = (
        replace(reporte, operacion=operacion)
        if operacion != OPERACION_PENDIENTE
        else reporte
    )
    sugerencia = sugerir_severidad(reporte_para_reglas)
    if sugerencia is not None:
        return AnalisisContextual(operacion, sugerencia, sugerencia.frase)

    hechos = _buscar_hechos(descripcion)
    if hechos.fallo is not None and hechos.alternativa is not None:
        if hechos.sin_alternativa is not None:
            return AnalisisContextual(operacion, None)
        cita = _cita(descripcion, hechos.alcance or hechos.fallo, hechos.alternativa)
        impacto = "Hay una forma de seguir trabajando, aunque la falla continúa."
        if "parcialmente" in _normalizar(hechos.alternativa[0]):
            impacto = "El trabajo puede continuar de forma parcial."
        return AnalisisContextual(
            operacion,
            Sugerencia(Severidad.MEDIA, "continuidad por otra vía", cita),
            impacto,
        )

    if hechos.bloqueo_general is not None and hechos.sin_alternativa is not None:
        cita = _cita(descripcion, hechos.bloqueo_general, hechos.sin_alternativa)
        return AnalisisContextual(
            operacion,
            Sugerencia(Severidad.ALTA, "bloqueo general sin alternativa", cita),
            "El equipo queda sin una vía para continuar.",
        )

    return AnalisisContextual(operacion, None)
