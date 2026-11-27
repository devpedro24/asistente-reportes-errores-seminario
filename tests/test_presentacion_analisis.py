"""Validar el análisis y la navegación de la ventana sin abrirla."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from interfaz import VentanaReportes
from reportes.formulario import FormularioReportes


def _resultado_visible(base: Path, descripcion: str) -> str:
    formulario = FormularioReportes(base)
    evaluacion = formulario.registrar(descripcion)
    vista = SimpleNamespace(
        identificador=Mock(),
        boton_ampliar=Mock(),
        resultado=Mock(),
        motivo=Mock(),
        severidad=Mock(),
        aviso_correccion=Mock(),
        _cancelar_analisis=Mock(),
        _habilitar_correccion=Mock(),
    )

    VentanaReportes._mostrar_evaluacion(vista, evaluacion, consultar_modelo=False)

    return "".join(llamada.args[1] for llamada in vista.resultado.insert.call_args_list)


def test_facturacion_presenta_el_impacto_y_una_accion_antes_de_preguntar(
    tmp_path: Path,
) -> None:
    texto = (
        "El sistema de facturación no permite registrar nuevas ventas y muestra un "
        "error al guardar. Esto afecta a tres empleados, quienes no pueden completar "
        "las transacciones con los clientes."
    )

    resultado = _resultado_visible(tmp_path / "reportes.sqlite3", texto)

    assert "Registrar nuevas ventas\n" in resultado
    assert "Prioridad provisional · Alta" in resultado
    assert "tres empleados" in resultado
    assert resultado.index("Siguiente paso") < resultado.index("Por confirmar")
    assert "otra vía" in resultado


def test_analisis_resuelto_muestra_evidencia_con_texto_para_soporte(
    tmp_path: Path,
) -> None:
    texto = "No se puede pagar, pero se puede completar el pedido por teléfono"

    resultado = _resultado_visible(tmp_path / "reportes.sqlite3", texto)

    assert "Prioridad automática · Media" in resultado
    assert "Evidencia" in resultado
    assert "Siguiente paso" in resultado
    assert "Reglas locales" not in resultado


def test_abrir_desde_bandeja_lleva_el_reporte_a_la_pestana_de_analisis() -> None:
    vista = SimpleNamespace(
        _pestanas=Mock(),
        _panel_analisis=Mock(),
        identificador=Mock(),
        _consultar=Mock(),
    )

    VentanaReportes._abrir_desde_bandeja(vista, "REP-007")

    vista._pestanas.select.assert_called_once_with(vista._panel_analisis)
    vista.identificador.set.assert_called_once_with("REP-007")
    vista._consultar.assert_called_once_with()


def test_facturacion_muestra_medida_temporal_separada_del_escalamiento(
    tmp_path: Path,
) -> None:
    texto = (
        "El sistema de facturación no permite registrar nuevas ventas y muestra un "
        "error al guardar. Esto afecta a tres empleados, quienes no pueden completar "
        "las transacciones con los clientes."
    )

    resultado = _resultado_visible(tmp_path / "reportes.sqlite3", texto)

    assert resultado.index("Siguiente paso") < resultado.index("Mientras se revisa")
    assert resultado.index("Mientras se revisa") < resultado.index("Por confirmar")
    medidas = resultado.split("Mientras se revisa", 1)[1].split("Por confirmar", 1)[0]
    assert "autoriza" in medidas.casefold()
    assert "pendiente" in medidas.casefold()
    assert "venta" in medidas.casefold()
