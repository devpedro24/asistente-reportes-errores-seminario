"""Ventana local para registrar reportes y revisar su severidad con soporte."""

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date
import os
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from reportes.chatbot import preguntas_chatbot
from reportes.flujo import Evaluacion
from reportes.formulario import FormularioReportes
from reportes.orientacion import orientar_reporte
from reportes.priorizacion import Severidad


class VentanaReportes(ttk.Frame):
    """Presentar el formulario y una revisión explícita del reporte consultado."""

    def __init__(self, ventana: tk.Tk, ruta_bd: Path) -> None:
        super().__init__(ventana, padding=(24, 18))
        self.ventana = ventana
        self.formulario = FormularioReportes(ruta_bd)
        self._identificador_consultado: str | None = None
        self._actualizando_identificador = False
        self._chatbot = ThreadPoolExecutor(max_workers=1)
        self._consulta_chatbot: Future[tuple[str, ...]] | None = None
        self.fecha = tk.StringVar(value=date.today().isoformat())
        self.operacion = tk.StringVar()
        self.identificador = tk.StringVar()
        self.severidad = tk.StringVar(value=Severidad.ALTA.value)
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

        contenido = ttk.Frame(self)
        contenido.grid(row=1, column=0, sticky="nsew", pady=(18, 12))
        contenido.columnconfigure(0, weight=2, minsize=340)
        contenido.columnconfigure(1, weight=3, minsize=520)
        contenido.rowconfigure(0, weight=1)
        self._crear_registro(contenido)
        self._crear_revision(contenido)
        self._limpiar_resultado()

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
            text="Recibe una prioridad automática o preguntas para aclarar el caso.",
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
        ttk.Label(panel, text="Fecha  ·  AAAA-MM-DD").grid(
            row=2, column=0, sticky="w", pady=(14, 5)
        )
        ttk.Entry(panel, textvariable=self.fecha).grid(row=3, column=0, sticky="ew")
        ttk.Label(panel, text="Operación afectada").grid(
            row=4, column=0, sticky="w", pady=(12, 5)
        )
        ttk.Entry(panel, textvariable=self.operacion).grid(row=5, column=0, sticky="ew")
        ttk.Label(
            panel,
            text="Ejemplos de operación: pago, confirmación o recuperación de acceso.",
            style="Secundario.TLabel",
            wraplength=310,
        ).grid(row=6, column=0, sticky="w", pady=(5, 12))
        ttk.Button(
            panel,
            text="Registrar reporte",
            style="Accion.TButton",
            command=self._registrar,
        ).grid(row=7, column=0, sticky="ew")
        ttk.Button(panel, text="Cargar ejemplo", command=self._cargar_ejemplo).grid(
            row=8, column=0, sticky="ew", pady=(8, 0)
        )
        ttk.Label(
            panel,
            text="El ejemplo solo completa el formulario.\nCtrl+Intro: registrar.",
            style="Secundario.TLabel",
            wraplength=310,
        ).grid(row=9, column=0, sticky="w", pady=(8, 0))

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
        self._cancelar_aclaracion()
        self.boton_ampliar.configure(state="disabled")
        self._habilitar_correccion(False)
        self.resultado.configure(state="normal")
        self.resultado.delete("1.0", "end")
        self.resultado.insert(
            "1.0",
            "Escribe un identificador y pulsa Consultar.\n\n"
            "Aquí verás la prioridad o las preguntas para completar el caso.",
        )
        self.resultado.yview_moveto(0)
        self.resultado.configure(state="disabled")
        self.motivo.configure(state="normal")
        self.motivo.delete("1.0", "end")
        self.motivo.configure(state="disabled")
        self.severidad.set(Severidad.ALTA.value)

    def _mostrar_evaluacion(self, evaluacion: Evaluacion) -> None:
        self._cancelar_aclaracion()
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
        self.resultado.insert(
            "end", f"{reporte.fecha.isoformat()}  ·  {reporte.operacion}\n\n"
        )
        self.resultado.insert("end", f"{reporte.descripcion}\n\n")
        sugerencia = evaluacion.sugerencia
        decision = evaluacion.decision
        vigente = evaluacion.severidad_vigente
        if sugerencia is None:
            orientacion = orientar_reporte(reporte)
            self.resultado.insert("end", "Prioridad por aclarar\n", "seccion")
            self.resultado.insert("end", f"{orientacion.observacion}\n\n")
            rango_inicio = self.resultado.index("end-1c")
            self.resultado.insert("end", "Qué falta saber\n", "seccion")
            self.resultado.insert("end", self._texto_preguntas(orientacion.preguntas))
            rango_fin = self.resultado.index("end-1c")
            self._consulta_chatbot = self._chatbot.submit(preguntas_chatbot, reporte)
            self.ventana.after(
                150,
                self._recibir_aclaracion,
                self._consulta_chatbot,
                rango_inicio,
                rango_fin,
            )
        else:
            titulo = (
                "Prioridad automática" if decision is None else "Prioridad ajustada"
            )
            self.resultado.insert("end", f"{titulo} · {vigente.value}\n", "seccion")
            self.resultado.insert(
                "end",
                f"Regla: {sugerencia.regla}\nFrase literal: {sugerencia.frase}\n",
            )
            if decision is not None:
                self.resultado.insert(
                    "end",
                    f"Prioridad automática original: {sugerencia.severidad.value}\n"
                    f"Motivo del ajuste: {decision.motivo}\n",
                )
        self.resultado.yview_moveto(0)
        self.resultado.configure(state="disabled")
        self._habilitar_correccion(sugerencia is not None)
        if vigente is not None:
            self.severidad.set(vigente.value)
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

    @staticmethod
    def _texto_preguntas(preguntas: tuple[str, ...]) -> str:
        return "".join(f"• {pregunta}\n" for pregunta in preguntas)

    def _cancelar_aclaracion(self) -> None:
        if self._consulta_chatbot is not None:
            self._consulta_chatbot.cancel()
            self._consulta_chatbot = None

    def _recibir_aclaracion(
        self, consulta: Future[tuple[str, ...]], inicio: str, fin: str
    ) -> None:
        if consulta is not self._consulta_chatbot:
            return
        if not consulta.done():
            self.ventana.after(150, self._recibir_aclaracion, consulta, inicio, fin)
            return
        self._consulta_chatbot = None
        preguntas = consulta.result()
        if preguntas:
            self.resultado.configure(state="normal")
            self.resultado.delete(inicio, fin)
            self.resultado.insert("end", "Preguntas del chatbot local\n", "seccion")
            self.resultado.insert("end", self._texto_preguntas(preguntas))
            self.resultado.configure(state="disabled")

    def _cerrar(self) -> None:
        self._cancelar_aclaracion()
        self._chatbot.shutdown(wait=False, cancel_futures=True)
        self.ventana.destroy()

    def _ampliar(self) -> None:
        identificador = self._identificador_consultado
        if identificador is None:
            return
        detalle = simpledialog.askstring(
            f"Añadir información a {identificador}",
            "Responde las preguntas de análisis que puedas. Describe el impacto y "
            "las alternativas de acceso sin escribir contraseñas ni datos personales.",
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
                self.descripcion.get("1.0", "end-1c"),
                self.fecha.get(),
                self.operacion.get(),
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
        self.fecha.set(date.today().isoformat())
        self.operacion.set("pago")
        self.estado.set("Ejemplo sintético cargado. Pulsa Registrar para guardarlo.")
        self.descripcion.focus_set()

    def _enfocar_consulta(self, _evento: tk.Event) -> str:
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
