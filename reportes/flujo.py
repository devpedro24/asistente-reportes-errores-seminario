"""Evaluación de reportes y corrección humana conservada en SQLite."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
import sqlite3

from .priorizacion import Severidad, Sugerencia, sugerir_severidad
from .registro import Reporte


@dataclass(frozen=True)
class DecisionSoporte:
    """Severidad elegida por soporte y motivo que justifica la corrección."""

    severidad: Severidad
    motivo: str


@dataclass(frozen=True)
class Evaluacion:
    """Reporte, sugerencia original y eventual decisión de soporte."""

    reporte: Reporte
    sugerencia: Sugerencia | None
    decision: DecisionSoporte | None

    @property
    def severidad_vigente(self) -> Severidad | None:
        """Usar la decisión humana si existe; en otro caso, la sugerencia."""
        if self.decision is not None:
            return self.decision.severidad
        if self.sugerencia is not None:
            return self.sugerencia.severidad
        return None


def _numero_reporte(identificador: str) -> int:
    """Obtener la clave de REP-001 y siguientes sin formar SQL con el texto."""
    coincidencia = (
        re.fullmatch(r"REP-([0-9]+)", identificador)
        if isinstance(identificador, str)
        else None
    )
    if coincidencia is None:
        raise LookupError("Reporte no encontrado")
    try:
        numero = int(coincidencia.group(1))
    except ValueError as error:
        raise LookupError("Reporte no encontrado") from error
    if not 1 <= numero <= 2**63 - 1:
        raise LookupError("Reporte no encontrado")
    return numero


def _abrir_base_existente(ruta_bd: str | Path, modo: str) -> sqlite3.Connection:
    """Abrir el archivo existente; mode=ro/rw impide crearlo por accidente."""
    ruta = Path(ruta_bd).resolve()
    if not ruta.is_file():
        raise LookupError("Reporte no encontrado")
    return sqlite3.connect(f"{ruta.as_uri()}?mode={modo}", uri=True)


def _existe_tabla(conexion: sqlite3.Connection, nombre: str) -> bool:
    """Comprobar el esquema sin modificar una base de HU-01 anterior."""
    fila = conexion.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (nombre,)
    ).fetchone()
    return fila is not None


def _leer_evaluacion(conexion: sqlite3.Connection, numero: int) -> Evaluacion:
    """Consultar el reporte y, si existe, el snapshot de su revisión."""
    if not _existe_tabla(conexion, "reportes"):
        raise LookupError("Reporte no encontrado")
    fila = conexion.execute(
        "SELECT id, descripcion, fecha, operacion FROM reportes WHERE id = ?",
        (numero,),
    ).fetchone()
    if fila is None:
        raise LookupError("Reporte no encontrado")
    reporte = Reporte(
        f"REP-{fila[0]:03d}", fila[1], date.fromisoformat(fila[2]), fila[3]
    )

    revision = None
    if _existe_tabla(conexion, "revisiones_soporte"):
        revision = conexion.execute(
            """
            SELECT sugerencia_severidad, sugerencia_regla, sugerencia_frase,
                   decision_severidad, motivo
            FROM revisiones_soporte WHERE reporte_id = ?
            """,
            (numero,),
        ).fetchone()
    if revision is None:
        return Evaluacion(reporte, sugerir_severidad(reporte), None)

    sugerencia = Sugerencia(Severidad(revision[0]), revision[1], revision[2])
    decision = DecisionSoporte(Severidad(revision[3]), revision[4])
    return Evaluacion(reporte, sugerencia, decision)


def evaluar_reporte(ruta_bd: str | Path, identificador: str) -> Evaluacion:
    """Evaluar un reporte existente sin escribir en el archivo.

    Una base previa de HU-01 no requiere migraciones para consultarse. Después
    de una corrección se devuelve la sugerencia original guardada junto con la
    decisión humana. Un identificador ausente genera LookupError.
    """
    numero = _numero_reporte(identificador)
    conexion = _abrir_base_existente(ruta_bd, "ro")
    try:
        with conexion:
            conexion.execute("BEGIN")
            evaluacion = _leer_evaluacion(conexion, numero)
    finally:
        conexion.close()
    return evaluacion


def ampliar_reporte(
    ruta_bd: str | Path, identificador: str, detalle: str
) -> Evaluacion:
    """Añadir contexto al mismo reporte y recalcular su evaluación."""
    if not isinstance(detalle, str):
        raise TypeError("El detalle debe ser texto")
    detalle = detalle.strip()
    if not detalle:
        raise ValueError("Escribe un detalle antes de guardar")

    numero = _numero_reporte(identificador)
    conexion = _abrir_base_existente(ruta_bd, "rw")
    try:
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")
            if not _existe_tabla(conexion, "reportes"):
                raise LookupError("Reporte no encontrado")
            actualizacion = conexion.execute(
                "UPDATE reportes SET descripcion = descripcion || ? WHERE id = ?",
                (f"\n\n{detalle}", numero),
            )
            if actualizacion.rowcount != 1:
                raise LookupError("Reporte no encontrado")
            evaluacion = _leer_evaluacion(conexion, numero)
    finally:
        conexion.close()
    return evaluacion


def corregir_severidad(
    ruta_bd: str | Path,
    identificador: str,
    severidad: Severidad,
    motivo: str,
) -> Evaluacion:
    """Guardar la decisión humana sin reemplazar la sugerencia original.

    La primera corrección captura la sugerencia y crea su revisión. Las
    siguientes actualizan únicamente la decisión y el motivo. La transacción
    inmediata evita que dos escrituras pierdan el snapshot original.
    """
    if not isinstance(motivo, str):
        raise TypeError("El motivo debe ser texto")
    motivo = motivo.strip()
    if not motivo:
        raise ValueError("Falta el motivo de la corrección")
    if not isinstance(severidad, Severidad):
        raise TypeError("La severidad debe ser una Severidad")

    numero = _numero_reporte(identificador)
    conexion = _abrir_base_existente(ruta_bd, "rw")
    try:
        conexion.execute("PRAGMA foreign_keys = ON")
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")
            evaluacion = _leer_evaluacion(conexion, numero)
            sugerencia = evaluacion.sugerencia
            if sugerencia is None:
                raise ValueError("No hay sugerencia para corregir")
            conexion.execute(
                """
                CREATE TABLE IF NOT EXISTS revisiones_soporte (
                    reporte_id INTEGER PRIMARY KEY REFERENCES reportes(id),
                    sugerencia_severidad TEXT NOT NULL,
                    sugerencia_regla TEXT NOT NULL,
                    sugerencia_frase TEXT NOT NULL,
                    decision_severidad TEXT NOT NULL,
                    motivo TEXT NOT NULL
                )
                """
            )
            conexion.execute(
                """
                INSERT INTO revisiones_soporte (
                    reporte_id, sugerencia_severidad, sugerencia_regla,
                    sugerencia_frase, decision_severidad, motivo
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(reporte_id) DO UPDATE SET
                    decision_severidad = excluded.decision_severidad,
                    motivo = excluded.motivo
                """,
                (
                    numero,
                    sugerencia.severidad.value,
                    sugerencia.regla,
                    sugerencia.frase,
                    severidad.value,
                    motivo,
                ),
            )
            resultado = Evaluacion(
                evaluacion.reporte, sugerencia, DecisionSoporte(severidad, motivo)
            )
    finally:
        conexion.close()
    return resultado
