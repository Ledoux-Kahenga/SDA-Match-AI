# 🎵 SDA-Match AI — Système de Correspondance d'Hymnes Adventistes

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)]()

> **Aligne automatiquement les hymnes EN ↔ FR** par analyse acoustique
> (Chroma / DTW) et analyse sémantique (Sentence-Transformers multilingue),
> même lorsque les enregistrements instrumentaux diffèrent en tempo,
> style ou ornementation.

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    SDA-Match AI                             │
├──────────────────┬──────────────────────────────────────────┤
│  Module Audio    │  Module Texte                            │
│  Chroma-CENS     │  Sentence-Transformers                   │
│  + DTW           │  (paraphrase-multilingual-MiniLM)        │
├──────────────────┴──────────────────────────────────────────┤
│              Moteur de Scoring (Fusion)                      │
│        Score = α·Audio + β·Texte → Top-K candidats          │
├─────────────────────────────────────────────────────────────┤
│              Rapport Excel (.xlsx)                           │
│         + GUI Tkinter / CLI                                  │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 Installation

```bash
# 1. Cloner le dépôt
git clone <repo-url>
cd sda-match-ai

# 2. Créer un environnement virtuel
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. Installer les dépendances
pip install -r requirements.txt

# (Optionnel) Mode développement
pip install -e ".[dev]"
```

> ⚠️ **PyTorch** : Si vous avez un GPU NVIDIA, installez la version CUDA :
> ```bash
> pip install torch --index-url https://download.pytorch.org/whl/cu121
> ```

## 📂 Organisation des Dossiers

Le système attend cette structure de fichiers :

```
data/
├── en/
│   ├── audio/          ← Fichiers audio anglais (.mp3, .wav, .flac …)
│   │   ├── 001 - Praise to the Lord.mp3
│   │   ├── 002 - All Creatures of Our God.mp3
│   │   └── …
│   └── lyrics/         ← (Optionnel) Paroles anglaises (.txt)
│       ├── 001.txt
│       └── …
├── fr/
│   ├── audio/          ← Fichiers audio français
│   │   ├── 001 - Louange au Seigneur.mp3
│   │   └── …
│   └── lyrics/         ← (Optionnel) Paroles françaises (.txt)
│       ├── 001.txt
│       └── …
```

> 💡 Les fichiers doivent commencer par un **numéro** (ex : `045 - titre.mp3`).
> Le numéro sert à associer audio ↔ paroles.

## 🎯 Utilisation

### Mode CLI (Ligne de Commande)

```bash
# Audio seulement
python -m sda_match \
    --en-audio data/en/audio \
    --fr-audio data/fr/audio \
    --output resultats.xlsx

# Audio + Paroles (meilleure précision)
python -m sda_match \
    --en-audio data/en/audio \
    --fr-audio data/fr/audio \
    --en-text  data/en/lyrics \
    --fr-text  data/fr/lyrics \
    --output   resultats.xlsx
```

#### Options CLI

| Option            | Défaut  | Description                            |
|-------------------|---------|----------------------------------------|
| `--en-audio`      | —       | Dossier audio anglais (requis)         |
| `--fr-audio`      | —       | Dossier audio français (requis)        |
| `--en-text`       | —       | Dossier paroles anglaises              |
| `--fr-text`       | —       | Dossier paroles françaises             |
| `--output`, `-o`  | `sda_match_results.xlsx` | Fichier Excel de sortie    |
| `--duration`      | `45`    | Secondes à analyser par piste          |
| `--weight-audio`  | `0.55`  | Poids de la composante acoustique      |
| `--weight-text`   | `0.45`  | Poids de la composante sémantique      |
| `--top-k`         | `3`     | Nombre de candidats par hymne          |
| `--gui`           | —       | Lancer l'interface graphique           |

### Mode GUI (Interface Graphique)

```bash
python -m sda_match --gui
```

L'interface permet de :
- 📂 Sélectionner les dossiers via un explorateur
- ⚙️ Ajuster tous les paramètres
- ▶️ Lancer l'analyse avec barre de progression en temps réel
- 📊 Visualiser les résultats dans un tableau interactif
- 📁 Ouvrir directement le rapport Excel

## 📊 Rapport Excel

Le fichier `.xlsx` généré contient :

| N° EN | Titre EN         | Match 1 – N° FR | Match 1 – Titre FR      | Score combiné | Score audio | Score texte |
|-------|------------------|------------------|--------------------------|---------------|-------------|-------------|
| 001   | Praise to the Lord | 045            | Louange au Seigneur      | 87%           | 82%         | 93%         |
| 002   | All Creatures     | 102             | Toutes les Créatures     | 79%           | 75%         | 84%         |

- 🟢 **Vert** : score ≥ 70% (correspondance fiable)
- 🟡 **Jaune** : score 50–70% (à vérifier)
- 🔴 **Rouge** : score < 50% (correspondance incertaine)

## 🔬 Comment ça Marche

### 1. Analyse Acoustique (Chroma-CENS + DTW)

1. Chargement audio → mono, 22 kHz, 45 premières secondes
2. Suppression des silences initiaux
3. Extraction des **Chroma-CENS** (robustes aux variations de tempo)
4. Comparaison par **Dynamic Time Warping** (alignement temporel non-linéaire)
5. Score : `sim = 1 / (1 + distance_DTW)`

### 2. Analyse Sémantique (Sentence-Transformers)

1. Lecture des paroles (.txt)
2. Encodage via le modèle multilingue `paraphrase-multilingual-MiniLM-L12-v2`
3. Projection EN et FR dans le même espace vectoriel (384 dimensions)
4. Score : **similitude cosinus** entre les vecteurs

### 3. Fusion

```
score_final = α × score_audio + β × score_texte
```

Par défaut : α = 0.55, β = 0.45. Si les paroles ne sont pas disponibles,
le score repose à 100% sur l'acoustique.

## 🧪 Tests

```bash
pytest tests/ -v --cov=sda_match
```

## 📁 Structure du Projet

```
sda-match-ai/
├── sda_match/
│   ├── __init__.py          # Version, metadata
│   ├── __main__.py          # python -m sda_match
│   ├── cli.py               # Interface CLI (argparse)
│   ├── gui.py               # Interface GUI (Tkinter)
│   ├── config.py            # Paramètres globaux
│   ├── utils.py             # Utilitaires (scan, parsing)
│   ├── audio_analysis.py    # Module Chroma + DTW
│   ├── text_analysis.py     # Module Sentence-Transformers
│   ├── matching_engine.py   # Moteur de scoring & fusion
│   └── report.py            # Génération du rapport Excel
├── tests/
│   ├── test_audio.py
│   ├── test_text.py
│   ├── test_matching.py
│   └── test_utils.py
├── requirements.txt
├── pyproject.toml
└── README.md
```

## 📜 Licence

MIT — Libre d'utilisation, modification et distribution.
