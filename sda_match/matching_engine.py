"""
Moteur de scoring & matching
==============================
Fusionne les résultats acoustiques et sémantiques pour identifier le
meilleur candidat FR pour chaque hymne EN.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

from sda_match.config import WEIGHT_AUDIO, WEIGHT_TEXT, TOP_K
from sda_match.audio_analysis import AudioFeatures, dtw_similarity
from sda_match.text_analysis import TextFeatures, text_similarity
from sda_match.utils import extract_hymn_number, extract_hymn_title


# ── Structures de résultat ──────────────────────────────────────────

@dataclass
class CandidateMatch:
    """Un candidat de correspondance pour un hymne donné."""
    fr_path: Path
    fr_number: str | None
    fr_title: str
    audio_score: float        # 0-1
    text_score: float         # 0-1  (NaN si paroles absentes)
    combined_score: float     # 0-1


@dataclass
class HymnMatch:
    """Résultat complet de matching pour un hymne EN."""
    en_path: Path
    en_number: str | None
    en_title: str
    candidates: list[CandidateMatch] = field(default_factory=list)

    @property
    def best(self) -> CandidateMatch | None:
        return self.candidates[0] if self.candidates else None


# ── Moteur principal ────────────────────────────────────────────────

class MatchingEngine:
    """
    Orchestre la fusion des scores audio + texte pour chaque paire
    (EN, FR) et sélectionne les meilleurs candidats.
    """

    def __init__(
        self,
        en_audio: dict[Path, AudioFeatures],
        fr_audio: dict[Path, AudioFeatures],
        en_text: dict[Path, TextFeatures] | None = None,
        fr_text: dict[Path, TextFeatures] | None = None,
        *,
        weight_audio: float = WEIGHT_AUDIO,
        weight_text: float = WEIGHT_TEXT,
        top_k: int = TOP_K,
    ):
        self.en_audio = en_audio
        self.fr_audio = fr_audio
        self.en_text = en_text or {}
        self.fr_text = fr_text or {}
        self.weight_audio = weight_audio
        self.weight_text = weight_text
        self.top_k = top_k

        # Associations audio ↔ texte par numéro d'hymne
        self._en_text_map = self._build_text_map(self.en_text)
        self._fr_text_map = self._build_text_map(self.fr_text)

    # ── Helpers ─────────────────────────────────────────────────────

    @staticmethod
    def _build_text_map(text_feats: dict[Path, TextFeatures]) -> dict[str, TextFeatures]:
        """
        Mappe numéro d'hymne → TextFeatures pour retrouver les paroles
        associées à un fichier audio.
        """
        mapping: dict[str, TextFeatures] = {}
        for path, feat in text_feats.items():
            num = extract_hymn_number(path)
            if num is not None:
                mapping[num] = feat
        return mapping

    def _get_text_feat(self, audio_path: Path, text_map: dict) -> TextFeatures | None:
        """Retrouve les paroles associées à un fichier audio."""
        num = extract_hymn_number(audio_path)
        if num and num in text_map:
            return text_map[num]
        return None

    # ── Scoring ─────────────────────────────────────────────────────

    def _score_pair(
        self,
        en_af: AudioFeatures,
        fr_af: AudioFeatures,
        en_tf: TextFeatures | None,
        fr_tf: TextFeatures | None,
    ) -> tuple[float, float, float]:
        """
        Calcule les scores audio, texte et combiné pour une paire.

        Returns
        -------
        (audio_score, text_score, combined_score)
        """
        # Score acoustique
        audio_score = dtw_similarity(en_af, fr_af)

        # Score sémantique
        if en_tf is not None and fr_tf is not None:
            txt_score = text_similarity(en_tf, fr_tf)
            combined = self.weight_audio * audio_score + self.weight_text * txt_score
        else:
            txt_score = float("nan")
            # Sans texte, on se fie à 100 % audio
            combined = audio_score

        return audio_score, txt_score, combined

    # ── Matching complet ────────────────────────────────────────────

    def run(self, *, callback=None) -> list[HymnMatch]:
        """
        Exécute le matching croisé EN → FR.

        callback : callable(current, total, en_path) | None
        """
        results: list[HymnMatch] = []
        en_items = list(self.en_audio.items())
        fr_items = list(self.fr_audio.items())
        total = len(en_items)

        for idx, (en_path, en_af) in enumerate(en_items, 1):
            en_tf = self._get_text_feat(en_path, self._en_text_map)

            candidates: list[CandidateMatch] = []
            for fr_path, fr_af in fr_items:
                fr_tf = self._get_text_feat(fr_path, self._fr_text_map)
                a_score, t_score, c_score = self._score_pair(en_af, fr_af, en_tf, fr_tf)

                candidates.append(CandidateMatch(
                    fr_path=fr_path,
                    fr_number=extract_hymn_number(fr_path),
                    fr_title=extract_hymn_title(fr_path),
                    audio_score=a_score,
                    text_score=t_score,
                    combined_score=c_score,
                ))

            # Tri décroissant par score combiné → top-K
            candidates.sort(key=lambda c: c.combined_score, reverse=True)
            candidates = candidates[: self.top_k]

            match = HymnMatch(
                en_path=en_path,
                en_number=extract_hymn_number(en_path),
                en_title=extract_hymn_title(en_path),
                candidates=candidates,
            )
            results.append(match)

            if callback:
                callback(idx, total, en_path)

        return results
