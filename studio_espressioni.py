"""Integrazione di StudioEspressioni nella sezione «Genera esercizi».

Carica il monolite storico senza duplicarlo: il modulo viene letto dal file
``generatore grafico librerie.py`` e le sue classi vengono esposte qui con
nomi stabili. L'obiettivo del merge è riutilizzare algoritmi e comandi già
presenti, non riscriverli.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent
SORGENTE = ROOT / "generatore grafico librerie.py"
_NOME_MODULO = "studio_espressioni_sorgente"


def _carica_sorgente() -> ModuleType:
    """Carica una sola volta il sorgente storico come modulo Python."""
    modulo = sys.modules.get(_NOME_MODULO)
    if modulo is not None:
        return modulo
    if not SORGENTE.is_file():
        raise FileNotFoundError(f"Sorgente StudioEspressioni mancante: {SORGENTE}")
    specifica = importlib.util.spec_from_file_location(_NOME_MODULO, SORGENTE)
    if specifica is None or specifica.loader is None:
        raise ImportError(f"Impossibile caricare {SORGENTE}")
    modulo = importlib.util.module_from_spec(specifica)
    sys.modules[_NOME_MODULO] = modulo
    try:
        specifica.loader.exec_module(modulo)
    except Exception:
        sys.modules.pop(_NOME_MODULO, None)
        raise
    return modulo


_sorgente = _carica_sorgente()

# API necessarie all'integrazione. Le funzioni algoritmiche restano quelle del
# sorgente storico, quindi eventuali correzioni vanno fatte lì.
StudioEspressioniWidget = _sorgente.StudioEspressioniWidget
StudioEspressioniWindow = _sorgente.StudioEspressioniWindow
PannelloLibrerieVlibWidget = _sorgente.PannelloLibrerieVlibWidget
PannelloSoluzioniWidget = _sorgente.PannelloSoluzioniWidget
LavagnaAlberoWidget = _sorgente.LavagnaAlberoWidget
DialogoOpzioniTermine = _sorgente.DialogoOpzioniTermine
NodoTermine = _sorgente.NodoTermine
EsercizioRandomVlib = _sorgente.EsercizioRandomVlib
genera_livello_da_obiettivo = _sorgente.genera_livello_da_obiettivo
ricostruisci_espressione_completa = _sorgente.ricostruisci_espressione_completa
prepara_html_esercizio = _sorgente.prepara_html_esercizio
normalizza_con_cdot = _sorgente.normalizza_con_cdot

__all__ = [
    "SORGENTE",
    "StudioEspressioniWidget",
    "StudioEspressioniWindow",
    "PannelloLibrerieVlibWidget",
    "PannelloSoluzioniWidget",
    "LavagnaAlberoWidget",
    "DialogoOpzioniTermine",
    "NodoTermine",
    "EsercizioRandomVlib",
    "genera_livello_da_obiettivo",
    "ricostruisci_espressione_completa",
    "prepara_html_esercizio",
    "normalizza_con_cdot",
]
