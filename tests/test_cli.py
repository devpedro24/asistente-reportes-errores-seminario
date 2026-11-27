"""Pruebas de la interfaz de consola con procesos y archivos SQLite reales."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


RAIZ_PROYECTO = Path(__file__).resolve().parents[1]


def ejecutar_cli(ruta_bd: Path, *argumentos: str) -> subprocess.CompletedProcess[str]:
    """Ejecutar el módulo como lo haría la persona usuaria, en UTF-8."""
    entorno = os.environ.copy()
    entorno["PYTHONUTF8"] = "1"
    entorno["PYTHONIOENCODING"] = "utf-8"
    entorno["PYTHONDONTWRITEBYTECODE"] = "1"
    # Ejecutable y módulo fijos; argumentos separados, sin intérprete de comandos.
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "reportes", "--bd", str(ruta_bd), *argumentos],
        cwd=RAIZ_PROYECTO,
        env=entorno,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=15,
    )


def registrar_ejemplo(ruta_bd: Path) -> subprocess.CompletedProcess[str]:
    """Registrar el caso Media cerrado por las reglas del incremento."""
    return ejecutar_cli(
        ruta_bd,
        "registrar",
        "--descripcion",
        "No se puede pagar en la aplicación, pero se puede completar el pedido "
        "por teléfono",
        "--fecha",
        "2026-11-27",
        "--operacion",
        "pago",
    )


def test_cli_registrar_evaluar_corregir_y_reabrir_la_decision(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    registro = registrar_ejemplo(ruta_bd)
    assert registro.returncode == 0, registro.stderr
    assert "Guardado REP-001" in registro.stdout
    assert "Fecha: 2026-11-27" in registro.stdout
    assert "Operación: pago" in registro.stdout

    evaluacion = ejecutar_cli(ruta_bd, "evaluar", "REP-001")
    assert evaluacion.returncode == 0, evaluacion.stderr
    assert "Sugerencia: Media" in evaluacion.stdout
    assert "por teléfono" in evaluacion.stdout
    assert "Decisión humana: pendiente" in evaluacion.stdout
    assert "Severidad vigente: Media" in evaluacion.stdout

    correccion = ejecutar_cli(
        ruta_bd,
        "corregir",
        "REP-001",
        "--severidad",
        "Alta",
        "--motivo",
        "La alternativa telefónica no está disponible para este equipo",
    )
    assert correccion.returncode == 0, correccion.stderr
    assert "Decisión guardada para REP-001" in correccion.stdout
    assert "Decisión humana: Alta" in correccion.stdout

    reapertura = ejecutar_cli(ruta_bd, "evaluar", "REP-001")
    assert reapertura.returncode == 0, reapertura.stderr
    assert "Sugerencia: Media" in reapertura.stdout
    assert "Decisión humana: Alta" in reapertura.stdout
    assert "Severidad vigente: Alta" in reapertura.stdout
    assert "La alternativa telefónica no está disponible" in reapertura.stdout


def test_cli_no_fabrica_sugerencia_sin_informacion_suficiente(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    registro = ejecutar_cli(
        ruta_bd,
        "registrar",
        "--descripcion",
        "No funciona",
        "--fecha",
        "2026-11-27",
        "--operacion",
        "pedidos",
    )
    assert registro.returncode == 0, registro.stderr

    resultado = ejecutar_cli(ruta_bd, "evaluar", "REP-001")
    assert resultado.returncode == 0, resultado.stderr
    assert "Información insuficiente" in resultado.stdout
    assert "Sin evidencia suficiente" in resultado.stdout
    assert "Sugerencia: Alta" not in resultado.stdout
    assert "Sugerencia: Media" not in resultado.stdout
    assert "Sugerencia: Baja" not in resultado.stdout


@pytest.mark.parametrize("descripcion", ["", " \t "])
def test_cli_descripcion_vacia_no_crea_base(tmp_path: Path, descripcion: str) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    resultado = ejecutar_cli(
        ruta_bd,
        "registrar",
        "--descripcion",
        descripcion,
        "--fecha",
        "2026-11-27",
        "--operacion",
        "pago",
    )
    assert resultado.returncode != 0
    assert "Falta la descripción" in resultado.stderr
    assert "Traceback" not in resultado.stderr
    assert not ruta_bd.exists()


@pytest.mark.parametrize("fecha", ["2026-02-30", "27/11/2026", "20261127"])
def test_cli_fecha_invalida_no_crea_base(tmp_path: Path, fecha: str) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    resultado = ejecutar_cli(
        ruta_bd,
        "registrar",
        "--descripcion",
        "Falla el pago",
        "--fecha",
        fecha,
        "--operacion",
        "pago",
    )
    assert resultado.returncode != 0
    assert "YYYY-MM-DD" in resultado.stderr
    assert "Traceback" not in resultado.stderr
    assert not ruta_bd.exists()


def test_cli_reporte_inexistente_informa_error_sin_traceback(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    assert registrar_ejemplo(ruta_bd).returncode == 0

    resultado = ejecutar_cli(ruta_bd, "evaluar", "REP-999")
    assert resultado.returncode != 0
    assert "no encontrado" in resultado.stderr.lower()
    assert "Traceback" not in resultado.stderr


def test_cli_motivo_vacio_no_persiste_decision(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    assert registrar_ejemplo(ruta_bd).returncode == 0
    assert ejecutar_cli(ruta_bd, "evaluar", "REP-001").returncode == 0

    resultado = ejecutar_cli(
        ruta_bd,
        "corregir",
        "REP-001",
        "--severidad",
        "Alta",
        "--motivo",
        "   ",
    )
    assert resultado.returncode != 0
    assert "motivo" in resultado.stderr.lower()
    assert "Traceback" not in resultado.stderr
    reapertura = ejecutar_cli(ruta_bd, "evaluar", "REP-001")
    assert reapertura.returncode == 0, reapertura.stderr
    assert "Decisión humana: pendiente" in reapertura.stdout
    assert "Severidad vigente: Media" in reapertura.stdout


def test_cli_severidad_invalida_conserva_el_reporte(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "reportes.sqlite3"
    assert registrar_ejemplo(ruta_bd).returncode == 0

    resultado = ejecutar_cli(
        ruta_bd,
        "corregir",
        "REP-001",
        "--severidad",
        "Crítica",
        "--motivo",
        "Revisión de soporte",
    )
    assert resultado.returncode != 0
    assert "Crítica" in resultado.stderr
    assert "Traceback" not in resultado.stderr
    with closing(sqlite3.connect(ruta_bd)) as conexion:
        assert conexion.execute("SELECT COUNT(*) FROM reportes").fetchone() == (1,)


def test_cli_error_sqlite_se_muestra_sin_traceback(tmp_path: Path) -> None:
    ruta_bd = tmp_path / "carpeta_inexistente" / "reportes.sqlite3"
    resultado = registrar_ejemplo(ruta_bd)

    assert resultado.returncode != 0
    assert "almacenamiento" in resultado.stderr.lower()
    assert "Traceback" not in resultado.stderr
    assert not ruta_bd.exists()
