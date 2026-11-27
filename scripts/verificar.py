"""Ejecutar las mismas comprobaciones en el equipo local y en GitHub Actions."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys


RAIZ = Path(__file__).resolve().parents[1]
SALIDAS = RAIZ / "artifacts"
UMBRAL_COBERTURA = 90


def ejecutar(nombre: str, argumentos: list[str]) -> None:
    """Guardar la salida y detener la verificación si una herramienta falla."""
    comando = [sys.executable, "-m", *argumentos]
    print(f"\n== {nombre} ==", flush=True)
    # Comando fijo de este archivo; no se usa shell ni se aceptan argumentos externos.
    resultado = subprocess.run(  # noqa: S603
        comando,
        cwd=RAIZ,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    salida = resultado.stdout
    (SALIDAS / f"{nombre}.txt").write_text(salida, encoding="utf-8")
    print(salida, end="" if salida.endswith("\n") else "\n", flush=True)
    if resultado.returncode:
        raise SystemExit(resultado.returncode)


def main() -> None:
    """Comprobar dependencias, código, pruebas, cobertura y avisos conocidos."""
    SALIDAS.mkdir(exist_ok=True)
    ejecutar("01_dependencias", ["pip", "check"])
    ejecutar("02_ruff", ["ruff", "check", "."])
    ejecutar("00_cobertura_limpia", ["coverage", "erase"])
    ejecutar("03_pruebas", ["coverage", "run", "-m", "pytest", "-v"])
    ejecutar("03_cobertura_procesos", ["coverage", "combine"])
    ejecutar(
        "04_cobertura",
        ["coverage", "report", "--show-missing", f"--fail-under={UMBRAL_COBERTURA}"],
    )
    ejecutar("05_cobertura_xml", ["coverage", "xml", "-o", "artifacts/coverage.xml"])
    with TemporaryDirectory(prefix="priorizacion-auditoria-") as cache:
        ejecutar(
            "06_auditoria",
            [
                "pip_audit",
                "-r",
                "requirements-dev.txt",
                "--cache-dir",
                cache,
                "--progress-spinner",
                "off",
            ],
        )
    print("\nVerificación completa: todas las comprobaciones pasaron.", flush=True)


if __name__ == "__main__":
    main()
