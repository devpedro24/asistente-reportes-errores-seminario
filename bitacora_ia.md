# Bitácora de uso de IA

Proyecto: Asistente para priorizar reportes de errores  
Estudiante: Pedro José Ortiz Méndez  
Funcionalidad: HU-01 Registrar un reporte de error, prioridad Must  
Asistente usado: Codex, modo agente en el entorno local, con agentes auxiliares de revisión, pruebas e implementación.  
Fecha de trabajo: 2026-11-07.

Esta bitácora registra propuestas efectivamente producidas y verificaciones ejecutadas durante esta entrega. Las decisiones describen lo incorporado en el repositorio por el flujo asistido; no afirman una revisión personal del estudiante que no se haya observado. Las respuestas citadas son extractos literales o resúmenes identificados como tales. No se inventa una entrevista con cliente ni resultados de pruebas.

## Entradas

### Entrada 1 Seleccionar la historia y fijar el contrato

- **Fecha:** 2026-11-07.
- **Prompt o sugerencia:** Se pidió revisar la guía y las historias Must del documento de Semana 3 y recomendar un contrato pequeño para registrar y conservar reportes con SQLite.
- **Respuesta del asistente, extracto:** «La selección adecuada es HU-01, prioridad Must» y «SQLite permite demostrar conservación reabriendo la base». Propuso `registrar_reporte(ruta_bd, descripcion, fecha, operacion) -> Reporte` y separar las nuevas decisiones técnicas de los criterios originales.
- **Decisión:** Aceptada.
- **Por qué:** HU-01 tiene un resultado observable y acotado. La persistencia local permite demostrar que se conserva el incidente sin servidor ni credenciales. No agrega la clasificación de severidad de HU-05.
- **Verificación:** Se comprobó HU-01 y su prioridad en el Word de Semana 3. El README conserva ambos criterios originales, documenta firma, entradas, salida, errores y cuatro ejemplos. ADR-001 declara expresamente que la elección técnica se toma ahora.
- **Commit relacionado:** `587800f`, contrato y pruebas en rojo.

### Entrada 2 Proponer y revisar las pruebas antes del código

- **Fecha:** 2026-11-07.
- **Prompt o sugerencia, extracto literal:** «Escribe solo tests/test_registro.py (no implementación, no cambios al contrato y no commits). Usa pytest y tmp_path. Cubre los dos criterios originales de HU-01».
- **Respuesta del asistente, resumen:** Escribió 12 funciones con 20 casos parametrizados. Comprobó el objeto devuelto, los registros persistidos mediante una conexión nueva, valores vacíos, tipos y caracteres con aspecto de SQL. La propuesta inicial abría conexiones de lectura con `with sqlite3.connect(...)`.
- **Decisión:** Aceptada con cambios.
- **Por qué:** Se incorporó `contextlib.closing` a las conexiones de lectura antes de congelar las pruebas. El contexto de SQLite controla la transacción, pero no cierra la conexión. El ajuste evita dejar archivos abiertos en Windows; no cambia resultados esperados ni reduce la cobertura.
- **Verificación:** Se ejecutaron las 20 pruebas antes de implementar y todas fallaron por `NotImplementedError`, no por problemas de importación. El resultado está en `evidencias/01_pruebas_rojo.txt`. Ese archivo de pruebas quedó guardado en el primer commit y no cambió después.
- **Commit relacionado:** `587800f`.

### Entrada 3 Evaluar y rechazar almacenamiento en memoria

