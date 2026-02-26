"""
Module d'analyse sémantique — Sentence Embeddings multilingues
================================================================
Compare le *sens* des paroles d'hymnes EN ↔ FR en projetant les
textes dans un espace vectoriel commun et en mesurant la similitude
cosinus.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np

from sda_match.config import SENTENCE_MODEL


# ── Structures ──────────────────────────────────────────────────────

class TextFeatures(NamedTuple):
    """Résultat de l'encodage sémantique."""
    path: Path
    text: str
    embedding: np.ndarray    # vecteur 384-d (MiniLM)


# ── Chargement paresseux du modèle ─────────────────────────────────

@functools.lru_cache(maxsize=1)
def _load_model():
    """Charge le modèle Sentence-Transformer (une seule fois)."""
    from sentence_transformers import SentenceTransformer
    print(f"  📦 Chargement du modèle \"{SENTENCE_MODEL}\" …")
    model = SentenceTransformer(SENTENCE_MODEL)
    print("  ✅ Modèle prêt.")
    return model


# ── Lecture de texte ────────────────────────────────────────────────

def read_lyrics(filepath: Path) -> str:
    """
    Lit un fichier texte de paroles (.txt / .md / .lrc).
    Nettoie les marqueurs LRC le cas échéant.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier texte introuvable : {filepath}")

    raw = filepath.read_text(encoding="utf-8", errors="replace")

    # Nettoyage basique des timestamps LRC  [mm:ss.xx]
    import re
    raw = re.sub(r"\[\d{2}:\d{2}[.\d]*\]", "", raw)

    return raw.strip()


def read_lyrics_json(filepath: Path) -> str:
    """
    Lit un fichier JSON de paroles d'hymne et retourne le texte brut
    (titre + toutes les strophes concaténées).
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier JSON introuvable : {filepath}")

    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)

    lines = []
    if "title" in data:
        lines.append(data["title"])
    for verse in data.get("verses", []):
        stanzas = verse.get("stanzas", [])
        lines.extend(stanzas)
    return "\n".join(lines).strip()


# ── Encodage ────────────────────────────────────────────────────────

def encode_text(text: str) -> np.ndarray:
    """Encode un texte en vecteur dense via Sentence-Transformers."""
    model = _load_model()
    embedding = model.encode(text, convert_to_numpy=True, show_progress_bar=False)
    return embedding


def encode_file(filepath: Path) -> TextFeatures:
    """Lit un fichier et retourne son embedding sémantique."""
    filepath = Path(filepath)
    if filepath.suffix.lower() == ".json":
        text = read_lyrics_json(filepath)
    else:
        text = read_lyrics(filepath)
    emb = encode_text(text)
    return TextFeatures(path=filepath, text=text, embedding=emb)


# ── Similitude ──────────────────────────────────────────────────────

def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Calcule la similitude cosinus entre deux vecteurs."""
    dot = np.dot(vec_a, vec_b)
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(dot / (norm_a * norm_b))


def text_similarity(feat_a: TextFeatures, feat_b: TextFeatures) -> float:
    """Score de similitude sémantique entre deux hymnes (0–1)."""
    return cosine_similarity(feat_a.embedding, feat_b.embedding)


# ── Batch ───────────────────────────────────────────────────────────

def encode_batch(
    files: list[Path],
    *,
    callback=None,
) -> dict[Path, TextFeatures]:
    """
    Encode une liste de fichiers texte.

    callback : callable(current, total, filepath) | None
    """
    features: dict[Path, TextFeatures] = {}
    total = len(files)
    for idx, fp in enumerate(files, 1):
        try:
            features[fp] = encode_file(fp)
        except Exception as exc:
            print(f"  ⚠ Erreur sur {fp.name} : {exc}")
        if callback:
            callback(idx, total, fp)
    return features


def encode_text_from_hymns(
    catalog: list[dict],
    *,
    callback=None,
) -> dict[Path, TextFeatures]:
    """
    Encode les paroles de tout un catalogue d'hymnes (depuis les dicts
    chargés par build_hymn_catalog).

    Chaque hymne du catalogue doit avoir les clés :
    - 'text' : str (paroles concaténées)
    - 'json_path' : Path (chemin du fichier JSON, utilisé comme clé)
    - 'midi_path' : Path | None (chemin MIDI, utilisé comme clé alternative)

    Retourne un dict[Path, TextFeatures] indexé par le midi_path (si
    disponible) pour faciliter la correspondance avec les features audio.
    """
    features: dict[Path, TextFeatures] = {}
    total = len(catalog)

    for idx, hymn in enumerate(catalog, 1):
        text = hymn.get("text", "")
        if not text:
            if callback:
                callback(idx, total, Path(hymn.get("json_path", "unknown")))
            continue

        try:
            emb = encode_text(text)
            # On indexe par le midi_path pour que le matching_engine puisse
            # retrouver les features texte associées à un fichier audio
            key = Path(hymn["midi_path"]) if hymn.get("midi_path") else Path(hymn["json_path"])
            features[key] = TextFeatures(
                path=Path(hymn["json_path"]),
                text=text,
                embedding=emb,
            )
        except Exception as exc:
            print(f"  ⚠ Erreur encodage hymne {hymn.get('number', '?')} : {exc}")

        if callback:
            callback(idx, total, Path(hymn.get("json_path", "unknown")))

    return features
