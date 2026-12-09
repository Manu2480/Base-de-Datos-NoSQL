**Universidad de Caldas** 

# **Bases de datos no relacionales** 

# **Plantilla Entrega 1. Proyecto Final** 

## **Información del grupo** 

|**Campo**|**Información del grupo**|
|---|---|
|Nombre del<br>proyecto|DermAssist: Sistema RAG NoSQL para enfermedades dermatológicas|
|Dominio de<br>datos|Enfermedades dermatológicas, síntomas, diagnósticos, tratamientos, medicamentos, imágenes<br>clínicas y documentos de conocimiento|
|Modalidad|Terna|
|Integrante 1|Blanca Lucy García García · 46143 · blanca.garcia46143@ucaldas.edu.co|
|Integrante 2|Alejandra Montoya Rojas · 36751 · alejandra.montoya36751@ucaldas.edu.co|
|Integrante 3|Manuela Vallejo Toro · 28239 · manuela.vallejo28239@ucaldas.edu.co|
|Repositorio Git|Manu2480/Base-de-Datos-NoSQL|
|Infraestructura|Opción A: MongoDB Atlas; la aplicación usa<br>`MONGODB_URI`y la base<br>`vector_db`por defecto|
|Lenguaje de la<br>API|Python + FastAPI|
|Fecha de<br>entrega|Octubre de 2026|



Este documento diligencia la plantilla con la información disponible en el informe del proyecto y en el código actual. Los datos marcados como **pendientes** deben ser completados por el grupo antes de convertir el documento a PDF. 

# **1. Documento de análisis** 

## **1.1 Universo del discurso** 

DermAssist modela información sobre enfermedades, afecciones y lesiones dermatológicas. El sistema centraliza características clínicas, síntomas, manifestaciones visuales, tratamientos, medicamentos, contraindicaciones, historias médicas, resultados de laboratorio, imágenes y documentos de conocimiento. Se diferencia entre un diagnóstico dermatológico establecido —la descripción general de una afección— y un diagnóstico asignado —la ocurrencia de esa afección en un paciente y fecha determinados—. 

El sistema está dirigido a usuarios académicos y de consulta informativa. Debe permitir buscar afecciones a partir de síntomas o texto libre, consultar tratamientos asociados, revisar riesgos de medicamentos según alergias, recuperar documentos y fragmentos relevantes, comparar imágenes de lesiones y generar respuestas en español con contexto y fuentes mediante RAG. No sustituye la valoración de un profesional de la salud y no debe operarse con datos reales de pacientes. 

Los datos son heterogéneos y semiestructurados: hay atributos clínicos variables, arreglos de síntomas y medicamentos, documentos de texto, imágenes y resultados de laboratorio con estructuras propias. MongoDB es 

adecuado porque permite documentos flexibles, combinación de embedding y referencing, referencias entre colecciones, índices de texto y búsqueda vectorial en Atlas. 

El código implementado está en `backend/` : <u>main.py</u> expone la API, <u>mongo.py</u> administra la conexión y conversión BSON, <u>init_db.py</u> crea colecciones, validadores e índices, chunking.py implementa las estrategias y ai.py integra Jina y Groq. 

## **1.2 Fuentes y volumen de datos** 

|**Fuente o tipo de dato**|**Uso en el sistema**|**Estado**|
|---|---|---|
|Documentos de conocimiento sobre<br>dermatología|Texto para ingesta, fragmentación,<br>embeddings y RAG|Implementado en<br>`documentos_conocimiento`|
|Registros de diagnósticos, síntomas,<br>medicamentos y tratamientos<br>Imágenes de lesiones|Consultas clínicas de demostración y<br>relaciones del dominio<br>Almacenamiento en GridFS,<br>metadatos y similitud visual|Esquema y endpoints<br>implementados<br>Endpoint implementado;<br>dataset final pendiente|
|Historias médicas y resultados de<br>laboratorio|Consultas por paciente y trazabilidad<br>clínica|Colecciones y endpoints<br>implementados|
|Embeddings generados por Jina|Búsqueda semántica de texto e<br>imágenes|Requiere<br>`JINA_API_KEY`|



