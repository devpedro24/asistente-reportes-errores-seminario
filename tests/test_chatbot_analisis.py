"""Comprobar que el análisis del modelo usa hechos del reporte."""

from datetime import date
from pathlib import Path
import subprocess
from unittest.mock import Mock

import pytest

from reportes import chatbot
from reportes.priorizacion import Severidad
from reportes.registro import Reporte


@pytest.fixture
def modelo_instalado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    carpeta = tmp_path / "AsistenteReportes" / "modelo"
    carpeta.mkdir(parents=True)
    (carpeta / "llama-completion.exe").touch()
    (carpeta / "qwen2.5-1.5b-instruct-q4_k_m.gguf").touch()


def test_modelo_analiza_una_operacion_fuera_del_catalogo(
    modelo_instalado: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidencia = "El turno puede emitir guías desde otra oficina, pero con demoras."
    reporte = Reporte(
        "REP-001",
        "Al emitir guías de despacho se detuvo la impresora. " + evidencia,
        date(2026, 11, 27),
        "Por identificar",
    )

    def responder(argumentos: list[str], **_opciones: object) -> object:
        assert all("guías de despacho" not in argumento for argumento in argumentos)
        gramatica = Path(argumentos[argumentos.index("--grammar-file") + 1])
        assert "guías de despacho" in gramatica.read_text(encoding="utf-8")
        prompt = Path(argumentos[argumentos.index("-f") + 1]).read_text(
            encoding="utf-8"
        )
        assert evidencia in prompt
        return subprocess.CompletedProcess(
            argumentos, 0, '["emitir guías de despacho","Media",2] [end of text]'
        )

    monkeypatch.setattr(chatbot.subprocess, "run", responder)
    analisis = chatbot.analizar_chatbot(reporte)
    assert analisis is not None
    assert analisis.operacion == "Emitir guías de despacho"
    assert analisis.sugerencia is not None
    assert analisis.sugerencia.severidad is Severidad.MEDIA
    assert analisis.sugerencia.frase == evidencia
    assert analisis.impacto == evidencia


@pytest.mark.parametrize(
    "salida",
    [
        '["enviar correos","Alta",1]',
        '["enviar correos","Media",1]',
        '["enviar correos","Baja",1]',
        '["enviar correos","Alta",99]',
        '["enviar correos","Alta",true]',
        '["reparar servidores","Alta",1]',
    ],
)
def test_modelo_descarta_prioridad_sin_hechos_que_la_sustenten(
    modelo_instalado: None, monkeypatch: pytest.MonkeyPatch, salida: str
) -> None:
    reporte = Reporte(
        "REP-001", "No pude enviar correos.", date(2026, 11, 27), "Por identificar"
    )
    respuesta = Mock(return_value=subprocess.CompletedProcess([], 0, salida))
    monkeypatch.setattr(chatbot.subprocess, "run", respuesta)
    analisis = chatbot.analizar_chatbot(reporte)
    assert analisis is None or analisis.sugerencia is None


def test_modelo_no_repite_como_operacion_texto_agregado_a_su_respuesta(
    modelo_instalado: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    reporte = Reporte(
        "REP-001", "Algo dejó de funcionar.", date(2026, 11, 27), "Por identificar"
    )
    respuesta = Mock(
        return_value=subprocess.CompletedProcess(
            [], 0, '["reiniciar router","Media",1]'
        )
    )
    monkeypatch.setattr(chatbot.subprocess, "run", respuesta)
    assert chatbot.analizar_chatbot(reporte) is None


def test_modelo_distingue_informacion_pendiente_de_un_fallo_de_ejecucion(
    modelo_instalado: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    reporte = Reporte(
        "REP-001", "Algo da error.", date(2026, 11, 27), "Por identificar"
    )
    respuesta = Mock(
        return_value=subprocess.CompletedProcess(
            [], 0, '["Algo da error.","Pendiente",0]'
        )
    )
    monkeypatch.setattr(chatbot.subprocess, "run", respuesta)
    analisis = chatbot.analizar_chatbot(reporte)
    assert analisis is not None
    assert analisis.operacion == "Por identificar"
    assert analisis.sugerencia is None

    respuesta.side_effect = subprocess.TimeoutExpired("llama", 10)
    assert chatbot.analizar_chatbot(reporte) is None
