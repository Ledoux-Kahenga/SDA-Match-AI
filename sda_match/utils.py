"""
Fonctions utilitaires partagées entre les modules.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Generator

from sda_match.config import (
    AUDIO_EXTENSIONS,
    TEXT_EXTENSIONS,
    EN_MIDI_DIR,
    EN_JSON_DIR,
    EN_META_FILE,
    FR_MIDI_DIR,
    FR_JSON_DIR,
    FR_META_FILE,
)


# ── Scan de dossiers ────────────────────────────────────────────────

def scan_audio_files(folder: Path) -> list[Path]:
    """Retourne la liste triée des fichiers audio dans *folder*."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"Dossier introuvable : {folder}")
    files = sorted(
        f for f in folder.iterdir()
        if f.suffix.lower() in AUDIO_EXTENSIONS
    )
    return files


def scan_midi_files(folder: Path) -> list[Path]:
    """Retourne la liste triée des fichiers MIDI dans *folder*."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"Dossier introuvable : {folder}")
    files = sorted(
        f for f in folder.iterdir()
        if f.suffix.lower() in {".mid", ".midi"}
    )
    return files


def scan_json_files(folder: Path) -> list[Path]:
    """Retourne la liste triée des fichiers JSON de paroles dans *folder*."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = sorted(
        f for f in folder.iterdir()
        if f.suffix.lower() == ".json"
    )
    return files


def scan_text_files(folder: Path) -> list[Path]:
    """Retourne la liste triée des fichiers texte dans *folder*."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = sorted(
        f for f in folder.iterdir()
        if f.suffix.lower() in TEXT_EXTENSIONS
    )
    return files


# ── Chargement des données JSON intégrées ───────────────────────────

def load_hymn_json(filepath: Path) -> dict:
    """
    Charge un fichier JSON de paroles d'hymne.
    Retourne un dict avec 'number', 'title', 'verses'.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier JSON introuvable : {filepath}")
    with open(filepath, encoding="utf-8") as f:
        return json.load(f)


def hymn_json_to_text(data: dict) -> str:
    """
    Convertit un dict JSON d'hymne en texte plat (toutes les strophes
    concaténées), utilisable pour l'analyse sémantique.
    """
    lines = []
    if "title" in data:
        lines.append(data["title"])
    for verse in data.get("verses", []):
        stanzas = verse.get("stanzas", [])
        lines.extend(stanzas)
        lines.append("")  # séparateur entre couplets
    return "\n".join(lines).strip()


def load_metadata(meta_path: Path) -> dict:
    """Charge un fichier de métadonnées (en_sda2_meta.json ou fr_sda1_meta.json)."""
    if not meta_path.exists():
        return {}
    with open(meta_path, encoding="utf-8") as f:
        return json.load(f)


def get_hymn_title_from_meta(meta: dict, number: str) -> str:
    """
    Retrouve le titre d'un hymne dans les métadonnées par son numéro.
    Parcourt themes → subThemes → hymns.
    """
    for theme in meta.get("themes", []):
        for sub in theme.get("subThemes", []):
            for hymn in sub.get("hymns", []):
                if hymn.get("number") == number:
                    return hymn.get("title", "")
    return ""


def build_hymn_catalog(meta_path: Path, json_dir: Path, midi_dir: Path) -> list[dict]:
    """
    Construit un catalogue complet d'hymnes à partir des fichiers intégrés.

    Retourne une liste de dicts :
    [
        {
            "number": "001",
            "title": "Praise to the Lord",
            "json_path": Path(...),
            "midi_path": Path(...),
            "text": "Praise to the Lord\n...",
            "verses": [...],
        },
        ...
    ]
    """
    meta = load_metadata(meta_path) if meta_path.exists() else {}
    json_files = scan_json_files(json_dir) if json_dir.is_dir() else []

    catalog = []
    for jf in json_files:
        try:
            data = load_hymn_json(jf)
        except Exception:
            continue

        number = data.get("number", jf.stem)
        title = data.get("title", "")
        if not title:
            title = get_hymn_title_from_meta(meta, number)

        midi_path = midi_dir / f"{number}.mid"

        catalog.append({
            "number": number,
            "title": title,
            "json_path": jf,
            "midi_path": midi_path if midi_path.exists() else None,
            "text": hymn_json_to_text(data),
            "verses": data.get("verses", []),
        })

    catalog.sort(key=lambda h: h["number"])
    return catalog


# ── Extraction du numéro d'hymne ────────────────────────────────────

_NUM_RE = re.compile(r"(\d+)")


def extract_hymn_number(path: Path) -> str | None:
    """
    Extrait le premier nombre trouvé dans le nom du fichier.
    Ex : ``"045 - Amazing Grace.mp3"`` → ``"045"``
    """
    if isinstance(path, str):
        m = _NUM_RE.search(path)
    else:
        m = _NUM_RE.search(path.stem)
    return m.group(1) if m else None


def extract_hymn_title(path: Path) -> str:
    """
    Retourne le nom du fichier sans extension, nettoyé des chiffres de
    numérotation initiaux.
    Ex : ``"045 - Amazing Grace.mp3"`` → ``"Amazing Grace"``
    """
    name = path.stem
    # Retire les numéros au début + séparateurs
    name = re.sub(r"^\d+[\s\-_.]*", "", name)
    return name.strip() or path.stem


# ── Barre de progression texte ──────────────────────────────────────

def progress_bar(current: int, total: int, width: int = 40, label: str = "") -> str:
    """Génère une barre de progression ASCII."""
    pct = current / max(total, 1)
    filled = int(width * pct)
    bar = "█" * filled + "░" * (width - filled)
    return f"\r{label} |{bar}| {current}/{total} ({pct:.0%})"
