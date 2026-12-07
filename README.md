# Population synthetique BFC

Tableau de bord de la population synthetique Bourgogne-Franche-Comte :
cartographie IRIS, comparaison INSEE, exposition NO2 (modelisation HD 2025).

## Streamlit Community Cloud

Fichier principal : `streamlit_app.py`.

1. https://share.streamlit.io
2. Depot `opsam-bfc/population-synthetique-bfc`, branche `main`
3. Main file path : `streamlit_app.py`

Les donnees precalculees sont dans `data/processed`. Le TIFF HD (514 Mo,
chemin `U:`) n'est pas dans le depot : l'onglet NO2 lit le cube parquet.

## Appli locale Dash

```
python app.py
```

http://127.0.0.1:8050
