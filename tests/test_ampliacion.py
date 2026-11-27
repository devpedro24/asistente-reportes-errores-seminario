"""Ampliar un reporte existente y reevaluar sin crear un duplicado."""

from pathlib import Path

import pytest

from reportes.formulario import FormularioReportes
from reportes.priorizacion import Severidad


def test_ampliar_incidente_de_acceso_da_prioridad_sin_decision_humana(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    formulario = FormularioReportes(ruta)
    original = formulario.registrar(
        "No pude recuperar la contraseña", "2026-11-27", "contraseña"
    )
    assert original.severidad_vigente is None

    detalle = "Nadie puede iniciar sesión y no hay otra forma de acceder."
    ampliado = formulario.ampliar(original.reporte.identificador, detalle)

    assert ampliado.reporte.identificador == original.reporte.identificador == "REP-001"
    assert (
        ampliado.reporte.descripcion == f"{original.reporte.descripcion}\n\n{detalle}"
    )
    assert ampliado.severidad_vigente is Severidad.ALTA
    assert ampliado.decision is None
    assert FormularioReportes(ruta).consultar("REP-001") == ampliado

    siguiente = formulario.registrar(
        "El texto queda cortado en la pantalla", "2026-11-27", "vista"
    )
    assert siguiente.reporte.identificador == "REP-002"


def test_ampliar_valida_seleccion_y_conserva_revision_existente(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    original = formulario.registrar("No se puede pagar en la app", "2026-11-27", "pago")
    corregido = formulario.corregir(
        original.reporte.identificador, "Media", "Hay soporte telefónico."
    )
    with pytest.raises(ValueError, match="Consulta"):
        formulario.ampliar("REP-002", "Detalle de otro caso")
    with pytest.raises(ValueError, match="detalle"):
        formulario.ampliar(original.reporte.identificador, "   ")

    ampliado = formulario.ampliar(original.reporte.identificador, "Falla desde las 8.")
    assert ampliado.sugerencia == original.sugerencia
    assert ampliado.decision == corregido.decision
    assert ampliado.reporte.descripcion.endswith("Falla desde las 8.")
