# Resultados del experimento de chunking (jina-clip-v2)

Experimento `20261208-1827-jina-clip-v2-k5` · modelo de embeddings `jina-clip-v2` · top_k = 5 · 10 consultas · sin filtro de idioma.

## Resumen por estrategia

| Estrategia | Chunks | Palabras/chunk (prom · mín–máx) | Hit@1 | Hit@3 | Hit@5 | MRR | Pasaje completo@5 |
|---|---:|---|---:|---:|---:|---:|---:|
| fixed-size | 2052 | 243.2 · 33–256 | 0.80 | 0.90 | 1.00 | 0.88 | 1.00 |
| sentence-aware | 5616 | 87.3 · 4–1038 | 0.60 | 0.80 | 1.00 | 0.73 | 1.00 |
| semantic | 21906 | 18.1 · 1–256 | 0.50 | 0.70 | 0.90 | 0.62 | 0.20 |

## Detalle por consulta

Posición del primer chunk de un documento relevante (— si no aparece en el top_k) y si algún chunk recuperado contiene el pasaje completo (✔/✘).

| Consulta | fixed-size | sentence-aware | semantic |
|---|---|---|---|
| C1 | 1 · pasaje ✔ | 1 · pasaje ✔ | 1 · pasaje ✘ |
| C2 | 1 · pasaje ✔ | 4 · pasaje ✔ | — · pasaje ✘ |
| C3 | 1 · pasaje ✔ | 2 · pasaje ✔ | 2 · pasaje ✔ |
| C4 | 4 · pasaje ✔ | 4 · pasaje ✔ | 5 · pasaje ✘ |
| C5 | 1 · pasaje ✔ | 1 · pasaje ✔ | 1 · pasaje ✘ |
| C6 | 1 · pasaje ✔ | 1 · pasaje ✔ | 1 · pasaje ✘ |
| C7 | 2 · pasaje ✔ | 3 · pasaje ✔ | 3 · pasaje ✘ |
| C8 | 1 · pasaje ✔ | 1 · pasaje ✔ | 1 · pasaje ✘ |
| C9 | 1 · pasaje ✔ | 1 · pasaje ✔ | 5 · pasaje ✘ |
| C10 | 1 · pasaje ✔ | 1 · pasaje ✔ | 1 · pasaje ✔ |

## Cómo leerlo

- **Hit@n**: proporción de consultas con al menos un chunk de un documento relevante entre los n primeros.
- **MRR**: promedio de 1/posición del primer chunk relevante; premia recuperarlo arriba.
- **Pasaje completo**: el chunk recuperado contiene el pasaje de referencia entero; mide si la estrategia partió la respuesta entre fragmentos.
- Cada consulta quedó en la colección `consultas` (chunks, puntaje y posición) y cada resumen en `evaluaciones`.
