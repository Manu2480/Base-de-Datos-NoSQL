# **Plan de mejoras · DermAssist** 

Revisión de la Entrega I – Bases de Datos No Relacionales 

Blanca Lucy García · Alejandra Montoya · Manuela Vallejo 

**3.8 6 179** Nota Entrega I Frentes de trabajo Documentos ya en el corpus (es/en) 

El profesor valoró la implementación (API, inicialización, chunking y pruebas). Las debilidades están en **la justificación del modelo no relacional** , en un esquema que **reproduce un diseño normalizado** y en un **experimento sin métricas de recuperación** . Este plan convierte cada observación en tareas concretas. 

## **Lo que ya tenemos a favor** 

- Corpus con **179 documentos en español e inglés** , cada uno con su fuente (MedlinePlus, StatPearls, guías colombianas y españolas), además de los PDFs originales. 

- Índice multikey sobre `sintomas_ids` ya creado en `01-esquema.js` . 

- `resultados_laboratorio` ya tiene el campo `formato` : base para mostrar estructuras distintas por tipo de examen. 

- Consultas NoSQL, API, init_db.py, estrategias de chunking y pruebas automatizadas funcionando. 

## **1. Justificación de NoSQL** 

### **PRIORIDAD ALTA** 

- _Es lo que más pesa. El profesor pide argumentos que salgan del problema, no una lista de características de MongoDB._ 

- ☐ **Reconocer que el catálogo clínico es relacional** (síntomas, medicamentos, tratamientos) y que PostgreSQL con pgvector también serviría. Decirlo de frente da credibilidad. 

- ☐ **Mostrar dónde gana el modelo documental** , con un documento de ejemplo para cada caso: 

   - `resultados_laboratorio` : cada tipo de examen tiene una estructura distinta (KOH, biopsia, cultivo, hemograma). Mostrar 2 o 3 documentos con formas diferentes. 

   - `imagenes` : la descripción visual cambia según la lesión; binario (GridFS), metadatos y vector quedan juntos. 

   - – `chunks` : texto, vector, estrategia y metadatos en un solo documento, filtrados en el mismo `$vectorSearch` . 

   - Contexto del paciente para la IA en una sola lectura (consulta 06). 

- ☐ **Tabla «consulta → cómo se resuelve»** indicando cuáles no necesitan $lookup gracias al diseño. 

## **2. Rediseño de embedding** **<u>y referencing</u>** 

### **PRIORIDAD ALTA** 

_El profesor encontró contradicciones: arreglos de ids que crecen sin límite y un $lookup evitable._ 

- ☐ **Patrón de referencia extendida:** guardar `sintomas: [{sintoma_id, nombre}]` dentro de cada diagnóstico. Desaparece el $lookup a síntomas de la consulta 01. Igual con un resumen de los tratamientos. 

- ☐ **Quitar** `diagnosticos_asignados_ids` **e** `historias_clinicas_ids` **de pacientes.** La relación ya existe por `paciente_id` en la colección hija, con su índice. 

Página 1 

DermAssist · Plan de mejoras Entrega I 

- ☐ **Episodios sin límite:** sacarlos a una colección `episodios` , o aplicar el patrón bucket (una historia por año o por N episodios). Justificar la elección. 

## **3. Corpus definido** 

**PRIORIDAD ALTA** 

_Falta lo esencial para un RAG: fuentes, licencias, idioma y volumen._ 

- ☐ **Tabla del corpus:** fuente, URL, licencia, idioma, número de documentos y número de chunks. 

- ☐ **Verificar la licencia de cada fuente.** No todas permiten reutilización libre (por ejemplo, confirmar la de StatPearls). 

- ☐ **Decidir el idioma (RF02).** Propuesta: mantener es y en, argumentando que jina-clip-v2 es multilingüe. Experimento extra: preguntar en español y ver si recupera documentos en inglés. 

- ☐ Quitar el archivo .docx suelto ( `celulitis__sintomas.docx` ). 

## **4. Experimento de chunking medible** 

