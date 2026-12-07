# ENTREGA II
import unittest

from backend.chunking import (
    cap_sentences,
    chunk_text,
    fixed_size_chunks,
    semantic_chunks,
    sentence_aware_chunks,
    split_sentences,
)


class ChunkingTests(unittest.TestCase):
    def test_fixed_size_chunks_keep_overlap(self):
        chunks = fixed_size_chunks("uno dos tres cuatro cinco", size=3, overlap=1)
        self.assertEqual(chunks, ["uno dos tres", "tres cuatro cinco"])

    def test_sentence_aware_chunks_keep_one_sentence_overlap(self):
        text = "Primera. Segunda. Tercera. Cuarta."
        self.assertEqual(
            sentence_aware_chunks(text, max_sentences=2, overlap_sentences=1),
            ["Primera. Segunda.", "Segunda. Tercera.", "Tercera. Cuarta."],
        )

    def test_sentence_splitter_handles_question_and_exclamation(self):
        self.assertEqual(
            split_sentences("¿Qué es esto? Es una prueba. ¡Fin!"),
            ["¿Qué es esto?", "Es una prueba.", "¡Fin!"],
        )

    def test_sentence_splitter_does_not_cut_medical_abbreviations(self):
        text = (
            "El Dr. Pérez indicó mupirocina, p. ej. tres veces al día. "
            "La dosis es de 500 mg. al día durante 7 días. "
            "Ver fig. 2 para más detalles. Fin del texto."
        )
        self.assertEqual(
            split_sentences(text),
            [
                "El Dr. Pérez indicó mupirocina, p. ej. tres veces al día.",
                "La dosis es de 500 mg. al día durante 7 días.",
                "Ver fig. 2 para más detalles.",
                "Fin del texto.",
            ],
        )

    def test_sentence_splitter_keeps_lists_and_initials(self):
        self.assertEqual(
            split_sentences("Según J. Smith et al. el riesgo es bajo. Segunda oración."),
            ["Según J. Smith et al. el riesgo es bajo.", "Segunda oración."],
        )

    def test_long_sentences_are_capped(self):
        long_sentence = " ".join(f"p{n}" for n in range(600))
        capped = cap_sentences([long_sentence, "corta."], max_words=256)
        self.assertEqual([len(item.split()) for item in capped], [256, 256, 88, 1])

    def test_sentence_aware_chunks_respect_the_cap_on_pdf_text(self):
        text = " ".join(f"celda{n}" for n in range(1500))  # tabla sin puntuación
        chunks = chunk_text(text, "sentence-aware")
        self.assertTrue(all(len(chunk.split()) <= 5 * 256 for chunk in chunks))
        self.assertGreater(len(chunks), 1)

    def test_semantic_chunks_start_new_group_below_threshold(self):
        chunks = semantic_chunks(
            ["tema uno", "tema relacionado", "otro tema"],
            [[1.0, 0.0], [0.99, 0.01], [0.0, 1.0]],
            threshold=0.8,
        )
        self.assertEqual(chunks, ["tema uno tema relacionado", "otro tema"])

    def test_semantic_chunking_requires_one_vector_per_sentence(self):
        with self.assertRaises(ValueError):
            semantic_chunks(["una", "dos"], [[1.0, 0.0]])

    def test_invalid_fixed_chunk_overlap_is_rejected(self):
        with self.assertRaises(ValueError):
            fixed_size_chunks("texto", size=4, overlap=4)


if __name__ == "__main__":
    unittest.main()
