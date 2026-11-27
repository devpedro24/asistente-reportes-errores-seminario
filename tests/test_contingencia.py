"""Recomendaciones de continuidad según la operación y la vía disponible."""

from datetime import date

from reportes.contexto import analizar_contexto
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad
from reportes.registro import Reporte


_FACTURACION = (
    "El sistema de facturación no permite registrar nuevas ventas y muestra un "
    "error al guardar. Esto afecta a tres empleados, quienes no pueden completar "
    "las transacciones con los clientes."
)


def _reporte(texto: str) -> Reporte:
    return Reporte("REP-001", texto, date(2026, 11, 27), "Por identificar")


def test_facturacion_propone_ambas_acciones_cuando_la_via_no_esta_confirmada() -> None:
    reporte = _reporte(_FACTURACION)
    resultado = orientar_reporte(reporte)
    medida = resultado.mientras_se_revisa

    assert resultado.prioridad_provisional is Severidad.ALTA
    assert "soporte" in resultado.siguiente_paso
    assert medida.index("Verifica") < medida.index("Si hay un canal autorizado")
    assert "cada venta una sola vez" in medida
    assert "pendientes" in medida and "demora" in medida
    assert "antes de reintentar" in medida


def test_facturacion_aprovecha_el_sistema_autorizado_que_indica_el_reporte() -> None:
    reporte = _reporte(
        _FACTURACION + " Pueden registrar las ventas por otro sistema autorizado."
    )
    resultado = orientar_reporte(reporte, analizar_contexto(reporte))
    medida = resultado.mientras_se_revisa

    assert resultado.prioridad_provisional is None
    assert "otro sistema autorizado indicado" in medida
    assert "cada venta una sola vez" in medida
    assert "antes de reintentar" in medida


def test_facturacion_con_via_descartada_propone_seguimiento_de_pendientes() -> None:
    reporte = _reporte(
        _FACTURACION + " No hay un canal autorizado para registrar ventas."
    )
    resultado = orientar_reporte(reporte)
    medida = resultado.mientras_se_revisa

    assert "pendientes" in medida and "demora" in medida
    assert "antes de reintentar" in medida
    assert "usa" not in medida.casefold()
    assert "si hay un canal" not in medida.casefold()


def test_pago_revisa_el_cobro_y_usa_el_canal_mencionado_para_el_pedido() -> None:
    reporte = _reporte(
        "No se puede pagar en la aplicación, pero se puede completar el pedido "
        "por teléfono."
    )
    medida = orientar_reporte(reporte).mientras_se_revisa

    assert "canal telefónico" in medida and "autorizado" in medida
    assert "estado del cobro" in medida
    assert "registrar una venta" not in medida


def test_acceso_y_celular_reciben_medidas_distintas() -> None:
    acceso = orientar_reporte(
        _reporte("No pude recuperar la contraseña.")
    ).mientras_se_revisa
    celular = orientar_reporte(
        _reporte(
            "Al intentar reiniciar el celular, la pantalla quedó congelada. Un "
            "empleado puede continuar parcialmente desde el computador."
        )
    ).mientras_se_revisa

    assert "recuperación oficial" in acceso
    assert "computador indicado" in celular
    assert "autorizado" in celular


def test_reporte_vago_da_una_medida_sin_suponer_una_via_disponible() -> None:
    resultado = orientar_reporte(_reporte("Algo da error."))

    assert resultado.prioridad_provisional is None
    assert resultado.mientras_se_revisa
    assert "si" in resultado.mientras_se_revisa.casefold()


def test_facturacion_aprovecha_el_sistema_de_respaldo_autorizado() -> None:
    reporte = _reporte(
        _FACTURACION + " Podemos registrar ventas en el sistema de respaldo autorizado."
    )

    assert (
        "Usa el sistema de respaldo autorizado"
        in orientar_reporte(reporte).mientras_se_revisa
    )


def test_falla_visual_permite_continuar_la_operacion_verificable() -> None:
    reporte = _reporte("La fecha se ve desalineada en el celular.")

    assert (
        "Continúa la operación normal" in orientar_reporte(reporte).mientras_se_revisa
    )
