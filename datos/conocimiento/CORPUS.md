# Corpus del RAG de DermAssist

Generado con `python scripts/resumen_corpus.py` a partir de `documentos_conocimiento.json`.

## Volumen

| Medida | Valor |
|---|---:|
| Documentos | 179 |
| En español / en inglés | 140 / 39 |
| Textos redactados (es / en) | 116 / 30 |
| Artículos y guías en PDF (es / en) | 24 / 9 |
| Afecciones cubiertas | 28 |
| Palabras en total | 439.103 |
| Chunks fixed-size (256 palabras, solape 32) | 2.052 |
| Chunks sentence-aware (5 oraciones, solape 1) | 5.616 |

Los chunks semantic dependen del modelo de embeddings (umbral 0,8 entre oraciones consecutivas), por eso se cuentan desde MongoDB después de la ingesta.

Documentos por categoría: articulo (33), descripcion (26), sintomas (26), tratamiento (26), cuidados (26), overview (26), guia (12), guide (4).

## Idioma (RF02)

El corpus es bilingüe: el núcleo está en español y hay un resumen en inglés por afección, más artículos en inglés. jina-clip-v2 es multilingüe, así que una pregunta en español puede recuperar texto en inglés; el filtro `idioma` del índice vectorial permite restringirlo cuando se quiera.

## Fuentes y licencias

Los textos `.txt` resumen estas fuentes y las citan en el campo `fuente`. Para las fuentes con derechos reservados, el texto debe ser una redacción propia (paráfrasis con cita), no una copia literal. Los PDF son artículos y guías completos: se usan solo con fines académicos y no deben publicarse.

| Fuente | Documentos que la citan | Licencia | Reutilización |
|---|---:|---|---|
| medlineplus.gov | 104 | Mixta: páginas de la NLM en dominio público; la enciclopedia (/ency/) es © A.D.A.M. | Las páginas /ency/ no son reutilizables sin licencia; las de temas de salud sí, con atribución. |
| mayoclinic.org | 92 | © Mayo Foundation, todos los derechos reservados | Solo referencia citada; no copiar texto. |
| niams.nih.gov | 33 | Dominio público (gobierno de EE. UU.) | Reutilizable con atribución. |
| msdmanuals.com | 21 | © Merck & Co., todos los derechos reservados | Solo referencia citada. |
| cdc.gov | 18 | Dominio público (gobierno de EE. UU.) | Reutilizable con atribución. |
| cancer.gov | 16 | Dominio público (NCI, sumarios PDQ) | Reutilizable con atribución. |
| who.int | 11 | © OMS; muchas publicaciones CC BY-NC-SA 3.0 IGO | Verificar cada documento. |
| quironsalud.com | 10 | Verificar | Revisar términos de uso del sitio o de la revista. |
| kidshealth.org | 9 | © Nemours, todos los derechos reservados | Solo referencia citada. |
| ncbi.nlm.nih.gov | 7 | StatPearls: CC BY-NC-ND 4.0 | Uso no comercial, sin obras derivadas, con atribución. |
| aeped.es | 6 | Verificar | Revisar términos de uso del sitio o de la revista. |
| massgeneralbrigham.org | 6 | Verificar | Revisar términos de uso del sitio o de la revista. |
| cigna.com | 5 | Verificar | Revisar términos de uso del sitio o de la revista. |
| cun.es | 5 | Verificar | Revisar términos de uso del sitio o de la revista. |
| extapps.childrenshospital.org | 5 | Verificar | Revisar términos de uso del sitio o de la revista. |
| lupus.org | 5 | Verificar | Revisar términos de uso del sitio o de la revista. |
| revactamedica.sld.cu | 5 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Pediatría Integral, vol. XVI n.º 3, abril 2012 (SEPEAP) | 4 | Verificar | Revisar términos de uso del sitio o de la revista. |
| dialnet.unirioja.es | 4 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Actas Dermo-Sifiliográficas, 2021 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Actas Dermo-Sifiliográficas, 2024 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| AsoColDerma, Centro Dermatológico Federico Lleras Acosta e IETS, octubre de 2018 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| CADTH Rapid Response Report, 16 de mayo de 2019 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Código Científico, 2026 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Dermatología Revista Mexicana, 2012 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Heridas y Cicatrización (heridasycicatrizacion.es), 2018 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| J. Álvarez Schoendorff, Universidad de Sevilla (idus.us.es), 2017 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Leandro-Sandí et al., revisión bibliográfica | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Leung et al., Drugs in Context 2023;12 (PMC10321471) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Metodología, Instrumentación, Lógica (mileees.cucs.udg.mx), 2021 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Más Dermatología, 2011 (Dialnet) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Organización Mundial de la Salud, 2016 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| PDF aportado por el equipo (Chile) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| PDF aportado por el equipo (Colombia, 2022) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Revista Argentina de Dermatología, SciELO Argentina, 2017 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Revista CES Salud Pública 2012;3(2):259-272 (Dialnet) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Revista Iberoamericana de Micología 2002;19:63-67 | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Revista Sanitaria de Investigación, 2025 (Dialnet) | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Terapéutica en APS, Llardén-Garcia et al. | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| Valderrama-Beltrán et al., Colombia | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
| cuevaseditores.com | 1 | Verificar | Revisar términos de uso del sitio o de la revista. |
