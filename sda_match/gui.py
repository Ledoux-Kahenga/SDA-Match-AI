"""
SDA-Match AI — Interface Graphique (Tkinter)
===============================================
GUI permettant de :
- Explorer les hymnes EN et FR (catalogue intégré)
- Auditionner chaque chant via le lecteur MIDI intégré
- Voir les paroles de chaque hymne
- Lancer l'analyse de matching
- Visualiser les résultats et ouvrir le rapport Excel
"""

from __future__ import annotations

import math
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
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
    build_hymn_catalog,
    scan_audio_files,
    scan_text_files,
)


# ── Couleurs & Style ────────────────────────────────────────────────

BG = "#1e1e2e"
BG_CARD = "#2a2a3d"
BG_HOVER = "#353550"
FG = "#cdd6f4"
ACCENT = "#89b4fa"
GREEN = "#a6e3a1"
YELLOW = "#f9e2af"
RED = "#f38ba8"
ORANGE = "#fab387"
PURPLE = "#cba6f7"
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 16, "bold")
FONT_SUBTITLE = ("Segoe UI", 12, "bold")
FONT_MONO = ("Consolas", 9)
FONT_SMALL = ("Segoe UI", 9)
FONT_LYRICS = ("Georgia", 10)


# ── Styles ttk personnalisés ────────────────────────────────────────

def _configure_styles():
    """Configure les thèmes ttk pour le look sombre."""
    style = ttk.Style()
    style.theme_use("clam")

    style.configure("Dark.TNotebook", background=BG, borderwidth=0)
    style.configure("Dark.TNotebook.Tab", background=BG_CARD, foreground=FG,
                     padding=[15, 6], font=FONT_BOLD)
    style.map("Dark.TNotebook.Tab",
              background=[("selected", ACCENT)],
              foreground=[("selected", "#1e1e2e")])

    style.configure("Dark.Treeview",
                     background=BG_CARD, foreground=FG,
                     fieldbackground=BG_CARD, rowheight=28,
                     font=FONT)
    style.configure("Dark.Treeview.Heading",
                     background="#3b3b54", foreground=FG,
                     font=FONT_BOLD)
    style.map("Dark.Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", "#1e1e2e")])

    style.configure("Dark.Horizontal.TProgressbar",
                     background=ACCENT, troughcolor=BG_CARD)


