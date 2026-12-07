// =====================================================================
// 01-esquema.js
// Crea las colecciones del diagrama con validación $jsonSchema e índices.
// Escribe en vector_db, la misma base que usa la API.
// Borra y recrea las colecciones clínicas. Conserva documentos_conocimiento,
// chunks, usuarios, consultas y evaluaciones.
// =====================================================================
db = db.getSiblingDB('vector_db');

const S = { bsonType: 'string' };
const OID = { bsonType: 'objectId' };
const DATE = { bsonType: 'date' };
const BOOL = { bsonType: 'bool' };
const OIDN = { bsonType: ['objectId', 'null'] };
const DATEN = { bsonType: ['date', 'null'] };
const INT = { bsonType: ['int', 'long'] };
const arr = (items) => ({ bsonType: 'array', items });
const obj = (required, properties) => {
  const schema = { bsonType: 'object', properties };
  if (required.length) schema.required = required;
  return schema;
};
const VECTOR_1024 = { bsonType: 'array', minItems: 1024, maxItems: 1024 };

const CONSERVAR = new Set([
  'documentos_conocimiento', 'chunks', 'usuarios', 'consultas', 'evaluaciones',
]);

function crear(nombre, schema) {
  const opciones = {
    validator: { $jsonSchema: schema },
    validationLevel: 'strict',
    validationAction: 'error',
  };
  if (CONSERVAR.has(nombre)) {
    if (!db.getCollectionNames().includes(nombre)) {
      db.createCollection(nombre, opciones);
      print(`✔ colección creada: ${nombre}`);
    } else {
      db.runCommand({ collMod: nombre, ...opciones });
      print(`✔ colección conservada (validador actualizado): ${nombre}`);
    }
    return;
  }
  if (db.getCollectionNames().includes(nombre)) db.getCollection(nombre).drop();
  db.createCollection(nombre, opciones);
  print(`✔ colección creada: ${nombre}`);
}

// ---------------------------------------------------------------------
// Conocimiento clínico
// ---------------------------------------------------------------------
crear('sintomas', obj(['nombre'], {
  _id: OID, nombre: S, descripcion: S,
}));

crear('diagnosticos_dermatologicos', obj(['nombre', 'categoria'], {
  _id: OID, nombre: S, categoria: S, descripcion: S,
  manifestaciones_visuales: arr(S),
  // Referencia extendida: el catálogo de síntomas casi no cambia, así que cada
  // diagnóstico guarda {sintoma_id, nombre} y la búsqueda por síntomas no
  // necesita $lookup a la colección sintomas.
  sintomas: arr(obj(['sintoma_id', 'nombre'], { sintoma_id: OID, nombre: S })),
  tratamientos_ids: arr(OID),
}));

crear('tratamientos', obj(['nombre', 'diagnosticos_ids'], {
  _id: OID, nombre: S, descripcion: S,
  diagnosticos_ids: arr(OID),
  indicaciones: arr(S),
  precauciones: arr(S),
  medicamentos: arr(obj(['medicamento_id'], {
    medicamento_id: OID,
    pautas_generales: arr(obj(['grupo_poblacional', 'cantidad', 'frecuencia'], {
      grupo_poblacional: S, cantidad: S, frecuencia: S,
    })),
  })),
}));

crear('medicamentos', obj(['nombre', 'principio_activo'], {
  _id: OID, nombre: S, principio_activo: S,
  indicaciones: arr(S),
  contraindicaciones: arr(S),
  interacciones: arr(obj(['medicamento_relacionado_id', 'descripcion'], {
    medicamento_relacionado_id: OID, descripcion: S,
  })),
}));

// ---------------------------------------------------------------------
// Pacientes y casos clínicos
// ---------------------------------------------------------------------
crear('pacientes', obj(['codigo_paciente', 'nombre_completo', 'fecha_nacimiento'], {
  _id: OID, codigo_paciente: S, nombre_completo: S,
  fecha_nacimiento: DATE, fecha_defuncion: DATEN,
  lugar_residencia: obj(['pais', 'ciudad'], { pais: S, ciudad: S }),
  // Alergias embebidas: se leen siempre junto con el paciente para evaluar riesgos.
  // Sin arreglos de ids hacia historias o diagnósticos: esas colecciones crecen
  // sin límite y ya apuntan al paciente con paciente_id (indexado).
  alergias: arr(obj(['sustancia'], { sustancia: S, reaccion: S })),
}));

