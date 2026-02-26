"""
SDA-Match AI — Interface en Ligne de Commande (CLI)
=====================================================
Point d'entrée principal : ``python -m sda_match``
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from sda_match import __version__
from sda_match.config import (
    CLIP_DURATION,
    WEIGHT_AUDIO,
    WEIGHT_TEXT,
    TOP_K,
    DEFAULT_OUTPUT,
    EN_MIDI_DIR,
    EN_JSON_DIR,
    EN_META_FILE,
    FR_MIDI_DIR,
    FR_JSON_DIR,
    FR_META_FILE,
)
from sda_match.utils import (
    scan_audio_files,
    scan_text_files,
    scan_midi_files,
    build_hymn_catalog,
    progress_bar,
)


BANNER = r"""
╔═══════════════════════════════════════════════════════════════╗
║              🎵  SDA-Match AI  v{ver}  🎵                ║
║     Système de Correspondance d'Hymnes Adventistes          ║
║         Analyse Acoustique + Sémantique (IA)                ║
╚═══════════════════════════════════════════════════════════════╝
""".format(ver=__version__)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sda-match",
        description="Aligne automatiquement les hymnes EN ↔ FR par mélodie et paroles.",
    )
    p.add_argument("--en-audio", type=Path, default=None,
                   help="Dossier des fichiers audio/MIDI anglais (défaut: dossier intégré)")
    p.add_argument("--fr-audio", type=Path, default=None,
                   help="Dossier des fichiers audio/MIDI français (défaut: dossier intégré)")
    p.add_argument("--en-text", type=Path, default=None,
                   help="Dossier des paroles anglaises (défaut: dossier JSON intégré)")
    p.add_argument("--fr-text", type=Path, default=None,
                   help="Dossier des paroles françaises (défaut: dossier JSON intégré)")
    p.add_argument("--output", "-o", type=Path, default=Path(DEFAULT_OUTPUT), help="Fichier Excel de sortie")
    p.add_argument("--duration", type=float, default=CLIP_DURATION, help="Secondes à analyser par piste")
    p.add_argument("--weight-audio", type=float, default=WEIGHT_AUDIO, help="Poids audio (0-1)")
    p.add_argument("--weight-text", type=float, default=WEIGHT_TEXT, help="Poids texte (0-1)")
    p.add_argument("--top-k", type=int, default=TOP_K, help="Nombre de candidats par hymne")
    p.add_argument("--cli", action="store_true", help="Forcer le mode ligne de commande")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _print_progress(current: int, total: int, filepath: Path):
    sys.stdout.write(progress_bar(current, total, label="  🔊") + f"  {filepath.name[:40]}")
    sys.stdout.flush()
    if current == total:
        print()


def run_cli(args: argparse.Namespace):
    """Exécution du pipeline complet en mode CLI avec les dossiers intégrés."""
    print(BANNER)

    # ── 1. Chargement des catalogues intégrés ───────────────────────
    print("📂 Chargement des catalogues intégrés …")

    en_audio_dir = args.en_audio or EN_MIDI_DIR
    fr_audio_dir = args.fr_audio or FR_MIDI_DIR

    en_catalog = build_hymn_catalog(EN_META_FILE, EN_JSON_DIR, EN_MIDI_DIR)
    fr_catalog = build_hymn_catalog(FR_META_FILE, FR_JSON_DIR, FR_MIDI_DIR)

    print(f"   EN : {len(en_catalog)} hymnes (midi + json)")
    print(f"   FR : {len(fr_catalog)} hymnes (midi + json)")

    en_midi_files = [Path(h["midi_path"]) for h in en_catalog if h.get("midi_path")]
    fr_midi_files = [Path(h["midi_path"]) for h in fr_catalog if h.get("midi_path")]

    print(f"   EN audio : {len(en_midi_files)} fichiers MIDI")
    print(f"   FR audio : {len(fr_midi_files)} fichiers MIDI")

    if not en_midi_files or not fr_midi_files:
        print("❌ Aucun fichier MIDI trouvé. Abandon.")
        sys.exit(1)

    # ── 2. Extraction audio ─────────────────────────────────────────
    from sda_match.audio_analysis import extract_chroma_batch

    print(f"\n🎹 Extraction des empreintes audio EN ({args.duration}s par piste) …")
    en_audio = extract_chroma_batch(en_midi_files, duration=args.duration, callback=_print_progress)

    print(f"\n🎹 Extraction des empreintes audio FR ({args.duration}s par piste) …")
    fr_audio = extract_chroma_batch(fr_midi_files, duration=args.duration, callback=_print_progress)

    # ── 3. Extraction texte (depuis les JSON intégrés) ──────────────
    from sda_match.text_analysis import encode_text_from_hymns

    print("\n📝 Encodage sémantique des paroles EN …")
    en_text_feats = encode_text_from_hymns(en_catalog, callback=_print_progress)

    print("\n📝 Encodage sémantique des paroles FR …")
    fr_text_feats = encode_text_from_hymns(fr_catalog, callback=_print_progress)

    # ── 4. Matching croisé ──────────────────────────────────────────
    from sda_match.matching_engine import MatchingEngine

    print("\n🔀 Matching croisé EN → FR …")
    t0 = time.perf_counter()

    engine = MatchingEngine(
        en_audio=en_audio,
        fr_audio=fr_audio,
        en_text=en_text_feats,
        fr_text=fr_text_feats,
        weight_audio=args.weight_audio,
        weight_text=args.weight_text,
        top_k=args.top_k,
    )
    results = engine.run(callback=_print_progress)
    elapsed = time.perf_counter() - t0
    print(f"   ⏱  Matching terminé en {elapsed:.1f}s")

    # ── 5. Rapport ──────────────────────────────────────────────────
    from sda_match.report import generate_report

    print("\n📊 Génération du rapport Excel …")
    generate_report(results, output_path=args.output)

    # ── Résumé console ──────────────────────────────────────────────
    print("\n" + "═" * 60)
    print("✅  RÉSUMÉ DES MEILLEURES CORRESPONDANCES")
    print("═" * 60)
    for hm in results:
        best = hm.best
        if best:
            tag = f"{best.combined_score:.0%}"
            print(f"  EN {hm.en_number or '?':>4}  →  FR {best.fr_number or '?':>4}  ({tag})  {best.fr_title}")
    print("═" * 60)
    print(f"📁 Fichier : {args.output.resolve()}\n")


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.cli:
        run_cli(args)
    else:
        # Par défaut, lancer la GUI (les données sont intégrées)
        from sda_match.gui import launch_gui
        launch_gui()


if __name__ == "__main__":
    main()