- **Fecha:** 2026-11-07.
- **Prompt o sugerencia:** Se pidió comparar una lista en memoria con SQLite mediante un fragmento candidato y una prueba observable.
- **Respuesta del asistente, extracto:** «Guardar los reportes en una lista en memoria y asignar REP-{len(reportes)+1:03d} para reducir el código». También advirtió que una ejecución nueva empieza sin los registros.
- **Decisión:** Rechazada.
- **Por qué:** La lista solo conserva reportes durante la vida del proceso. No cumple el contrato de conservación entre ejecuciones fijado para este incremento.
- **Verificación:** Se ejecutó una prueba aislada con dos procesos: el primero agregó REP-001 y el segundo inició una lista nueva. Falló con `AssertionError: La alternativa en memoria pierde el reporte al comenzar otra ejecución`. El código de la comparación y su explicación están en `evidencias/alternativa_memoria.md`; la salida real está en `evidencias/02_alternativa_rechazada.txt`.
- **Commit relacionado:** `docs: completa bitácora y evidencias de entrega de Semana 5`.
- **Alcance de la evidencia:** Es una comparación deliberada de alternativas, no un fallo accidental atribuido a la versión SQLite ni una validación del cliente.

### Entrada 4 Implementar el contrato con el asistente

- **Fecha:** 2026-11-07.
- **Prompt o sugerencia, extracto literal:** «Ya se ejecutaron 20 pruebas en rojo y se guardaron en commit 587800f75444fb33ed801bb9a0da6f38d42cb285. Modifica solo reportes/registro.py. No cambies pruebas, contrato, firma ni hagas commits».
- **Respuesta del asistente, resumen:** Generó validación inline antes de abrir la base, creación del esquema, inserción parametrizada, transacción, cierre explícito y devolución de `Reporte`. No añadió dependencias ni modificó las pruebas.
- **Decisión:** Aceptada.
- **Por qué:** Cumple el contrato pequeño de HU-01 y respeta la separación entre datos y SQL. La función devuelve el registro después de confirmar la escritura.
- **Verificación:** `python -m pytest -q --tb=short` produjo `20 passed in 0.22s`. El diff de pruebas estaba vacío. La salida está en `evidencias/03_pruebas_verde.txt`.
- **Commit relacionado:** `8dc816a`, implementación en verde.

### Entrada 5 Refactorizar sin modificar el comportamiento

- **Fecha:** 2026-11-07.
- **Prompt o sugerencia, extracto literal:** «Extrae la validación y limpieza de descripción/operación a un helper privado con tipos y docstring para que la función principal se lea como validar, guardar y devolver. Preserva exactamente firma pública, orden de errores, transacción, salida y comportamiento».
- **Respuesta del asistente, extracto:** «Extraje _validar_y_limpiar_datos(...) -> tuple[str, str]». Incluyó la comprobación de fecha en el helper para conservar el orden de los errores.
- **Decisión:** Aceptada.
- **Por qué:** Hace más legible la función principal y separa la validación del almacenamiento sin incorporar capas ni nuevas reglas.
- **Verificación:** La misma suite produjo `20 passed in 0.19s`; salida en `evidencias/04_pruebas_refactor.txt`. El identificador Git del archivo de pruebas coincide en rojo, verde y refactor: `f178981bbb4a4ab0622245519007a1f064850100`.
- **Commit relacionado:** `49e4b51`, extracción del helper de validación.

## Resumen

| Decisión | Cantidad |
|---|---:|
| Aceptadas | 3 |
| Aceptadas con cambios | 1 |
| Rechazadas | 1 |
| Total | 5 |

## Errores que atraparon las pruebas

El estado rojo detectó que el contrato ejecutable aún no estaba implementado: las 20 pruebas fallaron por `NotImplementedError`. Se conserva el commit anterior al código funcional como evidencia real del orden del trabajo.

La prueba de conservación entre procesos detectó un defecto concreto en la alternativa generada de lista en memoria: el resultado de la segunda ejecución era `[]` y debía conservar REP-001. Se rechazó ese almacenamiento y se eligió SQLite, cuyas pruebas verifican los datos con conexiones nuevas. La implementación SQLite pasó sus 20 casos en la primera ejecución; no se inventa un error accidental adicional para la bitácora.

El ajuste a `closing` se realizó durante la revisión de pruebas, antes del primer commit. Después del rojo no se eliminó ni modificó ninguna prueba para alcanzar el verde o hacer el refactor.

## Reflexión final

