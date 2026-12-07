"""Metadonnees liees a l'export Parquet pipeline (horodatage dans le nom)."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

_EXPORT_RE = re.compile(
    r"^(?:personnes|menages)_(\d{8})_(\d{6})\.parquet$"
)


def parse_export_timestamp(path: Path) -> datetime | None:
    """Extrait l'horodatage du nom de fichier ou utilise la date de modification."""
    match = _EXPORT_RE.match(path.name)
    if match:
        try:
            return datetime.strptime(
                f"{match.group(1)}{match.group(2)}",
                "%Y%m%d%H%M%S",
            )
        except ValueError:
            pass
    if path.is_file():
        return datetime.fromtimestamp(path.stat().st_mtime)
    return None


def build_metadata_dict(
    pers_path: Path,
    men_path: Path,
    n_personnes: int,
    n_menages: int,
) -> dict[str, Any]:
    """Construit le dictionnaire enregistre dans run_metadata.json."""
    export_dt = parse_export_timestamp(pers_path)
    return {
        "source_personnes": pers_path.name,
        "source_menages": men_path.name,
        "export_timestamp": (
            export_dt.isoformat(timespec="seconds") if export_dt else None
        ),
        "preprocess_at": datetime.now().isoformat(timespec="seconds"),
        "n_personnes": n_personnes,
        "n_menages": n_menages,
    }


def write_run_metadata(path: Path, metadata: dict[str, Any]) -> None:
    """Ecrit les metadonnees sur disque."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def format_export_display(export_timestamp: str | None) -> str:
    """Libelle affichable pour la navbar."""
    if not export_timestamp:
        return "date inconnue (lancer preprocess.py)"
    dt = datetime.fromisoformat(export_timestamp)
    return dt.strftime("%d/%m/%Y %H:%M")
