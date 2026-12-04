from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import traceback
import venv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VENV_DIR = ROOT / ".venv"
MARKER = VENV_DIR / "root_path.txt"
REQUIREMENTS = ROOT / "requirements.txt"
READY_FLAG = "VERIFICHISSIMO_RIORDINATO_READY"
VERSIONE_APP = "Verifichissimo Riordinato"
STILE_FILE = ROOT / "stile_moderno.qss"


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def dipendenze_ok(interprete: str | Path) -> bool:
    try:
        result = subprocess.run(
            [str(interprete), "-c", "import PySide6.QtWidgets, PySide6.QtWebEngineWidgets, reportlab"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=90,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def crea_o_ripara_venv() -> Path:
    """Ricrea il virtualenv se la cartella è stata spostata o è incompleto."""
    python_sistema_ha_dipendenze = dipendenze_ok(sys.executable)

    pyvenv_config = VENV_DIR / "pyvenv.cfg"
    if pyvenv_config.is_file() and MARKER.is_file():
        try:
            marker_valido = MARKER.read_text(encoding="utf-8").strip() == str(ROOT)
        except OSError:
            marker_valido = False
        python = venv_python()
        if marker_valido and python.is_file() and dipendenze_ok(python):
            return python

    if python_sistema_ha_dipendenze:
        return Path(sys.executable)

    spostato = False
    if VENV_DIR.is_dir():
        try:
            spostato = MARKER.read_text(encoding="utf-8").strip() != str(ROOT)
        except OSError:
            spostato = True
    elif (VENV_DIR / "pyvenv.cfg").is_file():
        spostato = True

    if spostato:
        shutil.rmtree(VENV_DIR, ignore_errors=True)

    python = venv_python()
    if not python.is_file():
        # Se l'interprete corrente non ha già le dipendenze, l'ambiente viene
        # creato isolato e le dipendenze vengono installate al suo interno.
        condividi_sistema = dipendenze_ok(sys.executable)
        builder = venv.EnvBuilder(
            with_pip=True, system_site_packages=condividi_sistema
        )
        builder.create(VENV_DIR)
        MARKER.write_text(str(ROOT), encoding="utf-8")

    if not dipendenze_ok(python):
        cmd = [str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)]
        subprocess.run(cmd, check=True, timeout=600)
    return python


def applica_stile(app) -> None:
    """Applica solo il tema grafico definito in stile_moderno.qss."""
    app.setStyle("Fusion")
    try:
        foglio = STILE_FILE.read_text(encoding="utf-8")
    except OSError:
        return
    app.setStyleSheet(foglio)


def avvia(check_only: bool = False) -> int:
    python_venv = crea_o_ripara_venv()

    if check_only:
        import importlib

        from core.paths import ROOT as RADICE, TEMP_DIR
        from services.services import V2Services

        servizi = V2Services()
        moduli = {}
        for nome in (
            "core.paths", "services.services", "services.generazione",
            "Configurazione.compositore", "Configurazione.modelli",
            "Impaginazione.generatore_pdf", "metodi", "motore_verifica",
            "services.esercizi", "ui.exercises_tab", "ui.main_window",
            "Motore", "Frazioni", "Grafica",
        ):
            try:
                modulo = importlib.import_module(nome)
                moduli[nome] = str(Path(modulo.__file__).resolve())
            except Exception as exc:
                moduli[nome] = f"NON CARICABILE: {exc}"
        stato = {
            "root": str(RADICE),
            "python": sys.executable,
            "venv": str(python_venv),
            "dependencies": dipendenze_ok(python_venv),
            "libraries": len(servizi.gestore.librerie),
            "classes": len(servizi.classi()),
            "measures": sum(len(v) for v in servizi.carica_misure().values()),
            "output": str(servizi.cartella_output()),
            "temp": str(TEMP_DIR),
            "avvisi": servizi.avvisi,
            "modules": moduli,
        }
        print(json.dumps(stato, ensure_ascii=False, indent=2))
        return 0

    if not os.environ.get(READY_FLAG) and Path(sys.executable).resolve() != python_venv.resolve():
        ambiente = dict(os.environ)
        ambiente[READY_FLAG] = "1"
        result = subprocess.run([str(python_venv), str(Path(__file__).resolve()), *sys.argv[1:]], env=ambiente)
        return result.returncode

    from PySide6.QtWidgets import QApplication
    from ui.main_window import MainWindow

    app = QApplication(sys.argv)
    applica_stile(app)
    app.setApplicationName(VERSIONE_APP)
    app.setOrganizationName("Verifichissimo")
    finestra = MainWindow()
    finestra.setMaximumSize(16777215, 16777215)
    finestra.showMaximized()
    return app.exec()


def main() -> int:
    try:
        return avvia(check_only="--check" in sys.argv[1:])
    except subprocess.CalledProcessError as exc:
        print(f"Errore durante la preparazione dell'ambiente: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # ultima ratio: errore di avvio leggibile
        traceback.print_exc()
        print(f"Avvio non riuscito: {exc!r}", file=sys.stderr)
        # Nelle console lascia il tempo di leggere l'errore invece di
        # chiudere subito la finestra come accadeva in precedenza.
        if sys.stdin is not None and sys.stdin.isatty():
            try:
                input("Premi Invio per chiudere...")
            except (EOFError, OSError):
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

