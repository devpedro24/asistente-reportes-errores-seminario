"""Orientación local para completar la información de un incidente."""

from dataclasses import dataclass
import re

from .priorizacion import _es_contexto_de_acceso, _normalizar
from .registro import Reporte


_RECUPERACION = re.compile(
    r"\b(?:recuper|restablec|resete)[a-z]+ (?:de )?"
    r"(?:(?:mi|la|su|tu|una) )?contrasena\b"
)


@dataclass(frozen=True)
class Orientacion:
    """Observación basada en el reporte y preguntas que aclaran su impacto."""

    observacion: str
    preguntas: tuple[str, ...]


def orientar_reporte(reporte: Reporte) -> Orientacion:
    """Proponer qué información agregar cuando todavía falta estimar el impacto."""
    if _es_contexto_de_acceso(reporte):
        recuperacion = _RECUPERACION.search(_normalizar(reporte.descripcion))
        observacion = (
            "El reporte menciona la recuperación de la contraseña."
            if recuperacion
            else "El reporte describe un incidente relacionado con el acceso."
        )
        return Orientacion(
            observacion,
            (
                "¿El fallo te impide iniciar sesión por completo?",
                "¿También les pasa a otras personas?",
                "¿Puedes entrar o recuperar la cuenta por otra vía?",
            ),
        )

    return Orientacion(
        "Para estimar la urgencia, aclara el efecto de la falla.",
        (
            "¿Qué acción intentabas realizar y qué ocurrió?",
            "¿A quiénes afecta y pueden continuar de otra manera?",
        ),
    )