La Entrega 2 exige como mínimo 100 documentos de texto y 50 imágenes. El repositorio no contiene evidencia verificable del conteo final de ese dataset; por tanto, **el número real de documentos e imágenes queda pendiente de registrar** . 

## **1.3 Requerimientos funcionales** 

|**ID**|**Requerimiento**|**Operación o componente**<br>**MongoDB**|**Endpoint implementado**|
|---|---|---|---|
|RF-<br>01|Búsqueda semántica sobre<br>documentos fragmentados|`$vectorSearch`en<br>`chunks`con<br>`chunks_vector_index`|`POST /api/search`con<br>`modo=vector`|
|RF-<br>02|Filtrar la búsqueda por idioma,<br>fecha y estrategia|`$vectorSearch.filter`y filtros de<br>aplicación|`POST /api/search`|
|RF-<br>03|Búsqueda de texto completo|Índice de texto; fallback<br>controlado a expresión regular|`POST /api/search`con<br>`modo=text`|
|RF-<br>04|Búsqueda de imágenes<br>similares a una imagen|Embedding visual +<br>`$vectorSearch`en<br>`imagenes`|`POST /api/images/search`|
|RF-<br>05|Búsqueda de imágenes a<br>partir de texto|Embedding textual y<br>`$vectorSearch`visual|`POST /api/images/search-text`|
|RF-<br>06|Respuesta generada con<br>contexto recuperado|Recuperación de chunks +<br>Groq/Llama|`POST /api/rag`|
|RF-<br>07|Consultar y registrar el<br>historial de consultas de un<br>usuario|Documento en<br>`usuarios`con<br>arreglo de consultas y/o<br>`consultas`|`GET/POST /api/users/{user_id}/queries`|
|RF-|Consultar diagnósticos y|Referencias y agregaciones entre|`GET /api/diagnoses`,<br>`GET`|
|08|tratamientos relacionados|colecciones|`/api/diagnoses/{diagnosis_id}/treatments`|
|RF-<br>09|Consultar historia y secuencia<br>de diagnósticos de un<br>paciente|Referencias por<br>`paciente_id`e<br>`historia_medica_id`|`GET /api/patients/{patient_id}/history`y<br>`/diagnosis-sequence`|
|RF-<br>10|Detectar riesgos de<br>medicamentos considerando<br>alergias|Lectura de pacientes,<br>diagnósticos y medicamentos|`GET`<br>`/api/patients/{patient_id}/medication-`<br>`risks`|
|RF-<br>11|Ingerir documentos con una o<br>varias estrategias de chunking|Inserción en<br>`documentos_conocimiento`y<br>`chunks`|`POST /api/documents`y<br>`POST /api/ingest`|



## **1.4 Patrones de acceso** 

**# Patrón de acceso** 

- 1<sup>Recuperar los top-k chunks por similitud,</sup> 

- filtrando idioma, fecha o estrategia 

- 2<sup>Buscar texto completo en chunks o</sup> documentos 

- 3<sup>Recuperar contexto y generar una</sup> 

- respuesta RAG con fuentes 

- 4<sup>Ingerir un documento, fragmentarlo y</sup> 

- guardar embeddings por estrategia 

- 5<sup>Buscar una imagen similar o buscar</sup> imágenes mediante texto 

- 6<sup>Consultar historia, secuencia diagnóstica y</sup> riesgos de medicamentos 

- 7 Guardar la consulta de un usuario 

**Lectura o Frecuencia Colecciones involucradas escritura** Alta Lectura `chunks` , `documentos_conocimiento` Alta Lectura `chunks` , `documentos_conocimiento chunks` , `documentos_conocimiento` , Alta Lectura servicio Groq Media Escritura `documentos_conocimiento` , `chunks` Media Lectura/escritura `imagenes` , GridFS `pacientes` , `historias_medicas` , Media Lectura `diagnosticos_asignados` , `medicamentos` , `tratamientos` Media Escritura `usuarios` , `consultas` 

