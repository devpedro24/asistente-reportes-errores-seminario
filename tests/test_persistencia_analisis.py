from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

import pytest

from reportes import flujo
from reportes.contexto import AnalisisContextual
from reportes.flujo import (
    ampliar_reporte,
    corregir_severidad,
    evaluar_reporte,
    guardar_analisis_chatbot,
)
from reportes.priorizacion import Severidad, Sugerencia
from reportes.registro import Reporte, registrar_reporte


@pytest.fixture
def reporte_sin_regla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Reporte]:
    def sin_regla(reporte: Reporte) -> AnalisisContextual:
        return AnalisisContextual("Por identificar", None)

    monkeypatch.setattr(flujo, "analizar_contexto", sin_regla)
    ruta = tmp_path / "reportes.sqlite3"
    reporte = registrar_reporte(
        ruta,
        "Al iniciar Alisio sale E49. Podemos tramitar parte por teléfono.",
        date(2026, 10, 24),
        "Por identificar",
    )
    return ruta, reporte


def test_persiste_el_analisis_del_modelo_para_el_mismo_reporte(
    reporte_sin_regla: tuple[Path, Reporte],
) -> None:
    ruta, reporte = reporte_sin_regla
    assert not evaluar_reporte(ruta, reporte.identificador).analisis_chatbot_guardado
    evidencia = "Podemos tramitar parte por teléfono."
    sugerencia = Sugerencia(Severidad.MEDIA, "Trámite parcial disponible", evidencia)
    nuevo = guardar_analisis_chatbot(
        ruta, reporte, AnalisisContextual("Iniciar Alisio", sugerencia, evidencia)
    )

    assert nuevo.reporte == reporte
    assert nuevo.operacion_inferida == "Iniciar Alisio"
    assert nuevo.severidad_vigente is Severidad.MEDIA
    assert nuevo.origen == "IA local"
    assert nuevo.impacto == evidencia
    assert nuevo == evaluar_reporte(ruta, reporte.identificador)


def test_ampliar_impide_reaplicar_una_respuesta_del_modelo_vieja(
    reporte_sin_regla: tuple[Path, Reporte],
) -> None:
    ruta, reporte = reporte_sin_regla
    evidencia = "Podemos tramitar parte por teléfono."
    propuesta = AnalisisContextual(
        "Iniciar Alisio",
        Sugerencia(Severidad.MEDIA, "Trámite parcial disponible", evidencia),
    )
    guardar_analisis_chatbot(ruta, reporte, propuesta)
    ampliado = ampliar_reporte(
        ruta, reporte.identificador, "El teléfono también falló."
    )

    assert not ampliado.analisis_chatbot_guardado
    assert ampliado.sugerencia is None
    assert guardar_analisis_chatbot(ruta, reporte, propuesta) == ampliado
    assert evaluar_reporte(ruta, reporte.identificador) == ampliado


def test_correccion_conserva_sugerencia_y_fuente_original_del_modelo(
    reporte_sin_regla: tuple[Path, Reporte],
) -> None:
    ruta, reporte = reporte_sin_regla
    evidencia = "Podemos tramitar parte por teléfono."
    sugerencia = Sugerencia(Severidad.MEDIA, "Trámite parcial disponible", evidencia)
    guardar_analisis_chatbot(
        ruta, reporte, AnalisisContextual("Iniciar Alisio", sugerencia, evidencia)
    )
    corregido = corregir_severidad(
        ruta, reporte.identificador, Severidad.ALTA, "La otra vía dejó de funcionar."
    )

    assert corregido.sugerencia == sugerencia
    assert corregido.severidad_vigente is Severidad.ALTA
    assert corregido.operacion_inferida == "Iniciar Alisio"
    assert corregido.impacto == evidencia
    assert corregido == evaluar_reporte(ruta, reporte.identificador)

    ampliado = ampliar_reporte(ruta, reporte.identificador, "Soporte revisó el caso.")
    assert ampliado.sugerencia == sugerencia
    assert ampliado.decision == corregido.decision
    assert ampliado.origen == "IA local"


def test_modelo_sin_cita_literal_no_puede_asignar_prioridad(
    reporte_sin_regla: tuple[Path, Reporte],
) -> None:
    ruta, reporte = reporte_sin_regla
    sugerencia = Sugerencia(Severidad.ALTA, "Bloqueo general", "Nadie puede trabajar.")
    guardado = guardar_analisis_chatbot(
        ruta, reporte, AnalisisContextual("Autorización nacional", sugerencia)
    )

    assert guardado.analisis_chatbot_guardado
    assert guardado.sugerencia is None
    assert guardado.operacion_inferida is None
    assert guardado == evaluar_reporte(ruta, reporte.identificador)


def test_modelo_no_reemplaza_operacion_ni_prioridad_de_reglas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidencia = "El texto se corta en la pantalla."
    sugerencia_local = Sugerencia(Severidad.BAJA, "Incidente visual", evidencia)
    contexto_local = AnalisisContextual("Visualización", sugerencia_local)

    def analizar(reporte: Reporte) -> AnalisisContextual:
        return contexto_local

    monkeypatch.setattr(flujo, "analizar_contexto", analizar)
    ruta = tmp_path / "reportes.sqlite3"
    reporte = registrar_reporte(ruta, evidencia, date(2026, 10, 24), "pantalla")
    propuesta = AnalisisContextual(
        "Pantalla", Sugerencia(Severidad.ALTA, "Interrupción", evidencia)
    )
    nuevo = guardar_analisis_chatbot(ruta, reporte, propuesta)

    assert nuevo.operacion_inferida == "Visualización"
    assert nuevo.sugerencia == sugerencia_local
    assert nuevo.origen == "Reglas locales"


def test_una_revision_antigua_se_consulta_y_actualiza_sin_perder_cita(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    evidencia = "Solo es un problema visual"
    reporte = registrar_reporte(ruta, evidencia, date(2026, 10, 24), "vista")
    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute(
            """
            CREATE TABLE revisiones_soporte (
                reporte_id INTEGER PRIMARY KEY,
                sugerencia_severidad TEXT NOT NULL,
                sugerencia_regla TEXT NOT NULL,
                sugerencia_frase TEXT NOT NULL,
                decision_severidad TEXT NOT NULL,
                motivo TEXT NOT NULL
            )
            """
        )
        conexion.execute(
            "INSERT INTO revisiones_soporte VALUES (?, ?, ?, ?, ?, ?)",
            (
                1,
                "Baja",
                "impacto solo visual",
                evidencia,
                "Media",
                "Afecta al cliente.",
            ),
        )

    anterior = evaluar_reporte(ruta, reporte.identificador)
    assert anterior.origen == "Reglas locales"
    assert anterior.severidad_vigente is Severidad.MEDIA
    actual = corregir_severidad(
        ruta, reporte.identificador, Severidad.BAJA, "Verificado con el cliente."
    )

    assert actual.sugerencia == anterior.sugerencia
    assert actual.origen == anterior.origen
    assert actual == evaluar_reporte(ruta, reporte.identificador)
