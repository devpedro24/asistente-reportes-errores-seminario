"""Vista de los reportes guardados y sus prioridades."""

from collections.abc import Callable
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import ttk

from reportes.bandeja import FILTROS_PRIORIDAD, listado_reportes


_PENDIENTE = "Por aclarar"
_TODAS = "Todas"
_DESCENDENTE = "Mayor a menor"
_ASCENDENTE = "Menor a mayor"


class BandejaReportes(ttk.Frame):
    """Mostrar prioridades filtradas y abrir el detalle del reporte elegido."""

    def __init__(
        self,
        padre: tk.Misc,
        ruta_bd: Path,
        abrir_reporte: Callable[[str], None],
    ) -> None:
        super().__init__(padre, padding=(16, 12))
        self.ruta_bd = ruta_bd
        self._abrir_reporte = abrir_reporte
        self.filtro = tk.StringVar(self, value=_TODAS)
        self.orden = tk.StringVar(self, value=_DESCENDENTE)
        self.resumen = tk.StringVar(self)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._crear_controles()
        self._crear_tabla()
        self._crear_acciones()

    def _crear_controles(self) -> None:
        barra = ttk.Frame(self)
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        ttk.Label(barra, text="Prioridad").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        filtro = ttk.Combobox(
            barra,
            state="readonly",
            values=FILTROS_PRIORIDAD,
            textvariable=self.filtro,
            width=15,
        )
        filtro.grid(row=1, column=0, sticky="w", padx=(0, 16))
        filtro.bind("<<ComboboxSelected>>", self._cambiar_lista)

        ttk.Label(barra, text="Orden").grid(row=0, column=1, sticky="w", pady=(0, 4))
        orden = ttk.Combobox(
            barra,
            state="readonly",
            values=(_DESCENDENTE, _ASCENDENTE),
            textvariable=self.orden,
            width=18,
        )
        orden.grid(row=1, column=1, sticky="w", padx=(0, 16))
        orden.bind("<<ComboboxSelected>>", self._cambiar_lista)

        ttk.Button(barra, text="Actualizar", command=self.actualizar).grid(
            row=1, column=2, sticky="w"
        )

    def _crear_tabla(self) -> None:
        contenedor = ttk.Frame(self)
        contenedor.grid(row=1, column=0, sticky="nsew")
        contenedor.columnconfigure(0, weight=1)
        contenedor.rowconfigure(0, weight=1)
        columnas = ("prioridad", "identificador", "operacion", "fecha")
        self.tabla = ttk.Treeview(
            contenedor, columns=columnas, show="headings", selectmode="browse"
        )
        self.tabla.heading("prioridad", text="Prioridad", anchor="w")
        self.tabla.heading("identificador", text="Reporte", anchor="w")
        self.tabla.heading("operacion", text="Operación afectada", anchor="w")
        self.tabla.heading("fecha", text="Fecha de registro", anchor="w")
        self.tabla.column("prioridad", width=135, minwidth=120, stretch=False)
        self.tabla.column("identificador", width=116, minwidth=100, stretch=False)
        self.tabla.column("operacion", width=450, minwidth=180)
        self.tabla.column("fecha", width=140, minwidth=130, stretch=False)
        self.tabla.grid(row=0, column=0, sticky="nsew")
        desplazar = ttk.Scrollbar(
            contenedor, orient="vertical", command=self.tabla.yview
        )
        desplazar.grid(row=0, column=1, sticky="ns")
        self.tabla.configure(yscrollcommand=desplazar.set)

    def _crear_acciones(self) -> None:
        pie = ttk.Frame(self)
        pie.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        pie.columnconfigure(0, weight=1)
        ttk.Label(pie, textvariable=self.resumen, style="Secundario.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.boton_abrir = ttk.Button(
            pie, text="Abrir reporte", command=self._abrir_seleccion, state="disabled"
        )
        self.boton_abrir.grid(row=0, column=1, sticky="e")
        self.tabla.bind("<<TreeviewSelect>>", self._cambiar_seleccion)
        self.tabla.bind("<Return>", self._abrir_con_teclado)
        self.tabla.bind("<Double-1>", self._abrir_con_raton)

    def actualizar(self) -> None:
        """Volver a leer la bandeja preservando la selección si sigue visible."""
        filtro = self.filtro.get()
        seleccion = self.tabla.selection()
        self.tabla.delete(*self.tabla.get_children())
        self.boton_abrir.configure(state="disabled")
        try:
            filas = listado_reportes(
                self.ruta_bd, filtro, descendente=self.orden.get() == _DESCENDENTE
            )
        except (sqlite3.Error, OSError):
            self.resumen.set("No se pudieron cargar los reportes. Pulsa Actualizar.")
            return
        for fila in filas:
            prioridad = (
                fila.prioridad.value if fila.prioridad is not None else _PENDIENTE
            )
            if fila.provisional:
                prioridad = f"{prioridad} · provisional"
            self.tabla.insert(
                "",
                "end",
                iid=fila.identificador,
                values=(
                    prioridad,
                    fila.identificador,
                    fila.operacion,
                    fila.fecha.isoformat(),
                ),
            )
        if seleccion and self.tabla.exists(seleccion[0]):
            self.tabla.selection_set(seleccion[0])
            self.tabla.focus(seleccion[0])
            self.tabla.see(seleccion[0])
        cantidad = len(filas)
        if cantidad == 0:
            mensaje = (
                "Todavía no hay reportes registrados."
                if filtro == _TODAS
                else "No hay reportes con esta prioridad."
            )
        elif cantidad == 1:
            mensaje = "1 reporte"
        else:
            mensaje = f"{cantidad} reportes"
        self.resumen.set(mensaje)

    def _cambiar_lista(self, _evento: tk.Event) -> None:
        self.actualizar()

    def _cambiar_seleccion(self, _evento: tk.Event) -> None:
        self.boton_abrir.configure(
            state="normal" if self.tabla.selection() else "disabled"
        )

    def _abrir_seleccion(self) -> None:
        seleccion = self.tabla.selection()
        if seleccion:
            self._abrir_reporte(seleccion[0])

    def _abrir_con_teclado(self, _evento: tk.Event) -> str:
        self._abrir_seleccion()
        return "break"

    def _abrir_con_raton(self, evento: tk.Event) -> None:
        identificador = self.tabla.identify_row(evento.y)
        if identificador:
            self._abrir_reporte(identificador)
