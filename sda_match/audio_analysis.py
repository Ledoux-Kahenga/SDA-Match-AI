"""
Module d'analyse acoustique — Chroma Features + DTW
=====================================================
Extrait les empreintes mélodiques des fichiers audio/MIDI et mesure la
distance entre deux pistes via Dynamic Time Warping.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import NamedTuple

import numpy as np
import librosa

from sda_match.config import (
    SAMPLE_RATE,
    MONO,
    CLIP_DURATION,
    SILENCE_TOP_DB,
    HOP_LENGTH,
    N_CHROMA,
    CHROMA_TYPE,
    DTW_METRIC,
)

warnings.filterwarnings("ignore", category=FutureWarning)


# ── Structures de données ───────────────────────────────────────────

class AudioFeatures(NamedTuple):
    """Résultat de l'extraction audio."""
    path: Path
    chroma: np.ndarray        # (12, T)  – matrice chroma
    duration: float           # durée effective analysée (s)
    sr: int                   # taux d'échantillonnage utilisé


# ── Synthèse MIDI → Audio ──────────────────────────────────────────

def midi_to_audio(filepath: Path, *, sr: int = SAMPLE_RATE, duration: float = CLIP_DURATION) -> tuple[np.ndarray, int]:
    """
    Convertit un fichier MIDI en signal audio synthétique.
    Utilise mido pour lire les événements MIDI et génère des ondes
    sinusoïdales pour chaque note (synthèse additive simple).
    """
    import mido

    mid = mido.MidiFile(str(filepath))

    # Calculer la durée totale du MIDI
    total_duration = min(mid.length, duration) if mid.length > 0 else duration
    n_samples = int(total_duration * sr)
    audio = np.zeros(n_samples, dtype=np.float32)

    # Parcourir toutes les pistes et noter les événements note_on/note_off
    notes = []  # liste de (start_time, end_time, midi_note, velocity)

    for track in mid.tracks:
        current_time = 0.0
        active_notes = {}  # midi_note -> (start_time, velocity)

        for msg in track:
            # Conversion ticks → secondes
            current_time += mido.tick2second(msg.time, mid.ticks_per_beat,
                                              _get_tempo(mid))

            if current_time > duration:
                break

            if msg.type == "note_on" and msg.velocity > 0:
                active_notes[msg.note] = (current_time, msg.velocity)
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                if msg.note in active_notes:
                    start, vel = active_notes.pop(msg.note)
                    notes.append((start, current_time, msg.note, vel))

        # Fermer les notes restantes
        for note, (start, vel) in active_notes.items():
            notes.append((start, min(current_time, duration), note, vel))

    # Synthèse additive
    for start, end, midi_note, velocity in notes:
        freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
        amp = (velocity / 127.0) * 0.3

        start_sample = int(start * sr)
        end_sample = min(int(end * sr), n_samples)

        if start_sample >= end_sample or start_sample >= n_samples:
            continue

        t = np.arange(end_sample - start_sample) / sr
        wave = amp * np.sin(2 * np.pi * freq * t)

        # Enveloppe ADSR simplifiée (attack + release)
        n_wave = len(wave)
        if n_wave > 0:
            attack = min(int(0.01 * sr), n_wave)  # 10ms attack
            release = min(int(0.02 * sr), n_wave)   # 20ms release
            env = np.ones(n_wave, dtype=np.float32)
            if attack > 0:
                env[:attack] = np.linspace(0, 1, attack)
            if release > 0:
                env[-release:] = np.linspace(1, 0, release)
            wave *= env

        audio[start_sample:end_sample] += wave.astype(np.float32)

    # Normalisation
    peak = np.max(np.abs(audio))
    if peak > 0:
        audio = audio / peak * 0.8

    return audio, sr


def _get_tempo(mid) -> int:
    """Extrait le tempo du fichier MIDI (défaut: 120 BPM = 500000 µs/beat)."""
    import mido
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                return msg.tempo
    return 500000  # 120 BPM par défaut


# ── Prétraitement ───────────────────────────────────────────────────

