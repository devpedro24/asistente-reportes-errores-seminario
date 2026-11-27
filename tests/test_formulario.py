"""Pruebas de los formularios del integrador sin iniciar una ventana."""

from datetime import date
from pathlib import Path

import pytest

from reportes.formulario import FormularioReportes
from reportes.priorizacion import Severidad


DESCRIPCION = (
    "No se puede pagar en la app, pero se puede completar el pedido por teléfono"
)


def test_registra_consulta_y_corrige_desde_una_segunda_sesion(tmp_path: Path) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    formulario = FormularioReportes(ruta)
    inicial = formulario.registrar(DESCRIPCION, "2026-11-27", "pago")

    assert inicial.reporte.identificador == "REP-001"
    assert inicial.reporte.fecha == date(2026, 11, 27)
    assert inicial.sugerencia is not None
    assert inicial.sugerencia.severidad is Severidad.MEDIA
    assert inicial.sugerencia.frase == DESCRIPCION
    assert formulario.evaluacion == inicial

    otra_sesion = FormularioReportes(ruta)
    assert otra_sesion.consultar(" rep-001 ") == inicial
    corregida = otra_sesion.corregir(
        "REP-001", "Alta", "La alternativa dejó de estar activa"
    )
    assert corregida.severidad_vigente is Severidad.ALTA
    assert corregida.sugerencia == inicial.sugerencia
    assert corregida.decision is not None
    assert corregida.decision.motivo == "La alternativa dejó de estar activa"
    assert formulario.consultar("REP-001") == corregida


@pytest.mark.parametrize("fecha", ["", "2026-02-30", "20261127", "27/11/2026"])
def test_fecha_invalida_se_rechaza_antes_de_guardar(tmp_path: Path, fecha: str) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    formulario = FormularioReportes(ruta)

    with pytest.raises(ValueError, match="AAAA-MM-DD"):
        formulario.registrar(DESCRIPCION, fecha, "pago")

    assert not ruta.exists()
    assert formulario.evaluacion is None


def test_editar_el_id_no_corrige_un_reporte_distinto(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    primero = formulario.registrar(DESCRIPCION, "2026-11-27", "pago")
    segundo = formulario.registrar(DESCRIPCION, "2026-11-27", "pago")
    assert formulario.consultar(primero.reporte.identificador) == primero

    with pytest.raises(ValueError, match="Consulta"):
        formulario.corregir(segundo.reporte.identificador, "Alta", "Motivo de prueba")

    assert formulario.evaluacion == primero
    assert formulario.consultar(segundo.reporte.identificador).decision is None
    assert formulario.consultar(primero.reporte.identificador).decision is None


def test_consulta_fallida_quita_la_seleccion_anterior(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    formulario.registrar(DESCRIPCION, "2026-11-27", "pago")

    with pytest.raises(LookupError, match="Reporte no encontrado"):
        formulario.consultar("REP-999")
    assert formulario.evaluacion is None

    with pytest.raises(ValueError, match="Consulta"):
        formulario.corregir("REP-001", "Alta", "Motivo de prueba")


def test_correccion_invalida_no_reemplaza_el_resultado_visible(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    inicial = formulario.registrar(DESCRIPCION, "2026-11-27", "pago")
    with pytest.raises(ValueError, match="Alta, Media o Baja"):
        formulario.corregir("REP-001", "urgente", "Motivo de prueba")
    with pytest.raises(ValueError, match="Falta el motivo"):
        formulario.corregir("REP-001", "Alta", " ")
    assert formulario.evaluacion == inicial
    assert formulario.consultar("REP-001") == inicial


def test_un_reporte_sin_evidencia_no_admite_correccion(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    inicial = formulario.registrar("No funciona", "2026-11-27", "pedidos")
    assert inicial.severidad_vigente is None

    with pytest.raises(ValueError, match="No hay sugerencia"):
        formulario.corregir("REP-001", "Alta", "Motivo de prueba")

    assert formulario.evaluacion == inicial