# **2. Justificación del modelado NoSQL** 

## **2.1 Embedding vs. referencing por relación** 

|**Relación**|**Cardinalidad**|**Estrategia**|**Patrón de acceso que la justifica**|**Riesgo considerado**|
|---|---|---|---|---|
|Usuario →<br>historial de<br>consultas|1:N acotado|Híbrida: usuario con<br>historial pequeño y<br>colección<br>`consultas`<br>disponible|Consultar rápidamente el historial<br>del usuario|El arreglo debe limitarse<br>o archivarse para evitar<br>crecimiento ilimitado|
|Documento →<br>metadatos|1:1|Embedded|El nombre, idioma, tipo, fuente y<br>fecha se recuperan con el texto|Bajo; son datos<br>pequeños<br>El binario se conserva|
|Documento →<br>imágenes|1:N|Referenced/híbrida|Las imágenes tienen ciclo de vida,<br>embeddings y binarios propios|en GridFS; no se<br>incrusta en el<br>documento|
|Documento →<br>chunks|1:N|Referenced|La búsqueda vectorial opera sobre<br>chunks independientes y cada<br>estrategia genera sus propios<br>registros|Muchos documentos y<br>vectores de 1024<br>dimensiones|
|Diagnóstico →<br>síntomas|N:M|Referenced|Un síntoma puede asociarse a<br>varias afecciones|Requiere resolver<br>referencias en consultas<br>Cambios en|
|Tratamiento|||El tratamiento referencia el|medicamentos|
|→<br>medicamentos|N:M|Híbrida|medicamento y embebe pautas<br>generales acotadas|compartidos deben<br>mantenerse<br>consistentes|
|Paciente →<br>alergias|1:N acotado|Embedded|Las alergias se consultan junto con<br>el paciente para evaluar riesgos|Mantener la lista<br>acotada y proteger<br>datos clínicos|
|Paciente →<br>historias<br>médicas|1:N creciente|Referenced|Las historias y episodios crecen<br>independientemente|Se requieren índices por<br>`paciente_id`|
|Historia →<br>imágenes y<br>laboratorios|1:N|Referenced|Son recursos independientes y<br>potencialmente grandes|Integridad de<br>referencias y<br>crecimiento|



## **2.2 Comparación general** 

**Criterio** 

**Referencing** 

**Decisión del grupo** 

**Embedding** 

**Criterio Embedding Referencing Decisión del grupo** Puede requerir Embedding para metadatos, alergias y Lecturas en una Muy eficiente para datos consultas adicionales pautas; referencing para entidades sola operación dependientes y pequeños o `$lookup` independientes Simple en un documento; Referencing para síntomas, Actualizaciones y Centraliza entidades duplicar dificulta mantener medicamentos, diagnósticos e imágenes consistencia compartidas consistencia reutilizables Adecuado para arreglos Maneja mejor Tamaño y Referencing para historias, chunks, acotados; riesgo de crecimiento crecimiento imágenes y laboratorios documento grande independiente Datos compartidos Puede duplicarlos Permite reutilización Referencing entre documentos Necesidad de Se acepta en consultas de diagnóstico y Menor Puede ser necesaria `$lookup` recuperación de fuentes 

# **3. Diseño del esquema NoSQL** 

## **3.1 Catálogo de colecciones** 

