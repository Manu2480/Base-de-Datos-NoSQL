# Cambios tras la revisión de la Entrega I

Este documento responde, punto por punto, a la revisión de la Entrega I (nota 3.8) y sirve de base para actualizar el informe. Cada cambio indica dónde quedó en el repositorio.

## 1. Resumen: observación → cambio

| Observación del profesor | Cambio | Dónde |
|---|---|---|
| Justificación NoSQL basada en características de MongoDB, no en el problema | Argumento reescrito sobre el dominio (sección 2) | este documento |
| Referenciar síntomas obliga a `$lookup` en C1 | Síntomas embebidos como `{sintoma_id, nombre}` en cada diagnóstico; C1 sin `$lookup` a `sintomas` | `01-esquema.js`, `02-catalogo.js`, consulta `01` |
| Arreglos `diagnosticos_asignados_ids` e `historias_clinicas_ids` en el paciente crecen sin límite | Eliminados; la relación va por `paciente_id` indexado en las colecciones hijas | `01-esquema.js`, `03-pacientes.js`, `clinical.py` |
| Cada historia embebe un arreglo de episodios sin límite | Patrón bucket: una historia por paciente y año, con `n_episodios` y tope de 366; los episodios ya no guardan arreglos de ids | `01-esquema.js`, `03-pacientes.js`, `clinical.py` |
| Mostrar qué aprovecha el modelo documental (p. ej. laboratorios con estructuras distintas) | `resultado` polimórfico validado con `oneOf`: cuantitativo (JSON) o informe (TXT) | `01-esquema.js`, `init_db.py` |
| Faltan índices para las relaciones que se consultan | Multikey `sintomas.nombre` (C1, confirmado con `explain()`), `{paciente_id, anio}` único, `{historia_medica_id, episodio_fecha}` | `01-esquema.js`, `init_db.py` |
| Solo 3 de 14 colecciones con validador; chunks no exige idioma ni fecha; imágenes no exige el embedding | Las 14 colecciones con `$jsonSchema`; `chunks` exige `idioma`, `fecha`, `estrategia_chunking`, `embedding` y `modelo`; `imagenes` exige `embedding_visual` | `init_db.py`, `01-esquema.js` |
| Ejemplos con `"ObjectId(...)"` e `"ISODate(...)"` entre comillas | Ejemplos en JSON extendido válido (sección 3), exportados de la base | este documento |
| La colección `consultas` queda "para una futura trazabilidad" | Cada búsqueda y cada respuesta RAG registra los chunks recuperados, su puntaje, su posición y la estrategia | `main.py` (`log_query`) |
| Corpus sin fuentes, licencia, idioma ni volumen | Tabla generada del corpus: 179 documentos, 41 fuentes con su licencia, idioma decidido | `datos/conocimiento/CORPUS.md` |
| Consultas sin respuesta esperada; métricas sin medida de recuperación | Conjunto de referencia (documento y pasaje por consulta), Hit@1/3/5, MRR y pasaje completo por estrategia | `datos/conocimiento/evaluacion/`, `backend/evaluate_chunking.py` |
| C7 depende de los datos de pacientes | Reformulada sobre el corpus: "¿Qué antibióticos para el impétigo debe evitar una persona alérgica a la penicilina?" | `consultas_referencia.json` |
| La segmentación por regex corta en "Dr.", "p. ej.", "mg." | Divisor que no corta en abreviaturas ni cuando la oración sigue en minúscula; tope de 256 palabras por oración para texto de PDF sin puntuación | `backend/chunking.py`, pruebas |
| Infraestructura no confirmada (tier y versión de Atlas) | Script que imprime despliegue, versión, colecciones, validadores e índices vectoriales | `scripts/verificar_atlas.py` |

## 2. Justificación del modelo documental (texto para el informe)

Una parte del dominio es relacional y lo reconocemos: el catálogo de síntomas, medicamentos y tratamientos es estable, está muy interrelacionado y un modelo relacional lo representaría bien, con integridad referencial más fuerte. También es cierto que PostgreSQL con pgvector permite búsqueda vectorial con filtros. La elección de MongoDB no se apoya en que lo relacional no pueda, sino en tres partes del problema donde el documento encaja mejor y en que todo vive en una sola base:

1. **Resultados de laboratorio heterogéneos.** Un hemograma es un valor numérico con unidad; una biopsia, un cultivo o una PCR son informes de texto libre. En relacional habría que elegir entre una tabla por tipo de examen o columnas genéricas `valor_texto`/`valor_numero` casi siempre nulas. Aquí `resultado` cambia de forma según `formato`, y el validador lo controla con `oneOf`, sin perder la validación.
2. **Imágenes con descripción variable y su vector.** Cada imagen guarda metadatos, una descripción visual que cambia según la lesión (colores, texturas, región) y su embedding de 1024 valores en el mismo documento, con el binario en GridFS. La búsqueda texto→imagen e imagen→imagen se hace sobre esa misma colección.
3. **Chunks del RAG.** Texto, vector, estrategia, idioma y fecha están en un solo documento, y `$vectorSearch` filtra por esos campos en la misma operación. El mismo documento sirve para el experimento: cambiar de estrategia es cambiar un filtro, no una tabla.

