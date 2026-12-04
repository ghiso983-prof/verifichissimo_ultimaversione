from __future__ import annotations

import sys
from pathlib import Path


def cartella_programma() -> Path:
    """Radice dell'installazione autonoma, indipendentemente dalla cwd."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


ROOT = cartella_programma()
DATA = ROOT / "Dati"
CLASSI = DATA / "Classi"
LIBRERIE = DATA / "Librerie"
ANTEPRIMA = DATA / "Anteprima"
MISURE_FILE = DATA / "misure.txt"
OUTPUT = ROOT / "Output"
CONFIG = ROOT / "Configurazione" / "v2"
PREFERENCES_FILE = CONFIG / "preferenze.json"
EXTERNAL_LIBRARIES_FILE = CONFIG / "cartelle_librerie.json"
HIDDEN_LIBRARIES_FILE = CONFIG / "librerie_ia_nascoste.json"
BACKUP_DIR = CONFIG / "Backup"
TEMP_DIR = ROOT / "Temp"
VENV_DIR = ROOT / ".venv"
VENV_MARKER = VENV_DIR / "root_path.txt"
REQUIREMENTS_FILE = ROOT / "requirements.txt"

for directory in (DATA, CLASSI, LIBRERIE, ANTEPRIMA, OUTPUT, CONFIG, BACKUP_DIR, TEMP_DIR):
    directory.mkdir(parents=True, exist_ok=True)
