"""
Tests pour le module d'analyse sémantique (text_analysis.py).
Mock le modèle Sentence-Transformers pour des tests rapides.
"""

import pytest
import numpy as np
from pathlib import Path

from sda_match.text_analysis import (
    cosine_similarity,
    TextFeatures,
    text_similarity,
    read_lyrics,
)


class TestCosineSimilarity:
    def test_identical_vectors(self):
        v = np.array([1.0, 2.0, 3.0])
        assert abs(cosine_similarity(v, v) - 1.0) < 1e-6

    def test_orthogonal_vectors(self):
        a = np.array([1.0, 0.0])
        b = np.array([0.0, 1.0])
        assert abs(cosine_similarity(a, b)) < 1e-6

    def test_opposite_vectors(self):
        a = np.array([1.0, 0.0])
        b = np.array([-1.0, 0.0])
        assert abs(cosine_similarity(a, b) - (-1.0)) < 1e-6

    def test_zero_vector(self):
        a = np.array([0.0, 0.0])
        b = np.array([1.0, 2.0])
        assert cosine_similarity(a, b) == 0.0


class TestTextSimilarity:
    def test_similar_embeddings(self):
        """Embeddings proches → similarité élevée."""
        emb = np.array([1.0, 2.0, 3.0])
        fa = TextFeatures(path=Path("a.txt"), text="hello", embedding=emb)
        fb = TextFeatures(path=Path("b.txt"), text="bonjour", embedding=emb + 0.01)
        sim = text_similarity(fa, fb)
        assert sim > 0.99

    def test_different_embeddings(self):
        """Embeddings éloignés → similarité basse."""
        fa = TextFeatures(path=Path("a.txt"), text="hello", embedding=np.array([1, 0, 0], dtype=float))
        fb = TextFeatures(path=Path("b.txt"), text="xyz", embedding=np.array([0, 0, 1], dtype=float))
        sim = text_similarity(fa, fb)
        assert sim < 0.1


class TestReadLyrics:
    def test_read_txt(self, tmp_path):
        f = tmp_path / "001.txt"
        f.write_text("Amazing grace, how sweet the sound", encoding="utf-8")
        text = read_lyrics(f)
        assert "Amazing grace" in text

    def test_read_lrc_strips_timestamps(self, tmp_path):
        f = tmp_path / "002.lrc"
        f.write_text("[00:04.50]Praise the Lord\n[00:08.20]Forever", encoding="utf-8")
        text = read_lyrics(f)
        assert "[00:" not in text
        assert "Praise the Lord" in text

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            read_lyrics(Path("nonexistent.txt"))
