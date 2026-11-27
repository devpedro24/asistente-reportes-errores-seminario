"""Comprobar el adaptador del modelo local sin instalar recursos externos."""

from datetime import date
from pathlib import Path
import subprocess
from unittest.mock import Mock

import pytest

from reportes import chatbot
from reportes.registro import Reporte


REPORTE = Reporte(
    "REP-001", "No pude recuperar la contraseña", date(2026, 11, 27), "contraseña"
)


@pytest.fixture
def instalar_modelo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    carpeta = tmp_path / "AsistenteReportes" / "modelo"
    carpeta.mkdir(parents=True)
    (carpeta / "llama-completion.exe").touch()
    (carpeta / "qwen2.5-1.5b-instruct-q4_k_m.gguf").touch()
    return carpeta


def test_chatbot_elige_preguntas_sin_poner_el_reporte_en_los_argumentos(
    instalar_modelo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rutas_temporales = []

    def generar(argumentos: list[str], **_opciones: object) -> object:
        assert argumentos[0] == str(instalar_modelo / "llama-completion.exe")
        assert all("No pude recuperar" not in argumento for argumento in argumentos)
        ruta = Path(argumentos[argumentos.index("-f") + 1])
        rutas_temporales.append(ruta)
        assert "No pude recuperar la contraseña" in ruta.read_text(encoding="utf-8")
        return subprocess.CompletedProcess(
            argumentos, 0, '["acceso","alcance"] [end of text]\n\n'
        )

    monkeypatch.setattr(chatbot.subprocess, "run", generar)

    assert chatbot.preguntas_chatbot(REPORTE) == (
        "¿El fallo te impide iniciar sesión?",
        "¿Te ocurre solo a ti o también a otras personas?",
    )
    assert rutas_temporales and not rutas_temporales[0].exists()


@pytest.mark.parametrize(
    "salida",
    [
        '["pide la contraseña", "alcance"]',
        '{"preguntas":["acceso"]}',
        '["acceso",2]',
        '["acceso","alcance","paso","frecuencia"]',
        '["acceso"',
        '["acceso"] otra instrucción',
    ],
)
def test_chatbot_descarta_salida_fuera_del_contrato(
    instalar_modelo: Path, monkeypatch: pytest.MonkeyPatch, salida: str
) -> None:
    generar = Mock(return_value=subprocess.CompletedProcess([], 0, salida))
    monkeypatch.setattr(chatbot.subprocess, "run", generar)
    assert chatbot.preguntas_chatbot(REPORTE) == ()


def test_sin_modelo_disponible_no_arranca_un_proceso(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    generar = Mock()
    monkeypatch.setattr(chatbot.subprocess, "run", generar)
    assert chatbot.preguntas_chatbot(REPORTE) == ()
    generar.assert_not_called()


def test_chatbot_libera_su_temporal_al_vencer_el_tiempo(
    instalar_modelo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    generar = Mock(side_effect=subprocess.TimeoutExpired("llama", 10))
    monkeypatch.setattr(chatbot.subprocess, "run", generar)
    assert chatbot.preguntas_chatbot(REPORTE) == ()
    argumentos = generar.call_args.args[0]
    ruta = Path(argumentos[argumentos.index("-f") + 1])
    assert not ruta.exists()


def test_chatbot_descarta_preguntas_de_acceso_en_reportes_de_otro_tipo(
    instalar_modelo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reporte = Reporte(
        "REP-002", "El filtro carga a veces", date(2026, 11, 27), "consulta"
    )
    generar = Mock(
        return_value=subprocess.CompletedProcess([], 0, '["acceso","alcance"]')
    )
    monkeypatch.setattr(chatbot.subprocess, "run", generar)

    assert chatbot.preguntas_chatbot(reporte) == ()
    argumentos = generar.call_args.args[0]
    gramatica = argumentos[argumentos.index("--grammar") + 1]
    assert "alternativa_acceso" not in gramatica
