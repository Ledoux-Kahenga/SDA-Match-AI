"""
Tests pour le module d'analyse audio (audio_analysis.py).
Utilise des signaux synthétiques pour éviter de nécessiter des fichiers réels.
"""

import pytest
import numpy as np
from pathlib import Path

from sda_match.audio_analysis import (
    AudioFeatures,
    dtw_similarity,
    dtw_distance,
    _compute_dtw,
)


class TestDTW:
    def test_identical_chroma(self):
        """Deux chromas identiques → distance proche de 0, similarité ~1."""
        rng = np.random.default_rng(42)
        chroma = rng.random((12, 50))
        feat_a = AudioFeatures(path=Path("a.mp3"), chroma=chroma, duration=5.0, sr=22050)
        feat_b = AudioFeatures(path=Path("b.mp3"), chroma=chroma, duration=5.0, sr=22050)
        sim = dtw_similarity(feat_a, feat_b)
        assert sim > 0.95, f"Similarité attendue > 0.95, obtenue : {sim}"

    def test_different_chroma(self):
        """Deux chromas orthogonaux → similarité nettement inférieure à 1."""
        rng = np.random.default_rng(42)
        # Créer deux chromas avec des profils mélodiques très différents
        chroma_a = np.zeros((12, 50))
        chroma_a[0, :] = 1.0   # Tout sur le Do
        chroma_b = np.zeros((12, 50))
        chroma_b[6, :] = 1.0   # Tout sur le Fa#
        feat_a = AudioFeatures(path=Path("a.mp3"), chroma=chroma_a, duration=5.0, sr=22050)
        feat_b = AudioFeatures(path=Path("b.mp3"), chroma=chroma_b, duration=5.0, sr=22050)
        sim = dtw_similarity(feat_a, feat_b)
        assert sim < 0.7, f"Similarité attendue < 0.7 pour chromas orthogonaux, obtenue : {sim}"

    def test_dtw_symmetry(self):
        """DTW doit être symétrique : d(A,B) == d(B,A)."""
        rng = np.random.default_rng(7)
        chroma_a = rng.random((12, 30))
        chroma_b = rng.random((12, 40))
        feat_a = AudioFeatures(path=Path("a.mp3"), chroma=chroma_a, duration=3.0, sr=22050)
        feat_b = AudioFeatures(path=Path("b.mp3"), chroma=chroma_b, duration=4.0, sr=22050)
        d_ab = dtw_distance(feat_a, feat_b)
        d_ba = dtw_distance(feat_b, feat_a)
        assert abs(d_ab - d_ba) < 1e-6

    def test_compute_dtw_basic(self):
        """Vérifie la matrice DTW sur un exemple trivial."""
        C = np.array([[1, 2], [3, 1]], dtype=float)
        D = _compute_dtw(C)
        assert D[1, 1] == 2.0
