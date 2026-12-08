# Resultados de evaluación automática con RAGAS (DermAssist)

Experimento `ragas-20261208-1926-fixed-size` · estrategia `fixed-size` · `top_k=3` · embeddings `jina-clip-v2` · LLM RAG `openai/gpt-oss-20b` · evaluador `ragas-0.4.4 (openai/gpt-oss-120b)` · 20 pares `(pregunta, ground_truth)`.

## Resumen global

| Métrica | Promedio (0.0 – 1.0) | Evaluados válidos | Descripción |
|---|---:|---:|---|
| **Faithfulness** | 0.9519 | 20/20 | Consistencia factual de la respuesta respecto al contexto recuperado. |
| **Answer Relevancy** | 0.7773 | 20/20 | Pertinencia y completitud de la respuesta frente a la pregunta original. |
| **Context Recall** | 1.0000 | 20/20 | Cobertura del contexto recuperado frente al `ground_truth` esperado. |

## Detalle por par evaluado (R01–R20)

| ID | Tema | Faithfulness | Answer Relevancy | Context Recall | `id_consulta` |
|---|---|---:|---:|---:|---|
| R01 | psoriasis-en-placas | 1.0000 | 0.7353 | 1.0000 | `6b1859f2194decdb5f13adbb` |
| R02 | dermatitis-atopica | 1.0000 | 0.8442 | 1.0000 | `6b185a03194decdb5f13adbc` |
| R03 | epidermolisis-ampollosa | 1.0000 | 0.6836 | 1.0000 | `6b185a43194decdb5f13adbd` |
| R04 | carcinoma-espinocelular | 1.0000 | 0.6648 | 1.0000 | `6b185a8a194decdb5f13adbe` |
| R05 | melanoma | 0.9286 | 0.8987 | 1.0000 | `6b185ad4194decdb5f13adbf` |
| R06 | infecciones-contacto | 1.0000 | 0.8446 | 1.0000 | `6b185b20194decdb5f13adc0` |
| R07 | alergia-penicilina | 1.0000 | 0.8361 | 1.0000 | `6b185b55194decdb5f13adc1` |
| R08 | rosacea | 1.0000 | 0.8342 | 1.0000 | `6b185b8f194decdb5f13adc2` |
| R09 | lupus-eritematoso-cutaneo | 0.8049 | 0.7946 | 1.0000 | `6b185bd0194decdb5f13adc3` |
| R10 | vitiligo | 1.0000 | 0.7797 | 1.0000 | `6b185c17194decdb5f13adc4` |
| R11 | celulitis | 1.0000 | 0.7582 | 1.0000 | `6b185c79194decdb5f13adc5` |
| R12 | herpes-zoster | 0.8824 | 0.7940 | 1.0000 | `6b185caf194decdb5f13adc6` |
| R13 | acne-vulgar | 1.0000 | 0.7225 | 1.0000 | `6b185cea194decdb5f13adc7` |
| R14 | escabiosis | 1.0000 | 0.7734 | 1.0000 | `6b185d33194decdb5f13adc8` |
| R15 | tinea-pedis | 1.0000 | 0.7133 | 1.0000 | `6b185d69194decdb5f13adc9` |
| R16 | alopecia-areata | 1.0000 | 0.6726 | 1.0000 | `6b185da9194decdb5f13adca` |
| R17 | alopecia-androgenetica | 0.7143 | 0.8079 | 1.0000 | `6b185dbd194decdb5f13adcb` |
| R18 | candidiasis-cutanea | 1.0000 | 0.7712 | 1.0000 | `6b185e0c194decdb5f13adcc` |
| R19 | verruga-vulgar | 0.7941 | 0.8226 | 1.0000 | `6b185e28194decdb5f13adcd` |
| R20 | dermatitis-contacto-alergica | 0.9130 | 0.7944 | 1.0000 | `6b185e7e194decdb5f13adce` |

## Trazabilidad en MongoDB Atlas

- Cada una de las 20 ejecuciones RAG quedó registrada en `consultas` (`experimento_id: "ragas-20261208-1926-fixed-size"`).
- Cada evaluación individual (`id_consulta`, `faithfulness`, `answer_relevancy`, `context_recall`, `modelo_eval`, `fecha`) y el resumen global (`ragas-20261208-1926-fixed-size`) quedaron guardados en `evaluaciones`.
