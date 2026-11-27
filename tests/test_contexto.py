"""Pruebas de informes escritos con lenguaje cotidiano."""

from datetime import date

import pytest

from reportes.contexto import analizar_contexto, inferir_operacion
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad
from reportes.registro import Reporte


_REINICIO_BREVE = (
    "Al intentar reiniciar el celular, la pantalla quedó congelada y los botones "
    "dejaron de responder. Esto afecta a un empleado del área comercial, quien puede "
    "continuar parcialmente sus actividades desde el computador, pero no puede "
    "acceder a aplicaciones esenciales para su trabajo."
)
_REINICIO_EXTENSO = (
    "Al intentar reiniciar el celular debido a problemas de rendimiento y bloqueo "
    "de algunas aplicaciones, el dispositivo no respondió a la opción de reinicio. "
    "Se intentó realizar el procedimiento en varias ocasiones, pero la pantalla "
    "quedó congelada y los botones físicos dejaron de responder.\n\n"
    "La falla afecta directamente a un empleado del área comercial, quien utiliza "
    "el dispositivo para comunicarse con clientes, consultar información y gestionar "
    "solicitudes de servicio.\n\n"
    "Actualmente, el empleado puede continuar parcialmente sus actividades desde "
    "un computador, pero no tiene acceso a algunas aplicaciones y herramientas de "
    "autenticación que están vinculadas exclusivamente al celular.\n\n"
    "El inconveniente se presentó aproximadamente a las 10:30 a. m. y persiste "
    "hasta el momento. Se requiere soporte técnico para restablecer el "
    "funcionamiento del dispositivo sin perder la información almacenada."
)


def _reporte(descripcion: str, operacion: str = "Por identificar") -> Reporte:
    return Reporte("REP-009", descripcion, date(2026, 11, 27), operacion)


@pytest.mark.parametrize("descripcion", (_REINICIO_BREVE, _REINICIO_EXTENSO))
def test_reinicio_desde_texto_infiere_operacion_alcance_y_prioridad(
    descripcion: str,
) -> None:
    reporte = _reporte(descripcion, "reiniciar celular")
    analisis = analizar_contexto(reporte)
    assert (
        inferir_operacion(descripcion) == analisis.operacion == "Reinicio del celular"
    )
    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is Severidad.MEDIA
    assert analisis.sugerencia.frase in descripcion
    assert "un empleado" in analisis.sugerencia.frase
    assert "continuar parcialmente" in analisis.sugerencia.frase
    assert "computador" in analisis.sugerencia.frase
    assert analisis.impacto
    assert not orientar_reporte(reporte).preguntas


def test_la_operacion_se_extrae_fuera_del_catalogo_conocido() -> None:
    descripcion = (
        "Al intentar sincronizar el inventario regional, aparece un error. "
        "El operador puede terminar la tarea manualmente desde una hoja de cálculo."
    )
    analisis = analizar_contexto(_reporte(descripcion))
    assert analisis.operacion == "Sincronizar el inventario regional"
    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is Severidad.MEDIA
    assert analisis.sugerencia.frase in descripcion


def test_alternativa_hipotetica_o_contradicha_no_califica_como_media() -> None:
    caso = "Al intentar sincronizar el inventario, el programa se cierra."
    for alternativa in (
        "Tal vez el operador pueda terminar la tarea manualmente.",
        "El operador no puede terminar la tarea por otra vía.",
        "El operador puede terminar la tarea manualmente, pero ya no.",
        "El operador puede terminar la tarea manualmente si le asignan permisos.",
    ):
        analisis = analizar_contexto(_reporte(f"{caso} {alternativa}"))
        assert analisis.sugerencia is None


def test_bloqueo_general_sin_alternativa_en_otra_operacion_es_alta() -> None:
    descripcion = (
        "Al intentar emitir las facturas, aparece un error. "
        "Nadie puede trabajar. No existe otra forma de continuar."
    )
    analisis = analizar_contexto(_reporte(descripcion))
    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is Severidad.ALTA
    assert analisis.sugerencia.frase == (
        "Nadie puede trabajar. No existe otra forma de continuar."
    )


def test_se_conserva_ejemplo_original_con_operacion_inferida() -> None:
    descripcion = (
        "No se puede pagar en la aplicación, pero se puede completar el pedido "
        "por teléfono"
    )
    analisis = analizar_contexto(_reporte(descripcion))
    assert analisis.operacion == "Pago"
    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is Severidad.MEDIA
    assert analisis.sugerencia.frase == descripcion


def test_una_pregunta_para_dato_que_realmente_falta() -> None:
    descripcion = (
        "Al intentar reiniciar el celular, quedó congelado. "
        "La falla afecta a un empleado."
    )
    orientacion = orientar_reporte(_reporte(descripcion))
    assert orientacion.preguntas == (
        "¿La persona puede seguir trabajando por otra vía?",
    )


def test_operacion_inferida_excluye_el_codigo_de_error() -> None:
    assert inferir_operacion("Al iniciar Alisio sale E49.") == "Iniciar Alisio"
