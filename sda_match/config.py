"""
Configuration globale du système SDA-Match AI.
"""

from pathlib import Path

# ── Racine du package (dossier sda_match/) ──────────────────────────
PACKAGE_DIR: Path = Path(__file__).resolve().parent

# ── Dossiers intégrés des hymnes ────────────────────────────────────
EN_DIR: Path = PACKAGE_DIR / "ENGLAIS"
FR_DIR: Path = PACKAGE_DIR / "FRANCAIS"

EN_MIDI_DIR: Path = EN_DIR / "mid"
EN_JSON_DIR: Path = EN_DIR / "json"
EN_META_FILE: Path = EN_DIR / "en_sda2_meta.json"

FR_MIDI_DIR: Path = FR_DIR / "mid"
FR_JSON_DIR: Path = FR_DIR / "json"
FR_META_FILE: Path = FR_DIR / "fr_sda1_meta.json"

# ── Audio ───────────────────────────────────────────────────────────
SAMPLE_RATE: int = 22_050          # Hz – standard librosa
MONO: bool = True
CLIP_DURATION: float = 45.0       # Secondes à analyser
SILENCE_TOP_DB: int = 30          # Seuil de suppression du silence (dB)
HOP_LENGTH: int = 512
N_CHROMA: int = 12                # Nombre de bandes chroma (standard)
CHROMA_TYPE: str = "cens"         # "cens" pour robustesse au tempo

# ── DTW ─────────────────────────────────────────────────────────────
DTW_METRIC: str = "cosine"        # Métrique de distance pour le DTW

# ── Texte / Sémantique ─────────────────────────────────────────────
SENTENCE_MODEL: str = "paraphrase-multilingual-MiniLM-L12-v2"

# ── Scoring / Fusion ───────────────────────────────────────────────
WEIGHT_AUDIO: float = 0.55        # Poids de la composante acoustique
WEIGHT_TEXT: float = 0.45         # Poids de la composante sémantique
TOP_K: int = 3                    # Nombre de candidats retenus

# ── Formats acceptés ────────────────────────────────────────────────
AUDIO_EXTENSIONS: set[str] = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".wma", ".mid", ".midi"}
TEXT_EXTENSIONS: set[str] = {".txt", ".md", ".lrc", ".json"}

# ── Export ──────────────────────────────────────────────────────────
DEFAULT_OUTPUT: str = "sda_match_results.xlsx"
