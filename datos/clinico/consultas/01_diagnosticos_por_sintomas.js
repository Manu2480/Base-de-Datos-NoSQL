// =====================================================================
// OBJETIVO 1 · Posibles diagnósticos para X cantidad de síntomas
// Uso:
//   docker compose exec mongodb mongosh vector_db /consultas/01_diagnosticos_por_sintomas.js
// Cambia la lista SINTOMAS_CONSULTA (nombres exactos del catálogo).
//
// Cada diagnóstico guarda sus síntomas como referencia extendida
// { sintoma_id, nombre }, así que esta consulta filtra por nombre con el índice
// multikey idx_dx_sintoma_nombre y no necesita $lookup a la colección sintomas.
// =====================================================================
db = db.getSiblingDB('vector_db');

const SINTOMAS_CONSULTA = ['Prurito', 'Vesículas', 'Costras melicéricas', 'Exudado'];

const conocidos = db.diagnosticos_dermatologicos.distinct('sintomas.nombre', { 'sintomas.nombre': { $in: SINTOMAS_CONSULTA } });
const noEncontrados = SINTOMAS_CONSULTA.filter((n) => !conocidos.includes(n));
if (noEncontrados.length) print('⚠ Síntomas que ningún diagnóstico tiene: ' + noEncontrados.join(', '));

const resultado = db.diagnosticos_dermatologicos.aggregate([
  { $match: { 'sintomas.nombre': { $in: SINTOMAS_CONSULTA } } },
  { $project: {
      _id: 0, diagnostico: '$nombre', categoria: 1, dx_id: '$_id',
      sintomas_coincidentes: { $setIntersection: ['$sintomas.nombre', SINTOMAS_CONSULTA] },
      total_sintomas_dx: { $size: '$sintomas' },
  } },
  { $addFields: { coincidencias: { $size: '$sintomas_coincidentes' } } },
  { $addFields: {
      // qué porcentaje de lo que trae el paciente explica el diagnóstico
      cobertura: { $round: [{ $divide: ['$coincidencias', SINTOMAS_CONSULTA.length] }, 2] },
      // qué porcentaje del cuadro típico del diagnóstico está presente
      especificidad: { $round: [{ $divide: ['$coincidencias', '$total_sintomas_dx'] }, 2] },
  } },
  { $addFields: { puntaje: { $round: [{ $add: [{ $multiply: ['$cobertura', 0.7] }, { $multiply: ['$especificidad', 0.3] }] }, 3] } } },
  // casos reales en las historias clínicas con ese diagnóstico (prevalencia en la base).
  // Pipeline con $count: solo se trae el número, no los documentos.
  { $lookup: {
      from: 'diagnosticos_asignados', localField: 'dx_id', foreignField: 'diagnostico_id',
      pipeline: [{ $count: 'n' }], as: 'casos',
  } },
  { $project: {
      diagnostico: 1, categoria: 1, coincidencias: 1, cobertura: 1, especificidad: 1, puntaje: 1,
      sintomas_coincidentes: 1,
      casos_en_historias: { $ifNull: [{ $first: '$casos.n' }, 0] },
  } },
  { $sort: { puntaje: -1, casos_en_historias: -1 } },
  { $limit: 10 },
]).toArray();

print(`\nSíntomas consultados: ${SINTOMAS_CONSULTA.join(', ')}\n`);
printjson(resultado);
