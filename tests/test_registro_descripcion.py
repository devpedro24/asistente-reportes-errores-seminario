"""Aceptar una descripción única y reutilizar los hechos del reporte."""

from datetime import date
from pathlib import Path

import pytest

from reportes.formulario import FormularioReportes
from reportes.priorizacion import Severidad


CELULAR_BREVE = (
    "Al intentar reiniciar el celular, la pantalla quedó congelada y los botones "
    "dejaron de responder. Esto afecta a un empleado del área comercial, quien puede "
    "continuar parcialmente sus actividades desde el computador, pero no puede acceder "
    "a aplicaciones esenciales para su trabajo."
)
CELULAR_DETALLADO = (
    "Al intentar reiniciar el celular debido a problemas de rendimiento y bloqueo de "
    "algunas aplicaciones, el dispositivo no respondió a la opción de reinicio. Se "
    "intentó realizar el procedimiento en varias ocasiones, pero la pantalla quedó "
    "congelada y los botones físicos dejaron de responder.\n\n"
    "La falla afecta directamente a un empleado del área comercial, quien utiliza el "
    "dispositivo para comunicarse con clientes, consultar información y gestionar "
    "solicitudes de servicio.\n\n"
    "Actualmente, el empleado puede continuar parcialmente sus actividades desde un "
    "computador, pero no tiene acceso a algunas aplicaciones y herramientas de "
    "autenticación que están vinculadas exclusivamente al celular.\n\n"
    "El inconveniente se presentó aproximadamente a las 10:30 a. m. y persiste hasta "
    "el momento. Se requiere soporte técnico para restablecer el funcionamiento del "
    "dispositivo sin perder la información almacenada."
)


@pytest.mark.parametrize("descripcion", [CELULAR_BREVE, CELULAR_DETALLADO])
def test_descripcion_del_celular_es_suficiente_para_operacion_y_prioridad(
    tmp_path: Path, descripcion: str
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    inicial = FormularioReportes(ruta).registrar(descripcion)

    assert inicial.reporte.fecha == date.today()
    assert inicial.reporte.operacion == "Reinicio del celular"
    assert inicial.reporte.descripcion == descripcion
    assert inicial.sugerencia is not None
    assert inicial.severidad_vigente is Severidad.MEDIA
    assert inicial.decision is None
    assert inicial.sugerencia.frase in descripcion
    assert "computador" in inicial.sugerencia.frase
    assert FormularioReportes(ruta).consultar(inicial.reporte.identificador) == inicial


def test_descripcion_vacia_no_crea_un_reporte(tmp_path: Path) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    with pytest.raises(ValueError, match="Falta la descripción"):
        FormularioReportes(ruta).registrar(" ")
    assert not ruta.exists()


def test_texto_nuevo_conserva_prioridad_del_ejemplo_de_pago(tmp_path: Path) -> None:
    formulario = FormularioReportes(tmp_path / "reportes.sqlite3")
    evaluado = formulario.registrar(
        "No se puede pagar en la aplicación, pero se puede completar el pedido "
        "por teléfono"
    )
    assert "pago" in evaluado.reporte.operacion.casefold()
    assert evaluado.severidad_vigente is Severidad.MEDIA