Además, el diseño evita joins en los accesos frecuentes:

| Consulta | Cómo se resuelve | ¿Join? |
|---|---|---|
| C1 · afecciones por síntomas | `find`/`aggregate` sobre `diagnosticos_dermatologicos` con el índice multikey `sintomas.nombre` | No |
| Síntomas probables de un diagnóstico (consulta 03) | Se leen del arreglo embebido `sintomas` | No |
| Alergias del paciente para evaluar riesgos (05, 06) | Embebidas en `pacientes` | No |
| Historia de un año del paciente | Un documento bucket `{paciente_id, anio}` | No |
| Chunks top-k por estrategia, idioma y fecha | `$vectorSearch` con filtros sobre `chunks` | No |
| Fuentes de una respuesta RAG | Lectura de `documentos_conocimiento` por los `doc_id` recuperados | Lectura por `_id`, sin `$lookup` |
| Prevalencia de un diagnóstico en historias (C1) | `$lookup` con `$count` a `diagnosticos_asignados` | Sí, deliberado: los diagnósticos asignados crecen sin límite y no se embeben |

## 3. Documentos de ejemplo (JSON extendido válido)

Exportados de la base con `bson.json_util` en modo relajado. `ObjectId` y fechas usan `$oid` y `$date`, así que se insertan con sus tipos reales y pasan los validadores.

**Diagnóstico con síntomas embebidos** (referencia extendida; se muestran 3 de sus síntomas):

```json
{
  "_id": {"$oid": "6b170381f44088d7867432ab"},
  "nombre": "Impétigo",
  "categoria": "Infecciosas / Bacteriana",
  "sintomas": [
    {"sintoma_id": {"$oid": "6b170381f44088d786743286"}, "nombre": "Costras melicéricas"},
    {"sintoma_id": {"$oid": "6b170381f44088d786743284"}, "nombre": "Vesículas"},
    {"sintoma_id": {"$oid": "6b170381f44088d786743287"}, "nombre": "Exudado"}
  ],
  "tratamientos_ids": [{"$oid": "6b170381f44088d7867432e9"}]
}
```

**Paciente** (alergias embebidas, sin arreglos de ids):

```json
{
  "_id": {"$oid": "6b170382f44088d786743302"},
  "codigo_paciente": "DERM-0001",
  "nombre_completo": "Laura Gómez Restrepo",
  "fecha_nacimiento": {"$date": "1994-03-12T00:00:00Z"},
  "fecha_defuncion": null,
  "lugar_residencia": {"pais": "Colombia", "ciudad": "Manizales"},
  "alergias": [{"sustancia": "Penicilinas", "reaccion": "Urticaria generalizada en 2009"}]
}
```

**Historia médica** (bucket de un año):

```json
{
  "_id": {"$oid": "6b170382f44088d786743303"},
  "paciente_id": {"$oid": "6b170382f44088d786743302"},
  "anio": 2016,
  "n_episodios": 1,
  "episodios": [
    {"fecha": {"$date": "2016-04-18T00:00:00Z"}, "observaciones": "Consulta por prurito intenso en pliegues de codos y rodillas desde la infancia. Antecedente de asma y rinitis."}
  ]
}
```

**Resultados de laboratorio con dos formas:**

```json
{
  "_id": {"$oid": "6b170382f44088d786743316"},
  "paciente_id": {"$oid": "6b170382f44088d786743302"},
  "historia_medica_id": {"$oid": "6b170382f44088d786743315"},
  "fecha": {"$date": "2026-01-15T00:00:00Z"},
  "tipo_examen": "Hemograma",
  "formato": "JSON",
  "resultado": {"parametro": "Eosinófilos", "valor": 5.1, "unidad": "%", "observaciones": "Mejoría"}
}
```

```json
{
  "_id": {"$oid": "6b170382f44088d78674330f"},
  "paciente_id": {"$oid": "6b170382f44088d786743302"},
  "historia_medica_id": {"$oid": "6b170382f44088d78674330d"},
  "fecha": {"$date": "2021-01-22T00:00:00Z"},
  "tipo_examen": "PCR viral",
  "formato": "TXT",
  "resultado": {"prueba": "PCR VHS-1/VHS-2", "informe": "PCR positiva para VHS-1. Negativa para VHS-2.", "observaciones": "Confirma eccema herpético"}
}
```

**Consulta registrada** (trazabilidad del experimento; se muestran 2 de los 5 resultados; viene de la corrida de prueba con el embedding local, ver sección 4):