|**Colección**|**Propósito**|**Estrategia**|**Referencias**|**Volumen**<br>**estimado**|
|---|---|---|---|---|
|`usuarios`|Usuarios y datos de<br>sesión/historial|Embedded/híbrida|`consultas`|Pendiente|
|`documentos_conocimiento`|Fuentes textuales para<br>el sistema RAG|Híbrida|`imagenes`,<br>`chunks`|Mínimo<br>esperado:<br>100|
|`imagenes`|Metadatos y<br>embedding visual de<br>imágenes|Referenced;<br>binario en GridFS|`documentos_conocimiento` <br>diagnósticos, pacientes|,<br>Mínimo<br>esperado: 50<br>Variable;|
||Fragmentos|||varias|
|`chunks`|vectorizados por<br>estrategia|Referenced|`documentos_conocimiento`|estrategias<br>por<br>documento|
|`consultas`|Consultas persistidas<br>de usuarios|Referenced|`usuarios`|Pendiente|
||Resultados de|||Opcional; se|
|`evaluaciones`|evaluación<br>RAG/chunking|Referenced|`consultas`|poblará al<br>medir|
|`diagnosticos_dermatologicos`|<sup>Catálogo de</sup><br>afecciones|Referenced|`sintomas`,<br>`tratamientos`|Pendiente|
|`sintomas`|Síntomas reutilizables <br>Indicaciones,|Independiente|Diagnósticos por ID<br>Tratamientos y|Pendiente|
|`medicamentos`|contraindicaciones e<br>interacciones|Híbrida|medicamentos<br>relacionados|Pendiente|
|`tratamientos`|Tratamientos de<br>referencia|Híbrida|Diagnósticos y<br>medicamentos|Pendiente|
|`diagnosticos_asignados`|Diagnósticos de un<br>paciente|Híbrida|`pacientes`,<br>`historias_medicas`|Pendiente|
|`pacientes`|Datos del paciente y<br>alergias|Embedded/híbrida|Historias y diagnósticos|Pendiente;<br>usar datos<br>ficticios|
|`historias_medicas`|Episodios clínicos|Referenced|Paciente, imágenes,<br>laboratorios|Pendiente|
|`resultados_laboratorio`|Resultados clínicos<br>semiestructurados|Referenced|Paciente e historia|Pendiente|



## **3.2 Documentos de ejemplo** 

Los siguientes ejemplos reflejan los nombres y campos usados por el código. Los vectores se abrevian en este documento; en MongoDB deben contener exactamente 1024 valores numéricos. 

#### **`documentos_conocimiento`** 

```
{
```

```
  "_id": "ObjectId(...)",
  "nombre_archivo": "guia_psoriasis_2026.txt",
  "tipo_documento": "Texto",
  "idioma": "es",
```

```
  "fuente": "Guía académica de dermatología",
```

```
  "contenido_texto": "La psoriasis es una enfermedad inflamatoria crónica de la piel caracterizada por pl
```

```
  "fecha": "ISODate('2026-01-10T00:00:00Z')"
```

```
}
```

#### **`chunks`** 

```
{
  "_id": "ObjectId(...)",
  "doc_id": "ObjectId(...)",
  "chunk_index": 0,
```

```
  "estrategia_chunking": "sentence-aware",
```

```
  "chunk_texto": "La psoriasis es una enfermedad inflamatoria crónica de la piel.",
  "embedding": [0.023, -0.117, 0.204, "... 1024 valores ..."],
  "modelo": "jina-clip-v2",
```

```
  "idioma": "es",
```

```
  "fecha": "ISODate('2026-01-10T00:00:00Z')",
```

```
  "fecha_ingesta": "ISODate('2026-03-16T00:00:00Z')"
```

```
}
```

#### **`imagenes`** 

```
{
  "_id": "ObjectId(...)",
  "paciente_id": "ObjectId(...)",
  "historia_medica_id": "ObjectId(...)",
  "diagnostico_id": "ObjectId(...)",
  "archivo": "lesion_codo_001.jpg",
  "archivo_file_id": "ObjectId(...)",
  "descripcion_visual": {
    "colores": ["rojizo", "blanquecino"],
    "texturas": ["descamación"],
    "region_corporal": "codo"
  },
  "embedding_visual": [0.12, -0.08, 0.31, "... 1024 valores ..."],
```

- `"modelo_embedding": "jina-clip-v2",` 

