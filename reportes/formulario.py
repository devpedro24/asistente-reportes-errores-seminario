"""Validar los campos de la interfaz y mantener el reporte revisado."""

from datetime import date
from pathlib import Path

from .contexto import AnalisisContextual, inferir_operacion
from .flujo import (
    Evaluacion,
    ampliar_reporte,
    corregir_severidad,
    evaluacion_inicial,
    evaluar_reporte,
    guardar_analisis_chatbot,
)
from .priorizacion import Severidad
from .registro import Reporte, registrar_reporte


class FormularioReportes:
    """Conservar el reporte seleccionado durante la revisión de soporte."""

    def __init__(self, ruta_bd: Path) -> None:
        """Iniciar una sesión sobre el archivo SQLite indicado."""
        self.ruta_bd = ruta_bd
        self.evaluacion: Evaluacion | None = None

    def registrar(
        self,
        descripcion: str,
        fecha_iso: str | None = None,
        operacion: str | None = None,
    ) -> Evaluacion:
        """Guardar la descripción e inferir la operación cuando se omite."""
        fecha = date.today()
        if fecha_iso is not None:
            fecha_iso = fecha_iso.strip()
            mensaje = "Escribe una fecha válida en formato AAAA-MM-DD."
            try:
                fecha = date.fromisoformat(fecha_iso)
            except ValueError as error:
                raise ValueError(mensaje) from error
            if fecha.isoformat() != fecha_iso:
                raise ValueError(mensaje)
        if operacion is None:
            operacion = inferir_operacion(
                descripcion if isinstance(descripcion, str) else ""
            )

        reporte = registrar_reporte(self.ruta_bd, descripcion, fecha, operacion)
        self.evaluacion = evaluacion_inicial(reporte)
        return self.evaluacion

    def completar_analisis(
        self, reporte: Reporte, analisis: AnalisisContextual
    ) -> Evaluacion:
        """Guardar la ampliación del modelo con los datos exactos que recibió."""
        self.evaluacion = guardar_analisis_chatbot(self.ruta_bd, reporte, analisis)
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
