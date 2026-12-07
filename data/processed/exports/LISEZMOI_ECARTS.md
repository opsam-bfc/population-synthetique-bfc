# Exports ecarts population synthetique vs INSEE (Base CC 2022)

Genere par `python scripts/export_ecarts_insee.py` (apres `preprocess.py`).

## Fichiers

| Fichier | Contenu |
|---------|---------|
| `ecarts_insee_par_iris_et_variable.csv` | **62400 lignes** = 4160 IRIS × 15 indicateurs (synth, ref, ecart abs, ecart %) |
| `synthese_ecarts_par_variable.csv` | Totaux regionaux, MAPE moyen IRIS, nb IRIS > 5 % / > 10 % |
| `pires_ecarts_par_variable_top50_iris.csv` | 50 pires IRIS par indicateur (tri |ecart %|) |

## Source pipeline (plus riche)

Le run BFC produit aussi :

`D:\python_work\population_synthetique_bfc\data\output\validation\coherence_iris_indicateurs.csv`

(format long, statut d'appariement, hors_tolerance, libelles pipeline).

## Lecture rapide (dernier export)

- **Population totale** : quasi parfaite au total regional ; ecarts IRIS surtout petits effectifs.
- **Sexes** : leger desequilibre regional (H/F) ; fortes disparites **locales** (MAPE IRIS ~5 %).
- **Tranches d'age** : ecarts IRIS tres eleves (MAPE 28–50 %) malgre totaux regionaux parfois proches → **repartition intra-IRIS / calage age** a investiguer.
- **Menages** : -0,7 % regional ; nombreux IRIS > 5 %.
- **Chomeurs** : **-8,3 %** regional ; MAPE IRIS ~104 % → variable mal calée ou mal agregee.
- **Motorisation** : sans voiture **-5 %** regional ; MAPE IRIS tres eleve (138 %) → **affectation voitures** apres calage menages.

Filtrer dans Excel/LibreOffice : `ecart_pct`, `indicateur`, `departement`, `commune_insee`.