```
  "fecha_registro": "ISODate('2026-03-15T11:00:00Z')"
```

```
}
```

El embedding visual se calcula sobre el contenido binario de la imagen mediante Jina; no se calcula sobre la ruta o el nombre del archivo. El binario se guarda con GridFS. 

```
diagnosticos_dermatologicos
```

```
{
  "_id": "ObjectId(...)",
  "nombre": "Psoriasis",
  "categoria": "Inflamatoria y autoinmune",
  "descripcion": "Afección inflamatoria crónica de la piel.",
  "sintomas_ids": ["ObjectId(...)"],
  "manifestaciones_visuales": ["Placas rojizas", "Escamas blanquecinas"],
  "tratamientos_ids": ["ObjectId(...)"]
}
```

### **`pacientes` y** **`historias_medicas`** 

```
{
  "_id": "ObjectId(...)",
  "codigo_paciente": "PAC-001",
  "nombre_completo": "Paciente ficticio",
  "fecha_nacimiento": "ISODate('1990-05-20T00:00:00Z')",
  "lugar_residencia": {"pais": "Colombia", "ciudad": "Manizales"},
  "alergias": [{"sustancia": "Penicilina", "reaccion": "Urticaria"}],
  "diagnosticos_asignados_ids": ["ObjectId(...)"],
  "historias_clinicas_ids": ["ObjectId(...)" ]
}
{
  "_id": "ObjectId(...)",
  "paciente_id": "ObjectId(...)",
  "episodios": [{
    "fecha": "ISODate('2026-03-15T10:30:00Z')",
    "diagnosticos_asignados_ids": ["ObjectId(...)"],
    "observaciones": "Placas eritemato-descamativas.",
    "imagenes_ids": ["ObjectId(...)"],
    "resultados_laboratorio_ids": ["ObjectId(...)"]
  }]
}
```

# **4. Índices y schema validation** 

## **4.1 Estrategia de índices** 

|**Colección**|**Índice**|**Tipo**|**Campos**|**Consulta o**<br>**patrón**|
|---|---|---|---|---|
|`documentos_conocimiento`|`idx_fecha_idioma`|Compuesto|`{ fecha: 1, idioma:`<br>`1 }`|Filtrar<br>fuentes por<br>fecha e<br>idioma|
|`documentos_conocimiento`|`idx_documentos_texto`|Texto|`{ nombre_archivo:`<br>`"text",`<br>`contenido_texto:`<br>`"text" }`|Búsqueda<br>textual de<br>documentos|
|`chunks`|`idx_chunk_documento_estrategia_posicion`|<sup>Compuesto</sup><br>único|`{ doc_id: 1,`<br>`estrategia_chunking:`<br>`1, chunk_index: 1 }`|Orden y no<br>duplicación<br>de chunks|



|**Colección**<br>`chunks`<br>`chunks`|**Índice**<br>`idx_chunks_texto`<br>`chunks_vector_index`|**Tipo**<br>Texto<br>Atlas<br>Vector<br>Search|**Campos**<br>`{ chunk_texto:`<br>`"text" }`<br>`embedding`, 1024<br>dimensiones, cosine;<br>filtros<br>`idioma`,<br>`estrategia_chunking` <br>`fecha`|**Consulta o**<br>**patrón**<br>Búsqueda<br>textual y<br>fallback<br>,<br>Búsqueda<br>semántica y<br>RAG|
|---|---|---|---|---|
|||||Similitud|
|`imagenes`<br>`imagenes`|`imagenes_vector_index`<br>`idx_imagen_diagnostico`|Atlas<br>Vector<br>Search<br>Simple|`embedding_visual`,<br>1024 dimensiones,<br>cosine<br>`{ diagnostico_id: 1`<br>`}`|imagen-<br>imagen y<br>texto-<br>imagen<br>Imágenes<br>asociadas a<br>diagnósticos|
|`pacientes`|`idx_codigo_paciente`|Único<br>disperso|`{ codigo_paciente: 1`<br>`}`|<br>Identificar<br>paciente|
|`historias_medicas`|`idx_historia_paciente`|Simple|`{ paciente_id: 1 }`|Historia del<br>paciente|
|`resultados_laboratorio`|`idx_laboratorio_paciente_fecha`|Compuesto|`{ paciente_id: 1,`<br>`fecha: -1 }`|Resultados<br>recientes|