def load_and_preprocess(filepath: Path, *, duration: float = CLIP_DURATION) -> tuple[np.ndarray, int]:
    """
    Charge un fichier audio ou MIDI, le convertit en mono/22 kHz et
    supprime les silences initiaux.

    Returns
    -------
    y : np.ndarray   – signal audio
    sr : int         – sample rate
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier audio introuvable : {filepath}")

    # Détection du type de fichier
    if filepath.suffix.lower() in {".mid", ".midi"}:
        y, sr = midi_to_audio(filepath, sr=SAMPLE_RATE, duration=duration)
    else:
        # Chargement classique (mono, 22 kHz, N premières secondes)
        y, sr = librosa.load(str(filepath), sr=SAMPLE_RATE, mono=MONO, duration=duration)

    # Suppression du silence initial
    y_trimmed, _ = librosa.effects.trim(y, top_db=SILENCE_TOP_DB)

    # Recouper à la durée souhaitée après trim
    max_samples = int(duration * sr)
    if len(y_trimmed) > max_samples:
        y_trimmed = y_trimmed[:max_samples]

    return y_trimmed, sr


# ── Extraction de features ──────────────────────────────────────────

def extract_chroma(filepath: Path, *, duration: float = CLIP_DURATION) -> AudioFeatures:
    """
    Calcule les Chroma-CENS (robustes au tempo) à partir d'un fichier
    audio.
    """
    y, sr = load_and_preprocess(filepath, duration=duration)

    if CHROMA_TYPE == "cens":
        chroma = librosa.feature.chroma_cens(
            y=y, sr=sr, hop_length=HOP_LENGTH, n_chroma=N_CHROMA,
        )
    else:
        chroma = librosa.feature.chroma_stft(
            y=y, sr=sr, hop_length=HOP_LENGTH, n_chroma=N_CHROMA,
        )

    # Normalisation L2 par colonne
    norms = np.linalg.norm(chroma, axis=0, keepdims=True)
    norms[norms == 0] = 1.0
    chroma = chroma / norms

    actual_duration = len(y) / sr
    return AudioFeatures(path=filepath, chroma=chroma, duration=actual_duration, sr=sr)


# ── Comparaison DTW ─────────────────────────────────────────────────

def dtw_distance(feat_a: AudioFeatures, feat_b: AudioFeatures) -> float:
    """
    Calcule la distance DTW normalisée entre deux empreintes chroma.

    La distance est ramenée entre 0 (identique) et 1+ (très différent).
    """
    from scipy.spatial.distance import cdist

    # Matrices de coût (T_a x T_b)
    C = cdist(feat_a.chroma.T, feat_b.chroma.T, metric=DTW_METRIC)

    # DTW via programmation dynamique
    D = _compute_dtw(C)

    # Normalisation par la longueur du chemin
    n, m = C.shape
    distance = D[n - 1, m - 1] / (n + m)
    return float(distance)


def _compute_dtw(C: np.ndarray) -> np.ndarray:
    """DTW classique (programmation dynamique) sur matrice de coûts C."""
    n, m = C.shape
    D = np.full((n, m), np.inf)
    D[0, 0] = C[0, 0]

    for i in range(1, n):
        D[i, 0] = D[i - 1, 0] + C[i, 0]
    for j in range(1, m):
        D[0, j] = D[0, j - 1] + C[0, j]

    for i in range(1, n):
        for j in range(1, m):
            D[i, j] = C[i, j] + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])

    return D


def dtw_similarity(feat_a: AudioFeatures, feat_b: AudioFeatures) -> float:
    """
    Retourne un score de similarité entre 0 et 1 (1 = identique).
    Transformation : ``sim = 1 / (1 + distance)``.
    """
    dist = dtw_distance(feat_a, feat_b)
    return 1.0 / (1.0 + dist)


# ── Batch ───────────────────────────────────────────────────────────

def extract_chroma_batch(
    files: list[Path],
    *,
    duration: float = CLIP_DURATION,
    callback=None,
) -> dict[Path, AudioFeatures]:
    """
    Extrait les features chroma pour une liste de fichiers.

    Parameters
    ----------
    callback : callable(current, total, filepath) | None
        Appelé après chaque extraction pour le suivi de progression.
    """
    features: dict[Path, AudioFeatures] = {}
    total = len(files)
    for idx, fp in enumerate(files, 1):
        try:
            features[fp] = extract_chroma(fp, duration=duration)
        except Exception as exc:
            print(f"  ⚠ Erreur sur {fp.name} : {exc}")
        if callback:
            callback(idx, total, fp)
    return features
