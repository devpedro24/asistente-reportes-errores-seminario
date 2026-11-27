"""Contratos HU-05, HU-06 y lote sintético de referencia RNF-01."""

from datetime import date
from time import perf_counter

import pytest

from reportes import Reporte
from reportes.priorizacion import Severidad, Sugerencia, sugerir_severidad


def reporte(descripcion: str, operacion: str) -> Reporte:
    """Preparar un reporte ficticio con los datos ya registrados."""
    return Reporte("REP-004", descripcion, date(2026, 10, 24), operacion)


def test_hu05_y_hu06_muestran_la_regla_y_frase_que_explican_alta() -> None:
    texto = "No se puede confirmar ningún pedido"
    incidente = reporte(texto, "confirmación")
    assert sugerir_severidad(incidente) == Sugerencia(
        Severidad.ALTA, "operación esencial bloqueada", texto
    )


def test_la_frase_es_literal_y_no_incluye_una_introduccion_neutra() -> None:
    frase = "NO se puede PAGAR ningún pedido."
    incidente = reporte(f"Reporte de ejemplo. {frase} Se avisó a soporte.", "pago")
    sugerencia = sugerir_severidad(incidente)
    assert sugerencia is not None
    assert sugerencia.severidad is Severidad.ALTA
    assert sugerencia.frase == frase


@pytest.mark.parametrize(
    ("descripcion", "operacion"),
    [
        ("No funciona", "pedidos"),
        ("Hay un problema", "pago"),
        ("El pago funciona con normalidad", "pago"),
        ("Tal vez exista otra vía para terminar", "pedidos"),
        ("No se sabe si se puede completar el pedido por correo", "pedidos"),
        ("No hay un problema visual", "pedidos"),
    ],
)
def test_se_abstiene_si_no_hay_una_frase_que_sostenga_la_severidad(
    descripcion: str, operacion: str
) -> None:
    assert sugerir_severidad(reporte(descripcion, operacion)) is None


def test_una_alternativa_negada_no_rebaja_un_bloqueo_esencial() -> None:
    incidente = reporte(
        "No se puede pagar en la aplicación. Tampoco se puede pagar por teléfono.",
        "pago",
    )
    sugerencia = sugerir_severidad(incidente)
    assert sugerencia is not None
    assert sugerencia.severidad is Severidad.ALTA
    assert sugerencia.frase == "No se puede pagar en la aplicación."


def test_lote_sintetico_rnf01() -> None:
    """Comparar con etiquetas fijadas por las reglas de la propuesta y de Semana 3."""
    referencias = [
        ("No se puede confirmar ningún pedido", "confirmación", Severidad.ALTA),
        ("No deja pagar el pedido", "pago", Severidad.ALTA),
        ("No se confirma el pedido", "confirmación", Severidad.ALTA),
        ("El pago falla en todos los pedidos", "pago", Severidad.ALTA),
        ("Se exponen datos de clientes en pantalla", "consulta", Severidad.ALTA),
        (
            "No se puede pagar desde la app, pero se puede completar "
            "el pedido por teléfono",
            "pago",
            Severidad.MEDIA,
        ),
        ("Se puede terminar el pedido por otra vía", "pedidos", Severidad.MEDIA),
        ("Se pudo confirmar el pedido por correo", "confirmación", Severidad.MEDIA),
        ("Es posible completar la compra por teléfono", "pedidos", Severidad.MEDIA),
        ("Logramos completar el pedido desde la web", "pedidos", Severidad.MEDIA),
        ("La fecha se ve desalineada en el celular", "vista", Severidad.BAJA),
        ("Solo es un problema visual en el resumen", "vista", Severidad.BAJA),
        ("El texto queda cortado en la pantalla", "vista", Severidad.BAJA),
        ("El color del botón de pago se ve mal", "pago", Severidad.BAJA),
        ("La imagen se ve pixelada en el catálogo", "catálogo", Severidad.BAJA),
    ]
    aciertos = 0
    for descripcion, operacion, severidad in referencias:
        resultado = sugerir_severidad(reporte(descripcion, operacion))
        aciertos += resultado is not None and resultado.severidad is severidad
        if resultado is not None:
            assert resultado.frase in descripcion
            assert resultado.regla

    print(f"RNF-01: {aciertos}/15 coincidencias")
    assert aciertos >= 12, f"Solo acertó {aciertos} de 15 reportes de referencia"


def test_el_bloqueo_generico_requiere_una_operacion_esencial_identificada() -> None:
    frase = "No funciona"
    assert sugerir_severidad(reporte(frase, "pedidos")) is None
    assert sugerir_severidad(reporte(frase, "pago")) == Sugerencia(
        Severidad.ALTA, "operación esencial bloqueada", frase
    )


def test_fallar_en_la_pantalla_de_pago_no_prueba_que_pagar_este_bloqueado() -> None:
    frase = "No se puede ampliar el texto en la pantalla de pago."
    assert sugerir_severidad(reporte(frase, "pago")) is None


@pytest.mark.parametrize(
    "segunda_frase",
    [
        "Se puede completar el perfil por web.",
        "Se puede pagar por otro canal.",
    ],
)
def test_una_alternativa_para_otra_operacion_no_reduce_la_severidad(
    segunda_frase: str,
) -> None:
    bloqueo = "No se puede confirmar ningún pedido."
    incidente = reporte(f"{bloqueo} {segunda_frase}", "confirmación")
    assert sugerir_severidad(incidente) == Sugerencia(
        Severidad.ALTA, "operación esencial bloqueada", bloqueo
    )


def test_ignora_una_afirmacion_de_bloqueo_que_el_reporte_niega() -> None:
    visual = "Solo es un problema visual."
    incidente = reporte(f"No es cierto que el pago falla. {visual}", "pago")
    assert sugerir_severidad(incidente) == Sugerencia(
        Severidad.BAJA, "impacto solo visual", visual
    )


def test_responde_dentro_del_limite_rnf03() -> None:
    frase = "No se puede confirmar ningún pedido."
    relleno = "Detalle " * (500 - len(frase.split()))
    incidente = reporte(frase + " " + relleno, "confirmación")
    assert len(incidente.descripcion.split()) == 500

    duraciones = []
    for _ in range(15):
        inicio = perf_counter()
        resultado = sugerir_severidad(incidente)
        duraciones.append(perf_counter() - inicio)
        assert resultado == Sugerencia(
            Severidad.ALTA, "operación esencial bloqueada", frase
        )
    print(f"RNF-03: 15 mediciones, máximo {max(duraciones):.6f} segundos")
    assert max(duraciones) <= 5