La aplicación no crea automáticamente los índices vectoriales porque Atlas requiere configurarlos desde la interfaz o API de Atlas. La configuración esperada usa `chunks_vector_index` e `imagenes_vector_index` , ambos con 1024 dimensiones y similitud `cosine` ; la inicialización lo deja registrado en init_db.py y la documentación operativa está en <u>API_Y_PLANTILLA.md.</u> 

## **4.2 Reglas de schema validation** 

La implementación aplica `validationLevel: "strict"` y `validationAction: "error"` para `documentos_conocimiento` , `chunks` e `imagenes` . 

```
db.createCollection("documentos_conocimiento", {
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["nombre_archivo", "tipo_documento", "idioma", "contenido_texto", "fecha"],
    properties: {
      nombre_archivo: { bsonType: "string", minLength: 1 },
      tipo_documento: { bsonType: "string" },
      idioma: { bsonType: "string" },
      contenido_texto: { bsonType: "string", minLength: 1 },
      fecha: { bsonType: "date" }
    }
  }},
  validationLevel: "strict",
  validationAction: "error"
});
```

```
db.createCollection("chunks", {
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["doc_id", "chunk_index", "estrategia_chunking", "chunk_texto", "embedding", "modelo"],
    properties: {
      doc_id: { bsonType: "objectId" },
      chunk_index: { bsonType: ["int", "long"], minimum: 0 },
```

```
      estrategia_chunking: { enum: ["fixed-size", "sentence-aware", "semantic"] },
      chunk_texto: { bsonType: "string", minLength: 1 },
      embedding: {
        bsonType: "array", minItems: 1024, maxItems: 1024,
        items: { bsonType: ["double", "int", "long"] }
      },
      modelo: { bsonType: "string" }
    }
  }},
  validationLevel: "strict",
  validationAction: "error"
});
```

# **5. Configuración del entorno** 

**Elemento Valor** Opción MongoDB Atlas, cluster M0 según el informe; confirmar el tier actual Base de datos `vector_db` por defecto Versión de MongoDB Pendiente de confirmar en Atlas Región del cluster Pendiente de confirmar Driver PyMongo `>=4.8,<5` API FastAPI `>=0.115,<1` , ejecutada con Uvicorn Scripts de inicialización `python -m backend.init_db` Variables de entorno `.env` local, basado en .env.example Verificación de conexión `admin.command("ping")` ; `GET /api/health` Embeddings Jina `jina-clip-v2` , 1024 dimensiones; requiere `JINA_API_KEY` LLM Groq, por defecto `llama-3.1-8b-instant` ; requiere `GROQ_API_KEY` Almacenamiento de imágenes GridFS 

No se incluyen credenciales en el repositorio. El notebook original contiene una URI que debe permanecer privada; la aplicación actual lee la URI desde `MONGODB_URI` . 

# **6. Plan de experimento de chunking** 

Las tres estrategias se aplican sobre los mismos documentos, con el mismo modelo de embeddings, recuperación, LLM, prompt y conjunto de consultas. Cada chunk almacena obligatoriamente `estrategia_chunking` . 

## **6.1 Estrategias y parámetros** 

|**Estrategia**|**¿Se**<br>**implementará?**|**Parámetros del código**|**Librería/componente**|**Justificación**|
|---|---|---|---|---|
|`fixed-`<br>`size`|Sí|256 palabras por ventana,<br>solapamiento de 32 palabras|chunking.py|Es una línea base simple<br>para textos extensos|
|`sentence-`<br>`aware`|Sí|Máximo 5 oraciones,<br>solapamiento de 1 oración|Segmentación con<br>expresión regular en<br>`chunking.py`|Conserva oraciones<br>completas y funciona con<br>descripciones clínicas|
|`semantic`|Sí|Umbral por defecto 0.8;<br>máximo 256 palabras;<br>embeddings por oración|Similitud coseno<br>implementada en<br>`chunking.py`y embeddings<br>Jina|Agrupa contenido<br>relacionado y puede separar<br>cambios de tema|