El asistente ayudó a convertir una historia pequeña en un contrato ejecutable.  
Las pruebas previas hicieron explícitos el dato vacío y la conservación de reportes.  
La comparación con memoria mostró que devolver datos correctos no garantiza conservarlos.  
El código SQLite pasó los casos y permitió revisar cada operación sin dependencias externas.  
El refactor mejoró la lectura sin cambiar el archivo de pruebas.  
En el próximo incremento conviene validar las reglas de severidad antes de programar HU-05.  
La explicación del código y sus límites debe revisarse antes de la exposición del estudiante.


## Semana 6 Revisión de código y seguridad

Fecha de las entradas: 2026-11-14. Proyecto y asistente: HU-01, Codex en modo agente. La base revisada fue `65f2ce4`. Se conservan arriba las cinco entradas históricas de Semana 5.

**Secuencia de revisión y autorización:** primero se prepararon correcciones y un historial local provisional. El usuario pidió retirarlo para revisar los archivos; se eliminaron nueve commits nuevos de las ramas activas y sus ramas temporales, conservando todos los cambios sin publicar. Después de revisar el trabajo y la rúbrica, el usuario autorizó explícitamente organizar nuevos commits y subir Semana 6. El historial publicado consolida esos archivos revisados; no se restauraron ni se backdatearon los commits retirados.

### S6-01 Segunda revisión de IA y contraste

- **Prompt o sugerencia, extracto literal:** «Revisa corrección, casos límite, diseño, legibilidad, consultas parametrizadas, secretos, contraseñas, acceso y dependencias. Devuelve tabla ID | archivo:línea baseline | hallazgo | severidad | evidencia | seguro o sospecha | cómo verificar».
- **Respuesta:** Cinco hallazgos: bases temporales sin persistencia, plantilla ausente, docstrings incompletos, README sin ocho secciones y versiones transitivas sin fijar. La IA no afirmó vulnerabilidades de paquetes sin consultar una auditoría ni inventó roles web.
- **Decisión y razón:** Aceptada tras comprobar cada hallazgo contra el contrato y la guía. Contraseñas y roles no aplican al ejecutable local sin usuarios.
- **Verificación:** Reproducción de rutas, lectura de código y títulos, check-ignore, Ruff y pip-audit. Los cinco hallazgos resultaron reales en el alcance descrito; no se fabricó un falso positivo. Tabla y prompt completos en `evidencias/semana6/revision_ia.md`.
- **Commits relacionados:** `7048e43`, `100f863`, `5a192c8`, `99bc731`, `3de559a`.

### S6-02 Corrección de persistencia y pruebas de abuso

- **Sugerencia:** Rechazar los nombres vacío y :memory: antes de abrir SQLite, para cumplir el contrato de archivo persistente.
- **Decisión y razón:** Aceptada. SQLite eliminaba esas bases al cerrar mientras la función devolvía éxito. Es un fallo de integridad y contrato, no una inyección remota.
- **Verificación:** Durante el trabajo local se añadieron tres regresiones: antes del arreglo hubo `3 failed, 22 passed`; después, `25 passed`. Se conservan las salidas reales 05 y 06. Las otras dos pruebas nuevas verifican SQL hostil en operación y escritura fallida sin perder el reporte anterior.
- **Pruebas anteriores:** El archivo `tests/test_registro.py` mantiene el blob `f178981bbb4a4ab0622245519007a1f064850100`; no se modificó para alcanzar verde.
- **Commit relacionado:** `100f863`, consolidación de la corrección y sus pruebas ya revisadas.

### S6-03 Herramientas y dependencias auditadas

