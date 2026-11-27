"""Regresiones del análisis con información útil y datos todavía sin verificar."""

from datetime import date

import pytest

from reportes.contexto import AnalisisContextual, analizar_contexto, inferir_operacion
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad, Sugerencia
from reportes.registro import Reporte


_FACTURACION = (
    "El sistema de facturación no permite registrar nuevas ventas y muestra un "
    "error al guardar. Esto afecta a tres empleados, quienes no pueden completar "
    "las transacciones con los clientes."
)


def _reporte(descripcion: str) -> Reporte:
    return Reporte("REP-001", descripcion, date(2026, 11, 27), "Por identificar")


def test_facturacion_da_analisis_y_alta_provisional_antes_de_aclarar() -> None:
    reporte = _reporte(_FACTURACION)

    assert inferir_operacion(reporte.descripcion) == "Registrar nuevas ventas"
    assert analizar_contexto(reporte).sugerencia is None
    resultado = orientar_reporte(reporte)

    assert resultado.prioridad_provisional is Severidad.ALTA
    assert "bloqueada" in resultado.observacion
    assert "tres empleados" in resultado.observacion
    assert resultado.evidencia in reporte.descripcion
    assert "error al guardar" in resultado.evidencia
    assert "no pueden completar" in resultado.evidencia
    assert len(resultado.preguntas) == 1
    assert "otra vía" in resultado.preguntas[0]
    assert "soporte" in resultado.siguiente_paso.casefold()
    assert "si" in resultado.siguiente_paso.casefold()


@pytest.mark.parametrize(
    ("detalle", "esperada"),
    [
        ("Pueden registrar las ventas manualmente por otro sistema.", Severidad.MEDIA),
        (
            "Podemos registrar ventas en el sistema de respaldo autorizado.",
            Severidad.MEDIA,
        ),
        ("Existe una vía autorizada para registrar las ventas.", Severidad.MEDIA),
        ("No existe otra forma de continuar.", Severidad.ALTA),
        ("No hay una vía autorizada para registrar ventas.", Severidad.ALTA),
        ("No hay un canal autorizado para registrar ventas.", Severidad.ALTA),
    ],
)
def test_continuidad_aclarada_actualiza_prioridad_y_resuelve_la_duda(
    detalle: str, esperada: Severidad
) -> None:
    reporte = _reporte(f"{_FACTURACION} {detalle}")
    analisis = analizar_contexto(reporte)
    orientacion = orientar_reporte(reporte, analisis)

    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is esperada
    assert orientacion.prioridad_provisional is None
    assert not orientacion.preguntas
    assert orientacion.observacion
    assert orientacion.evidencia in reporte.descripcion
    assert orientacion.siguiente_paso


def test_bloqueo_hipotetico_no_eleva_la_prioridad() -> None:
    reporte = _reporte(
        "El sistema tuvo un aviso al guardar. Si tres empleados no pueden "
        "completar transacciones, revisaremos mañana."
    )

    resultado = orientar_reporte(reporte)

    assert resultado.prioridad_provisional is None
    assert resultado.observacion
    assert resultado.siguiente_paso


def test_reporte_vago_da_paso_util_sin_inventar_impacto() -> None:
    reporte = _reporte("Algo da error.")

    resultado = orientar_reporte(reporte)

    assert resultado.prioridad_provisional is None
    assert resultado.observacion
    assert resultado.evidencia == reporte.descripcion
    assert resultado.siguiente_paso
    assert resultado.preguntas


def test_utiliza_analisis_disponible_y_evidencia_sin_regenerar_preguntas() -> None:
    reporte = _reporte(
        "La exportación de nómina falla. Generamos el archivo por correo."
    )
    evidencia = "Generamos el archivo por correo."
    analisis = AnalisisContextual(
        "Exportación de nómina",
        Sugerencia(Severidad.MEDIA, "continuidad parcial", evidencia),
        "El proceso continúa con un archivo alternativo.",
    )

    resultado = orientar_reporte(reporte, analisis)

    assert resultado.observacion == analisis.impacto
    assert resultado.evidencia == evidencia
    assert resultado.siguiente_paso
    assert not resultado.preguntas


def test_una_via_seguida_de_una_condicion_no_se_da_por_disponible() -> None:
    reporte = _reporte(
        f"{_FACTURACION} Si existe una vía autorizada para registrar las ventas, "
        "podremos continuar."
    )
    analisis = analizar_contexto(reporte)

    assert analisis.sugerencia is None
    assert orientar_reporte(reporte, analisis).prioridad_provisional is Severidad.ALTA
