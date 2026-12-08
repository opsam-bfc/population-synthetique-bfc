"""Corps HTML de l'onglet exposition pour embarquement Streamlit.

Repere les memes ids que dash_pages/exposition_no2.py pour
assets/exposition_no2.js.
"""

from __future__ import annotations


def _kpi(card_id: str, titre: str, icone: str, titre_id: str | None) -> str:
    tid = titre_id or f"{card_id}-titre"
    return f"""
    <div class="col-md-3 mb-3">
      <div class="card shadow-sm h-100">
        <div class="card-body py-2">
          <div class="text-muted small">
            <i class="bi {icone} me-2 text-primary"></i>
            <span id="{tid}">{titre}</span>
          </div>
          <h3 class="mb-0 mt-1 fw-bold" id="{card_id}">—</h3>
        </div>
      </div>
    </div>
    """


def _carte(element_id: str, hauteur: str) -> str:
    return f"""
    <div class="card shadow-sm mb-3">
      <div class="card-body p-2">
        <div id="{element_id}" style="height:{hauteur};width:100%;"></div>
      </div>
    </div>
    """


def _paire(identifiant: str, hauteur: str, hauteur_radar: str) -> str:
    return f"""
    <div class="row g-3 mb-2">
      <div class="col-md-7">{_carte(identifiant, hauteur)}</div>
      <div class="col-md-5">{_carte(identifiant + "-radar", hauteur_radar)}</div>
    </div>
    """


def corps_exposition_no2() -> str:
    """Structure visible de la page Dash /exposition."""
    kpis = "".join(
        [
            _kpi(
                "expo-kpi-region",
                "Population regionale localisee",
                "bi-people",
                "expo-kpi-region-titre",
            ),
            _kpi(
                "expo-kpi-expose",
                "Population exposee",
                "bi-exclamation-triangle",
                None,
            ),
            _kpi("expo-kpi-part", "Part exposee", "bi-percent", None),
            _kpi(
                "expo-kpi-median",
                "NO2 median des exposes",
                "bi-speedometer",
                None,
            ),
        ]
    )
    return f"""
    <div class="container-fluid px-0">
      <div class="row g-3 mb-2">{kpis}</div>
      <label class="fw-bold small">EPCI</label>
      <div id="expo-choix-epci" class="mb-3"></div>
      <h5 class="mt-2">Part de la population exposee</h5>
      <p class="text-muted small mb-2">
        Exposes / population totale de l'EPCI.
      </p>
      <div class="alert alert-info fw-semibold mb-3" role="alert">
        Cliquez sur un EPCI de la carte pour afficher les graphiques
        de ce territoire.
      </div>
      {_carte("expo-carte-part", "640px")}
      {_carte("expo-barres-age", "440px")}
      <h5>Populations sensibles</h5>
      <p class="text-muted small">
        Carte : sensibles exposes / sensibles de l'EPCI.
        Barres : nombre de sensibles exposes.
      </p>
      <button
        type="button"
        id="expo-morph"
        class="btn btn-sm btn-outline-secondary mb-2"
      >
        Voir les effectifs exposes
      </button>
      {_carte("expo-carte-sensible", "860px")}
      {_carte("expo-hist", "420px")}
      {_paire("expo-age", "420px", "440px")}
      {_paire("expo-sexe", "420px", "440px")}
      {_paire("expo-csp", "420px", "440px")}
      <h5 class="mt-2">Combinaisons les plus touchees</h5>
      <p class="text-muted small">
        Age, sexe, CSP et departement croises. Cellules d'au moins
        300 personnes. Le taux est celui de la combinaison,
        pas sa part dans la population exposee.
      </p>
      {_paire("expo-combo", "520px", "520px")}
    </div>
    """


def page_exposition_html(js_expo: str, geo_epci: str, payload_json: str) -> str:
    """Document complet pour streamlit.components.v1.html."""
    return f"""
    <!DOCTYPE html>
    <html lang="fr">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link
        href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
        rel="stylesheet"
      >
      <link
        href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css"
        rel="stylesheet"
      >
      <script src="https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"></script>
      <style>
        body {{ margin: 0; background: #fff; font-size: 15px; }}
      </style>
    </head>
    <body>
      {corps_exposition_no2()}
      <script type="application/json" id="epci-geojson">{geo_epci}</script>
      <script>
        window.dash_clientside = {{no_update: null}};
        window.EPCI_GEOJSON = JSON.parse(
          document.getElementById("epci-geojson").textContent
        );
        {js_expo}
        window.dash_clientside.exposition.dessiner({payload_json});
      </script>
    </body>
    </html>
    """