- **Sugerencia:** Configurar Ruff E,F,B,S, fijar las herramientas y sus transitivas y repetir la auditoría al actualizar.
- **Decisión y razón:** Aceptada. La aplicación continúa usando solo librería estándar; Ruff y pip-audit son herramientas de desarrollo.
- **Verificación:** Ruff señaló inicialmente 21 aserciones S101 de pytest y una línea E501. Se justifica S101 únicamente en tests y se dividió la línea. La auditoría del requisito inicial de pytest no presentó avisos; la del entorno detectó seis IDs únicos en pip 25.0.1, reflejados en doce entradas. Tras actualizar a pip 26.3, entorno y 34 paquetes fijados dieron cero avisos conocidos y pip check pasó.
- **Lo que la IA no encontró:** El problema de pip lo detectó la auditoría independiente. También se reparó un entorno virtual que apuntaba a un Python retirado; se verificó la instalación limpia. Las salidas JSON conservan el resultado antes y después, sin equipararlo con una garantía total de seguridad.
- **Commit relacionado:** `5a192c8`; la línea de demostración se corrige en `99bc731`.

### S6-04 Trabajo supervisado del agente en una rama propia

- **Trabajo previo:** Las revisiones locales de docstrings y extracción de persistencia se hicieron en ramas temporales; se conservan sus instrucciones y resultados en las evidencias 09 a 16. Esas ramas se retiraron durante la pausa solicitada.
- **Instrucción de consolidación autorizada, extracto literal:** «Consolida exactamente las dos fuentes ya revisadas [...] NO cambies lógica, docstrings, mensajes ni ninguna otra cosa. Verifica que solo difieran esos dos archivos, que las 25 pruebas pasen [...] Haz un commit descriptivo en TU rama [...] No integres ni publiques».
- **Rama y respuesta:** `agente/semana6-codigo-revisado`, base `5a192c8`, commit `99bc731`. Solo cambian `reportes/registro.py` y `demo.py`, idénticos a las fuentes revisadas por el usuario.
- **Decisión y razón:** Aceptada después de leer el diff completo. La función pública conserva la validación y construye Reporte después de confirmar y cerrar; el helper separa almacenamiento. Se mantienen firma, mensajes, SQL parametrizado y pruebas.
- **Verificación antes de integrar:** Se compararon los blobs y se ejecutaron 25 pruebas y Ruff sobre el worktree del agente: ambos controles pasaron. La evidencia 20 contiene comandos, respuesta y revisión. El agente no integró ni publicó por su cuenta.
- **Commits relacionados:** `99bc731`, integración supervisada `914fee7`.

### S6-05 README, informe y comprobación de entrega

- **Sugerencia:** Mantener el contrato de HU-01, organizar el README en ocho secciones y comprobar los comandos desde una carpeta limpia.
- **Decisión y razón:** Aceptada. README y docstrings describen la aplicación local; no se incorporó el código de práctica con fallos sembrados. La licencia se identifica sin conceder una licencia de código abierto que el autor no eligió.
- **Verificación:** Se comprobaron las ocho secciones y Args/Returns/Raises contra el código. La instalación local limpia ejecutó demo, ayuda, 25 pruebas, Ruff, auditoría y pip check con código 0 (`instalacion_limpia_local.txt`). El cierre de publicación repite la comprobación desde GitHub y añade `21_validacion_github.txt`.
- **Commits relacionados:** `3de559a` (README y guía); el informe y esta bitácora se consolidan en el commit «docs: cierra informe de seguridad y trazabilidad de Semana 6».

### Reflexión de Semana 6

La revisión encontró un caso que devolvía éxito sin conservar el reporte.
Las regresiones permitieron corregirlo sin tocar las pruebas anteriores.
La auditoría de herramientas detectó un riesgo que la lectura de IA no había comprobado.
Las ramas y los diffs delimitaron qué podía modificar el agente.
El refactor hizo visible la separación entre validar, persistir y devolver.
La próxima revisión debe renovar la auditoría y confirmar HU-05 antes de ampliar el alcance.


## Semana 7 Suite de pruebas con IA

Fecha de las entradas: 2026-11-22. Herramienta: Codex y agentes auxiliares. Base: entrega de Semana 6 (`3fe0561`).

### S7-P01

**Diseño de casos**

