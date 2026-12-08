# Evidencia en vivo — Casos de prueba obligatorios y verificación (Entrega II)

Ejecutado el **2026-12-08** contra **MongoDB Atlas 8.0.40** (`vector_db`, 14 colecciones con `$jsonSchema`), **Atlas Vector Search** (`chunks_vector_index` e `imagenes_vector_index` en **1024 dimensiones**, `cosine`, estado `READY`), embeddings **`jina-clip-v2`** y generación RAG con **Groq** (`openai/gpt-oss-20b`).

---

## Caso 1 · Búsqueda semántica (`POST /api/search`)

- **Consulta:** `¿Qué enfermedades de la piel producen placas rojizas con escamas blanquecinas en codos y rodillas?`
- **Parámetros:** `mode="vector"`, `estrategia_chunking="fixed-size"`, `top_k=3`
- **Estado:** `HTTP 200 OK` · trazabilidad registrada en `consultas` (`consulta_id: 6b184c4b8869241fae2ad435`)
- **Top 3 resultados:**
  1. `score=0.8173` — `psoriasis-en-placas__sintomas.txt` (*Psoriasis en placas: síntomas, localización y aspecto de las lesiones*)
  2. `score=0.7653` — `ictiosis-vulgar__sintomas.txt` (*Ictiosis vulgar: síntomas y áreas afectadas*)
  3. `score=0.7535` — `rosacea__descripcion.txt` (*Rosácea: qué es, cuáles son sus subtipos y qué la desencadena*)

---

## Caso 2 · Filtros híbridos por idioma y fecha + prueba bilingüe (`POST /api/search`)

### 2a. Con filtros combinados (`idioma="en"`, `fecha` en 2026, `estrategia_chunking="fixed-size"`)
- **Consulta:** `melanoma asymmetry border color ABCDE warning signs`
- **Estado:** `HTTP 200 OK` · 100 % de los resultados cumplen `idioma="en"` y rango de fecha
- **Top 3 resultados:**
  1. `score=0.8245` (`en`) — `general-abcde-rule__guide_en.txt`
  2. `score=0.7545` (`en`) — `melanoma__overview_en.txt`
  3. `score=0.7414` (`en`) — `Melanoma Treatment .pdf`

### 2b. Búsqueda multilingüe (consulta en español sin filtro de idioma — RF02)
- **Consulta:** `alopecia androgenética pérdida de cabello tratamiento minoxidil`
- **Top 5 recuperados (`es` y `en` en el mismo espacio vectorial `jina-clip-v2`):**
  1. `score=0.859` (`es`) — `alopecia-androgenetica__tratamiento.txt`
  2. `score=0.850` (`en`) — `Androgenetic Alopecia.pdf`
  3. `score=0.819` (`en`) — `androgenetic-alopecia__overview_en.txt`
  4. `score=0.813` (`es`) — `Recomendaciones sobre el manejo clínico de la alopecia androgénica_un documento de consenso del Grupo Español de Tricología.pdf`
  5. `score=0.804` (`en`) — `Androgenetic Alopecia.pdf`

---

## Caso 3 · Búsqueda multimodal (texto → imagen, imagen → imagen y chat con foto)

### 3a. Texto → Imagen (`POST /api/images/search-text` + descarga binaria desde GridFS)
- **Consulta:** `melanoma dark asymmetric pigmented skin lesion` (`top_k=3`)
- **Top 3 imágenes recuperadas (`imagenes_vector_index`, 1024d):**
  1. `score=0.6632` — `referencias/melanoma/Melanoma-Treatment_p3_3.jpg`
  2. `score=0.6622` — `referencias/nevus-melanocitico/Factores-de-riesgo-y-detecci-n-temprana_p7_4.jpg`
  3. `score=0.6434` — `referencias/queratosis-seborreica/Dermatoscopia-de-las-queratosis-seborrei_p5_2.jpg`
- **Verificación GridFS (`GET /api/images/6b184b478b1d1171fade70be/file`):** `HTTP 200 OK`, `image/jpeg`, `63.592 bytes`.

### 3b. Imagen → Imagen (`POST /api/images/search`)
- **Imagen de entrada:** `datos/conocimiento/imagenes_referencia/melanoma/Melanoma-Treatment_p3_3.jpg`
- **Top 3 imágenes similares:**
  1. `score=1.0000` — `referencias/melanoma/Melanoma-Treatment_p3_3.jpg`
  2. `score=0.9181` — `referencias/nevus-melanocitico/Factores-de-riesgo-y-detecci-n-temprana_p7_4.jpg`
  3. `score=0.8994` — `referencias/queratosis-seborreica/Dermatoscopia-de-las-queratosis-seborrei_p5_2.jpg`

### 3c. Chat multimodal RAG con foto adjunta (`POST /api/ask`)
- **Pregunta:** `¿Qué signos de alarma sugiere esta lesión pigmentada?` + foto `Melanoma-Treatment_p3_3.jpg`
- **Estado:** `HTTP 200 OK` · `consulta_id: 6b184c9d39bff5dc7c478cd6` · 5 fuentes citadas · 4 imágenes de referencia devueltas
- **Extracto de respuesta generada por Groq:** explica los criterios ABCDE (Asimetría, Bordes irregulares, Color, Diámetro, Evolución) con citas `[Fuente N]` y aviso académico.

