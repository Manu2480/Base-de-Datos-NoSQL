import json
import unittest

from backend.evaluate_chunking import REFERENCE_PATH, score_query, summarize


REFERENCE = {
    "documentos_relevantes": ["psoriasis__sintomas.txt", "psoriasis__overview_en.txt"],
    "pasaje": "los codos y las rodillas",
}


class EvaluateChunkingTests(unittest.TestCase):
    def test_rank_of_first_relevant_document_and_passage(self):
        results = [
            {"nombre_archivo": "acne__sintomas.txt", "chunk_texto": "otro tema"},
            {"nombre_archivo": "psoriasis__sintomas.txt", "chunk_texto": "Aparece en  los codos\ny las rodillas."},
        ]
        scored = score_query(results, REFERENCE)
        self.assertEqual(scored["rank_primer_relevante"], 2)
        self.assertFalse(scored["hit@1"])
        self.assertTrue(scored["hit@3"])
        self.assertEqual(scored["rr"], 0.5)
        self.assertTrue(scored["hit_pasaje"])

    def test_miss_when_no_relevant_document_is_retrieved(self):
        scored = score_query([{"nombre_archivo": "otro.txt", "chunk_texto": "x"}], REFERENCE)
        self.assertIsNone(scored["rank_primer_relevante"])
        self.assertEqual(scored["rr"], 0.0)
        self.assertFalse(scored["hit_pasaje"])

    def test_split_passage_does_not_count(self):
        results = [
            {"nombre_archivo": "psoriasis__sintomas.txt", "chunk_texto": "en los codos y"},
            {"nombre_archivo": "psoriasis__sintomas.txt", "chunk_texto": "las rodillas"},
        ]
        self.assertFalse(score_query(results, REFERENCE)["hit_pasaje"])

    def test_summary_averages_metrics(self):
        rows = [
            {"hit@1": True, "hit@3": True, "hit@k": True, "rr": 1.0, "hit_pasaje": True},
            {"hit@1": False, "hit@3": False, "hit@k": False, "rr": 0.0, "hit_pasaje": False},
        ]
        self.assertEqual(
            summarize(rows),
            {"hit@1": 0.5, "hit@3": 0.5, "hit@k": 0.5, "mrr": 0.5, "hit_pasaje@k": 0.5},
        )

    def test_reference_set_has_ten_complete_queries(self):
        queries = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))["consultas"]
        self.assertEqual([item["id"] for item in queries], [f"C{n}" for n in range(1, 11)])
        for item in queries:
            self.assertTrue(item["documentos_relevantes"] and item["pasaje"])
            self.assertIn(item["documento_pasaje"], item["documentos_relevantes"])


if __name__ == "__main__":
    unittest.main()
