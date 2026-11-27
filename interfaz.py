"""Ventana local para registrar reportes y revisar su severidad con soporte."""

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
import os
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from bandeja_interfaz import BandejaReportes
from reportes.chatbot import analizar_chatbot
from reportes.contexto import OPERACION_PENDIENTE, AnalisisContextual
from reportes.flujo import Evaluacion
from reportes.formulario import FormularioReportes
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad
from reportes.registro import Reporte


class VentanaReportes(ttk.Frame):
    """Presentar el formulario y una revisión explícita del reporte consultado."""

    def __init__(self, ventana: tk.Tk, ruta_bd: Path) -> None:
        super().__init__(ventana, padding=(24, 18))
        self.ventana = ventana
        self.formulario = FormularioReportes(ruta_bd)
        self._identificador_consultado: str | None = None
        self._actualizando_identificador = False
        self._chatbot = ThreadPoolExecutor(max_workers=1)
        self._consulta_chatbot: Future[AnalisisContextual | None] | None = None
        self.aviso_analisis = tk.StringVar()
        self.identificador = tk.StringVar()
        self.severidad = tk.StringVar()
        self.estado = tk.StringVar(
            value="Registra un reporte o consulta uno existente."
        )
        self.aviso_correccion = tk.StringVar(
            value="Consulta un reporte para ver su prioridad."
        )

        self._configurar_estilos()
        self.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._crear_cabecera()

        self._pestanas = ttk.Notebook(self)
        self._pestanas.grid(row=1, column=0, sticky="nsew", pady=(18, 12))
        self._panel_analisis = ttk.Frame(self._pestanas, padding=10)
        self._panel_analisis.columnconfigure(0, weight=2, minsize=320)
        self._panel_analisis.columnconfigure(1, weight=3, minsize=510)
        self._panel_analisis.rowconfigure(0, weight=1)
        self._crear_registro(self._panel_analisis)
        self._crear_revision(self._panel_analisis)
        self._limpiar_resultado()

        self._bandeja = BandejaReportes(
            self._pestanas, ruta_bd, self._abrir_desde_bandeja
        )
        self._pestanas.add(self._panel_analisis, text="Registrar y analizar")
        self._pestanas.add(self._bandeja, text="Todos los reportes")
        self._pestanas.bind("<<NotebookTabChanged>>", self._refrescar_bandeja)

        ttk.Separator(self).grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(self, textvariable=self.estado, wraplength=1000).grid(
            row=3, column=0, sticky="w"
        )
        ttk.Label(
            self,
            text=f"Archivo local: {ruta_bd}",
            style="Secundario.TLabel",
            wraplength=1000,
        ).grid(row=4, column=0, sticky="w", pady=(5, 0))

        self.identificador.trace_add("write", self._identificador_editado)
        self.ventana.bind("<Control-l>", self._enfocar_consulta)
        self.ventana.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.descripcion.bind("<Control-Return>", self._registrar_con_teclado)
        self.descripcion.focus_set()

    def _configurar_estilos(self) -> None:
        """Usar controles nativos, tipografía legible y un acento discreto."""
        estilo = ttk.Style(self.ventana)
        if "vista" in estilo.theme_names():
            estilo.theme_use("vista")
        estilo.configure(".", font=("Segoe UI", 10))
        estilo.configure("Titulo.TLabel", font=("Segoe UI", 23, "bold"))
        estilo.configure("Secundario.TLabel", foreground="#52616b")
        estilo.configure("TLabelframe.Label", font=("Segoe UI", 12, "bold"))
        estilo.configure("Accion.TButton", font=("Segoe UI", 10, "bold"), padding=8)
        estilo.configure("TButton", padding=(9, 6))

    def _crear_cabecera(self) -> None:
        cabecera = ttk.Frame(self)
        cabecera.grid(row=0, column=0, sticky="ew")
        ttk.Label(cabecera, text="Asistente de reportes", style="Titulo.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            cabecera,
            text="Describe el incidente para identificar la operación y su impacto.",
            style="Secundario.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(5, 0))

    def _crear_registro(self, padre: ttk.Frame) -> None:
        panel = ttk.LabelFrame(padre, text="Nuevo reporte", padding=16)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        ttk.Label(panel, text="Descripción del incidente").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        self.descripcion = ScrolledText(
            panel,
            height=9,
            width=32,
            wrap="word",
            font=("Segoe UI", 11),
            relief="solid",
            borderwidth=1,
            padx=9,
            pady=8,
            undo=True,
        )
        self.descripcion.grid(row=1, column=0, sticky="nsew")
        ttk.Label(
            panel,
            text="La fecha de registro y la operación se completan automáticamente.",
            style="Secundario.TLabel",
            wraplength=310,
        ).grid(row=2, column=0, sticky="w", pady=(10, 12))
        ttk.Button(
            panel,
            text="Registrar y analizar",
            style="Accion.TButton",
            command=self._registrar,
        ).grid(row=3, column=0, sticky="ew")
        ttk.Button(panel, text="Cargar ejemplo", command=self._cargar_ejemplo).grid(
            row=4, column=0, sticky="ew", pady=(8, 0)
        )
        ttk.Label(
            panel,
            text="Ctrl+Intro para registrar.",
            style="Secundario.TLabel",
        ).grid(row=5, column=0, sticky="w", pady=(8, 0))

    def _crear_revision(self, padre: ttk.Frame) -> None:
        panel = ttk.LabelFrame(padre, text="Análisis del reporte", padding=16)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)
        buscador = ttk.Frame(panel)
        buscador.grid(row=0, column=0, sticky="ew")
        buscador.columnconfigure(0, weight=1)
        ttk.Label(buscador, text="Identificador del reporte").grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )
        self.entrada_identificador = ttk.Entry(
            buscador, textvariable=self.identificador, width=20
        )
        self.entrada_identificador.grid(row=1, column=0, sticky="ew")
        self.entrada_identificador.bind("<Return>", self._consultar_con_teclado)
        ttk.Button(buscador, text="Consultar", command=self._consultar).grid(
            row=1, column=1, padx=(8, 0)
        )
        ttk.Label(
            buscador,
            text="Ejemplo: REP-001  ·  Ctrl+L: buscar",
            style="Secundario.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(5, 10))
        self.boton_ampliar = ttk.Button(
            buscador,
            text="Añadir información",
            command=self._ampliar,
            state="disabled",
        )
        self.boton_ampliar.grid(row=1, column=2, padx=(8, 0))
        ttk.Label(
            buscador, textvariable=self.aviso_analisis, style="Secundario.TLabel"
        ).grid(row=2, column=1, columnspan=2, sticky="e", pady=(5, 10))
        self.resultado = ScrolledText(
            panel,
            height=12,
            width=50,
            wrap="word",
            font=("Segoe UI", 10),
            relief="solid",
            borderwidth=1,
            padx=12,
            pady=10,
            background="#f8faf9",
            foreground="#182a25",
            state="disabled",
        )
        self.resultado.grid(row=2, column=0, sticky="nsew")
        self.resultado.tag_configure("titulo", font=("Segoe UI", 12, "bold"))
        self.resultado.tag_configure(
            "seccion", font=("Segoe UI", 10, "bold"), foreground="#176749"
        )
        correccion = ttk.LabelFrame(
            panel, text="Ajuste de soporte · opcional", padding=12
        )
        correccion.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        correccion.columnconfigure(1, weight=1)
        ttk.Label(correccion, text="Severidad").grid(row=0, column=0, sticky="w")
        self.selector_severidad = ttk.Combobox(
            correccion,
            textvariable=self.severidad,
            values=[valor.value for valor in Severidad],
            state="disabled",
            width=15,
        )
        self.selector_severidad.grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Label(correccion, text="Motivo obligatorio").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(10, 5)
        )
        self.motivo = ScrolledText(
            correccion,
            height=3,
            width=45,
            wrap="word",
            font=("Segoe UI", 10),
            relief="solid",
            borderwidth=1,
            padx=7,
            pady=5,
            state="disabled",
        )
        self.motivo.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.boton_corregir = ttk.Button(
            correccion,
            text="Guardar corrección",
            command=self._corregir,
            state="disabled",
        )
        self.boton_corregir.grid(row=3, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Label(
            correccion,
            textvariable=self.aviso_correccion,
            style="Secundario.TLabel",
            wraplength=440,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(7, 0))

    def _habilitar_correccion(self, habilitada: bool) -> None:
        self.selector_severidad.configure(
            state="readonly" if habilitada else "disabled"
        )
        self.motivo.configure(state="normal" if habilitada else "disabled")
        self.boton_corregir.configure(state="normal" if habilitada else "disabled")

    def _identificador_editado(self, *_argumentos: str) -> None:
        if not self._actualizando_identificador:
            self._limpiar_resultado()
            self.aviso_correccion.set("Consulta el identificador antes de corregir.")
            self.estado.set("Identificador editado. Pulsa Consultar para revisarlo.")

    def _limpiar_resultado(self) -> None:
        """Retirar datos anteriores cuando ya no hay una selección confirmada."""
        self._identificador_consultado = None
        self._cancelar_analisis()
        self.boton_ampliar.configure(state="disabled")
        self._habilitar_correccion(False)
        self.resultado.configure(state="normal")
        self.resultado.delete("1.0", "end")
        self.resultado.insert(
            "1.0",
            "Escribe un identificador y pulsa Consultar.\n\n"
            "Aquí verás el impacto, la prioridad y el siguiente paso del reporte.",
        )
        self.resultado.yview_moveto(0)
        self.resultado.configure(state="disabled")
        self.motivo.configure(state="normal")
        self.motivo.delete("1.0", "end")
        self.motivo.configure(state="disabled")
        self.severidad.set("")

    def _mostrar_evaluacion(
        self, evaluacion: Evaluacion, *, consultar_modelo: bool = True
    ) -> None:
        self._cancelar_analisis()
        reporte = evaluacion.reporte
        self._actualizando_identificador = True
        try:
            self.identificador.set(reporte.identificador)
        finally:
            self._actualizando_identificador = False
        self._identificador_consultado = reporte.identificador
        self.boton_ampliar.configure(state="normal")
        self.resultado.configure(state="normal")
        self.resultado.delete("1.0", "end")
        self.resultado.insert("end", f"{reporte.identificador}\n", "titulo")
        operacion = evaluacion.operacion_inferida or reporte.operacion
        self.resultado.insert("end", f"{reporte.fecha.isoformat()} · {operacion}\n\n")
        sugerencia = evaluacion.sugerencia
        decision = evaluacion.decision
        vigente = evaluacion.severidad_vigente
        orientacion = orientar_reporte(
            reporte,
            AnalisisContextual(operacion, sugerencia, evaluacion.impacto),
            prioridad_vigente=vigente,
        )
        if vigente is not None:
            titulo = "Prioridad ajustada" if decision else "Prioridad automática"
            prioridad = f"{titulo} · {vigente.value}"
        elif orientacion.prioridad_provisional is not None:
            prioridad = (
                f"Prioridad provisional · {orientacion.prioridad_provisional.value}"
            )
        else:
            prioridad = "Prioridad por aclarar"
        self.resultado.insert("end", f"{prioridad}\n", "seccion")
        observacion_es_cita = orientacion.observacion == orientacion.evidencia
        if observacion_es_cita:
            self.resultado.insert("end", "\nEvidencia del reporte\n", "seccion")
        self.resultado.insert("end", f"{orientacion.observacion}\n")
        if decision is not None and sugerencia is not None:
            self.resultado.insert(
                "end",
                f"Prioridad original: {sugerencia.severidad.value}\n"
                f"Motivo del ajuste: {decision.motivo}\n",
            )
        if orientacion.siguiente_paso:
            self.resultado.insert("end", "\nSiguiente paso\n", "seccion")
            self.resultado.insert("end", f"{orientacion.siguiente_paso}\n")
        if orientacion.mientras_se_revisa:
            self.resultado.insert("end", "\nMientras se revisa\n", "seccion")
            self.resultado.insert("end", f"{orientacion.mientras_se_revisa}\n")
        if orientacion.preguntas:
            self.resultado.insert("end", "\nPor confirmar\n", "seccion")
            for pregunta in orientacion.preguntas:
                self.resultado.insert("end", f"• {pregunta}\n")
        if orientacion.evidencia and not observacion_es_cita:
            self.resultado.insert("end", "\nEvidencia del reporte\n", "seccion")
            self.resultado.insert("end", f"«{orientacion.evidencia}»\n")
        self.resultado.insert("end", "\nDescripción registrada\n", "seccion")
        self.resultado.insert("end", reporte.descripcion)
        self.resultado.configure(state="disabled")
        self.resultado.yview_moveto(0)
        self._habilitar_correccion(sugerencia is not None)
        self.severidad.set(vigente.value if vigente is not None else "")
        self.motivo.configure(state="normal")
        self.motivo.delete("1.0", "end")
        if decision is not None:
            self.motivo.insert("1.0", decision.motivo)
        if sugerencia is None:
            self.motivo.configure(state="disabled")
        self.aviso_correccion.set(
            "Úsalo si soporte necesita cambiar la prioridad."
            if sugerencia is not None
            else "Pulsa Añadir información para que el asistente reevalúe el caso."
        )

        if (
            consultar_modelo
            and decision is None
            and not evaluacion.analisis_chatbot_guardado
            and (sugerencia is None or operacion == OPERACION_PENDIENTE)
        ):
            self.aviso_analisis.set("Analizando con IA local…")
            self._consulta_chatbot = self._chatbot.submit(analizar_chatbot, reporte)
            self.ventana.after(
                150, self._recibir_analisis, self._consulta_chatbot, reporte
            )

    def _cancelar_analisis(self) -> None:
        if self._consulta_chatbot is not None:
            self._consulta_chatbot.cancel()
            self._consulta_chatbot = None
        self.aviso_analisis.set("")

    def _recibir_analisis(
        self, consulta: Future[AnalisisContextual | None], reporte: Reporte
    ) -> None:
        if consulta is not self._consulta_chatbot:
            return
        if not consulta.done():
            self.ventana.after(150, self._recibir_analisis, consulta, reporte)
            return

        self._consulta_chatbot = None
        self.aviso_analisis.set("")
        analisis = consulta.result()
        if analisis is None:
            return

        anterior = self.formulario.evaluacion
        severidad = self.severidad.get()
        motivo = self.motivo.get("1.0", "end-1c")
        try:
            evaluacion = self.formulario.completar_analisis(reporte, analisis)
        except (ValueError, LookupError, sqlite3.Error, OSError) as error:
            self._informar_error(error)
            return
        self._mostrar_evaluacion(evaluacion, consultar_modelo=False)
        if motivo and anterior and anterior.sugerencia == evaluacion.sugerencia:
            self.severidad.set(severidad)
            self.motivo.delete("1.0", "end")
            self.motivo.insert("1.0", motivo)
        self._refrescar_bandeja()

    def _refrescar_bandeja(self, _evento: tk.Event | None = None) -> None:
        if self._pestanas.select() == str(self._bandeja):
            self._bandeja.actualizar()

    def _abrir_desde_bandeja(self, identificador: str) -> None:
        self._pestanas.select(self._panel_analisis)
        self.identificador.set(identificador)
        self._consultar()

    def _cerrar(self) -> None:
        self._cancelar_analisis()
        self._chatbot.shutdown(wait=False, cancel_futures=True)
        self.ventana.destroy()

    def _ampliar(self) -> None:
        identificador = self._identificador_consultado
        if identificador is None:
            return
        detalle = simpledialog.askstring(
            f"Añadir información a {identificador}",
            "Agrega los efectos, otras actividades afectadas o los recursos que "
            "todavía se pueden usar. Omite contraseñas y datos personales.",
            parent=self.ventana,
        )
        if detalle is None:
            return
        try:
            evaluacion = self.formulario.ampliar(identificador, detalle)
        except (ValueError, LookupError, sqlite3.Error, OSError) as error:
            self._informar_error(error)
            return
        self._mostrar_evaluacion(evaluacion)
        self.estado.set(f"Guardaste información adicional en {identificador}.")

    def _informar_error(self, error: Exception) -> None:
        self.estado.set(f"No se completó la operación: {error}")
        messagebox.showerror("Revisa los datos", str(error), parent=self.ventana)

    def _registrar(self) -> None:
        try:
            evaluacion = self.formulario.registrar(
                self.descripcion.get("1.0", "end-1c")
            )
        except (ValueError, LookupError, sqlite3.Error, OSError) as error:
            self._informar_error(error)
            return
        self._mostrar_evaluacion(evaluacion)
        self.estado.set(
            f"Guardado {evaluacion.reporte.identificador}. Consulta el análisis."
        )

    def _consultar(self) -> None:
        try:
            evaluacion = self.formulario.consultar(self.identificador.get())
        except (ValueError, LookupError, sqlite3.Error, OSError) as error:
            self._limpiar_resultado()
            self.aviso_correccion.set("Consulta un reporte válido para corregirlo.")
            self._informar_error(error)
            return
        self._mostrar_evaluacion(evaluacion)
        self.estado.set(f"Consultado {evaluacion.reporte.identificador}.")

    def _corregir(self) -> None:
        try:
            identificador = self.identificador.get()
            if identificador != self._identificador_consultado:
                raise ValueError("Consulta este identificador antes de corregirlo.")
            evaluacion = self.formulario.corregir(
                identificador, self.severidad.get(), self.motivo.get("1.0", "end-1c")
            )
        except (ValueError, LookupError, sqlite3.Error, OSError) as error:
            self._informar_error(error)
            return
        self._mostrar_evaluacion(evaluacion)
        self.estado.set(
            f"Corrección guardada en {evaluacion.reporte.identificador}. "
            "La sugerencia original se conserva."
        )

    def _cargar_ejemplo(self) -> None:
        self.descripcion.delete("1.0", "end")
        self.descripcion.insert(
            "1.0",
            "No se puede pagar en la aplicación, pero se puede completar "
            "el pedido por teléfono",
        )
        self.estado.set("Ejemplo cargado. Pulsa Registrar y analizar para evaluarlo.")
        self.descripcion.focus_set()

    def _enfocar_consulta(self, _evento: tk.Event) -> str:
        self._pestanas.select(self._panel_analisis)
        self.entrada_identificador.focus_set()
        self.entrada_identificador.selection_range(0, "end")
        return "break"

    def _registrar_con_teclado(self, _evento: tk.Event) -> str:
        self._registrar()
        return "break"

    def _consultar_con_teclado(self, _evento: tk.Event) -> str:
        self._consultar()
        return "break"


def main(argumentos: list[str] | None = None) -> None:
    """Abrir la ventana solo cuando se inicia explícitamente este archivo."""
    parser = argparse.ArgumentParser(description="Ventana del asistente de reportes")
    parser.add_argument("--bd", type=Path, help="Ruta del archivo SQLite")
    opciones = parser.parse_args(argumentos)
    ventana = tk.Tk()
    ventana.title("Asistente de reportes de errores")
    if opciones.bd is None:
        carpeta_perfil = "AppData/Local" if os.name == "nt" else ".local/share"
        perfil_local = Path(
            os.environ.get("LOCALAPPDATA") or Path.home() / carpeta_perfil
        )
        ruta_bd = perfil_local.absolute() / "AsistenteReportes" / "reportes.sqlite3"
        try:
            ruta_bd.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            messagebox.showerror(
                "Error de almacenamiento",
                f"No se pudo preparar la carpeta de reportes.\n\n{ruta_bd.parent}",
                parent=ventana,
            )
            ventana.destroy()
            return
    else:
        ruta_bd = opciones.bd.expanduser().absolute()
    ventana.geometry("1120x780")
    ventana.minsize(980, 680)
    ventana.columnconfigure(0, weight=1)
    ventana.rowconfigure(0, weight=1)
    VentanaReportes(ventana, ruta_bd)
    ventana.mainloop()


if __name__ == "__main__":
    main()
