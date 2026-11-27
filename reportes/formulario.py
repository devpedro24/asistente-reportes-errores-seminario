"""Validar los campos de la interfaz y mantener el reporte revisado."""

from datetime import date
from pathlib import Path

from .flujo import Evaluacion, ampliar_reporte, corregir_severidad, evaluar_reporte
from .priorizacion import Severidad, sugerir_severidad
from .registro import registrar_reporte


class FormularioReportes:
    """Conservar el reporte seleccionado durante la revisión de soporte."""

    def __init__(self, ruta_bd: Path) -> None:
        """Iniciar una sesión sobre el archivo SQLite indicado."""
        self.ruta_bd = ruta_bd
        self.evaluacion: Evaluacion | None = None

    def registrar(self, descripcion: str, fecha_iso: str, operacion: str) -> Evaluacion:
        """Validar la fecha, guardar el reporte y mostrar su primera sugerencia."""
        fecha_iso = fecha_iso.strip()
        mensaje = "Escribe una fecha válida en formato AAAA-MM-DD."
        try:
            fecha = date.fromisoformat(fecha_iso)
        except ValueError as error:
            raise ValueError(mensaje) from error
        if fecha.isoformat() != fecha_iso:
            raise ValueError(mensaje)

        reporte = registrar_reporte(self.ruta_bd, descripcion, fecha, operacion)
        self.evaluacion = Evaluacion(reporte, sugerir_severidad(reporte), None)
        return self.evaluacion

    def consultar(self, identificador: str) -> Evaluacion:
        """Cambiar la selección al reporte solicitado si existe."""
        self.evaluacion = None
        self.evaluacion = evaluar_reporte(self.ruta_bd, identificador.strip().upper())
        return self.evaluacion

    def ampliar(self, identificador: str, detalle: str) -> Evaluacion:
        """Guardar información adicional sobre el reporte en pantalla."""
        actual = self.evaluacion
        if (
            actual is None
            or actual.reporte.identificador != identificador.strip().upper()
        ):
            raise ValueError("Consulta el reporte antes de añadir información.")
        self.evaluacion = ampliar_reporte(
            self.ruta_bd, actual.reporte.identificador, detalle
        )
        return self.evaluacion

    def corregir(self, identificador: str, severidad: str, motivo: str) -> Evaluacion:
        """Cambiar la severidad únicamente del reporte que se mostró a soporte."""
        actual = self.evaluacion
        if (
            actual is None
            or actual.reporte.identificador != identificador.strip().upper()
        ):
            raise ValueError("Consulta el reporte antes de guardar una corrección.")
        try:
            nueva = Severidad(severidad)
        except ValueError as error:
            raise ValueError("Elige Alta, Media o Baja.") from error
        self.evaluacion = corregir_severidad(
            self.ruta_bd, actual.reporte.identificador, nueva, motivo
        )
        return self.evaluacion
