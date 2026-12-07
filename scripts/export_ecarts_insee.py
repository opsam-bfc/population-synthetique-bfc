"""Exporte tous les ecarts synth vs INSEE (dashboard), par IRIS et par variable."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
_BFC_ROOT = Path("D:/python_work/population_synthetique_bfc")
sys.path.insert(0, str(_ROOT))
if _BFC_ROOT.is_dir():
    sys.path.insert(0, str(_BFC_ROOT))

from config import VALIDATION_FILE

# Colonnes dashboard (preprocess) ↔ pipeline validate
_DASH_SYNTH = {
    "synth_pop": "synth_population",
    "synth_hommes": "synth_hommes",
    "synth_femmes": "synth_femmes",
    "synth_pop_0_14": "synth_pop_0_14",
    "synth_pop_15_29": "synth_pop_15_29",
    "synth_pop_30_44": "synth_pop_30_44",
    "synth_pop_45_59": "synth_pop_45_59",
    "synth_pop_60_74": "synth_pop_60_74",
    "synth_pop_75_plus": "synth_pop_75_plus",
    "synth_menages": "synth_menages",
    "synth_sans_voiture": "synth_sans_voiture",
    "synth_1_voiture": "synth_une_voiture",
    "synth_2plus_voiture": "synth_deux_plus_voitures",
    "synth_actocc1564": "synth_actifs_occupes_1564",
    "synth_chom1564": "synth_chomeurs_1564",
    "synth_act1564": "synth_actifs_1564",
    "synth_inact1564": "synth_inactifs_1564",
}


def _build_pairs():
    try:
        from validation.indicators import comparable_indicators

        pairs = []
        for spec in comparable_indicators():
            dash = _DASH_SYNTH.get(spec["synth_col"], spec["synth_col"])
            pairs.append((dash, spec["ref_col"], spec["label"]))
        return pairs
    except ImportError:
        return [
            ("synth_population", "P22_POP", "Population totale"),
            ("synth_hommes", "P22_POPH", "Hommes"),
            ("synth_femmes", "P22_POPF", "Femmes"),
        ]


PAIRS = _build_pairs()

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "processed" / "exports"


def _to_long(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for synth_col, ref_col, label in PAIRS:
        if synth_col not in df.columns or ref_col not in df.columns:
            continue
        synth = pd.to_numeric(df[synth_col], errors="coerce")
        ref = pd.to_numeric(df[ref_col], errors="coerce")
        ecart = synth - ref
        pct = ecart / ref.replace(0, np.nan) * 100
        block = pd.DataFrame(
            {
                "IRIS": df["IRIS"],
                "departement": df.get("departement"),
                "commune_insee": df["IRIS"].astype(str).str[:5],
                "indicateur": label,
                "ref_col": ref_col,
                "synth": synth,
                "ref_insee": ref,
                "ecart_abs": ecart,
                "ecart_pct": pct.round(2),
            }
        )
        rows.append(block)
    return pd.concat(rows, ignore_index=True)


def _synthese_variable(long: pd.DataFrame) -> pd.DataFrame:
    out = []
    for label, g in long.groupby("indicateur", sort=False):
        ap = g["ecart_pct"].abs()
        st = g["synth"].sum()
        rt = g["ref_insee"].sum()
        out.append(
            {
                "indicateur": label,
                "n_iris": len(g),
                "synth_total": int(st),
                "ref_insee_total": int(rt),
                "ecart_regional_abs": int(st - rt),
                "ecart_regional_pct": round(
                    100 * (st - rt) / max(rt, 1), 3
                ),
                "mape_moyen_iris_pct": round(ap.mean(), 2),
                "p95_ecart_abs_pct_iris": round(ap.quantile(0.95), 2),
                "nb_iris_ecart_abs_gt_5pct": int((ap > 5).sum()),
                "nb_iris_ecart_abs_gt_10pct": int((ap > 10).sum()),
            }
        )
    return pd.DataFrame(out)


def _export_gate(long: pd.DataFrame) -> None:
    try:
        from validation.coherence_gate import compute_coherence_scores

        long_gate = long.rename(
            columns={"ref_insee": "ref", "ecart_abs": "ecart"}
        )
        long_gate["comparable"] = True
        long_gate["statut_appariement"] = "apparie"
        long_gate["is_official_zone"] = True
        scores = compute_coherence_scores(long_gate)
        (OUT_DIR / "coherence_gate_summary.json").write_text(
            json.dumps(scores, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except ImportError:
        pass


def main() -> None:
    if not VALIDATION_FILE.is_file():
        raise SystemExit(
            f"Fichier absent : {VALIDATION_FILE}. Lancez preprocess.py."
        )

    df = pd.read_parquet(VALIDATION_FILE)
    long = _to_long(df)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    long.to_csv(OUT_DIR / "ecarts_insee_par_iris_et_variable.csv", index=False)
    synthese = _synthese_variable(long)
    synthese.to_csv(OUT_DIR / "synthese_ecarts_par_variable.csv", index=False)

    worst = long.assign(abs_pct=long["ecart_pct"].abs())
    worst = worst.sort_values(["indicateur", "abs_pct"], ascending=[True, False])
    worst.groupby("indicateur", sort=False).head(50).to_csv(
        OUT_DIR / "pires_ecarts_par_variable_top50_iris.csv",
        index=False,
    )
    _export_gate(long)

    print(f"IRIS : {df['IRIS'].nunique()} | lignes detail : {len(long)}")
    print(f"Export : {OUT_DIR}")
    print(synthese.to_string(index=False))


if __name__ == "__main__":
    main()