---

## Caso 4 · RAG complejo con citas completas (`POST /api/rag`)

- **Pregunta:** `¿Qué antibióticos para el impétigo debe evitar una persona alérgica a la penicilina y qué alternativas tópicas existen?`
- **Estado:** `HTTP 200 OK` · `consulta_id: 6b184c9f39bff5dc7c478cd7`
- **Fuentes citadas:**
  - `[Fuente 1]` `impetigo__cuidados.txt` — *Impétigo: alergia a la penicilina, prevención del contagio y cuándo consultar*
  - `[Fuente 2]` `transversal-alergia-penicilina__guia.txt` — *Alergia a la penicilina: reconocerla y qué antibióticos evitar*
  - `[Fuente 3]` `general-penicillin-allergy__guide_en.txt` — *Penicillin allergy: how to recognize it and which antibiotics to avoid*
  - `[Fuente 4]` `Impétigo_ diagnóstico clínico, tratamiento y recomendaciones en atención primaria.pdf`
- **Respuesta generada:** enumera penicilinas a evitar (penicilina V, amoxicilina, ampicilina, dicloxacilina, oxacilina, amoxicilina/clavulanato, precaución con cefalexina) y detalla alternativas tópicas (como mupirocina) citando las fuentes recuperadas.

---

## Caso 5 · Comparativo de chunking (misma consulta + experimento completo C1–C10)

### Misma consulta en las 3 estrategias (`C5` — regla ABCDE)
- `fixed-size`: `score=0.8764` · `transversal-regla-abcde__guia.txt` · `256 palabras` (incluye la regla ABCDE completa en el fragmento)
- `sentence-aware`: `score=0.8877` · `transversal-regla-abcde__guia.txt` · `109 palabras` (incluye el pasaje completo)
- `semantic`: `score=0.8507` · `transversal-regla-abcde__guia.txt` · `33 palabras` (fragmento demasiado corto por sobresegmentación con umbral `0.80`)

### Resumen del experimento completo (10 consultas C1–C10, `top_k=5`, `jina-clip-v2`)
Detalle completo en [`datos/conocimiento/evaluacion/resultados_jina-clip-v2.md`](../datos/conocimiento/evaluacion/resultados_jina-clip-v2.md):

| Estrategia | Chunks | Palabras/chunk | Hit@1 | Hit@3 | Hit@5 | MRR | Pasaje completo@5 |
|---|---:|---|---:|---:|---:|---:|---:|
| `fixed-size` | 2.052 | 243,2 (33–256) | **0,80** | **0,90** | **1,00** | **0,88** | **1,00** |
| `sentence-aware` | 5.616 | 87,3 (4–1.038) | 0,60 | 0,80 | **1,00** | 0,73 | **1,00** |
| `semantic` (umbral 0,80) | 21.906 | 18,1 (1–256) | 0,50 | 0,70 | 0,90 | 0,62 | 0,20 |

**Conclusión empírica para el dominio:** `fixed-size` (256 palabras, solapamiento 32) obtuvo el mejor desempeño en todas las métricas (`Hit@1=0,80`, `MRR=0,88`, `Hit@5=1,00`, `Pasaje completo@5=1,00`) con el menor volumen en Atlas (**2.052 chunks**). `sentence-aware` empató en `Hit@5` y `Pasaje completo@5` (`1,00`) conservando límites de oración. Con `jina-clip-v2` (espacio contrastivo multimodal donde las similitudes coseno entre oraciones consecutivas promedian ~0,44–0,49), el umbral `0,80` del rango sugerido (`0,75–0,85`) sobresegmenta `semantic` a ~18 palabras por chunk (21.906 fragmentos), reduciendo `Pasaje completo@5` a `0,20`.

---

## Verificación clínica, `explain()` y consultas NoSQL

- **`explain()` sobre C1 (`diagnosticos_dermatologicos` por `sintomas.nombre`):**
  - Índice utilizado: `idx_dx_sintoma_nombre` (`stage: IXSCAN`, `isMultiKey: true`)
  - Documentos examinados / devueltos: `10 / 10` (sin `COLLSCAN` ni `$lookup` a `sintomas`).
- **Laboratorios polimórficos (`POST /api/nosql`, colección `resultados_laboratorio`):** `47` documentos `JSON` (cuantitativos) y `45` documentos `TXT` (informes), ambos validados con `oneOf`.
- **Scripts clínicos (`mongosh` sobre Atlas):** los 6 scripts (`01_diagnosticos_por_sintomas.js` hasta `06_contexto_ia_paciente.js`) ejecutaron con código de salida `0`.
- **Endpoints clínicos verificados (`HTTP 200 OK`):** `/api/health`, `/api/dashboard`, `/api/diagnoses`, `/api/patients`, `/api/patients/{id}/history`, `/api/patients/{id}/diagnosis-sequence`, `/api/patients/{id}/medication-risks`, `/api/patients/{id}/profile`.