- **Prompt, extracto literal.** «Desde HU-01 y README/ADR-001, lista particiones válidas/inválidas y límites legítimos para alta, validación y conservación; sugiere tabla de decisión y casos candidatos que podríamos descartar por redundancia o falta de regla».
- **Respuesta de la IA.** Propuso cubrir alta, validación y almacenamiento. Identificó 0/1 caracteres limpios, 0/1 y 1/2 filas, cinco reglas de decisión para tipos y contenido, y casos para revisar, como fechas futuras, un supuesto máximo de 500 caracteres y la simulación de un error de escritura.
- **Decisión y razón.** Se conservaron las tres responsabilidades de HU-01 y la tabla de decisión. Se trazó la conservación a HU-01 y las reglas técnicas a README y ADR-001. Se descartó exigir un máximo de caracteres o un catálogo de operaciones. Se agregó el caso de 501 caracteres como aceptación. Quedó abierta la prioridad entre errores simultáneos.
- **Verificación.** Se cruzaron las reglas con los escenarios de Semana 3 y el contrato ya publicado. Cada tabla enlaza los casos de prueba. La lista detallada de decisiones está en el [registro](registro_pruebas.md).

### S7-P02

**Generación y revisión de pytest**

- **Prompt, extracto literal.** «Tabla revisada: A registrar_reporte, con base previa en secuencias 998/999, devuelve REP-999/REP-1000 y datos exactos […]. B _validar_y_limpiar_datos: limpia bordes preservando espacios internos con texto sintético/fecha bisiesta […]. C _guardar_en_sqlite: primera inserción confirma y se lee con conexión distinta, repetir datos añade segunda fila y clave, propagación de errores de apertura y escritura sin pérdida». Se solicitó `parametrize` comentado por caso, `pytest.raises` con tipo y esperados fijos.
- **Respuesta de la IA.** Entregó propuestas para las tres funciones con casos positivos y negativos. En alta propuso los identificadores literales y `numero_previo + 1` para la clave consultada. En validación propuso comprobar además dos combinaciones fijando prioridad entre tipos inválidos y texto ausente. En persistencia propuso consultas independientes, un fallo de apertura y un fallo de escritura con una restricción local.
- **Decisión y razón.** Se fijó cada clave esperada de alta como literal y se reforzó la comparación de filas. La revisión final dejó solo la clase de TypeError para los tipos inválidos, porque el contrato no fija esos mensajes. Se descartaron los dos casos que imponían prioridad entre errores simultáneos, un caso redundante con ambos campos de espacios y aserciones débiles como mirar solo el tipo de `Reporte` o la existencia del archivo. Se agregó una escritura válida después de la rechazada y se añadieron tres fallos de archivo o ruta durante la revisión de cobertura.
- **Verificación de la primera versión.** `pytest -v` ejecutó 48 casos con éxito, 23 de esta semana. El historial de Semana 6 se conservó, incluidos sus 25 casos. M1, M2 y M3 causaron 1, 5 y 11 fallos respectivamente. Después de cada `git restore`, volvieron a pasar las 48 pruebas. Se conservaron las [salidas](evidencias/semana7/mutaciones.txt).

### S7-P03

**Generación de datos sintéticos**

- **Prompt, extracto literal.** «propón un conjunto pequeño de reportes sintéticos para pytest con contexto de operaciones digitales de un negocio pequeño de Neiva, sin personas/contactos, incluya ñ, tilde, apóstrofo, espacios interiores/exteriores, fecha bisiesta, texto vacío y 1 carácter. Da datos escritos y sus salidas literales coherentes con strip, evitando inventar restricciones».
- **Respuesta de la IA.** Sugirió un pedido para recogida en Neiva, «El botón 'Añadir' no responde», «Falla  al cargar pedidos» rodeado de espacios y tabulación, una fecha bisiesta, un texto de un carácter y casos vacío o de solo espacios.
- **Decisión y razón.** Se combinaron las características en el fixture `incidente_neiva` para probar normalización y persistencia con el mismo contexto. Se conservaron los valores vacío, solo espacios y un carácter en las filas parametrizadas. Todos los textos, operaciones y fechas son sintéticos.
- **Verificación.** V01 verifica la cadena exacta limpiada, P01 y P02 comprueban las filas al reabrir el archivo, y V02, V04 y V05 verifican el borde entre 0 y 1 carácter limpio. Los resultados se cotejaron con el contrato; el fixture no contiene contactos ni nombres de personas.

