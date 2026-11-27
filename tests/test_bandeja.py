"""Pruebas de consulta y orden de la bandeja local de reportes."""

from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

import pytest

from reportes.bandeja import FilaReporte, listado_reportes
from reportes.contexto import AnalisisContextual
from reportes.flujo import (
    corregir_severidad,
    guardar_analisis_chatbot,
    listar_evaluaciones,
)
from reportes.priorizacion import Severidad, Sugerencia
from reportes.registro import registrar_reporte


_HOY = date(2026, 10, 24)
_AYER = date(2026, 10, 23)
_PAGO = (
    "No se puede pagar en la aplicación, pero se puede completar el pedido por teléfono"
)
_FACTURACION = (
    "El sistema de facturación no permite registrar nuevas ventas y muestra "
    "un error al guardar. Esto afecta a tres empleados, quienes no pueden "
    "completar las transacciones con los clientes."
)


def test_listado_vacio_no_crea_archivo_ni_tablas(tmp_path: Path) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    assert listar_evaluaciones(ruta) == []
    assert listado_reportes(ruta, "Alta") == []
    assert not ruta.exists()

    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute("CREATE TABLE otra (id INTEGER PRIMARY KEY)")
    assert listado_reportes(ruta) == []
    with closing(sqlite3.connect(ruta)) as conexion:
        nombres = conexion.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
    assert nombres == [("otra",)]


def test_bandeja_ordena_prioridades_y_deja_pendientes_al_final(tmp_path: Path) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    pendiente = registrar_reporte(ruta, "Algo da error.", _HOY, "Por identificar")
    media = registrar_reporte(ruta, _PAGO, _HOY, "pago")
    baja = registrar_reporte(
        ruta, "Solo es un problema visual", _HOY, "Vista de pedidos"
    )
    alta_provisional = registrar_reporte(ruta, _FACTURACION, _HOY, "Por identificar")

    descendente = listado_reportes(ruta)
    assert [fila.identificador for fila in descendente] == [
        alta_provisional.identificador,
        media.identificador,
        baja.identificador,
        pendiente.identificador,
    ]
    assert descendente[0] == FilaReporte(
        alta_provisional.identificador,
        _HOY,
        "Registrar nuevas ventas",
        Severidad.ALTA,
        True,
    )
    assert [
        fila.identificador for fila in listado_reportes(ruta, descendente=False)
    ] == [
        baja.identificador,
        media.identificador,
        alta_provisional.identificador,
        pendiente.identificador,
    ]
    assert listado_reportes(ruta, "Alta") == [descendente[0]]
    assert listado_reportes(ruta, "Media") == [descendente[1]]
    assert listado_reportes(ruta, "Baja") == [descendente[2]]
    assert listado_reportes(ruta, "Por aclarar") == [descendente[3]]


def test_empates_usan_fecha_y_identificador_numerico_descendentes(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    registrar_reporte(ruta, _PAGO, _AYER, "pago")
    registrar_reporte(ruta, _PAGO, _HOY, "pago")
    registrar_reporte(ruta, _PAGO, _HOY, "pago")
    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute("UPDATE reportes SET id = 2000 WHERE id = 1")
        conexion.execute("UPDATE reportes SET id = 999 WHERE id = 2")
        conexion.execute("UPDATE reportes SET id = 1000 WHERE id = 3")

    for descendente in (True, False):
        filas = listado_reportes(ruta, "Media", descendente=descendente)
        assert [fila.identificador for fila in filas] == [
            "REP-1000",
            "REP-999",
            "REP-2000",
        ]


def test_bandeja_respeta_el_modelo_guardado_y_el_ajuste_de_soporte(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    reporte = registrar_reporte(
        ruta, "Sale E49. Podemos tramitar parte por teléfono.", _HOY, "Trámite"
    )
    evidencia = "Podemos tramitar parte por teléfono."
    guardar_analisis_chatbot(
        ruta,
        reporte,
        AnalisisContextual(
            "Trámite",
            Sugerencia(Severidad.MEDIA, "Trámite parcial disponible", evidencia),
        ),
    )
    assert listado_reportes(ruta, "Media") == [
        FilaReporte(reporte.identificador, _HOY, "Trámite", Severidad.MEDIA, False)
    ]

    corregir_severidad(ruta, reporte.identificador, Severidad.ALTA, "Empeoró el fallo.")
    assert listado_reportes(ruta, "Media") == []
    assert listado_reportes(ruta, "Alta") == [
        FilaReporte(reporte.identificador, _HOY, "Trámite", Severidad.ALTA, False)
    ]


def test_filtro_desconocido_tiene_error_visible(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="prioridad"):
        listado_reportes(tmp_path / "reportes.sqlite3", "Crítica")
