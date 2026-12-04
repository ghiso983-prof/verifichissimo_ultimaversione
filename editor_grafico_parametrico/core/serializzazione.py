"""Salvataggio e caricamento JSON di documenti e librerie."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .modello import Documento, Oggetto

SCHEMA_LIBRERIA = 1


def salva_documento(documento: Documento, percorso: str | Path) -> Path:
    destinazione = Path(percorso)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text(
        json.dumps(documento.come_dato(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return destinazione


def carica_documento(percorso: str | Path) -> Documento:
    sorgente = Path(percorso)
    dati = json.loads(sorgente.read_text(encoding="utf-8"))
    return Documento.da_dato(dati)


def salva_libreria(oggetti: list[Oggetto], percorso: str | Path,
                   nome: str = "Libreria oggetti generati") -> Path:
    destinazione = Path(percorso)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    contenuto: dict[str, Any] = {
        "schema": SCHEMA_LIBRERIA,
        "nome": nome,
        "oggetti": [oggetto.come_dato() for oggetto in oggetti],
    }
    destinazione.write_text(
        json.dumps(contenuto, ensure_ascii=False, indent=2), encoding="utf-8")
    return destinazione


def carica_libreria(percorso: str | Path) -> tuple[str, list[Oggetto]]:
    sorgente = Path(percorso)
    dati = json.loads(sorgente.read_text(encoding="utf-8"))
    if int(dati.get("schema", SCHEMA_LIBRERIA)) != SCHEMA_LIBRERIA:
        raise ValueError("Schema libreria non supportato")
    return str(dati.get("nome", "Libreria")), [
        Oggetto.da_dato(o) for o in (dati.get("oggetti") or [])
    ]


def verifica_ricostruzione(documento: Documento) -> tuple[bool, str]:
    """Controlla che un viaggio JSON→Python non perda informazioni strutturali."""
    ricostruito = Documento.da_dato(documento.come_dato())
    if ricostruito.come_dato() != documento.come_dato():
        return False, "La serializzazione non è invertibile"
    return True, "Documento ricostruito senza perdite"