### S7-P04

**Revisión de cobertura con la rúbrica**

- **Prompt, extracto literal.** «Compárala con lo que hiciste de la semana 7 y ajusta lo que falte». Se contrastaron el enunciado de Q10, la rúbrica del PDF y el registro preparado.
- **Respuesta de la IA.** Identificó que D6 describía los defectos simultáneos sin una prueba que comprobara el estado del archivo. Propuso comprobar el rechazo de una entrada con fecha nula y descripción vacía y la conservación exacta del reporte anterior.
- **Decisión y razón.** Se agregó A11. Se conservaron la regla de rechazo y los dos tipos de excepción previstos en el contrato. La prueba acepta cualquiera de esas clases exactas porque el contrato deja abierta la precedencia entre los defectos concurrentes. El registro ahora documenta las tres preguntas de la rúbrica por caso.
- **Verificación.** Se introdujo M4 antes de agregar A11. Las 48 pruebas anteriores pasaron y el defecto quedó expuesto como hueco de cobertura. Se restauró el código, se agregó A11 y se aplicó M4 de nuevo. A11 falló porque el código aceptó un alta inválida. Después de restaurar, las 49 pruebas pasaron. También se reejecutaron M1, M2 y M3. [Evidencia de las ejecuciones](evidencias/semana7/mutaciones.txt).


## Integrador · Flujo de priorización

- **Solicitud.** Cerrar los casos Must de sugerencia, evidencia y corrección humana y verificar el flujo con pruebas y pipeline local.
- **Propuesta y decisión.** Se implementó un clasificador determinista con criterios de la propuesta y de HU-05/HU-06. Soporte puede corregir la severidad con motivo obligatorio. Se conservan la frase original, la regla y la sugerencia por separado de la decisión humana.
- **Revisión.** Una primera regla confundía la pantalla de pago con un bloqueo para pagar y aceptaba una vía alternativa de otra operación. Los casos fallaron en pytest. Se restringió el bloqueo a la acción afectada, se verificó que la alternativa permita completar el pedido o la misma operación y se descartaron afirmaciones que el reporte niega explícitamente.
- **Verificación.** Las pruebas usan casos sintéticos y una base temporal de SQLite. El comando compartido del pipeline registra cobertura, linter y auditoría de dependencias bajo `artifacts/`. La ejecución local obtuvo 82 pruebas aprobadas y 97 % de cobertura de líneas. El lote sintético de referencia obtuvo 15 aciertos de 15.

## Integrador · Interfaz gráfica

- **Solicitud.** Permitir que el flujo se pruebe desde una ventana con formularios y un acceso directo local.
- **Decisión.** Usar Tkinter y mantener el almacenamiento, las reglas y la revisión de soporte en el paquete existente. El formulario conserva el reporte consultado para impedir una corrección accidental al cambiar el identificador.
- **Verificación.** Se comprobó el controlador con SQLite temporal, incluidos el registro, la consulta, el cambio persistido, las fechas inválidas y los reportes sin evidencia. La apertura de la ventana corresponde al primer uso de Pedro.

### Corrección de la ruta de SQLite

- **Observación.** Al abrir `interfaz.py` directamente y registrar un reporte, SQLite devolvió `unable to open database file`. El arranque usaba una ruta relativa al directorio de trabajo.
- **Decisión.** La interfaz y el acceso directo usan por defecto una base en el perfil local de Windows. La ventana muestra la ruta completa. La opción `--bd` permite indicar otra base.
- **Verificación.** La prueba reprodujo el error antes del cambio. Con la corrección se guardó y se consultó el mismo reporte usando dos directorios de trabajo distintos. También se verificaron la ruta personalizada y el aviso ante una carpeta bloqueada. Las pruebas simularon la ventana y usaron SQLite real en una carpeta temporal.