**Hipótesis:** `sentence-aware` puede ofrecer el mejor equilibrio entre coherencia y costo para descripciones dermatológicas; `semantic` podría producir respuestas más relevantes en documentos con cambios temáticos, 

aunque con mayor costo de embeddings; `fixed-size` sirve como referencia y puede cortar listas o explicaciones. 

## **6.2 Conjunto de 10 consultas de prueba** 

|**ID**|**Consulta**|**Qué pone a prueba**|
|---|---|---|
|C1|¿Qué enfermedades de la piel producen placas rojizas con escamas<br>blanquecinas en codos y rodillas?|Relación entre síntomas y<br>afección|
|C2|¿Cuál es el tratamiento tópico recomendado para la dermatitis atópica en<br>niños?|Tratamiento y pauta pediátrica|
|C3|¿Por qué la epidermólisis ampollosa produce ampollas con traumatismos leves<br>y cómo se cuidan las heridas?|Causa genética y cuidados|
|C4<br>C5|¿En qué se diferencian el carcinoma basocelular y el carcinoma espinocelular? <br>¿Qué características de una lesión pigmentada sugieren melanoma según la<br>regla ABCDE?|Comparación de temas<br>Lista que puede fragmentarse|
|C6|¿Qué infecciones cutáneas se transmiten por contacto directo y cómo se<br>tratan?|Información distribuida|
|C7|Una paciente alérgica a la penicilina tiene impétigo, ¿qué antibióticos debería<br>evitar?|Contraindicaciones y alergias|
|C8|¿Cómo se distingue visualmente la rosácea del acné?|Comparación visual|
|C9|¿Qué factores desencadenan los brotes de lupus eritematoso cutáneo y cómo<br>se maneja la enfermedad?|Causas y manejo|
|C10|<sup>Me salen manchas blancas en la cara y las manos que no duelen, ¿qué podría</sup><br>ser?|Lenguaje coloquial y<br>búsqueda semántica|



Métricas planeadas: número total de chunks por estrategia, longitud promedio del chunk y calidad percibida de la 

respuesta en escala de 1 a 5. Los resultados numéricos del experimento todavía no están incluidos en el repositorio y deben diligenciarse en la Entrega 2. 

# **Justificación de las 14 colecciones** 

El informe original definió 11 colecciones de dominio: `diagnosticos_dermatologicos` , `sintomas` , `medicamentos` , 

`tratamientos` , `diagnosticos_asignados` , `pacientes` , `historias_medicas` , `imagenes` , `resultados_laboratorio` , 

`documentos_conocimiento` y `chunks` . El backend conserva esas 11 y agrega tres colecciones de soporte: 

- `usuarios` : representa el actor que realiza consultas y permite guardar un historial acotado de las últimas 50 

- consultas. Es pertinente porque el requerimiento de historial necesita un propietario. 

- `consultas` : queda disponible para una futura trazabilidad normalizada de consultas, respuestas, fuentes y 

- tiempos de recuperación. No reemplaza el historial embebido: el arreglo embebido optimiza la lectura rápida y esta colección permite crecer sin inflar el documento del usuario. 

- `evaluaciones` : permite guardar los resultados del experimento de chunking y de calidad RAG cuando se 

- ejecute la segunda entrega. No es necesaria para la operación mínima actual y puede permanecer vacía hasta que existan mediciones. 

