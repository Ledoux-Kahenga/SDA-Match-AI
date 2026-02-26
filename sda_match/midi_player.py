"""
Lecteur MIDI basé sur pygame.mixer.music
==========================================
Gère la lecture, pause, arrêt des fichiers MIDI intégrés.
"""

from __future__ import annotations

import threading
from pathlib import Path

_initialized = False
_lock = threading.Lock()
_current_file: Path | None = None


def _ensure_init():
    """Initialise pygame.mixer une seule fois."""
    global _initialized
    if _initialized:
        return
    with _lock:
        if _initialized:
            return
        try:
            import pygame
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            _initialized = True
        except Exception as exc:
            print(f"⚠ Impossible d'initialiser le lecteur MIDI : {exc}")
            raise


def play(filepath: Path | str):
    """Lance la lecture d'un fichier MIDI."""
    global _current_file
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier MIDI introuvable : {filepath}")

    _ensure_init()
    import pygame
    try:
        pygame.mixer.music.load(str(filepath))
        pygame.mixer.music.play()
        _current_file = filepath
    except Exception as exc:
        print(f"⚠ Erreur lecture MIDI : {exc}")
        raise


def stop():
    """Arrête la lecture en cours."""
    global _current_file
    if not _initialized:
        return
    import pygame
    try:
        pygame.mixer.music.stop()
        _current_file = None
    except Exception:
        pass


def pause():
    """Met en pause la lecture."""
    if not _initialized:
        return
    import pygame
    try:
        pygame.mixer.music.pause()
    except Exception:
        pass


def unpause():
    """Reprend la lecture après pause."""
    if not _initialized:
        return
    import pygame
    try:
        pygame.mixer.music.unpause()
    except Exception:
        pass


def is_playing() -> bool:
    """Vérifie si une lecture est en cours."""
    if not _initialized:
        return False
    import pygame
    try:
        return pygame.mixer.music.get_busy()
    except Exception:
        return False


def get_current_file() -> Path | None:
    """Retourne le fichier en cours de lecture."""
    return _current_file


def cleanup():
    """Libère les ressources pygame."""
    global _initialized, _current_file
    if _initialized:
        import pygame
        try:
            pygame.mixer.music.stop()
            pygame.mixer.quit()
        except Exception:
            pass
        _initialized = False
        _current_file = None