class SDAMatchApp(tk.Tk):
    """Fenêtre principale SDA-Match AI."""

    def __init__(self):
        super().__init__()
        self.title(f"SDA-Match AI  v{__version__}")
        self.geometry("1100x820")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(900, 650)

        _configure_styles()

        # ── État ────────────────────────────────────────────────────
        self.en_catalog: list[dict] = []
        self.fr_catalog: list[dict] = []
        self._playing_item: str | None = None   # iid de l'item en lecture
        self._playing_lang: str | None = None   # "en" ou "fr"

        # Variables de paramètres
        self.output_var = tk.StringVar(value=DEFAULT_OUTPUT)
        self.duration_var = tk.DoubleVar(value=CLIP_DURATION)
        self.w_audio_var = tk.DoubleVar(value=WEIGHT_AUDIO)
        self.w_text_var = tk.DoubleVar(value=WEIGHT_TEXT)
        self.top_k_var = tk.IntVar(value=TOP_K)
        self.status_var = tk.StringVar(value="Prêt.")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_pct_var = tk.StringVar(value="0%")

        # Variables de recherche
        self.en_search_var = tk.StringVar()
        self.fr_search_var = tk.StringVar()
        self.en_search_var.trace_add("write", lambda *_: self._filter_catalog("en"))
        self.fr_search_var.trace_add("write", lambda *_: self._filter_catalog("fr"))

        self._build_ui()
        self._load_catalogs()

        # Nettoyage à la fermeture
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ════════════════════════════════════════════════════════════════
    #  CONSTRUCTION DE L'INTERFACE
    # ════════════════════════════════════════════════════════════════

    def _build_ui(self):
        # ── Header ──────────────────────────────────────────────────
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", pady=(10, 5))
        tk.Label(header, text="🎵  SDA-Match AI", font=FONT_TITLE,
                 bg=BG, fg=ACCENT).pack()
        tk.Label(header, text="Correspondance automatique d'hymnes adventistes",
                 font=FONT_SMALL, bg=BG, fg=FG).pack()

        # ── Notebook (Onglets) ──────────────────────────────────────
        self.notebook = ttk.Notebook(self, style="Dark.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)

        # Tab 1 : Explorateur de Chants
        self.tab_explore = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.tab_explore, text="  📖  Explorateur de Chants  ")
        self._build_explore_tab()

        # Tab 2 : Analyse & Matching
        self.tab_match = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.tab_match, text="  🔀  Analyse & Matching  ")
        self._build_match_tab()

        # ── Barre de statut ─────────────────────────────────────────
        status_frame = tk.Frame(self, bg="#15152a")
        status_frame.pack(fill="x", side="bottom")
        tk.Label(status_frame, textvariable=self.status_var, font=FONT_MONO,
                 bg="#15152a", fg=FG, anchor="w", padx=10).pack(fill="x")

    # ── Tab Explorateur ─────────────────────────────────────────────

    def _build_explore_tab(self):
        parent = self.tab_explore

        # Haut : deux listes côte à côte
        top_frame = tk.Frame(parent, bg=BG)
        top_frame.pack(fill="both", expand=True, padx=5, pady=5)
        top_frame.columnconfigure(0, weight=1)
        top_frame.columnconfigure(1, weight=1)
        top_frame.rowconfigure(0, weight=1)

        # ── Panneau EN ──────────────────────────────────────────────
        en_frame = tk.Frame(top_frame, bg=BG)
        en_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
        self._build_hymn_panel(en_frame, "en", "🇬🇧  Hymnes Anglais (SDA Hymnal)", ACCENT)

        # ── Panneau FR ──────────────────────────────────────────────
        fr_frame = tk.Frame(top_frame, bg=BG)
        fr_frame.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
        self._build_hymn_panel(fr_frame, "fr", "🇫🇷  Hymnes Français (H&&L)", PURPLE)

        # ── Panneau des paroles (bas) ───────────────────────────────
        lyrics_outer = tk.Frame(parent, bg=BG)
        lyrics_outer.pack(fill="x", padx=5, pady=(0, 5))

        tk.Label(lyrics_outer, text="📝  Paroles", font=FONT_BOLD,
                 bg=BG, fg=ACCENT, anchor="w").pack(fill="x")

        lyrics_card = tk.Frame(lyrics_outer, bg=BG_CARD,
                                highlightbackground="#3b3b54", highlightthickness=1)
        lyrics_card.pack(fill="both", expand=True)

        self.lyrics_text = tk.Text(lyrics_card, bg=BG_CARD, fg=FG, font=FONT_LYRICS,
                                    wrap="word", height=8, relief="flat",
                                    insertbackground=FG, padx=15, pady=10,
                                    state="disabled", cursor="arrow")
        lyrics_scroll = ttk.Scrollbar(lyrics_card, orient="vertical",
                                       command=self.lyrics_text.yview)
        self.lyrics_text.configure(yscrollcommand=lyrics_scroll.set)
        self.lyrics_text.pack(side="left", fill="both", expand=True)
        lyrics_scroll.pack(side="right", fill="y")

        # Tags de style pour les paroles
        self.lyrics_text.tag_configure("title", font=("Georgia", 12, "bold"),
                                        foreground=ACCENT)
        self.lyrics_text.tag_configure("verse_num", font=FONT_BOLD,
                                        foreground=YELLOW)
        self.lyrics_text.tag_configure("chorus", font=("Georgia", 10, "italic"),
                                        foreground=GREEN)
        self.lyrics_text.tag_configure("normal", font=FONT_LYRICS, foreground=FG)

    def _build_hymn_panel(self, parent: tk.Frame, lang: str, title: str, color: str):
        """Construit un panneau de liste d'hymnes (EN ou FR)."""
        # Titre
        tk.Label(parent, text=title, font=FONT_SUBTITLE, bg=BG, fg=color,
                 anchor="w").pack(fill="x", padx=5)

        # Compteur
        count_var = tk.StringVar(value="0 chants")
        setattr(self, f"{lang}_count_var", count_var)
        tk.Label(parent, textvariable=count_var, font=FONT_SMALL,
                 bg=BG, fg=FG).pack(anchor="w", padx=5)

        # Barre de recherche
        search_frame = tk.Frame(parent, bg=BG)
        search_frame.pack(fill="x", padx=5, pady=(3, 3))

        search_var = self.en_search_var if lang == "en" else self.fr_search_var
        tk.Label(search_frame, text="🔍", bg=BG, fg=FG).pack(side="left")
        search_entry = tk.Entry(search_frame, textvariable=search_var, font=FONT,
                                 bg=BG_CARD, fg=FG, insertbackground=FG,
                                 relief="flat", highlightthickness=1,
                                 highlightcolor=color)
        search_entry.pack(side="left", fill="x", expand=True, padx=5)

        # Treeview
        tree_frame = tk.Frame(parent, bg=BG_CARD,
                               highlightbackground="#3b3b54", highlightthickness=1)
        tree_frame.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        cols = ("number", "title", "play")
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                             style="Dark.Treeview", selectmode="browse")
        tree.heading("number", text="N°")
        tree.heading("title", text="Titre")
        tree.heading("play", text="▶")
        tree.column("number", width=50, anchor="center", stretch=False)
        tree.column("title", width=250, anchor="w")
        tree.column("play", width=40, anchor="center", stretch=False)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Événements
        tree.bind("<<TreeviewSelect>>", lambda e: self._on_hymn_select(lang))
        tree.bind("<Double-1>", lambda e: self._on_play_click(lang))

        setattr(self, f"{lang}_tree", tree)

    # ── Tab Matching ────────────────────────────────────────────────

    def _build_match_tab(self):
        parent = self.tab_match

        # ── Paramètres ──────────────────────────────────────────────
        params_outer = tk.Frame(parent, bg=BG)
        params_outer.pack(fill="x", padx=10, pady=5)
        tk.Label(params_outer, text="⚙  Paramètres de l'analyse", font=FONT_BOLD,
                 bg=BG, fg=ACCENT, anchor="w").pack(fill="x")

        params_card = tk.Frame(params_outer, bg=BG_CARD,
                                highlightbackground="#3b3b54", highlightthickness=1)
        params_card.pack(fill="x")

        row = tk.Frame(params_card, bg=BG_CARD)
        row.pack(fill="x", padx=15, pady=8)

        self._param_entry(row, "Durée (s) :", self.duration_var, 0)
        self._param_entry(row, "Poids audio :", self.w_audio_var, 1)
        self._param_entry(row, "Poids texte :", self.w_text_var, 2)
        self._param_entry(row, "Top-K :", self.top_k_var, 3)

        row2 = tk.Frame(params_card, bg=BG_CARD)
        row2.pack(fill="x", padx=15, pady=(0, 8))
        tk.Label(row2, text="Fichier de sortie :", font=FONT, bg=BG_CARD, fg=FG).pack(side="left")
        tk.Entry(row2, textvariable=self.output_var, font=FONT, width=40,
                 bg=BG_CARD, fg=FG, insertbackground=FG, relief="flat").pack(side="left", padx=5)

        # Info dossiers intégrés
        info_frame = tk.Frame(params_card, bg=BG_CARD)
        info_frame.pack(fill="x", padx=15, pady=(0, 8))
        tk.Label(info_frame,
                 text=f"📂 EN: {EN_MIDI_DIR.parent.name}/  |  📂 FR: {FR_MIDI_DIR.parent.name}/  (dossiers intégrés)",
                 font=FONT_SMALL, bg=BG_CARD, fg=YELLOW).pack(anchor="w")

        # ── Boutons ─────────────────────────────────────────────────
        btn_frame = tk.Frame(parent, bg=BG)
        btn_frame.pack(fill="x", padx=10, pady=5)

        self.run_btn = tk.Button(
            btn_frame, text="▶  Lancer l'analyse", font=FONT_BOLD,
            bg=ACCENT, fg="#1e1e2e", activebackground="#b4d0fb",
            relief="flat", padx=20, pady=8, cursor="hand2",
            command=self._on_run,
        )
        self.run_btn.pack(side="left")

        self.open_btn = tk.Button(
            btn_frame, text="📂  Ouvrir le rapport", font=FONT,
            bg=BG_CARD, fg=FG, relief="flat", padx=15, pady=8,
            cursor="hand2", command=self._open_report, state="disabled",
        )
        self.open_btn.pack(side="left", padx=10)

        # Contrôle audio global
        self.stop_btn = tk.Button(
            btn_frame, text="⏹  Stop audio", font=FONT,
            bg=RED, fg="#1e1e2e", relief="flat", padx=10, pady=8,
            cursor="hand2", command=self._on_stop,
        )
        self.stop_btn.pack(side="right")

        # ── Progression ─────────────────────────────────────────────
        prog_frame = tk.Frame(parent, bg=BG)
        prog_frame.pack(fill="x", padx=10)

        prog_inner = tk.Frame(prog_frame, bg=BG)
        prog_inner.pack(fill="x")

        self.progress_bar = ttk.Progressbar(
            prog_inner, variable=self.progress_var, maximum=100,
            style="Dark.Horizontal.TProgressbar",
        )
        self.progress_bar.pack(side="left", fill="x", expand=True)

        self.pct_label = tk.Label(
            prog_inner, textvariable=self.progress_pct_var, font=FONT_BOLD,
            bg=BG, fg=ACCENT, width=6, anchor="e",
        )
        self.pct_label.pack(side="right", padx=(8, 0))

        # ── Résultats ───────────────────────────────────────────────
        results_outer = tk.Frame(parent, bg=BG)
        results_outer.pack(fill="both", expand=True, padx=10, pady=5)
        tk.Label(results_outer, text="📊  Résultats du matching", font=FONT_BOLD,
                 bg=BG, fg=ACCENT, anchor="w").pack(fill="x")

        results_card = tk.Frame(results_outer, bg=BG_CARD,
                                 highlightbackground="#3b3b54", highlightthickness=1)
        results_card.pack(fill="both", expand=True)

        cols = ("en_num", "en_title", "fr_num", "fr_title", "score_comb", "score_audio", "score_text")
        self.result_tree = ttk.Treeview(results_card, columns=cols, show="headings",
                                         style="Dark.Treeview", height=14)
        headers = {
            "en_num": ("N° EN", 55),
            "en_title": ("Titre EN", 180),
            "fr_num": ("N° FR", 55),
            "fr_title": ("Titre FR", 180),
            "score_comb": ("Combiné", 75),
            "score_audio": ("Audio", 65),
            "score_text": ("Texte", 65),
        }
        for col, (heading, width) in headers.items():
            self.result_tree.heading(col, text=heading)
            self.result_tree.column(col, width=width, anchor="center")

        scrollbar = ttk.Scrollbar(results_card, orient="vertical",
                                   command=self.result_tree.yview)
        self.result_tree.configure(yscrollcommand=scrollbar.set)
        self.result_tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        scrollbar.pack(side="right", fill="y", pady=5, padx=(0, 5))

    # ════════════════════════════════════════════════════════════════
    #  CHARGEMENT DES CATALOGUES
    # ════════════════════════════════════════════════════════════════

    def _load_catalogs(self):
        """Charge les catalogues EN et FR depuis les fichiers intégrés."""
        self.status_var.set("📂 Chargement des catalogues …")
        self.update_idletasks()

        try:
            self.en_catalog = build_hymn_catalog(EN_META_FILE, EN_JSON_DIR, EN_MIDI_DIR)
            self.fr_catalog = build_hymn_catalog(FR_META_FILE, FR_JSON_DIR, FR_MIDI_DIR)

            self.en_count_var.set(f"{len(self.en_catalog)} chants")
            self.fr_count_var.set(f"{len(self.fr_catalog)} chants")

            self._populate_tree("en", self.en_catalog)
            self._populate_tree("fr", self.fr_catalog)

            self.status_var.set(
                f"✅ {len(self.en_catalog)} hymnes EN + {len(self.fr_catalog)} hymnes FR chargés. "
                f"Double-cliquez sur un hymne pour l'écouter."
            )
        except Exception as exc:
            self.status_var.set(f"❌ Erreur chargement : {exc}")
            messagebox.showerror("Erreur", f"Impossible de charger les catalogues :\n{exc}")

    def _populate_tree(self, lang: str, catalog: list[dict]):
        """Remplit un Treeview avec le catalogue."""
        tree: ttk.Treeview = getattr(self, f"{lang}_tree")
        tree.delete(*tree.get_children())
        for hymn in catalog:
            midi_icon = "▶" if hymn.get("midi_path") else "—"
            tree.insert("", "end", iid=f"{lang}_{hymn['number']}",
                         values=(hymn["number"], hymn["title"], midi_icon))

    def _filter_catalog(self, lang: str):
        """Filtre la liste des hymnes selon la recherche."""
        search_var = self.en_search_var if lang == "en" else self.fr_search_var
        catalog = self.en_catalog if lang == "en" else self.fr_catalog
        tree: ttk.Treeview = getattr(self, f"{lang}_tree")
        query = search_var.get().strip().lower()

        tree.delete(*tree.get_children())
        for hymn in catalog:
            if query and query not in hymn["number"].lower() and query not in hymn["title"].lower():
                continue
            midi_icon = "▶" if hymn.get("midi_path") else "—"
            tree.insert("", "end", iid=f"{lang}_{hymn['number']}",
                         values=(hymn["number"], hymn["title"], midi_icon))

    # ════════════════════════════════════════════════════════════════
    #  SÉLECTION ET LECTURE D'HYMNES
    # ════════════════════════════════════════════════════════════════

    def _get_selected_hymn(self, lang: str) -> dict | None:
        """Retourne le dict de l'hymne sélectionné dans le Treeview."""
        tree: ttk.Treeview = getattr(self, f"{lang}_tree")
        sel = tree.selection()
        if not sel:
            return None
        item_id = sel[0]
        number = item_id.split("_", 1)[1]
        catalog = self.en_catalog if lang == "en" else self.fr_catalog
        for h in catalog:
            if h["number"] == number:
                return h
        return None

    def _on_hymn_select(self, lang: str):
        """Affiche les paroles de l'hymne sélectionné."""
        hymn = self._get_selected_hymn(lang)
        if not hymn:
            return
        self._display_lyrics(hymn, lang)

    def _display_lyrics(self, hymn: dict, lang: str):
        """Affiche les paroles formatées dans le widget Text."""
        self.lyrics_text.configure(state="normal")
        self.lyrics_text.delete("1.0", "end")

        lang_label = "EN" if lang == "en" else "FR"
        title_line = f"♪  [{lang_label} {hymn['number']}]  {hymn['title']}\n\n"
        self.lyrics_text.insert("end", title_line, "title")

        for verse in hymn.get("verses", []):
            v_num = verse.get("number", "?")
            is_chorus = verse.get("isChorus", False)

            if is_chorus:
                label = "  Refrain :\n"
                self.lyrics_text.insert("end", label, "verse_num")
                tag = "chorus"
            else:
                label = f"  Couplet {v_num} :\n"
                self.lyrics_text.insert("end", label, "verse_num")
                tag = "normal"

            for line in verse.get("stanzas", []):
                self.lyrics_text.insert("end", f"    {line}\n", tag)
            self.lyrics_text.insert("end", "\n")

        self.lyrics_text.configure(state="disabled")

    def _on_play_click(self, lang: str):
        """Toggle lecture/arrêt du MIDI de l'hymne sélectionné."""
        hymn = self._get_selected_hymn(lang)
        if not hymn:
            return

        tree: ttk.Treeview = getattr(self, f"{lang}_tree")
        item_id = f"{lang}_{hymn['number']}"

        # ── Si on clique sur l'hymne déjà en lecture → STOP ─────────
        if self._playing_item == item_id:
            self._stop_playback()
            return

        midi_path = hymn.get("midi_path")
        if not midi_path or not Path(midi_path).exists():
            self.status_var.set(f"⚠ Pas de fichier MIDI pour le n° {hymn['number']}")
            return

        try:
            from sda_match.midi_player import play, stop

            # Arrêter toute lecture précédente et restaurer son icône
            self._stop_playback()

            # Lancer la nouvelle lecture
            play(midi_path)

            # Mettre l'icône ⏹ sur cet item
            tree.set(item_id, "play", "⏹")
            self._playing_item = item_id
            self._playing_lang = lang

            lang_label = "EN" if lang == "en" else "FR"
            self.status_var.set(
                f"🎵 Lecture : [{lang_label} {hymn['number']}] {hymn['title']}"
            )

            # Lancer un poll pour détecter la fin de lecture
            self._poll_playback()

        except Exception as exc:
            self.status_var.set(f"❌ Erreur lecture : {exc}")

    def _stop_playback(self):
        """Arrête la lecture en cours et restaure l'icône ▶."""
        try:
            from sda_match.midi_player import stop
            stop()
        except Exception:
            pass

        # Restaurer l'icône ▶ de l'item précédent
        if self._playing_item and self._playing_lang:
            try:
                tree: ttk.Treeview = getattr(self, f"{self._playing_lang}_tree")
                if tree.exists(self._playing_item):
                    tree.set(self._playing_item, "play", "▶")
            except Exception:
                pass

        self._playing_item = None
        self._playing_lang = None
        self.status_var.set("⏹ Lecture arrêtée.")

    def _poll_playback(self):
        """Vérifie périodiquement si la lecture MIDI est terminée."""
        if not self._playing_item:
            return
        try:
            from sda_match.midi_player import is_playing
            if is_playing():
                self.after(500, self._poll_playback)
            else:
                # Lecture terminée naturellement
                if self._playing_item and self._playing_lang:
                    try:
                        tree: ttk.Treeview = getattr(self, f"{self._playing_lang}_tree")
                        if tree.exists(self._playing_item):
                            tree.set(self._playing_item, "play", "▶")
                    except Exception:
                        pass
                    self._playing_item = None
                    self._playing_lang = None
                    self.status_var.set("✅ Lecture terminée.")
        except Exception:
            self._playing_item = None
            self._playing_lang = None

    def _on_stop(self):
        """Arrête la lecture MIDI (bouton global)."""
        self._stop_playback()

    # ════════════════════════════════════════════════════════════════
    #  WIDGETS HELPERS
    # ════════════════════════════════════════════════════════════════

    def _param_entry(self, parent, label: str, var, col: int):
        tk.Label(parent, text=label, font=FONT, bg=BG_CARD, fg=FG).grid(
            row=0, column=col * 2, padx=(10, 2))
        tk.Entry(parent, textvariable=var, font=FONT, width=8,
                 bg=BG_CARD, fg=FG, insertbackground=FG, relief="flat").grid(
            row=0, column=col * 2 + 1, padx=(0, 10))

    # ════════════════════════════════════════════════════════════════
    #  ANALYSE & MATCHING
    # ════════════════════════════════════════════════════════════════

    def _on_run(self):
        """Lance l'analyse de matching."""
        if not self.en_catalog or not self.fr_catalog:
            messagebox.showwarning("Données manquantes",
                                    "Les catalogues n'ont pas été chargés.")
            return

        self.run_btn.configure(state="disabled", text="⏳  Analyse en cours …")
        self.open_btn.configure(state="disabled")
        self.result_tree.delete(*self.result_tree.get_children())
        self.progress_var.set(0)
        self.progress_pct_var.set("0%")
        self.status_var.set("Démarrage de l'analyse …")

        # Basculer sur l'onglet Matching
        self.notebook.select(self.tab_match)

        thread = threading.Thread(target=self._run_pipeline, daemon=True)
        thread.start()

    def _run_pipeline(self):
        """Pipeline complet exécuté dans un thread séparé."""
        try:
            output = Path(self.output_var.get())
            duration = self.duration_var.get()
            w_audio = self.w_audio_var.get()
            w_text = self.w_text_var.get()
            top_k = self.top_k_var.get()

            # ── 1. Préparation des fichiers MIDI ────────────────────
            self._set_status("🎹 Préparation des fichiers audio …")

            en_midi_files = [Path(h["midi_path"]) for h in self.en_catalog if h.get("midi_path")]
            fr_midi_files = [Path(h["midi_path"]) for h in self.fr_catalog if h.get("midi_path")]

            if not en_midi_files or not fr_midi_files:
                raise RuntimeError("Aucun fichier MIDI trouvé dans les dossiers intégrés.")

            total_steps = len(en_midi_files) + len(fr_midi_files) + \
                          len(self.en_catalog) + len(self.fr_catalog) + \
                          len(en_midi_files)
            done = [0]

            def _tick(label: str):
                def _cb(cur, tot, fp):
                    done[0] += 1
                    pct = done[0] / max(total_steps, 1) * 100
                    self._set_progress(pct)
                    name = fp.name if hasattr(fp, 'name') else str(fp)
                    self._set_status(f"{label} {name}  ({pct:.0f}%)")
                return _cb

            # ── 2. Extraction audio (Chroma depuis MIDI) ────────────
            from sda_match.audio_analysis import extract_chroma_batch

            self._set_status("🎹 Extraction audio EN …")
            en_audio = extract_chroma_batch(en_midi_files, duration=duration,
                                             callback=_tick("🎹 EN"))
            self._set_status("🎹 Extraction audio FR …")
            fr_audio = extract_chroma_batch(fr_midi_files, duration=duration,
                                             callback=_tick("🎹 FR"))

            # ── 3. Encodage sémantique (depuis les JSON) ────────────
            from sda_match.text_analysis import encode_text_from_hymns

            self._set_status("📝 Encodage sémantique EN …")
            en_text_feats = encode_text_from_hymns(self.en_catalog,
                                                    callback=_tick("📝 EN"))

            self._set_status("📝 Encodage sémantique FR …")
            fr_text_feats = encode_text_from_hymns(self.fr_catalog,
                                                    callback=_tick("📝 FR"))

            # ── 4. Matching croisé ──────────────────────────────────
            from sda_match.matching_engine import MatchingEngine

            self._set_status("🔀 Matching croisé EN → FR …")
            engine = MatchingEngine(
                en_audio=en_audio,
                fr_audio=fr_audio,
                en_text=en_text_feats,
                fr_text=fr_text_feats,
                weight_audio=w_audio,
                weight_text=w_text,
                top_k=top_k,
            )
            results = engine.run(callback=_tick("🔀"))

            # ── 5. Rapport Excel ────────────────────────────────────
            from sda_match.report import generate_report
            self._set_status("📊 Génération du rapport …")
            generate_report(results, output_path=output)

            # ── 6. Affichage ────────────────────────────────────────
            self.after(0, lambda: self._populate_result_tree(results))
            self._set_progress(100)
            self._set_status(f"✅ Terminé ! {len(results)} hymnes analysés → {output}")
            self.after(0, lambda: self.open_btn.configure(state="normal"))

        except Exception as exc:
            import traceback
            traceback.print_exc()
            self._set_status(f"❌ Erreur : {exc}")
            self.after(0, lambda: messagebox.showerror("Erreur", str(exc)))
        finally:
            self.after(0, lambda: self.run_btn.configure(
                state="normal", text="▶  Lancer l'analyse"))

    # ── Helpers thread-safe ─────────────────────────────────────────

    def _set_status(self, msg: str):
        self.after(0, lambda: self.status_var.set(msg))

    def _set_progress(self, val: float):
        def _update():
            self.progress_var.set(val)
            self.progress_pct_var.set(f"{val:.0f}%")
        self.after(0, _update)

    def _populate_result_tree(self, results):
        """Remplit le tableau de résultats."""
        for hm in results:
            best = hm.best
            if not best:
                continue
            vals = (
                hm.en_number or "?",
                hm.en_title,
                best.fr_number or "?",
                best.fr_title,
                f"{best.combined_score:.0%}",
                f"{best.audio_score:.0%}",
                f"{best.text_score:.0%}" if not math.isnan(best.text_score) else "—",
            )
            self.result_tree.insert("", "end", values=vals)

    # ════════════════════════════════════════════════════════════════
    #  RAPPORT & FERMETURE
    # ════════════════════════════════════════════════════════════════

    def _open_report(self):
        import os, subprocess, sys
        path = Path(self.output_var.get())
        if path.exists():
            if sys.platform == "win32":
                os.startfile(str(path))
            elif sys.platform == "darwin":
                subprocess.call(["open", str(path)])
            else:
                subprocess.call(["xdg-open", str(path)])
        else:
            messagebox.showinfo("Info", "Le rapport n'a pas encore été généré.")

    def _on_close(self):
        """Nettoyage avant fermeture."""
        try:
            from sda_match.midi_player import cleanup
            cleanup()
        except Exception:
            pass
        self.destroy()


def launch_gui():
    """Point d'entrée pour lancer la GUI."""
    app = SDAMatchApp()
    app.mainloop()


if __name__ == "__main__":
    launch_gui()
