"""
Tests pour le moteur de matching (matching_engine.py).
"""

import pytest
import math
import numpy as np
from pathlib import Path

from sda_match.audio_analysis import AudioFeatures
from sda_match.text_analysis import TextFeatures
from sda_match.matching_engine import MatchingEngine, HymnMatch


def _make_audio_feat(name: str, chroma: np.ndarray) -> tuple[Path, AudioFeatures]:
    p = Path(f"{name}.mp3")
    return p, AudioFeatures(path=p, chroma=chroma, duration=5.0, sr=22050)


def _make_text_feat(name: str, embedding: np.ndarray) -> tuple[Path, TextFeatures]:
    p = Path(f"{name}.txt")
    return p, TextFeatures(path=p, text="dummy", embedding=embedding)


class TestMatchingEngine:
    def test_perfect_audio_match(self):
        """Si EN et FR ont le même chroma, le match doit être parfait."""
        rng = np.random.default_rng(0)
        chroma = rng.random((12, 30))

        en_p, en_f = _make_audio_feat("001 - Song EN", chroma)
        fr_p, fr_f = _make_audio_feat("042 - Song FR", chroma)

        engine = MatchingEngine(
            en_audio={en_p: en_f},
            fr_audio={fr_p: fr_f},
        )
        results = engine.run()
        assert len(results) == 1
        assert results[0].best is not None
        assert results[0].best.combined_score > 0.9

    def test_top_k_ordering(self):
        """Les candidats sont triés par score décroissant."""
        rng = np.random.default_rng(1)
        en_chroma = rng.random((12, 30))

        en_p, en_f = _make_audio_feat("001 - EN", en_chroma)

        fr_feats = {}
        for i in range(5):
            c = rng.random((12, 30)) * (i + 1)
            p, f = _make_audio_feat(f"{i:03d} - FR", c)
            fr_feats[p] = f

        engine = MatchingEngine(en_audio={en_p: en_f}, fr_audio=fr_feats, top_k=3)
        results = engine.run()

        assert len(results[0].candidates) == 3
        scores = [c.combined_score for c in results[0].candidates]
        assert scores == sorted(scores, reverse=True)

    def test_with_text_features(self):
        """Le score texte est intégré quand les paroles sont disponibles."""
        rng = np.random.default_rng(2)
        chroma = rng.random((12, 30))
        emb = rng.random(384)

        en_ap, en_af = _make_audio_feat("001 - EN", chroma)
        fr_ap, fr_af = _make_audio_feat("042 - FR", chroma)

        en_tp, en_tf = _make_text_feat("001", emb)
        fr_tp, fr_tf = _make_text_feat("042", emb + 0.001)

        engine = MatchingEngine(
            en_audio={en_ap: en_af},
            fr_audio={fr_ap: fr_af},
            en_text={en_tp: en_tf},
            fr_text={fr_tp: fr_tf},
        )
        results = engine.run()
        best = results[0].best
        assert best is not None
        assert not math.isnan(best.text_score)
        assert best.text_score > 0.99

    def test_no_text_fallback(self):
        """Sans paroles, le score texte est NaN et le combiné = audio."""
        rng = np.random.default_rng(3)
        chroma_en = rng.random((12, 30))
        chroma_fr = rng.random((12, 30))

        en_p, en_f = _make_audio_feat("001 - EN", chroma_en)
        fr_p, fr_f = _make_audio_feat("042 - FR", chroma_fr)

        engine = MatchingEngine(en_audio={en_p: en_f}, fr_audio={fr_p: fr_f})
        results = engine.run()
        best = results[0].best
        assert math.isnan(best.text_score)
        assert abs(best.combined_score - best.audio_score) < 1e-6
