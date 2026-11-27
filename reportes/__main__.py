"""Consola local para registrar, evaluar y corregir reportes de errores."""

import argparse
from datetime import date
from pathlib import Path
import sqlite3
import sys

from .flujo import Evaluacion, corregir_severidad, evaluar_reporte
from .priorizacion import Severidad
from .registro import registrar_reporte


def _fecha_iso(valor: str) -> date:
    """Aceptar una fecha válida escrita exactamente como AAAA-MM-DD."""
    mensaje = "La fecha debe tener formato YYYY-MM-DD y ser válida"
    try:
        fecha = date.fromisoformat(valor)
    except ValueError as error:
        raise argparse.ArgumentTypeError(mensaje) from error
    if fecha.isoformat() != valor:
        raise argparse.ArgumentTypeError(mensaje)
    return fecha


def _crear_parser() -> argparse.ArgumentParser:
    """Definir comandos y argumentos de la interfaz local."""
    parser = argparse.ArgumentParser(
        description="Asistente local para reportes de errores",
    )
    parser.add_argument(
        "--bd",
        type=Path,
        default=Path("reportes.sqlite3"),
        help="Archivo SQLite persistente (su carpeta debe existir)",
    )
    comandos = parser.add_subparsers(dest="comando", required=True)

    registro = comandos.add_parser("registrar", help="Conservar un nuevo reporte")
    registro.add_argument("--descripcion", required=True, help="Descripción del error")
    registro.add_argument("--fecha", required=True, type=_fecha_iso, help="YYYY-MM-DD")
    registro.add_argument("--operacion", required=True, help="Operación afectada")

    evaluacion = comandos.add_parser("evaluar", help="Revisar sugerencia y decisión")
    evaluacion.add_argument("identificador", help="Por ejemplo, REP-001")

    correccion = comandos.add_parser("corregir", help="Guardar una decisión humana")
    correccion.add_argument("identificador", help="Por ejemplo, REP-001")
    correccion.add_argument(
        "--severidad",
        required=True,
        choices=[severidad.value for severidad in Severidad],
    )
    correccion.add_argument("--motivo", required=True, help="Motivo de la corrección")
    return parser


def _mostrar_evaluacion(evaluacion: Evaluacion) -> None:
    """Distinguir la sugerencia explicada de la decisión humana persistida."""
    print(f"Reporte: {evaluacion.reporte.identificador}")
    print(f"Descripción: {evaluacion.reporte.descripcion}")
    if evaluacion.sugerencia is None:
        print("Información insuficiente")
        print("Sin evidencia suficiente")
    else:
        print(f"Sugerencia: {evaluacion.sugerencia.severidad.value}")
        print(f"Regla: {evaluacion.sugerencia.regla}")
        print(f"Evidencia: {evaluacion.sugerencia.frase}")

    if evaluacion.decision is None:
        print("Decisión humana: pendiente")
    else:
        print(f"Decisión humana: {evaluacion.decision.severidad.value}")
        print(f"Motivo: {evaluacion.decision.motivo}")

    vigente = evaluacion.severidad_vigente
    print(f"Severidad vigente: {vigente.value if vigente is not None else 'pendiente'}")


def main(argumentos: list[str] | None = None) -> int:
    """Ejecutar un comando; devolver error sin traceback para entradas comunes."""
    opciones = _crear_parser().parse_args(argumentos)
    try:
        if opciones.comando == "registrar":
            reporte = registrar_reporte(
                opciones.bd, opciones.descripcion, opciones.fecha, opciones.operacion
            )
            print(f"Guardado {reporte.identificador}")
            print(f"Descripción: {reporte.descripcion}")
            print(f"Fecha: {reporte.fecha.isoformat()}")
            print(f"Operación: {reporte.operacion}")
        elif opciones.comando == "evaluar":
            _mostrar_evaluacion(evaluar_reporte(opciones.bd, opciones.identificador))
        else:
            evaluacion = corregir_severidad(
                opciones.bd,
                opciones.identificador,
                Severidad(opciones.severidad),
                opciones.motivo,
            )
            print(f"Decisión guardada para {opciones.identificador}")
            _mostrar_evaluacion(evaluacion)
    except sqlite3.Error as error:
        print(f"Error de almacenamiento: {error}", file=sys.stderr)
        return 1
    except (TypeError, ValueError, LookupError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
