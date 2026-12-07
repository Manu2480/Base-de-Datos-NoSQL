"""Create project collections, validators, and regular/text indexes."""

from __future__ import annotations

import logging
import sys

from pymongo.errors import CollectionInvalid

from .mongo import COLLECTIONS, close_client, get_database

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# Tipos reutilizables. Deben coincidir con datos/clinico/init/01-esquema.js,
# porque init_db se ejecuta al arrancar la API y actualiza los validadores.
S = {"bsonType": "string"}
OID = {"bsonType": "objectId"}
OIDN = {"bsonType": ["objectId", "null"]}
DATE = {"bsonType": "date"}
DATEN = {"bsonType": ["date", "null"]}
BOOL = {"bsonType": "bool"}
INT = {"bsonType": ["int", "long"]}
NUM = {"bsonType": ["double", "int", "long", "decimal"]}
VECTOR_1024 = {
    "bsonType": "array",
    "minItems": 1024,
    "maxItems": 1024,
    "items": {"bsonType": ["double", "int", "long"]},
}
STRATEGY = {"enum": ["fixed-size", "sentence-aware", "semantic"]}
MAX_EPISODIOS_POR_ANIO = 366


def arr(items: dict) -> dict:
    return {"bsonType": "array", "items": items}


def obj(required: list[str], properties: dict) -> dict:
    schema = {"bsonType": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _laboratory_schema() -> dict:
    """Polymorphic result: its shape depends on the exam format."""
    schema = obj(
        ["paciente_id", "historia_medica_id", "fecha", "tipo_examen", "formato", "resultado"],
        {
            "paciente_id": OID,
            "historia_medica_id": OID,
            "fecha": DATE,
            "tipo_examen": S,
            "formato": {"enum": ["JSON", "TXT"]},
            "resultado": {"bsonType": "object"},
        },
    )
    schema["oneOf"] = [
        {
            "properties": {
                "formato": {"enum": ["JSON"]},
                "resultado": obj(
                    ["parametro", "valor"],
                    {"parametro": S, "valor": NUM, "unidad": S, "observaciones": S},
                ),
            }
        },
        {
            "properties": {
                "formato": {"enum": ["TXT"]},
                "resultado": obj(
                    ["prueba", "informe"],
                    {"prueba": S, "informe": S, "observaciones": S},
                ),
            }
        },
    ]
    return schema


SCHEMAS: dict[str, dict] = {
    "sintomas": obj(["nombre"], {"nombre": S, "descripcion": S}),
    "diagnosticos_dermatologicos": obj(
        ["nombre", "categoria"],
        {
            "nombre": S,
            "categoria": S,
            "descripcion": S,
            "manifestaciones_visuales": arr(S),
            "sintomas": arr(obj(["sintoma_id", "nombre"], {"sintoma_id": OID, "nombre": S})),
            "tratamientos_ids": arr(OID),
        },
    ),
    "tratamientos": obj(
        ["nombre", "diagnosticos_ids"],
        {
            "nombre": S,
            "descripcion": S,
            "diagnosticos_ids": arr(OID),
            "indicaciones": arr(S),
            "precauciones": arr(S),
            "medicamentos": arr(
                obj(
                    ["medicamento_id"],
                    {
                        "medicamento_id": OID,
                        "pautas_generales": arr(
                            obj(
                                ["grupo_poblacional", "cantidad", "frecuencia"],
                                {"grupo_poblacional": S, "cantidad": S, "frecuencia": S},
                            )
                        ),
                    },
                )
            ),
        },
    ),
    "medicamentos": obj(
        ["nombre", "principio_activo"],
        {
            "nombre": S,
            "principio_activo": S,
            "indicaciones": arr(S),
            "contraindicaciones": arr(S),
            "interacciones": arr(
                obj(
                    ["medicamento_relacionado_id", "descripcion"],
                    {"medicamento_relacionado_id": OID, "descripcion": S},
                )
            ),
        },
    ),
    "pacientes": obj(
        ["codigo_paciente", "nombre_completo", "fecha_nacimiento"],
        {
            "codigo_paciente": S,
            "nombre_completo": S,
            "fecha_nacimiento": DATE,
            "fecha_defuncion": DATEN,
            "lugar_residencia": obj(["pais", "ciudad"], {"pais": S, "ciudad": S}),
            "alergias": arr(obj(["sustancia"], {"sustancia": S, "reaccion": S})),
        },
    ),
    "diagnosticos_asignados": obj(
        ["paciente_id", "historia_medica_id", "fecha_diagnostico", "vigente"],
        {
            "paciente_id": OID,
            "historia_medica_id": OID,
            "episodio_fecha": DATE,
            "diagnostico_id": OIDN,
            "fecha_diagnostico": DATE,
            "vigente": BOOL,
            "observaciones": S,
            "sintomas_ids": arr(OID),
            "tratamientos_asignados": arr(
                obj(
                    ["tratamiento_id", "fecha_inicio", "vigente"],
                    {
                        "tratamiento_id": OID,
                        "fecha_inicio": DATE,
                        "fecha_fin": DATEN,
                        "vigente": BOOL,
                        "observaciones": S,
                        "medicamentos": arr(
                            obj(
                                ["medicamento_id"],
                                {"medicamento_id": OID, "cantidad": S, "frecuencia": S},
                            )
                        ),
                    },
                )
            ),
        },
    ),
    "historias_medicas": obj(
        ["paciente_id", "anio", "episodios", "n_episodios"],
        {
            "paciente_id": OID,
            "anio": INT,
            "n_episodios": INT,
            "episodios": {
                "bsonType": "array",
                "maxItems": MAX_EPISODIOS_POR_ANIO,
                "items": obj(["fecha"], {"fecha": DATE, "observaciones": S}),
            },
        },
    ),
    "imagenes": obj(
        ["archivo", "embedding_visual", "fecha_registro"],
        {
            "paciente_id": OIDN,
            "historia_medica_id": OIDN,
            "episodio_fecha": DATEN,
            "diagnostico_id": OIDN,
            "archivo": {"bsonType": "string", "minLength": 1},
            "archivo_file_id": OID,
            "embedding_visual": VECTOR_1024,
            "modelo_embedding": S,
            "fecha_registro": DATE,
            "descripcion_visual": obj(
                [], {"colores": arr(S), "texturas": arr(S), "region_corporal": S}
            ),
        },
    ),
    "resultados_laboratorio": _laboratory_schema(),
    "documentos_conocimiento": obj(
        ["nombre_archivo", "tipo_documento", "idioma", "contenido_texto", "fecha"],
        {
            "nombre_archivo": {"bsonType": "string", "minLength": 1},
            "tipo_documento": S,
            "idioma": {"enum": ["es", "en"]},
            "contenido_texto": {"bsonType": "string", "minLength": 1},
            "fecha": DATE,
            "titulo": S,
            "tema": S,
            "categoria": S,
            "fuente": {"bsonType": ["string", "null"]},
            "diagnostico_id": OID,
        },
    ),
    # idioma y fecha son obligatorios porque chunks_vector_index filtra por ellos.
    "chunks": obj(
        [
            "doc_id",
            "chunk_index",
            "estrategia_chunking",
            "chunk_texto",
            "embedding",
            "modelo",
            "idioma",
            "fecha",
        ],
        {
            "doc_id": OID,
            "chunk_index": {"bsonType": ["int", "long"], "minimum": 0},
            "estrategia_chunking": STRATEGY,
            "chunk_texto": {"bsonType": "string", "minLength": 1},
            "embedding": VECTOR_1024,
            "modelo": S,
            "idioma": {"enum": ["es", "en"]},
            "fecha": DATE,
            "fecha_ingesta": DATE,
            "contenido_sha256": S,
        },
    ),
    "usuarios": obj(
        ["nombre", "correo"],
        {
            "nombre": S,
            "correo": S,
            "historial_consultas": {"bsonType": "array", "maxItems": 50},
        },
    ),
    # Trazabilidad: una consulta por documento, con los chunks recuperados,
    # su puntaje y su posición. Es la base para medir Hit@k por estrategia.
    "consultas": obj(
        ["texto", "modo", "top_k", "resultados", "fecha"],
        {
            "texto": S,
            "modo": {"enum": ["text", "vector", "rag"]},
            "estrategia_chunking": {"enum": ["fixed-size", "sentence-aware", "semantic", None]},
            "top_k": INT,
            "modelo": S,
            "origen": {"enum": ["api", "experimento"]},
            "consulta_referencia_id": S,
            "experimento_id": S,
            "latencia_ms": NUM,
            "fecha": DATE,
            "filtros": {"bsonType": "object"},
            "resultados": arr(
                obj(
                    ["rank", "score"],
                    {
                        "rank": INT,
                        "score": NUM,
                        "chunk_id": OID,
                        "doc_id": OID,
                        "nombre_archivo": S,
                    },
                )
            ),
            "hit_documento": BOOL,
            "hit_pasaje": BOOL,
        },
    ),
    "evaluaciones": obj(
        ["experimento_id", "estrategia_chunking", "modelo", "metricas", "fecha"],
        {
            "experimento_id": S,
            "estrategia_chunking": STRATEGY,
            "modelo": S,
            "top_k": INT,
            "metricas": {"bsonType": "object"},
            "por_consulta": {"bsonType": "array"},
            "fecha": DATE,
        },
    ),
}

COLLECTION_VALIDATORS = {name: {"$jsonSchema": schema} for name, schema in SCHEMAS.items()}


def initialize() -> None:
    database = get_database()
    database.command("ping")
    logger.info("Conexión a MongoDB verificada (PING OK).")
    existing = set(database.list_collection_names())
    for name in COLLECTIONS:
        if name not in existing:
            options = {}
            if name in COLLECTION_VALIDATORS:
                options = {
                    "validator": COLLECTION_VALIDATORS[name],
                    "validationLevel": "strict",
                    "validationAction": "error",
                }
            try:
                database.create_collection(name, **options)
                logger.info("Colección '%s' creada.", name)
            except CollectionInvalid:
                logger.exception("No se pudo crear la colección '%s'.", name)
                raise
        elif name in COLLECTION_VALIDATORS:
            database.command(
                {
                    "collMod": name,
                    "validator": COLLECTION_VALIDATORS[name],
                    "validationLevel": "strict",
                    "validationAction": "error",
                }
            )

    database["documentos_conocimiento"].create_index(
        [("fecha", 1), ("idioma", 1)], name="idx_fecha_idioma"
    )
    database["documentos_conocimiento"].create_index(
        [("nombre_archivo", 1)], unique=True, name="idx_documento_nombre"
    )
    database["documentos_conocimiento"].create_index(
        [("tema", 1)], name="idx_documento_tema"
    )
    database["documentos_conocimiento"].create_index(
        [("diagnostico_id", 1)], name="idx_documento_diagnostico"
    )
    database["documentos_conocimiento"].create_index(
        [("nombre_archivo", "text"), ("contenido_texto", "text")],
        name="idx_documentos_texto",
    )
    database["chunks"].create_index(
        [("doc_id", 1), ("estrategia_chunking", 1), ("chunk_index", 1)],
        unique=True,
        name="idx_chunk_documento_estrategia_posicion",
    )
    database["chunks"].create_index([("chunk_texto", "text")], name="idx_chunks_texto")
    database["imagenes"].create_index([("diagnostico_id", 1)], name="idx_imagen_diagnostico")
    database["diagnosticos_asignados"].create_index(
        [("paciente_id", 1), ("vigente", 1), ("fecha_diagnostico", -1)],
        name="idx_diagnosticos_paciente_vigencia_fecha",
    )
    database["pacientes"].create_index(
        [("codigo_paciente", 1)], unique=True, sparse=True, name="idx_codigo_paciente"
    )
    database["historias_medicas"].create_index(
        [("paciente_id", 1), ("anio", 1)], unique=True, name="idx_historia_paciente_anio"
    )
    database["diagnosticos_dermatologicos"].create_index(
        [("sintomas.nombre", 1)], name="idx_dx_sintoma_nombre"
    )
    database["consultas"].create_index([("fecha", -1)], name="idx_consultas_fecha")
    database["consultas"].create_index(
        [("experimento_id", 1), ("estrategia_chunking", 1)], name="idx_consultas_experimento"
    )
    database["evaluaciones"].create_index(
        [("experimento_id", 1), ("estrategia_chunking", 1)],
        unique=True,
        name="idx_evaluacion_experimento_estrategia",
    )
    database["resultados_laboratorio"].create_index(
        [("paciente_id", 1), ("fecha", -1)], name="idx_laboratorio_paciente_fecha"
    )
    logger.info("Índices normales y de texto listos.")
    logger.info(
        "En Atlas, cree también chunks_vector_index e imagenes_vector_index con "
        "1024 dimensiones y similitud cosine (configuración en docs/API_Y_PLANTILLA.md)."
    )


if __name__ == "__main__":
    try:
        initialize()
    except Exception:
        logger.exception("La inicialización de MongoDB falló.")
        sys.exit(1)
    finally:
        close_client()