## Integrador · Chatbot y prioridad automática

- **Solicitud.** Orientar ante «No pude recuperar la contraseña», permitir completar el mismo reporte y aplicar la prioridad cuando el texto aporte evidencia. Dejar el ajuste de soporte como opcional.
- **Propuesta descartada.** En una prueba local con datos ficticios, el modelo generó una pregunta que pedía nombre de usuario o correo cuando se le permitió redactar preguntas libremente.
- **Ajuste aceptado.** El modelo elige hasta tres preguntas de un catálogo sobre impacto, alcance y alternativas. Las reglas verifican qué severidad sustenta el texto y muestran una frase literal. La interfaz deja disponibles las preguntas de respaldo cuando el modelo falla o falta. Una prueba de consulta e inventario detectó preguntas fuera de tema sobre inicio de sesión. Se separaron los catálogos por tipo de incidente.
- **Verificación.** El modelo local seleccionó inicialmente acceso, alcance y alternativa para el ejemplo sintético. La prueba de SQLite añade la respuesta al mismo identificador, reabre la base y comprueba que la prioridad se aplica automáticamente con datos suficientes. La prueba de integración usó el modelo real, SQLite temporal y los controles de la ventana simulados. Se preservan los ajustes previos de soporte.

## Integrador · Análisis desde una sola descripción

- **Hallazgo.** La primera versión preguntó por el alcance, la acción y la vía alternativa aunque el reporte de un celular congelado ya los indicaba. Una segunda versión confundía las herramientas de autenticación mencionadas en el impacto con la operación principal.
- **Ajuste aceptado.** La interfaz registra la fecha actual y deduce la operación. El análisis conserva los hechos expresos, muestra la evidencia al inicio y consulta al modelo local para complementar casos sin resolución. Al añadir información se reevalúa el mismo identificador.
- **Verificación.** Se conservaron como regresión las dos versiones del reporte del celular. Ambas identifican el reinicio, clasifican el incidente como Media y muestran que la persona puede continuar parcialmente desde el computador. Se comprobó el registro desde la descripción y la consulta posterior con SQLite temporal. Fuera del caso del celular, el modelo real identificó «Exportación de nómina», asignó Media y citó la posibilidad de generar el archivo desde otro puesto. En «Algo da error» dejó la prioridad pendiente.

## Integrador · Análisis provisional y bandeja de reportes

- **Hallazgo.** En el caso de facturación, la interfaz detectó la operación y pidió confirmar otra vía, aunque la descripción ya permitía explicar el bloqueo de ventas para tres empleados.
- **Ajuste aceptado.** Mostrar el impacto y un siguiente paso aunque falte información. Si el bloqueo afecta a varias personas, mostrar Alta provisional y distinguir el hecho confirmado de la alternativa por verificar. La bandeja agrupa los reportes por su prioridad visible y mantiene al final los que aún no tienen una estimación.
- **Verificación.** La regresión del reporte de facturación comprueba la etiqueta de operación limpia, la estimación provisional y la pregunta sobre la alternativa. Los casos de SQLite temporal comprueban el filtro, el orden y la prioridad vigente tras un ajuste de soporte. La navegación se probó con controles simulados.

## Integrador · Medidas mientras se revisa un incidente

- **Solicitud.** Mantener el escalamiento a soporte y proponer cómo continuar según el problema y las alternativas disponibles.
- **Decisión.** Mostrar la medida temporal por separado. En ventas, usar un canal alterno si está autorizado. Si no existe o está por confirmar, conservar las operaciones pendientes mediante el proceso interno. Antes de reintentar, verificar cuáles ventas ya se registraron.
- **Verificación.** Se probaron los tres estados de la alternativa en facturación, así como la orientación para pagos, acceso y dispositivos. La prueba de interfaz comprueba que el plan temporal aparece junto con el escalamiento y el dato por confirmar.
