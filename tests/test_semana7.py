"""Casos de Semana 7 trazados a HU-01 y a su contrato local."""

from contextlib import closing
from datetime import date, datetime
from pathlib import Path
import sqlite3

import pytest

from reportes import Reporte, registrar_reporte
from reportes.registro import _guardar_en_sqlite, _validar_y_limpiar_datos


@pytest.fixture
def incidente_neiva() -> tuple[str, str, date, str]:
    """Combina un pedido ficticio de Neiva, tildes, ñ, apóstrofo y fecha bisiesta."""
    return (
        " \tEl botón 'Añadir'  no responde al confirmar en Neiva\n",
        "El botón 'Añadir'  no responde al confirmar en Neiva",
        date(2024, 2, 29),
        "confirmación",
    )


def leer_filas(ruta: Path) -> list[tuple[int, str, str, str]]:
    """Consultar desde otra conexión para verificar datos ya confirmados."""
    with closing(sqlite3.connect(ruta)) as conexion:
        return conexion.execute(
            "SELECT id, descripcion, fecha, operacion FROM reportes ORDER BY id"
        ).fetchall()


@pytest.mark.parametrize(
    "id_previo, id_nuevo, codigo",
    [
        pytest.param(998, 999, "REP-999", id="ultimo-de-tres-digitos"),  # A08
        pytest.param(999, 1000, "REP-1000", id="primer-de-cuatro-digitos"),  # A09
    ],
)
def test_identificador_usa_al_menos_tres_digitos(
    tmp_path: Path, id_previo: int, id_nuevo: int, codigo: str
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    # Se materializa una fila previa de la numeración sin repetir cientos de altas.
    registrar_reporte(ruta, "Anterior", date(2026, 11, 21), "consulta")
    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute(
            "INSERT INTO reportes (id, descripcion, fecha, operacion)"
            " VALUES (?, ?, ?, ?)",
            (id_previo, "Antecedente de prueba", "2026-11-21", "consulta"),
        )

    nuevo = registrar_reporte(ruta, "Falló la vista", date(2026, 11, 22), "vista")

    assert nuevo == Reporte(codigo, "Falló la vista", date(2026, 11, 22), "vista")
    assert leer_filas(ruta) == [
        (1, "Anterior", "2026-11-21", "consulta"),
        (id_previo, "Antecedente de prueba", "2026-11-21", "consulta"),
        (id_nuevo, "Falló la vista", "2026-11-22", "vista"),
    ]


def test_alta_rechaza_defectos_simultaneos_y_conserva_el_reporte_previo(
    tmp_path: Path,
) -> None:
    """A11/D6: una fecha nula y un texto vacío jamás producen un alta."""
    ruta = tmp_path / "reportes.sqlite3"
    registrar_reporte(ruta, "Reporte anterior", date(2026, 11, 21), "consulta")
    fecha_ausente = None

    # El contrato exige rechazar la entrada y deja abierta la precedencia.
    with pytest.raises((TypeError, ValueError)) as error:
        registrar_reporte(ruta, "", fecha_ausente, "consulta")  # type: ignore[arg-type]

    assert type(error.value) in (TypeError, ValueError)
    assert leer_filas(ruta) == [(1, "Reporte anterior", "2026-11-21", "consulta")]


def test_normaliza_bordes_y_conserva_texto_interno(
    incidente_neiva: tuple[str, str, date, str],
) -> None:
    """V01: el fixture fija un esperado literal para los textos limpios."""
    descripcion, limpia, fecha, operacion = incidente_neiva

    resultado = _validar_y_limpiar_datos(descripcion, fecha, "  " + operacion + "\t")

    assert resultado == (limpia, "confirmación")


@pytest.mark.parametrize(
    "descripcion, fecha, operacion, esperado",
    [
        pytest.param("x", date(2026, 11, 22), "y", ("x", "y"), id="un-caracter"),  # V02
        # V03: fecha futura y operación libre según el contrato.
        pytest.param(
            "Error en el pedido",
            date(2099, 1, 1),
            "reprogramación",
            ("Error en el pedido", "reprogramación"),
            id="fecha-futura-y-operacion-libre",
        ),
        # V14: el contrato no limita el texto a 500 caracteres.
        pytest.param(
            "x" * 501,
            date(2026, 11, 22),
            "y" * 501,
            ("x" * 501, "y" * 501),
            id="textos-de-501-caracteres",
        ),
    ],
)
def test_valida_entradas_admitidas(
    descripcion: str, fecha: date, operacion: str, esperado: tuple[str, str]
) -> None:
    assert _validar_y_limpiar_datos(descripcion, fecha, operacion) == esperado


@pytest.mark.parametrize(
    "descripcion, fecha, operacion, tipo, mensaje",
    [
        # V04: descripción vacía, justo antes del primer largo válido.
        pytest.param(
            "",
            date(2026, 11, 22),
            "consulta",
            ValueError,
            "^Falta la descripción$",
            id="descripcion-vacia",
        ),
        # V05: una descripción de espacios pierde todo su contenido al limpiar.
        pytest.param(
            " \t\n ",
            date(2026, 11, 22),
            "consulta",
            ValueError,
            "^Falta la descripción$",
            id="descripcion-solo-espacios",
        ),
        # V06: operación vacía, justo antes del primer largo válido.
        pytest.param(
            "Error",
            date(2026, 11, 22),
            "",
            ValueError,
            "^Falta la operación afectada$",
            id="operacion-vacia",
        ),
        # V07: una operación de espacios pierde todo su contenido al limpiar.
        pytest.param(
            "Error",
            date(2026, 11, 22),
            " \t ",
            ValueError,
            "^Falta la operación afectada$",
            id="operacion-solo-espacios",
        ),
        # V08: con ambos textos ausentes se verifica la clase de error.
        pytest.param("", date(2026, 11, 22), "", ValueError, None, id="ambos-vacios"),
        # V09: el número cero no es una descripción.
        pytest.param(
            0,
            date(2026, 11, 22),
            "consulta",
            TypeError,
            None,
            id="descripcion-numero",
        ),
        # V10: un valor nulo no es una operación.
        pytest.param(
            "Error",
            date(2026, 11, 22),
            None,
            TypeError,
            None,
            id="operacion-nula",
        ),
        # V11: datetime hereda de date, pero el contrato exige date exacto.
        pytest.param(
            "Error",
            datetime(2026, 11, 22, 12),
            "consulta",
            TypeError,
            None,
            id="fecha-con-hora",
        ),
        # V12: una fecha en formato de texto conserva un tipo no admitido.
        pytest.param(
            "Error",
            "2026-11-22",
            "consulta",
            TypeError,
            None,
            id="fecha-texto",
        ),
        # V13: fecha ausente, distinta de una fecha mal representada.
        pytest.param(
            "Error",
            None,
            "consulta",
            TypeError,
            None,
            id="fecha-nula",
        ),
    ],
)
def test_validacion_rechaza_entradas_invalidas(
    descripcion: object,
    fecha: object,
    operacion: object,
    tipo: type[Exception],
    mensaje: str | None,
) -> None:
    with pytest.raises(tipo, match=mensaje) as error:
        _validar_y_limpiar_datos(descripcion, fecha, operacion)  # type: ignore[arg-type]

    assert type(error.value) is tipo


@pytest.mark.parametrize(
    "cantidad, claves_esperadas",
    [
        pytest.param(1, (1,), id="primera-fila"),  # P01: límite de 0 a 1.
        pytest.param(
            2, (1, 2), id="dos-filas-con-el-mismo-incidente"
        ),  # P02: de 1 a 2.
    ],
)
def test_persistencia_agrega_filas_visibles_desde_otra_conexion(
    tmp_path: Path,
    incidente_neiva: tuple[str, str, date, str],
    cantidad: int,
    claves_esperadas: tuple[int, ...],
) -> None:
    ruta = tmp_path / "reportes.sqlite3"
    _, descripcion, fecha, operacion = incidente_neiva

    claves = tuple(
        _guardar_en_sqlite(ruta, descripcion, fecha, operacion) for _ in range(cantidad)
    )

    assert claves == claves_esperadas
    assert leer_filas(ruta) == [
        (
            clave,
            "El botón 'Añadir'  no responde al confirmar en Neiva",
            "2024-02-29",
            "confirmación",
        )
        for clave in claves_esperadas
    ]


def test_persistencia_propaga_error_al_abrir_una_ruta_que_es_directorio(
    tmp_path: Path,
) -> None:
    """P03: SQLite no puede usar una carpeta existente como archivo de datos."""
    with pytest.raises(sqlite3.OperationalError) as error:
        _guardar_en_sqlite(tmp_path, "Error", date(2026, 11, 22), "consulta")

    assert type(error.value) is sqlite3.OperationalError
    assert list(tmp_path.iterdir()) == []


def test_persistencia_propaga_escritura_fallida_y_permite_la_siguiente(
    tmp_path: Path,
) -> None:
    """P04: la fila previa se conserva y la próxima alta procede."""
    ruta = tmp_path / "reportes.sqlite3"
    assert _guardar_en_sqlite(ruta, "Anterior", date(2026, 11, 21), "consulta") == 1
    with closing(sqlite3.connect(ruta)) as conexion, conexion:
        conexion.execute(
            """
            CREATE TRIGGER bloquear_insercion BEFORE INSERT ON reportes
            WHEN NEW.descripcion = 'bloqueado'
            BEGIN SELECT RAISE(ABORT, 'inserción bloqueada'); END;
            """
        )

    with pytest.raises(sqlite3.IntegrityError, match="^inserción bloqueada$") as error:
        _guardar_en_sqlite(ruta, "bloqueado", date(2026, 11, 22), "vista")

    assert type(error.value) is sqlite3.IntegrityError
    assert leer_filas(ruta) == [(1, "Anterior", "2026-11-21", "consulta")]
    assert _guardar_en_sqlite(ruta, "Siguiente", date(2026, 11, 22), "vista") == 2
    assert leer_filas(ruta) == [
        (1, "Anterior", "2026-11-21", "consulta"),
        (2, "Siguiente", "2026-11-22", "vista"),
    ]


@pytest.mark.parametrize(
    "ruta, tipo",
    [
        pytest.param(
            42, TypeError, id="ruta-entera"
        ),  # P05: tipo no admitido por SQLite.
        pytest.param(
            "reportes\x00.sqlite3", ValueError, id="ruta-con-nulo"
        ),  # P06: valor inválido.
    ],
)
def test_persistencia_propaga_errores_de_ruta_invalida(
    ruta: object, tipo: type[Exception]
) -> None:
    with pytest.raises(tipo) as error:
        _guardar_en_sqlite(ruta, "Error", date(2026, 11, 22), "consulta")  # type: ignore[arg-type]

    assert type(error.value) is tipo


def test_persistencia_no_reemplaza_un_archivo_que_no_es_sqlite(tmp_path: Path) -> None:
    """P07: un archivo de otro formato conserva su contenido."""
    ruta = tmp_path / "reportes.sqlite3"
    ruta.write_bytes(b"Archivo de prueba de otro formato.")

    with pytest.raises(sqlite3.DatabaseError) as error:
        _guardar_en_sqlite(ruta, "Error", date(2026, 11, 22), "consulta")

    assert type(error.value) is sqlite3.DatabaseError
    assert ruta.read_bytes() == b"Archivo de prueba de otro formato."
