"""Aceptación y persistencia del flujo de revisión de soporte."""

from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

import pytest

from reportes import registrar_reporte
from reportes.flujo import DecisionSoporte, corregir_severidad, evaluar_reporte
from reportes.priorizacion import Severidad


def test_hu08_persiste_el_cambio_y_conserva_la_sugerencia_original(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    texto = (
        "No se puede pagar en la app, pero se puede completar el pedido por teléfono"
    )
    reporte = registrar_reporte(ruta, texto, date(2026, 10, 24), "pago")
    inicial = evaluar_reporte(str(ruta), reporte.identificador)
    assert inicial.reporte == reporte
    assert inicial.severidad_vigente is Severidad.MEDIA
    assert inicial.decision is None

    actual = corregir_severidad(
        ruta,
        reporte.identificador,
        Severidad.ALTA,
        "  La vía de soporte dejó de operar  ",
    )
    assert actual.severidad_vigente is Severidad.ALTA
    assert actual.decision == DecisionSoporte(
        Severidad.ALTA, "La vía de soporte dejó de operar"
    )
    assert actual.sugerencia == inicial.sugerencia
    assert actual.sugerencia is not None
    assert actual.sugerencia.frase == texto
    assert evaluar_reporte(ruta, reporte.identificador) == actual

    segunda = corregir_severidad(
        ruta, reporte.identificador, Severidad.BAJA, "Impacto visual"
    )
    assert segunda.decision == DecisionSoporte(Severidad.BAJA, "Impacto visual")
    assert segunda.sugerencia == inicial.sugerencia
    assert evaluar_reporte(ruta, reporte.identificador) == segunda


@pytest.mark.parametrize("motivo", ["", " \t\n "])
def test_hu08_motivo_ausente_mantiene_la_severidad_anterior(
    tmp_path: Path, motivo: str
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    reporte = registrar_reporte(
        ruta, "Se puede terminar el pedido por otra vía", date(2026, 10, 24), "pedidos"
    )
    antes = evaluar_reporte(ruta, reporte.identificador)

    with pytest.raises(ValueError, match="^Falta el motivo de la corrección$"):
        corregir_severidad(ruta, reporte.identificador, Severidad.ALTA, motivo)

    assert antes.severidad_vigente is Severidad.MEDIA
    assert evaluar_reporte(ruta, reporte.identificador) == antes


def test_si_falta_evidencia_no_se_crea_una_prioridad(tmp_path: Path) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    reporte = registrar_reporte(ruta, "No funciona", date(2026, 10, 24), "pedidos")
    resultado = evaluar_reporte(ruta, reporte.identificador)
    assert (
        resultado.sugerencia
        is resultado.decision
        is resultado.severidad_vigente
        is None
    )

    with pytest.raises(ValueError, match="^No hay sugerencia para corregir$"):
        corregir_severidad(ruta, reporte.identificador, Severidad.ALTA, "Faltan datos")

    assert evaluar_reporte(ruta, reporte.identificador) == resultado


def test_el_identificador_ausente_no_crea_base_ni_mueve_otros_reportes(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    with pytest.raises(LookupError, match="^Reporte no encontrado$"):
        evaluar_reporte(ruta, "REP-999")
    assert not ruta.exists()

    reporte = registrar_reporte(
        ruta, "Solo es un problema visual", date(2026, 10, 24), "vista"
    )
    with pytest.raises(LookupError, match="^Reporte no encontrado$"):
        corregir_severidad(ruta, "REP-999", Severidad.ALTA, "Motivo de ejemplo")

    assert (
        evaluar_reporte(ruta, reporte.identificador).severidad_vigente is Severidad.BAJA
    )


def test_consulta_reporte_hu01_antiguo_con_identificador_de_cuatro_cifras(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    registrar_reporte(ruta, "La fecha se ve desalineada", date(2026, 10, 24), "vista")
    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute("UPDATE reportes SET id = 1000 WHERE id = 1")

    evaluacion = evaluar_reporte(ruta, "REP-1000")
    assert evaluacion.reporte.identificador == "REP-1000"
    assert evaluacion.severidad_vigente is Severidad.BAJA
    assert evaluacion.decision is None
