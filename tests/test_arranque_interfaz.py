"""Probar la ruta que usa el arranque gráfico sin abrir ventanas."""

from pathlib import Path
from unittest.mock import Mock

import pytest

import interfaz
from reportes.formulario import FormularioReportes


@pytest.fixture
def arranque(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock]:
    crear_ventana = Mock()
    presentar_formulario = Mock()
    monkeypatch.setattr(interfaz.tk, "Tk", crear_ventana)
    monkeypatch.setattr(interfaz, "VentanaReportes", presentar_formulario)
    return crear_ventana, presentar_formulario


def test_base_predeterminada_persiste_desde_otra_carpeta(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arranque: tuple[Mock, Mock],
) -> None:
    perfil = tmp_path / "Perfil local"
    inicio = tmp_path / "Carpeta de inicio"
    (inicio / "reportes.sqlite3").mkdir(parents=True)
    monkeypatch.setenv("LOCALAPPDATA", str(perfil))
    monkeypatch.chdir(inicio)
    _, presentar_formulario = arranque

    interfaz.main([])
    ruta = presentar_formulario.call_args.args[1]
    formulario = FormularioReportes(ruta)
    guardado = formulario.registrar("La página tarda", "2026-11-27", "consulta")

    monkeypatch.chdir(tmp_path)
    interfaz.main([])
    segunda_ruta = presentar_formulario.call_args.args[1]
    assert segunda_ruta == ruta == perfil / "AsistenteReportes" / "reportes.sqlite3"
    assert FormularioReportes(segunda_ruta).consultar("REP-001") == guardado


def test_base_explicita_conserva_el_destino_elegido(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arranque: tuple[Mock, Mock],
) -> None:
    monkeypatch.chdir(tmp_path)
    perfil = tmp_path / "Perfil local"
    monkeypatch.setenv("LOCALAPPDATA", str(perfil))
    _, presentar_formulario = arranque

    interfaz.main(["--bd", "otra base.sqlite3"])

    assert presentar_formulario.call_args.args[1] == tmp_path / "otra base.sqlite3"
    assert not perfil.exists()


def test_error_al_preparar_base_predeterminada_muestra_aviso(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arranque: tuple[Mock, Mock],
) -> None:
    perfil = tmp_path / "perfil-bloqueado"
    perfil.touch()
    monkeypatch.setenv("LOCALAPPDATA", str(perfil))
    mostrar_error = Mock()
    monkeypatch.setattr(interfaz.messagebox, "showerror", mostrar_error)
    crear_ventana, presentar_formulario = arranque
    ventana = crear_ventana.return_value

    interfaz.main([])

    mostrar_error.assert_called_once()
    assert str(perfil) in mostrar_error.call_args.args[1]
    presentar_formulario.assert_not_called()
    ventana.mainloop.assert_not_called()
    ventana.destroy.assert_called_once()