crear('diagnosticos_asignados', obj(['paciente_id', 'historia_medica_id', 'fecha_diagnostico', 'vigente'], {
  _id: OID, paciente_id: OID, historia_medica_id: OID, episodio_fecha: DATE,
  diagnostico_id: OIDN, fecha_diagnostico: DATE, vigente: BOOL, observaciones: S,
  sintomas_ids: arr(OID),
  tratamientos_asignados: arr(obj(['tratamiento_id', 'fecha_inicio', 'vigente'], {
    tratamiento_id: OID, fecha_inicio: DATE, fecha_fin: DATEN, vigente: BOOL, observaciones: S,
    medicamentos: arr(obj(['medicamento_id'], { medicamento_id: OID, cantidad: S, frecuencia: S })),
  })),
}));

// Patrón bucket: una historia por paciente y por año. Cada documento acota sus
// episodios (MAX_EPISODIOS_POR_ANIO) y los episodios solo guardan fecha y
// observaciones; diagnósticos, imágenes y laboratorios apuntan al episodio con
// historia_medica_id + fecha, así que la historia no acumula arreglos de ids.
const MAX_EPISODIOS_POR_ANIO = 366;
crear('historias_medicas', obj(['paciente_id', 'anio', 'episodios', 'n_episodios'], {
  _id: OID, paciente_id: OID, anio: INT, n_episodios: INT,
  episodios: {
    bsonType: 'array', maxItems: MAX_EPISODIOS_POR_ANIO,
    items: obj(['fecha'], { fecha: DATE, observaciones: S }),
  },
}));

// El binario va en GridFS (archivo_file_id); aquí quedan metadatos, descripción
// visual variable y el vector. Las imágenes de referencia pueden no tener
// paciente ni diagnóstico, por eso esos campos admiten null.
crear('imagenes', obj(['archivo', 'embedding_visual', 'fecha_registro'], {
  _id: OID, paciente_id: OIDN, historia_medica_id: OIDN, episodio_fecha: DATEN,
  diagnostico_id: OIDN, archivo: S, archivo_file_id: OID, embedding_visual: VECTOR_1024,
  modelo_embedding: S, fecha_registro: DATE,
  descripcion_visual: obj([], { colores: arr(S), texturas: arr(S), region_corporal: S }),
}));

// Documento polimórfico: la forma de `resultado` depende del tipo de examen.
//   JSON (cuantitativo): { parametro, valor: número, unidad, observaciones }
//   TXT  (informe):      { prueba, informe: texto libre, observaciones }
const NUM = { bsonType: ['double', 'int', 'long', 'decimal'] };
const laboratorio = obj(['paciente_id', 'historia_medica_id', 'fecha', 'tipo_examen', 'formato', 'resultado'], {
  _id: OID, paciente_id: OID, historia_medica_id: OID, fecha: DATE, tipo_examen: S,
  formato: { enum: ['JSON', 'TXT'] },
  resultado: { bsonType: 'object' },
});
laboratorio.oneOf = [
  { properties: {
    formato: { enum: ['JSON'] },
    resultado: obj(['parametro', 'valor'], { parametro: S, valor: NUM, unidad: S, observaciones: S }),
  } },
  { properties: {
    formato: { enum: ['TXT'] },
    resultado: obj(['prueba', 'informe'], { prueba: S, informe: S, observaciones: S }),
  } },
];
crear('resultados_laboratorio', laboratorio);

// ---------------------------------------------------------------------
// Base de conocimiento RAG (se crean vacías)
// ---------------------------------------------------------------------
crear('documentos_conocimiento', obj(
  ['nombre_archivo', 'tipo_documento', 'idioma', 'contenido_texto', 'fecha'],
  {
    _id: OID, nombre_archivo: S, tipo_documento: S, idioma: S,
    contenido_texto: S, fecha: DATE, titulo: S, tema: S, categoria: S, fuente: S,
    diagnostico_id: OID,
  },
));

// idioma y fecha son obligatorios porque el índice vectorial filtra por ellos.
crear('chunks', obj(
  ['doc_id', 'chunk_index', 'estrategia_chunking', 'chunk_texto', 'embedding', 'modelo', 'idioma', 'fecha'],
  {
    _id: OID, doc_id: OID, chunk_index: INT,
    estrategia_chunking: { enum: ['fixed-size', 'sentence-aware', 'semantic'] },
    chunk_texto: S, embedding: VECTOR_1024, modelo: S, idioma: { enum: ['es', 'en'] },
    fecha: DATE, fecha_ingesta: DATE, contenido_sha256: S,
  },
));

// ---------------------------------------------------------------------
// Soporte: usuarios, trazabilidad de consultas y evaluaciones del experimento
// ---------------------------------------------------------------------
crear('usuarios', obj(['nombre', 'correo'], {
  _id: OID, nombre: S, correo: S,
  historial_consultas: { bsonType: 'array', maxItems: 50 },
}));