### **PRIORIDAD ALTA** 

_El cambio más llamativo: hoy no hay respuesta esperada por consulta ni ninguna métrica de recuperación._ 

- ☐ **Conjunto de referencia:** para cada una de las 10 consultas, el `doc_id` y el pasaje que la responde. 

- ☐ **Métricas:** Hit@1, Hit@3, Hit@5 y MRR por estrategia (fija, por oraciones, semántica), en tabla y gráfico comparativo. 

- ☐ **Usar la colección** `consultas` para registrar cada búsqueda: 

```
{ "texto": "...", "estrategia": "semantica", "k": 5,
  "resultados": [{ "chunk_id": {"$oid": "..."}, "doc_id": "...", "score": 0.83, "rank": 1 }],
  "hit": true, "latencia_ms": 120, "fecha": {"$date": "2026-12-07T00:00:00Z"} }
```

- ☐ **Cambiar C7** por una consulta que dependa del corpus y no de los datos de pacientes. 

- ☐ **Arreglar el divisor de oraciones** para que no corte en «Dr.», «p. ej.» o «mg.» (lista de excepciones, o pysbd/spaCy), con un test. 

## **5. Validación e índices** 

### **PRIORIDAD MEDIA** 

_Solo 3 de las 14 colecciones tienen validador, y chunks no exige los campos por los que filtra el índice vectorial._ 

- ☐ Validadores $jsonSchema en **las 14 colecciones** , incluidas las clínicas (pacientes, diagnósticos asignados, historias). 

- ☐ En `chunks` , hacer obligatorios `idioma` , `fecha` , `estrategia_chunking` y `embedding` . 

- ☐ Revisar que cada consulta use un índice, con su `explain()` como evidencia. 

## **6. Arreglos rápidos** 

### **PRIORIDAD BAJA** 

_Poco esfuerzo, pero el profesor los señaló explícitamente._ 

- ☐ Ejemplos en **JSON extendido válido** : `{"$oid": ...}` y `{"$date": ...}` , no «ObjectId(...)» entre comillas. 

- ☐ **Evidencia de Atlas:** captura del clúster (tier y región) y salida de `db.version()` conectados a Atlas. La versión reportada antes era de un build de Windows local. 

- ☐ Documentar las **cuotas de la API de Jina** y qué pasa si se agotan (caché de embeddings o modelo alternativo). 

Página 2 

DermAssist · Plan de mejoras Entrega I 

**PRIORIDAD EXTRA** 

## **7. Extras para que quede cool** 

_No los pidió el profesor, pero hacen brillar la sustentación._ 

- ☐ **Búsqueda híbrida** (texto + vector) comparada contra la vectorial pura. 

- ☐ **Respuestas RAG con citas** que enlacen a la fuente de cada chunk usado. 

- ☐ **Demo texto → imagen** : «placas rojas con escamas» devuelve imágenes de psoriasis. 

- ☐ **Dashboard del experimento** con Hit@k por estrategia. 

- ☐ Actualizar el **diagrama drawio** con el nuevo diseño. 

Página 3 

DermAssist · Plan de mejoras Entrega I 

## **Reparto y seguimiento** 

Orden sugerido: **4 → 3 → 2 → 5 → 1 → 6** . El experimento y el corpus son la base de la justificación, y es más fácil escribirla al final con el diseño ya corregido. 

|**#**|**Frente**|**Prioridad**|**Responsable**|**Fecha**|**Estado**|
|---|---|---|---|---|---|
|4|Experimento medible (Hit@k,<br>consultas)|**Alta**||||
|3|Corpus: tabla, licencias, idioma|**Alta**||||
|2|Rediseño embedding / referencing|**Alta**||||
|5|Validadores e índices|**Media**||||
|1|Reescribir justificación NoSQL|**Alta**||||
|6|JSON válido, Atlas, cuotas Jina|**Baja**||||
|7|Extras|**Extra**||||



Página 4 

DermAssist · Plan de mejoras Entrega I 

