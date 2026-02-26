"""
Génération du rapport Excel (.xlsx)
=====================================
Produit un tableau récapitulatif coloré avec les correspondances
trouvées, les scores et les candidats alternatifs.
"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from sda_match.matching_engine import HymnMatch


def _score_fmt(v: float) -> str:
    """Formate un score en pourcentage lisible."""
    if math.isnan(v):
        return "—"
    return f"{v:.1%}"


def generate_report(
    results: list[HymnMatch],
    output_path: str | Path = "sda_match_results.xlsx",
) -> Path:
    """
    Écrit le fichier Excel contenant une ligne par hymne EN avec :
    - N° EN, Titre EN
    - Meilleur match FR : N°, Titre, Score combiné, Score audio, Score texte
    - Candidats 2 & 3

    Returns
    -------
    Path vers le fichier généré.
    """
    output_path = Path(output_path)
    rows: list[dict] = []

    for hm in results:
        row: dict = {
            "N° EN": hm.en_number or "?",
            "Titre EN": hm.en_title,
            "Fichier EN": hm.en_path.name,
        }

        for rank, cand in enumerate(hm.candidates, 1):
            prefix = f"Match {rank}"
            row[f"{prefix} – N° FR"] = cand.fr_number or "?"
            row[f"{prefix} – Titre FR"] = cand.fr_title
            row[f"{prefix} – Score combiné"] = _score_fmt(cand.combined_score)
            row[f"{prefix} – Score audio"] = _score_fmt(cand.audio_score)
            row[f"{prefix} – Score texte"] = _score_fmt(cand.text_score)

        rows.append(row)

    df = pd.DataFrame(rows)

    # ── Écriture avec mise en forme ─────────────────────────────────
    with pd.ExcelWriter(str(output_path), engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Correspondances")

        ws = writer.sheets["Correspondances"]

        # Auto-largeur des colonnes
        for col_cells in ws.columns:
            max_len = 0
            col_letter = col_cells[0].column_letter
            for cell in col_cells:
                try:
                    if cell.value:
                        max_len = max(max_len, len(str(cell.value)))
                except Exception:
                    pass
            ws.column_dimensions[col_letter].width = min(max_len + 4, 50)

        # Style de l'en-tête
        from openpyxl.styles import Font, PatternFill, Alignment

        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")

        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", wrap_text=True)

        # Coloration conditionnelle du meilleur score
        from openpyxl.styles import PatternFill as PF

        green_fill = PF(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        yellow_fill = PF(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
        red_fill = PF(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

        # Trouver la colonne "Match 1 – Score combiné"
        score_col = None
        for col_idx, cell in enumerate(ws[1], 1):
            if cell.value and "Match 1" in str(cell.value) and "combiné" in str(cell.value):
                score_col = col_idx
                break

        if score_col:
            for row_idx in range(2, ws.max_row + 1):
                cell = ws.cell(row=row_idx, column=score_col)
                val_str = str(cell.value).replace("%", "").replace("—", "")
                try:
                    val = float(val_str) / 100 if val_str else 0
                    if val >= 0.70:
                        cell.fill = green_fill
                    elif val >= 0.50:
                        cell.fill = yellow_fill
                    else:
                        cell.fill = red_fill
                except ValueError:
                    pass

    print(f"\n📊 Rapport enregistré : {output_path.resolve()}")
    return output_path