No se necesita crear una clase o entidad Python por cada colección. MongoDB es documental y varias colecciones son catálogos o documentos semiestructurados. En este prototipo se usan modelos Pydantic solo para validar entradas HTTP, mientras MongoDB valida los documentos mediante `$jsonSchema` . Crear 14 clases de dominio sin comportamiento propio duplicaría el esquema y no aportaría valor. 

# **Organización del código** 

```
backend/
  main.py                 # composición de la aplicación y rutas
  mongo.py                # conexión y utilidades BSON
  init_db.py              # colecciones, validadores e índices
  chunking.py             # estrategias de fragmentación
  ai.py                   # embeddings y LLM
  services/file_storage.py # staging validado para Entrega 2
  tests/
frontend/static/          # HTML, JavaScript y CSS
data/incoming/            # archivos de preparación, no versionados
```

La separación por carpetas organiza responsabilidades técnicas; no obliga a crear una entidad por colección. 

# **Preparación de archivos para la Entrega 2** 

Se agregaron rutas de staging para que la interfaz futura pueda subir archivos sin insertarlos todavía en MongoDB: 

|**Tipo**|**Carpeta local**||**Endpoint**|**Validación**|
|---|---|---|---|---|
|Textos académicos<br>`data/`|`incoming/texts/`|`POST`<br>`/api/`|`uploads/texts`|`.txt`o<br>`.md`, máximo 10 MB|
|Imágenes<br>`data/`|`incoming/images/`|`POST`<br>`/api/`|`uploads/images`|`.jpg`,<br>`.jpeg`,<br>`.png`o<br>`.webp`,<br>máximo 20 MB|
|Exámenes de<br>laboratorio<br>`data/`|`incoming/laboratory/`|`POST`<br>`/api/`|`uploads/laboratory`|<sup>JSON UTF-8 válido, máximo 5 MB</sup>|



Estas rutas solo almacenan temporalmente el archivo con un nombre sanitizado. La ingesta posterior leerá los 

textos para crear `documentos_conocimiento` y `chunks` , almacenará las imágenes en GridFS y convertirá los JSON de laboratorio a `resultados_laboratorio` . 

Los 100 textos se obtendrán de Google Académico y deben conservar referencia bibliográfica, URL y condiciones de uso. Los pacientes serán ficticios o anonimizados; los 20 JSON de laboratorio representarán casos clínicos accesibles sin incluir datos personales reales. 

# **Plan de carga de datos estructurados** 

La inicialización crea las 14 colecciones vacías, aplica validaciones e índices y no carga registros clínicos automáticamente. Un script de carga separado deberá insertar registros sintéticos o anonimizados de diagnósticos, síntomas, medicamentos, tratamientos, pacientes, historias, diagnósticos asignados y laboratorios. Las relaciones usarán `ObjectId` y se probarán con consultas de integridad referencial. 

# **Datos que no puedo completar con las fuentes disponibles** 

1. Región, versión y tier exactos del cluster Atlas. 

2. Conteo final verificable de documentos de texto, imágenes y JSON. 

3. Dataset final completo y sus fuentes/licencias. 

4. Resultados numéricos del experimento de chunking. 

5. Evidencias de ejecución en Atlas, capturas o enlaces de demostración. 

6. Cualquier dato real de pacientes: no debe agregarse; usar únicamente datos ficticios o anonimizados. 

# **Referencias de implementación** 

- <u>README_IMPLEMENTACION.md: instalación, ejecución, variables de entorno y limitaciones. backend/main.py: endpoints REST y validación de entradas.</u> 

- <u>backend/init_db.py: colecciones, validadores e índices convencionales.</u> 

- <u>backend/chunking.py: tres estrategias de fragmentación.</u> 

- <u>backend/ai.py: embeddings Jina y generación con Groq.</u> 

- <u>backend/tests/test_api.py</u> y <u>backend/tests/test_chunking.py: pruebas automatizadas.</u> 

- <u>docs/API_Y_PLANTILLA.md: correspondencia entre requerimientos, endpoints e índices.</u> 

# **Evaluación docente** 

_Se conserva esta sección para diligenciamiento del docente._ 