// Una consulta por documento: qué se preguntó, con qué estrategia y qué chunks
// se recuperaron con su puntaje y posición. Es la base para medir Hit@k.
crear('consultas', obj(['texto', 'modo', 'top_k', 'resultados', 'fecha'], {
  _id: OID, texto: S, modo: { enum: ['text', 'vector', 'rag'] },
  estrategia_chunking: { enum: ['fixed-size', 'sentence-aware', 'semantic', null] },
  top_k: INT, modelo: S, origen: { enum: ['api', 'experimento'] },
  consulta_referencia_id: S, experimento_id: S, latencia_ms: NUM, fecha: DATE,
  filtros: { bsonType: 'object' },
  resultados: arr(obj(['rank', 'score'], {
    rank: INT, score: NUM, chunk_id: OID, doc_id: OID, nombre_archivo: S,
  })),
  hit_documento: BOOL, hit_pasaje: BOOL,
}));

crear('evaluaciones', obj(['experimento_id', 'estrategia_chunking', 'modelo', 'metricas', 'fecha'], {
  _id: OID, experimento_id: S, modelo: S, top_k: INT, fecha: DATE,
  estrategia_chunking: { enum: ['fixed-size', 'sentence-aware', 'semantic'] },
  metricas: { bsonType: 'object' },
  por_consulta: { bsonType: 'array' },
}));

// ---------------------------------------------------------------------
// Índices
// ---------------------------------------------------------------------
db.sintomas.createIndex({ nombre: 1 }, { unique: true });
db.diagnosticos_dermatologicos.createIndex({ nombre: 1 }, { unique: true });
db.diagnosticos_dermatologicos.createIndex({ categoria: 1 });
// multikey sobre el arreglo embebido: consulta C1 (afecciones por síntomas)
db.diagnosticos_dermatologicos.createIndex({ 'sintomas.nombre': 1 }, { name: 'idx_dx_sintoma_nombre' });
db.diagnosticos_dermatologicos.createIndex({ 'sintomas.sintoma_id': 1 }, { name: 'idx_dx_sintoma_id' });
db.tratamientos.createIndex({ nombre: 1 }, { unique: true });
db.tratamientos.createIndex({ diagnosticos_ids: 1 });
db.medicamentos.createIndex({ nombre: 1 }, { unique: true });
db.medicamentos.createIndex({ principio_activo: 1 });

db.pacientes.createIndex({ codigo_paciente: 1 }, { unique: true, sparse: true, name: 'idx_codigo_paciente' });
db.pacientes.createIndex({ 'alergias.sustancia': 1 });
db.diagnosticos_asignados.createIndex({ paciente_id: 1, fecha_diagnostico: 1 });
db.diagnosticos_asignados.createIndex({ diagnostico_id: 1 });
db.diagnosticos_asignados.createIndex({ 'tratamientos_asignados.vigente': 1, 'tratamientos_asignados.medicamentos.medicamento_id': 1 });
db.historias_medicas.createIndex({ paciente_id: 1, anio: 1 }, { unique: true, name: 'idx_historia_paciente_anio' });
db.diagnosticos_asignados.createIndex({ historia_medica_id: 1, episodio_fecha: 1 }, { name: 'idx_dxa_historia_episodio' });
db.resultados_laboratorio.createIndex({ historia_medica_id: 1, fecha: 1 }, { name: 'idx_laboratorio_historia_fecha' });
db.imagenes.createIndex({ diagnostico_id: 1 }, { name: 'idx_imagen_diagnostico' });
db.imagenes.createIndex({ paciente_id: 1 });
db.resultados_laboratorio.createIndex({ paciente_id: 1, fecha: -1 }, { name: 'idx_laboratorio_paciente_fecha' });
db.resultados_laboratorio.createIndex({ tipo_examen: 1 });
db.chunks.createIndex(
  { doc_id: 1, estrategia_chunking: 1, chunk_index: 1 },
  { unique: true, name: 'idx_chunk_documento_estrategia_posicion' },
);
db.consultas.createIndex({ fecha: -1 }, { name: 'idx_consultas_fecha' });
db.consultas.createIndex({ experimento_id: 1, estrategia_chunking: 1 }, { name: 'idx_consultas_experimento' });
db.evaluaciones.createIndex({ experimento_id: 1, estrategia_chunking: 1 }, { unique: true, name: 'idx_evaluacion_experimento_estrategia' });

print('✔ Esquema e índices listos');
