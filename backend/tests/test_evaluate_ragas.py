# ENTREGA II
import json
import unittest
from datetime import datetime, timezone

from bson import ObjectId

from backend.evaluate_ragas import (
    DATASET_PATH,
    build_query_evaluation_doc,
    render_ragas_report,
    summarize_ragas,
)
from backend.load_conocimiento import CORPUS_PATH


class EvaluateRagasTests(unittest.TestCase):
    def test_dataset_has_at_least_twenty_complete_pairs_grounded_in_corpus(self):
        payload = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        pairs = payload["pares"]
        self.assertGreaterEqual(len(pairs), 20)
        corpus_files = {
            doc["nombre_archivo"]
            for doc in json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
        }
        seen_ids = set()
        for pair in pairs:
            self.assertTrue(pair["id"] and pair["id"] not in seen_ids)
            seen_ids.add(pair["id"])
            self.assertTrue(pair["pregunta"].strip())
            self.assertTrue(pair["ground_truth"].strip())
            self.assertIn(pair["documento_fuente"], corpus_files)

    def test_summarize_ragas_averages_valid_scores(self):
        rows = [
            {"id": "R01", "faithfulness": 1.0, "answer_relevancy": 0.8, "context_recall": 1.0},
            {"id": "R02", "faithfulness": 0.8, "answer_relevancy": None, "context_recall": 0.6},
        ]
        summary = summarize_ragas(rows)
        self.assertEqual(summary["n_pares"], 2)
        self.assertEqual(summary["faithfulness"], 0.9)
        self.assertEqual(summary["answer_relevancy"], 0.8)
        self.assertEqual(summary["answer_relevancy_validos"], 1)
        self.assertEqual(summary["context_recall"], 0.8)

    def test_query_evaluation_doc_matches_schema_and_spec_fields(self):
        consulta_id = ObjectId()
        now = datetime(2026, 12, 8, 19, 0, tzinfo=timezone.utc)
        doc = build_query_evaluation_doc(
            experiment_id="ragas-20261208-fixed-size",
            strategy="fixed-size",
            embedding_model="jina-clip-v2",
            eval_model="ragas-0.4.4 (openai/gpt-oss-20b)",
            top_k=4,
            fecha=now,
            pair={"id": "R01", "pregunta": "¿Qué es la psoriasis?", "ground_truth": "Placas rojas con escamas."},
            consulta_id=consulta_id,
            scores={"faithfulness": 0.95, "answer_relevancy": 0.88, "context_recall": 1.0},
            answer="La psoriasis produce placas rojas.",
            retrieved_files=["psoriasis-en-placas__sintomas.txt"],
        )
        # Required by MongoDB $jsonSchema on evaluaciones
        for required in ("experimento_id", "estrategia_chunking", "modelo", "metricas", "fecha"):
            self.assertIn(required, doc)
        # Required by §8.2 RAGAS spec
        for spec_field in ("id_consulta", "faithfulness", "answer_relevancy", "context_recall", "modelo_eval", "fecha"):
            self.assertIn(spec_field, doc)
        self.assertEqual(doc["id_consulta"], consulta_id)

    def test_render_ragas_report_includes_summary_and_rows(self):
        md = render_ragas_report(
            experiment_id="ragas-demo",
            strategy="fixed-size",
            embedding_model="jina-clip-v2",
            rag_model="openai/gpt-oss-20b",
            eval_model="ragas-0.4.4",
            top_k=4,
            rows=[
                {
                    "id": "R01",
                    "tema": "psoriasis",
                    "id_consulta": "abc123",
                    "faithfulness": 0.91,
                    "answer_relevancy": 0.87,
                    "context_recall": 0.78,
                }
            ],
        )
        self.assertIn("Faithfulness", md)
        self.assertIn("0.9100", md)
        self.assertIn("R01", md)


if __name__ == "__main__":
    unittest.main()