```json
{
  "_id": {"$oid": "6b1704b046ee10b2b89227b2"},
  "texto": "Me salen manchas blancas en la cara y las manos que no duelen, ¿qué podría ser?",
  "modo": "vector",
  "estrategia_chunking": "sentence-aware",
  "top_k": 5,
  "modelo": "hash-local",
  "origen": "experimento",
  "experimento_id": "20261207-1910-hash-local-k5",
  "consulta_referencia_id": "C10",
  "latencia_ms": 1344.7,
  "fecha": {"$date": "2026-12-07T19:10:20.234Z"},
  "filtros": {},
  "resultados": [
    {"rank": 1, "score": 0.4658, "chunk_id": {"$oid": "6b1704751bae9030c68a5ce6"}, "doc_id": {"$oid": "6b17047379928ca5ab359bd8"}, "nombre_archivo": "vitiligo__sintomas.txt"},
    {"rank": 2, "score": 0.4285, "chunk_id": {"$oid": "6b17047e1bae9030c68a7b25"}, "doc_id": {"$oid": "6b17047479928ca5ab359c5e"}, "nombre_archivo": "Candidiasis Cutánea.pdf"}
  ],
  "hit_documento": true,
  "hit_pasaje": false
}
```

Un chunk tiene la forma `{doc_id, chunk_index, estrategia_chunking, chunk_texto, embedding, modelo, idioma, fecha, fecha_ingesta, contenido_sha256}`, con `embedding` de exactamente 1024 números.

## 4. Experimento de chunking

- **Conjunto de referencia:** [consultas_referencia.json](../datos/conocimiento/evaluacion/consultas_referencia.json). Para cada consulta C1–C10 están los documentos que la responden y un pasaje literal del corpus. Una prueba automática comprueba que los documentos existen y que el pasaje aparece tal cual.
- **Variable única:** la estrategia. El modelo, el `top_k`, el corpus y las consultas son los mismos; solo cambia el filtro `estrategia_chunking` de la búsqueda vectorial.
- **Métricas:** Hit@1, Hit@3, Hit@5 (un chunk de un documento relevante entre los primeros n), MRR (1/posición del primer relevante) y pasaje completo@5 (algún chunk contiene el pasaje entero, es decir, la estrategia no partió la respuesta). Se conservan el número de chunks y su longitud.
- **Trazabilidad:** cada consulta queda en `consultas` con sus chunks, puntajes y posiciones, y cada resumen por estrategia en `evaluaciones`.

Para ejecutarlo con el modelo real, con `JINA_API_KEY` en `.env`:

```powershell
python -m backend.load_conocimiento      # genera chunks y vectores jina-clip-v2
python -m backend.evaluate_chunking      # escribe datos/conocimiento/evaluacion/resultados_jina-clip-v2.md
```

Sin `JINA_API_KEY`, el sistema usa un embedding local de respaldo (`hash-local`, una bolsa de palabras) que sirve para probar el flujo pero no para reportar resultados. La primera corrida de prueba con ese respaldo dio Hit@5 de 0,70 (fixed-size), 0,60 (sentence-aware) y 0,40 (semantic). Con un umbral de 0,8, `semantic` parte casi en cada oración (17 palabras por chunk en promedio), porque la similitud entre oraciones con bolsa de palabras es baja. Con jina-clip-v2 hay que volver a medirlo y, si sigue igual, ajustar el umbral dentro del rango 0,75–0,85 del plan.

## 5. Corpus

[datos/conocimiento/CORPUS.md](../datos/conocimiento/CORPUS.md) se genera con `python scripts/resumen_corpus.py`. Tiene 179 documentos (140 en español y 39 en inglés), 28 afecciones, 2.052 chunks fixed-size y 5.616 sentence-aware, y la lista de las 41 fuentes con su licencia.

**Pendiente del equipo:** Mayo Clinic, la enciclopedia de MedlinePlus (A.D.A.M.), MSD y KidsHealth tienen derechos reservados. Los textos que las citan deben ser redacción propia con cita, no copia, y los PDF completos de revistas no deberían quedar en un repositorio público. Las fuentes marcadas "Verificar" hay que revisarlas antes de la entrega.

## 6. Infraestructura

Con la URI de Atlas en `.env`:

```powershell
python scripts/verificar_atlas.py > docs/evidencia_atlas.txt
```

El script imprime si el despliegue es Atlas (hosts `*.mongodb.net`), la versión del servidor, el replica set, cada colección con sus documentos y los campos obligatorios de su validador, y los índices `chunks_vector_index` e `imagenes_vector_index` con su estado, dimensiones y filtros. Junto con una captura del panel de Atlas que muestre el tier del clúster, reemplaza la fila "M0 según el informe; confirmar el tier actual". La versión que se reportó en la Entrega I (8.3.11, build de Windows) era la del servidor local.

**Cuotas de Jina:** hay que revisar en el panel de Jina los tokens disponibles de la clave. El consumo está acotado porque cada chunk se vectoriza una sola vez: `load_conocimiento` guarda un `contenido_sha256` y no vuelve a llamar a la API si el texto, el modelo y la versión del chunking no cambiaron. Si se agota la cuota, la API sigue funcionando con el embedding local de respaldo, pero los resultados del experimento deben reportarse con jina-clip-v2.
