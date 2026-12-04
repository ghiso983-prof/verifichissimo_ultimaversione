"""Avvia l'editor grafico parametrico.

Uso::

    python editor_grafico_parametrico.py

L'applicazione non richiede Verifichissimo: la cartella sorgente viene usata
solo su richiesta esplicita, per importare oggetti in sola lettura.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import QApplication

from ui.finestra import FinestraEditor


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Language.Italian, QLocale.Country.Italy))
    finestra = FinestraEditor()
    finestra.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
