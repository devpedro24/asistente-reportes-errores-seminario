"""Comprobaciones de orientación e impacto de incidentes de acceso."""

from datetime import date

import pytest

from reportes import Reporte
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad, sugerir_severidad


def _reporte(descripcion: str, operacion: str = "contraseña") -> Reporte:
    return Reporte("REP-006", descripcion, date(2026, 11, 27), operacion)


def test_un_fallo_al_recuperar_contrasena_recibe_preguntas_concretas() -> None:
    reporte = _reporte("No pude recuperar la contraseña")
    assert sugerir_severidad(reporte) is None

    orientacion = orientar_reporte(reporte)
    assert "recuperación de la contraseña" in orientacion.observacion.lower()
    assert any("iniciar sesión" in pregunta for pregunta in orientacion.preguntas)
    assert any("otras personas" in pregunta for pregunta in orientacion.preguntas)
    assert any("otra" in pregunta for pregunta in orientacion.preguntas)


def test_un_incidente_generico_tiene_siguiente_paso() -> None:
    orientacion = orientar_reporte(_reporte("No funciona", "pedidos"))
    assert orientacion.observacion
    assert any("qué" in pregunta.lower() for pregunta in orientacion.preguntas)
    assert all(pregunta.endswith("?") for pregunta in orientacion.preguntas)


def test_una_recuperacion_de_cuenta_no_se_presenta_como_contrasena() -> None:
    reporte = _reporte("No pude recuperar mi cuenta.", "acceso")
    orientacion = orientar_reporte(reporte)
    assert "contraseña" not in orientacion.observacion


def test_bloqueo_de_acceso_generalizado_sin_alternativa_es_alta() -> None:
    evidencia = "Varias personas no pueden iniciar sesión. No hay otra forma de entrar."
    reporte = _reporte(f"Desde esta mañana. {evidencia}", "inicio de sesión")

    sugerencia = sugerir_severidad(reporte)
    assert sugerencia is not None
    assert sugerencia.severidad is Severidad.ALTA
    assert sugerencia.frase == evidencia


def test_alternativa_disponible_para_recuperar_acceso_es_media() -> None:
    evidencia = "Pude entrar por el navegador."
    reporte = _reporte(f"No pude recuperar la contraseña. {evidencia}")

    sugerencia = sugerir_severidad(reporte)
    assert sugerencia is not None
    assert sugerencia.severidad is Severidad.MEDIA
    assert sugerencia.frase == evidencia


@pytest.mark.parametrize(
    "descripcion",
    [
        "Nadie puede iniciar sesión.",  # Falta saber si hay una alternativa.
        "No pude recuperar la contraseña. Tal vez pueda entrar por el navegador.",
        "No pude recuperar la contraseña. No puedo entrar por el navegador.",
        "No pude recuperar la contraseña. Puedo entrar por el navegador, quizá.",
        "No pude recuperar la contraseña. Pude entrar por navegador, pero ya no.",
        "Nadie puede iniciar sesión. No hay otra forma de entrar. Pude entrar por web.",
        "No puedo iniciar sesión. No hay otra forma de entrar.",  # Falta alcance.
        "No pude recuperar la contraseña. Mi hermana sí pudo entrar por navegador.",
        "No pude recuperar la contraseña. Se puede completar el pedido por teléfono.",
        "Varias personas no pueden iniciar sesión. No hay otra forma de pagar.",
    ],
)
def test_no_inventa_el_alcance_o_una_alternativa_de_acceso(descripcion: str) -> None:
    assert sugerir_severidad(_reporte(descripcion)) is None
