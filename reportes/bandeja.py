"""Prioridad y orden de los incidentes que muestra la bandeja."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .contexto import AnalisisContextual
from .flujo import Evaluacion, listar_evaluaciones
from .orientacion import orientar_reporte
from .priorizacion import Severidad


_PRIORIDAD_POR_FILTRO = {
    "Alta": Severidad.ALTA,
    "Media": Severidad.MEDIA,
    "Baja": Severidad.BAJA,
    "Por aclarar": None,
}
FILTROS_PRIORIDAD = ("Todas", *_PRIORIDAD_POR_FILTRO)
_RANGO = {Severidad.ALTA: 3, Severidad.MEDIA: 2, Severidad.BAJA: 1, None: 0}


@dataclass(frozen=True)
class FilaReporte:
    """Datos necesarios para identificar un incidente y mostrar su prioridad."""

    identificador: str
    fecha: date
    operacion: str
    prioridad: Severidad | None
    provisional: bool


def _crear_fila(evaluacion: Evaluacion) -> FilaReporte:
    reporte = evaluacion.reporte
    operacion = evaluacion.operacion_inferida or reporte.operacion
    prioridad = evaluacion.severidad_vigente
    provisional = False
    if prioridad is None:
        analisis = AnalisisContextual(operacion, None, evaluacion.impacto)
        prioridad = orientar_reporte(reporte, analisis).prioridad_provisional
        provisional = prioridad is not None
    return FilaReporte(
        reporte.identificador, reporte.fecha, operacion, prioridad, provisional
    )


def listado_reportes(
    ruta_bd: str | Path, filtro: str = "Todas", *, descendente: bool = True
) -> list[FilaReporte]:
    """Filtrar y ordenar los reportes por la prioridad vigente o provisional."""
    if filtro not in FILTROS_PRIORIDAD:
        raise ValueError("Filtro de prioridad inválido")

    filas = [_crear_fila(evaluacion) for evaluacion in listar_evaluaciones(ruta_bd)]
    if filtro != "Todas":
        prioridad = _PRIORIDAD_POR_FILTRO[filtro]
        filas = [fila for fila in filas if fila.prioridad is prioridad]

    sentido = -1 if descendente else 1
    return sorted(
        filas,
        key=lambda fila: (
            fila.prioridad is None,
            sentido * _RANGO[fila.prioridad],
            -fila.fecha.toordinal(),
            -int(fila.identificador.removeprefix("REP-")),
        ),
    )
