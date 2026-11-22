# Registro de pruebas de Semana 7

- **Proyecto** Asistente para priorizar reportes de errores
- **Estudiante** Pedro José Ortiz Méndez
- **Fecha** 2026-11-22
- **Base** Entrega de Semana 6, commit `3fe0561`

## 1. Tabla de casos

Las tres funciones pertenecen a HU-01. La historia proviene del documento de requisitos de Semana 3, sección 4, y se reproduce en el [README](README.md#funcionalidad-de-la-semana-5-y-cierre-de-la-semana-6). El contrato de validación y conservación está en el [README](README.md#contrato) y en el [ADR-001](docs/ADR-001-registro-local.md). Los esperados se fijaron a partir de esas fuentes antes de ejecutar las pruebas.

Las referencias `S7` apuntan a [tests/test_semana7.py](tests/test_semana7.py), `R` a [tests/test_registro.py](tests/test_registro.py) y `S6` a [tests/test_seguridad.py](tests/test_seguridad.py).

### Alta de un reporte · `registrar_reporte`

**Regla HU-01 / N-01.** Como persona que reporta un error, quiero registrar su descripción, fecha y operación afectada para conservar la información del incidente. Para «No se confirma el pedido», el 24/10/2026 y con operación «confirmación», un archivo nuevo debe guardar los datos y devolver `REP-001`. Una descripción vacía muestra «Falta la descripción» y no genera un registro.

**Contrato del alta.** La función valida los datos antes de abrir la base. Una ruta permanente y una entrada válida producen exactamente un reporte confirmado, con sus tres datos e identificador de al menos tres dígitos. Las altas sucesivas agregan registros, incluso si coinciden sus datos. Una ruta temporal lanza `ValueError` y un fallo de SQLite se propaga.

| Caso | Técnica | Entrada o estado | Esperado | Prueba que lo cubre |
|---|---|---|---|---|
| A01 | Partición válida y límite inicial | Base nueva; escenario original 24/10/2026 | `REP-001` y una fila con descripción, fecha y operación exactas | R `test_registra_el_caso_original_y_devuelve_sus_datos` |
| A02 | Partición válida y límite de altas sucesivas | Archivo con `REP-001`, segunda llamada válida con ruta `str` | `REP-002`, dos filas y la primera intacta | R `test_segundo_reporte_recibe_otro_identificador_y_conserva_el_primero` |
| A03 | Partición inválida y límite inferior | Descripción `""` o solo espacios, en archivo nuevo o con datos previos | `ValueError("Falta la descripción")`, sin crear archivo nuevo ni agregar filas al existente | R `test_descripcion_vacia_informa_el_mensaje_y_no_abre_la_base` y `test_error_de_descripcion_conserva_los_registros_existentes` |
| A04 | Partición inválida y límite inferior | Operación vacía o solo espacios | `ValueError("Falta la operación afectada")`, se conserva la fila previa | R `test_operacion_vacia_no_inserta_ni_pierde_el_reporte_anterior` |
| A05 | Partición inválida de tipo | Fecha como texto, `datetime` o `None`; descripción u operación numérica o nula | `TypeError`, sin crear un archivo | R `test_fecha_con_tipo_incorrecto_no_crea_la_base` y `test_campos_no_textuales_no_crean_la_base` |
| A06 | Partición inválida de ruta | `""`, `":memory:"` o `Path(":memory:")` | `ValueError("La base debe ser un archivo persistente")` antes de conectar | S6 `test_rechaza_almacenamiento_temporal_antes_de_abrir_sqlite` |
| A07 | Partición inválida de almacenamiento | Carpeta padre inexistente; restricción que impide insertar | `sqlite3.OperationalError` o `sqlite3.IntegrityError`, respectivamente. Sin alta ni pérdida de la fila anterior | R `test_carpeta_inexistente_propaga_el_error_de_almacenamiento` y S6 `test_fallo_de_escritura_no_devuelve_exito_ni_pierde_datos` |
| A08 | Valor límite | Clave previa `998`, siguiente `999` | `REP-999`, datos guardados y filas previas intactas | S7 `test_identificador_usa_al_menos_tres_digitos[ultimo-de-tres-digitos]` |
| A09 | Valor límite | Clave previa `999`, siguiente `1000` | `REP-1000`, datos guardados y filas previas intactas | S7 `test_identificador_usa_al_menos_tres_digitos[primer-de-cuatro-digitos]` |
| A10 | Valor límite | Descripción `"x"` y operación `"y"`, frente a longitud 0 en A03 y A04 | Alta con `"x"` y `"y"` | R `test_admite_descripcion_y_operacion_de_un_caracter` |
| A11 | Combinación inválida de tipo y contenido | Fecha `None`, descripción `""`, operación válida y un reporte confirmado | Se rechaza el alta con `TypeError` o `ValueError` exactos. La única fila sigue siendo el reporte previo, con sus datos intactos | S7 `test_alta_rechaza_defectos_simultaneos_y_conserva_el_reporte_previo` |

**Ambigüedad.** Semana 3 fija `REP-001` como primer ejemplo. El ancho mínimo de tres dígitos y el alcance local secuencial proceden del contrato publicado en Semana 6. Los casos A08 y A09 preparan un archivo con una fila de clave alta para probar el formato y la conservación, sin repetir cientos de altas.

### Validación y limpieza · `_validar_y_limpiar_datos`

**Regla de entrada de HU-01.** La descripción y la operación son textos que deben conservar contenido al quitar solo los espacios exteriores. La fecha es un `date` exacto. Los tipos incorrectos producen `TypeError`; un texto que queda vacío produce `ValueError` con el mensaje del campo. Si todo es válido, la función devuelve los dos textos limpios, con espacios interiores intactos. El contrato admite operaciones libres, fechas futuras y textos sin máximo de longitud fijado.

| Caso | Técnica | Entrada | Esperado | Prueba que lo cubre |
|---|---|---|---|---|
| V01 | Partición válida con normalización | Incidente sintético de Neiva con bordes de espacios, tabulación o salto de línea, doble espacio interior y 29/02/2024 | `("El botón 'Añadir'  no responde al confirmar en Neiva", "confirmación")` | S7 `test_normaliza_bordes_y_conserva_texto_interno` |
| V02 | Primer valor válido | Textos `"x"`, `"y"` y fecha `date(2026, 11, 22)` | `("x", "y")` | S7 `test_valida_entradas_admitidas[un-caracter]` |
| V03 | Partición válida | Fecha futura `date(2099, 1, 1)` y operación `"reprogramación"` | `("Error en el pedido", "reprogramación")` | S7 `test_valida_entradas_admitidas[fecha-futura-y-operacion-libre]` |
| V04 | Último valor inválido | Descripción `""`, longitud limpia 0 | `ValueError("Falta la descripción")` | S7 `test_validacion_rechaza_entradas_invalidas[descripcion-vacia]` |
| V05 | Partición inválida tras limpiar | Descripción `" \t\n "`, longitud inicial positiva y longitud final 0 | `ValueError("Falta la descripción")` | S7 `test_validacion_rechaza_entradas_invalidas[descripcion-solo-espacios]` |
| V06 | Último valor inválido | Operación `""`, longitud limpia 0 | `ValueError("Falta la operación afectada")` | S7 `test_validacion_rechaza_entradas_invalidas[operacion-vacia]` |
| V07 | Partición inválida tras limpiar | Operación `" \t "`, longitud inicial positiva y longitud final 0 | `ValueError("Falta la operación afectada")` | S7 `test_validacion_rechaza_entradas_invalidas[operacion-solo-espacios]` |
| V08 | Combinación de decisión | Ambos textos `""`, fecha válida | `ValueError`, mensaje sin fijar | S7 `test_validacion_rechaza_entradas_invalidas[ambos-vacios]` |
| V09 | Partición inválida de tipos | Descripción `0` | `TypeError` | S7 `test_validacion_rechaza_entradas_invalidas[descripcion-numero]` |
| V10 | Partición inválida de tipos | Operación `None` | `TypeError` | S7 `test_validacion_rechaza_entradas_invalidas[operacion-nula]` |
| V11 | Partición inválida de tipos | `datetime(2026, 11, 22, 12)` | `TypeError` | S7 `test_validacion_rechaza_entradas_invalidas[fecha-con-hora]` |
| V12 | Partición inválida de tipos | Fecha `"2026-11-22"` | `TypeError` | S7 `test_validacion_rechaza_entradas_invalidas[fecha-texto]` |
| V13 | Partición inválida de tipos | Fecha `None` | `TypeError` | S7 `test_validacion_rechaza_entradas_invalidas[fecha-nula]` |
| V14 | Partición válida sin máximo definido | `"x" * 501` y `"y" * 501` | Los dos textos de 501 caracteres se devuelven completos | S7 `test_valida_entradas_admitidas[textos-de-501-caracteres]` |

#### Tabla de decisión de validación

| Regla | Tipos admitidos | Descripción con contenido | Operación con contenido | Resultado | Casos |
|---|---|---|---|---|---|
| D1 | No, un dato tiene tipo inválido y los demás datos son válidos | — | — | `TypeError` | V09–V13 |
| D2 | Sí | Sí | Sí | Tupla con los textos limpios | V01–V03, V14 |
| D3 | Sí | No | Sí | `ValueError("Falta la descripción")` | V04, V05 |
| D4 | Sí | Sí | No | `ValueError("Falta la operación afectada")` | V06, V07 |
| D5 | Sí | No | No | `ValueError` por falta de contenido | V08 |
| D6 | No, coincide al menos un tipo inválido con otro defecto | — | — | La entrada se rechaza y el alta no escribe. Queda abierta la precedencia de la excepción y su mensaje | A11 prueba un representante de la combinación por la función pública |

El guion agrupa los valores que no cambian la decisión de rechazar la entrada. Para un tipo inválido aislado, la clase esperada es `TypeError`. Para dos textos vacíos, V08 comprueba `ValueError`. Para defectos de tipo y contenido simultáneos, A11 comprueba el rechazo y que las filas previas se conserven. **Ambigüedad pendiente de confirmar con el docente:** en este último escenario pueden competir `TypeError` y `ValueError`. Falta acordar cuál debe mostrarse primero y con qué mensaje. La fecha bisiesta es válida y la construcción de una fecha imposible corresponde a `datetime.date`.

### Conservación del reporte · `_guardar_en_sqlite`

**Regla de conservación de HU-01 y decisión técnica del ADR-001.** Con descripción, fecha y operación ya validadas, cada llamada agrega una fila con fecha ISO y conserva las filas previas, aun si se repite el mismo incidente. Devuelve su clave numérica después de confirmar la escritura. Si la base falla al abrir o escribir, se propaga el error y se conservan los reportes confirmados. El contrato interno precisa `TypeError` para tipos de ruta rechazados por SQLite y `ValueError` para una ruta con carácter nulo.

| Caso | Técnica | Entrada o estado | Esperado | Prueba que lo cubre |
|---|---|---|---|---|
| P01 | Partición válida y límite 0 → 1 | Archivo nuevo, incidente sintético de Neiva | Clave `1`, una fila exacta con fecha `2024-02-29` visible al reabrir | S7 `test_persistencia_agrega_filas_visibles_desde_otra_conexion[primera-fila]` |
| P02 | Partición válida y límite 1 → 2 | Segunda alta con los mismos datos | Claves `1` y `2`, ambas filas intactas | S7 `test_persistencia_agrega_filas_visibles_desde_otra_conexion[dos-filas-con-el-mismo-incidente]` |
| P03 | Partición inválida de apertura | Directorio existente usado como archivo | `sqlite3.OperationalError`, directorio vacío | S7 `test_persistencia_propaga_error_al_abrir_una_ruta_que_es_directorio` |
| P04 | Partición inválida de escritura | Tabla con una fila, restricción temporal de prueba contra «bloqueado» | `sqlite3.IntegrityError("inserción bloqueada")`; la fila previa permanece y una nueva alta válida obtiene `2` | S7 `test_persistencia_propaga_escritura_fallida_y_permite_la_siguiente` |
| P05 | Partición inválida de tipo | Ruta entera `42` | `TypeError` | S7 `test_persistencia_propaga_errores_de_ruta_invalida[ruta-entera]` |
| P06 | Partición inválida de valor | Nombre `"reportes\x00.sqlite3"` | `ValueError` | S7 `test_persistencia_propaga_errores_de_ruta_invalida[ruta-con-nulo]` |
| P07 | Partición inválida del archivo | Archivo existente de otro formato | `sqlite3.DatabaseError`; contenido del archivo intacto | S7 `test_persistencia_no_reemplaza_un_archivo_que_no_es_sqlite` |

**Ambigüedad.** La historia exige conservar el reporte, mientras que SQLite, la clave numérica y el formato ISO son decisiones técnicas del proyecto. Las pruebas internas cubren ese contrato con datos ya validados. Los casos de apertura y escritura clasifican fallos propios del archivo autorizado; los mensajes de plataforma quedan libres. En P04 el mensaje lo fija el escenario local de prueba.

## 2. Revisión de las pruebas propuestas por IA

Se revisó cada caso con las tres preguntas de la rúbrica. La fuente del esperado, el fallo que detecta y su cobertura quedan en columnas separadas. La sección 3 muestra los resultados observados al probar cuatro fallos deliberados. [Diseño de casos](bitacora_ia.md#s7-p01), [generación de pruebas](bitacora_ia.md#s7-p02) y [revisión con la rúbrica](bitacora_ia.md#s7-p04).

| Propuesta o caso | Decisión | Fuente del esperado | Fallo que detecta | Cobertura propia o sustitución |
|---|---|---|---|---|
| A08. Alta con clave previa 998 | Corregida | El contrato exige al menos tres dígitos. Se fijó `999` en la fila esperada en vez de calcularla a partir de la entrada. | Identificador o fila incorrectos antes del cambio de ancho. | Último identificador de tres dígitos. |
| A09. Alta con clave previa 999 | Corregida | El ancho mínimo permite `REP-1000`. La clave `1000` se escribe de forma literal. | Truncar el cuarto dígito, como en M1. | Primer identificador de cuatro dígitos. |
| A11. Fecha nula y descripción vacía | Añadida en la revisión | HU-01 exige rechazar la descripción vacía. El contrato también rechaza una fecha de tipo inválido. | Sustituir los dos datos ausentes por valores automáticos y guardar, como en M4. | Cubre el rechazo simultáneo y la conservación del registro previo sin imponer la precedencia entre errores. |
| V01. Limpiar bordes de un texto sintético | Corregida | El contrato permite quitar espacios exteriores y conserva los interiores. | Omitir la limpieza o eliminar caracteres o espacios interiores. Detectó M2. | Caso íntegro con tilde, ñ, apóstrofo, tabulación y salto de línea. |
| V02. Un carácter por texto | Conservada | HU-01 y el contrato solo exigen contenido en los textos. | Requerir de forma indebida dos o más caracteres. | Primer valor válido después del 0 de V04 y V06. |
| V03. Fecha futura y operación libre | Conservada | El README admite ambos valores. | Imponer una fecha máxima o cerrar el catálogo de operaciones. | Entradas válidas fuera de los ejemplos habituales. |
| V04. Descripción vacía | Conservada | HU-01 exige `ValueError` con «Falta la descripción». | Aceptar una descripción de longitud cero. | Último valor inválido del límite de la descripción. |
| V05. Descripción de espacios | Conservada | El contrato evalúa la descripción después de limpiarla. | Validar antes de limpiar u omitir `strip()`, como en M2. | Descripción de longitud inicial positiva que queda vacía. |
| V06. Operación vacía | Conservada | El contrato exige `ValueError` con «Falta la operación afectada». | Aceptar una operación de longitud cero. | Último valor inválido del límite de la operación. |
| V07. Operación de espacios | Conservada | El contrato evalúa la operación después de limpiarla. | Omitir solo la limpieza de la operación. | Operación de longitud inicial positiva que queda vacía. |
| V08. Ambos campos vacíos | Conservada | Los dos textos requieren contenido. Se comprueba `ValueError` y se deja abierto el mensaje. | Permitir que falten ambos textos. | Regla D5 con tipos correctos y dos textos vacíos. |
| V09. Descripción numérica | Corregida | La descripción debe ser `str`. Se usó `0` en lugar de `None` y se exige `TypeError` exacto. | Admitir o convertir números como descripción. | Tipo incorrecto en el primer campo. |
| V10. Operación nula | Corregida | La operación debe ser `str`. Se usó `None` en lugar de `0` y se exige `TypeError` exacto. | Admitir `None` como operación. | Tipo incorrecto en el segundo texto. |
| V11. Fecha con hora | Corregida | El contrato exige `date` exacto y `TypeError` para otro tipo. | Admitir `datetime` por ser una subclase de `date`. | Rechazo de fechas con hora. |
| V12. Fecha textual | Corregida | El contrato exige `date` exacto y `TypeError` para otro tipo. | Admitir una cadena con formato ISO como fecha. | Rechazo de conversiones implícitas de texto. |
| V13. Fecha nula | Corregida | El contrato exige `date` exacto y `TypeError` para otro tipo. | Usar una fecha por defecto cuando el valor es nulo. | Fecha ausente con los dos textos válidos. |
| V14. Textos de 501 caracteres | Añadida en la revisión | El README deja abierta la longitud máxima. | Rechazar o cortar texto por un máximo de 500 inventado. | Recepción y devolución completa de textos largos. |
| P01. Guardar el primer reporte | Conservada | HU-01 exige conservar los tres datos y el ADR fija fecha ISO y clave. | No confirmar la primera fila o guardar una fecha incorrecta, como en M3. | Límite de 0 a 1 fila y lectura independiente. |
| P02. Guardar dos veces el mismo reporte | Conservada | El contrato agrega una fila por llamada, aun con datos iguales. | Eliminar duplicados, sobrescribir una fila o reutilizar la primera clave. | Límite de 1 a 2 filas con datos idénticos. |
| P03. Propagar un fallo de apertura | Corregida | La ruta debe referirse a un archivo SQLite. Se comprueba el error de apertura. | Ocultar el error o crear un archivo dentro del directorio que se pasó como ruta. | Directorio existente como archivo. La carpeta padre inexistente ya está en A07. |
| P04. Guardado bloqueado por una restricción | Corregida | El ADR exige una transacción por escritura. La restricción del escenario fija `IntegrityError`. | Ocultar la excepción, perder la fila previa o impedir la siguiente alta válida. | Secuencia éxito, fallo y nueva alta con datos exactos. |
| P05. Ruta entera | Añadida en la revisión | El contrato interno documenta `TypeError` cuando SQLite rechaza el tipo de ruta. | Convertir un entero en una ruta de archivo. | Ruta de tipo no admitido. |
| P06. Ruta con carácter nulo | Añadida en la revisión | El contrato interno documenta `ValueError` para la ruta con carácter nulo. | Recortar el nombre y guardar en un archivo distinto. | Tipo de ruta correcto con valor inválido. |
| P07. Archivo existente de otro formato | Añadida en la revisión | El contrato propaga errores del esquema o del archivo. | Ocultar el error o reemplazar el archivo existente. | Compara el contenido exacto que debe conservarse. |
| Comprobar además `isinstance(resultado, Reporte)` | Descartada | El contrato define todos los campos del reporte. | La clase por sí sola dejaría pasar campos incorrectos. | A08 y A09 comparan el reporte completo. |
| Ambos textos compuestos solo por espacios | Descartada | Las reglas de contenido se aplican después de limpiar. | Repite la misma combinación de vacíos y la limpieza de cada campo. | V05, V07 y V08. |
| Fecha nula con dos textos vacíos. Operación nula con descripción vacía | Descartadas como fueron propuestas | El contrato exige rechazar los datos y deja abierta la precedencia. | Exigir que un tipo de error gane respetaría el orden actual del código sin respaldo del contrato. | A11 verifica el rechazo en la combinación de tipo y contenido. V08, V10 y V13 verifican los errores por separado. |
| Rechazar textos de 501 caracteres | Descartada | El contrato no establece una longitud máxima. | El rechazo crearía una regla ajena al contrato. | V14 verifica la aceptación de los 501 caracteres. |
| Rechazar fechas futuras u operaciones libres | Descartadas | El contrato permite esas entradas. | Las pruebas exigirían restricciones ajenas al incremento. | V03 comprueba que ambas se aceptan. |
| Aserción opcional que comprueba solo la existencia del archivo | Descartada | HU-01 exige conservar contenido en el archivo. | Un archivo vacío podría pasar esta aserción. | P01 y P02 comparan las filas desde una conexión nueva. |

Las pruebas usan valores exactos para cadenas, fechas, claves y filas, además de `pytest.raises` y comprobación de la clase del error. `pytest.approx` se reserva para resultados decimales. Estas funciones devuelven textos, enteros y fechas.

## 3. Romper el código a propósito

Se ejecutó la suite completa por separado con cada cambio. Después de cada ejecución se restauró `reportes/registro.py` con `git restore --worktree -- reportes/registro.py` y se comprobó que coincidiera con la versión base. Con M4, las 48 pruebas anteriores quedaron en verde. Se agregó A11 a partir de la regla de rechazo de HU-01, se comprobó que M4 hiciera fallar A11 y se restauró el código. La suite final de 49 casos se ejecutó después de volver a aplicar y revertir cada cambio.

| Cambio deliberado | Archivo y línea | Pruebas que fallaron | Qué se hizo |
|---|---|---|---|
| M1. Limitar el identificador a tres dígitos mediante `% 1000` | `reportes/registro.py:139` | 1 fallo. `test_identificador_usa_al_menos_tres_digitos[primer-de-cuatro-digitos]` | A09 detectó que `REP-1000` se truncaba. Restaurado y 49 en verde. |
| M2. Omitir `strip()` de la descripción | `reportes/registro.py:50` | 5 fallos. Entre ellos `test_normaliza_bordes_y_conserva_texto_interno` y `test_validacion_rechaza_entradas_invalidas[descripcion-solo-espacios]` | El texto perdió su normalización y se admitieron espacios sin contenido. Restaurado y 49 en verde. |
| M3. Guardar siempre `2026-11-22` en lugar de la fecha recibida | `reportes/registro.py:98` | 12 fallos. Entre ellos `test_persistencia_agrega_filas_visibles_desde_otra_conexion[primera-fila]`, que requería `2024-02-29` | La fila confirmada tenía una fecha distinta a la del incidente. Restaurado y 49 en verde. |
| M4. Rellenar fecha nula y descripción vacía con datos inventados antes de validar | `reportes/registro.py:134` | 0 fallos con la suite anterior. Tras añadir A11, 1 fallo en `test_alta_rechaza_defectos_simultaneos_y_conserva_el_reporte_previo` | A11 detectó un alta que debió rechazarse. Restaurado y 49 en verde. |

Los [resultados](evidencias/semana7/mutaciones.txt) enumeran todos los casos fallidos y guardan la ejecución anterior y posterior a agregar A11.

## 4. Datos de prueba

El fixture `incidente_neiva` se generó con Codex y se ajustó al contexto de pedidos de un negocio ficticio de Neiva. El reporte utiliza «El botón 'Añadir'  no responde al confirmar en Neiva», operación «confirmación» y fecha bisiesta 29/02/2024. Incluye tildes, ñ, apóstrofo, doble espacio interior y espacios exteriores con tabulación y salto de línea. Las tablas añaden texto vacío, solo espacios, un carácter, el número `0` y una fecha futura. Cada archivo SQLite de prueba se crea en `tmp_path`.

Las entradas nuevas consisten en operaciones, fechas de escenario y textos inventados. El modelo de HU-01 carece de datos de contacto.

## 5. Autoevaluación con la rúbrica

| Criterio | Evidencia |
|---|---|
| Tabla de casos · 20 puntos | Tres funciones con reglas y fuentes, particiones válidas e inválidas, límites 0/1 y 999/1000, y tabla de decisión con casos para las seis filas. El rechazo de D6 se comprueba. Su precedencia queda por confirmar. |
| Suite · 20 puntos | 24 casos nuevos y 25 anteriores. `pytest -v` en verde, parametrización, aserciones exactas y comprobación de la clase de cada excepción esperada. |
| Revisión de la IA · 15 puntos | Sección 2 permite consultar el origen del esperado, el fallo que detecta y la cobertura de cada caso. |
| Romper el código · 10 puntos | M1–M4 detectados y restaurados. El registro muestra que M4 escapó a la suite previa y que A11 lo detectó. |
| Datos sintéticos · 10 puntos | Fixture local con casos difíciles, sin datos personales. |
| Registro de pruebas · 15 puntos | Las decisiones incluyen motivo y sustitución. El orden de mensajes simultáneos queda como ambigüedad. |
| Uso responsable y bitácora · 10 puntos | Cuatro entradas de Semana 7 con prompt, respuesta, decisión y verificación. |
