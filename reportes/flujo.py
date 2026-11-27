"""Evaluación de reportes y corrección humana conservada en SQLite."""

from dataclasses import dataclass, replace
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from .contexto import AnalisisContextual, analizar_contexto
from .priorizacion import Severidad, Sugerencia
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
    operacion_inferida: str | None = None
    impacto: str = ""
    origen: str = "Reglas locales"
    analisis_chatbot_guardado: bool = False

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


def evaluacion_inicial(reporte: Reporte) -> Evaluacion:
    """Evaluar el texto con las reglas disponibles, sin acceder a SQLite."""
    analisis = analizar_contexto(reporte)
    return Evaluacion(
        reporte,
        analisis.sugerencia,
        None,
        operacion_inferida=_operacion_identificada(analisis.operacion),
        impacto=analisis.impacto,
    )


def _operacion_identificada(operacion: str) -> str | None:
    return (
        operacion if operacion.strip().lower() not in ("", "por identificar") else None
    )


def _huella(reporte: Reporte) -> str:
    datos = (reporte.fecha.isoformat(), reporte.operacion, reporte.descripcion)
    return sha256(json.dumps(datos, ensure_ascii=False).encode("utf-8")).hexdigest()


def _leer_analisis_chatbot(
    conexion: sqlite3.Connection, numero: int, reporte: Reporte
) -> AnalisisContextual | None:
    if not _existe_tabla(conexion, "analisis_chatbot"):
        return None
    fila = conexion.execute(
        """
        SELECT operacion, impacto, severidad, regla, evidencia
        FROM analisis_chatbot WHERE reporte_id = ? AND huella = ?
        """,
        (numero, _huella(reporte)),
    ).fetchone()
    if fila is None:
        return None
    operacion, impacto, severidad, regla, evidencia = fila
    sugerencia = (
        Sugerencia(Severidad(severidad), regla, evidencia) if severidad else None
    )
    return AnalisisContextual(operacion, sugerencia, impacto)


def _combinar_analisis(
    evaluacion: Evaluacion, analisis_chatbot: AnalisisContextual
) -> Evaluacion:
    fuente = evaluacion.origen
    if evaluacion.sugerencia is None and analisis_chatbot.sugerencia is not None:
        fuente = "IA local"
    return replace(
        evaluacion,
        sugerencia=evaluacion.sugerencia or analisis_chatbot.sugerencia,
        impacto=evaluacion.impacto or analisis_chatbot.impacto,
        origen=fuente,
        operacion_inferida=(
            evaluacion.operacion_inferida
            or _operacion_identificada(analisis_chatbot.operacion)
        ),
        analisis_chatbot_guardado=True,
    )


def _origen_guardado(conexion: sqlite3.Connection, numero: int) -> str:
    if not _incluye_origen_sugerencia(conexion):
        return "Reglas locales"
    return conexion.execute(
        "SELECT origen_sugerencia FROM revisiones_soporte WHERE reporte_id = ?",
        (numero,),
    ).fetchone()[0]


def _incluye_origen_sugerencia(conexion: sqlite3.Connection) -> bool:
    return any(
        fila[1] == "origen_sugerencia"
        for fila in conexion.execute("PRAGMA table_info(revisiones_soporte)")
    )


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
    evaluacion = evaluacion_inicial(reporte)
    analisis_chatbot = _leer_analisis_chatbot(conexion, numero, reporte)
    if analisis_chatbot is not None:
        evaluacion = _combinar_analisis(evaluacion, analisis_chatbot)
    if revision is None:
        return evaluacion

    sugerencia = Sugerencia(Severidad(revision[0]), revision[1], revision[2])
    decision = DecisionSoporte(Severidad(revision[3]), revision[4])
    return replace(
        evaluacion,
        sugerencia=sugerencia,
        decision=decision,
        origen=_origen_guardado(conexion, numero),
    )


def guardar_analisis_chatbot(
    ruta_bd: str | Path, reporte: Reporte, analisis: AnalisisContextual
) -> Evaluacion:
    """Conservar un análisis de IA validado solo para la versión que lo originó."""
    numero = _numero_reporte(reporte.identificador)
    sugerencia = analisis.sugerencia
    if sugerencia is not None and (
        not sugerencia.frase.strip() or sugerencia.frase not in reporte.descripcion
    ):
        sugerencia = None
    impacto = analisis.impacto if analisis.impacto in reporte.descripcion else ""
    operacion = " ".join(analisis.operacion.split())
    descripcion = " ".join(reporte.descripcion.casefold().split())
    if len(operacion) > 120 or operacion.casefold() not in descripcion:
        operacion = "Por identificar"
    validado = AnalisisContextual(operacion, sugerencia, impacto)
    conexion = _abrir_base_existente(ruta_bd, "rw")
    try:
        conexion.execute("PRAGMA foreign_keys = ON")
        with conexion:
            conexion.execute("BEGIN IMMEDIATE")
            actual = _leer_evaluacion(conexion, numero)
            if actual.reporte != reporte or actual.analisis_chatbot_guardado:
                return actual

            conexion.execute(
                """
                CREATE TABLE IF NOT EXISTS analisis_chatbot (
                    reporte_id INTEGER PRIMARY KEY REFERENCES reportes(id),
                    huella TEXT NOT NULL,
                    operacion TEXT NOT NULL,
                    impacto TEXT NOT NULL,
                    severidad TEXT,
                    regla TEXT,
                    evidencia TEXT
                )
                """
            )
            conexion.execute(
                """
                INSERT INTO analisis_chatbot (
                    reporte_id, huella, operacion, impacto, severidad, regla, evidencia
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(reporte_id) DO UPDATE SET
                    huella = excluded.huella,
                    operacion = excluded.operacion,
                    impacto = excluded.impacto,
                    severidad = excluded.severidad,
                    regla = excluded.regla,
                    evidencia = excluded.evidencia
                """,
                (
                    numero,
                    _huella(reporte),
                    operacion,
                    impacto,
                    sugerencia.severidad.value if sugerencia else None,
                    sugerencia.regla if sugerencia else None,
                    sugerencia.frase if sugerencia else None,
                ),
            )
            return _combinar_analisis(actual, validado)
    finally:
        conexion.close()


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


def listar_evaluaciones(ruta_bd: str | Path) -> list[Evaluacion]:
    """Consultar los reportes guardados en una sola instantánea de lectura."""
    try:
        conexion = _abrir_base_existente(ruta_bd, "ro")
    except LookupError:
        return []

    try:
        with conexion:
            conexion.execute("BEGIN")
            if not _existe_tabla(conexion, "reportes"):
                return []
            numeros = conexion.execute("SELECT id FROM reportes")
            return [_leer_evaluacion(conexion, numero) for (numero,) in numeros]
    finally:
        conexion.close()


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
                    motivo TEXT NOT NULL,
                    origen_sugerencia TEXT NOT NULL DEFAULT 'Reglas locales'
                )
                """
            )
            if not _incluye_origen_sugerencia(conexion):
                conexion.execute(
                    "ALTER TABLE revisiones_soporte ADD COLUMN origen_sugerencia "
                    "TEXT NOT NULL DEFAULT 'Reglas locales'"
                )
            conexion.execute(
                """
                INSERT INTO revisiones_soporte (
                    reporte_id, sugerencia_severidad, sugerencia_regla,
                    sugerencia_frase, decision_severidad, motivo, origen_sugerencia
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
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
                    evaluacion.origen,
                ),
            )
            resultado = replace(evaluacion, decision=DecisionSoporte(severidad, motivo))
    finally:
        conexion.close()
    return resultado
