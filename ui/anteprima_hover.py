"""Supporto condiviso per l'anteprima fluttuante degli esercizi.

La anteprima deve essere un semplice riquadro informativo: non deve rubare il
fuoco alla finestra principale, non deve intercettare i click sull'elenco e non
deve uscire dallo schermo. Queste regole valgono identiche nelle tre pagine che
mostrano anteprime, quindi sono tenute in un unico posto.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from layout.adattamento_gui import area_disponibile


def crea_anteprima(genitore: QWidget) -> tuple[QDialog, QWebEngineView]:
    """Crea il dialogo riutilizzabile e il suo visualizzatore MathML."""
    dialogo = QDialog(
        genitore,
        Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus,
    )
    dialogo.setObjectName("dialogo")
    dialogo.setWindowTitle("Anteprima esercizio")
    dialogo.resize(560, 380)
    # La finestra principale resta sempre attiva e visibile: mostrare l'anteprima
    # non deve attivarla né portarla in primo piano sopra l'elenco.
    dialogo.setAttribute(Qt.WA_ShowWithoutActivating, True)
    # I click devono raggiungere l'elenco sottostante, non la finestra flottante.
    dialogo.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    disposizione = QVBoxLayout(dialogo)
    disposizione.setObjectName("disposizione")
    # QTextBrowser/QTextDocument non interpretano MathML: le formule verrebbero
    # appiattite in testo. Il motore web di Qt renderizza il MathML nativamente.
    visualizzatore = QWebEngineView(dialogo)
    visualizzatore.setObjectName("visualizzatore")
    visualizzatore.setContextMenuPolicy(Qt.NoContextMenu)
    visualizzatore.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    disposizione.addWidget(visualizzatore)
    return dialogo, visualizzatore


def posiziona_anteprima(dialogo: QDialog, elenco: QWidget | None = None) -> None:
    """Posiziona l'anteprima vicino al cursore senza coprire l'elenco.

    Se c'è spazio, il riquadro viene messo a destra (o a sinistra) dell'elenco:
    così non si sovrappone alle righe selezionabili. In caso contrario torna
    vicino al cursore, ma sempre dentro l'area utilizzabile dello schermo.
    """
    area = area_disponibile(dialogo)
    larghezza, altezza = dialogo.width(), dialogo.height()
    cursore = QCursor.pos()
    x, y = cursore.x() + 12, cursore.y() + 12

    if elenco is not None and elenco.isVisible():
        sinistra_elenco = elenco.mapToGlobal(QPoint(0, 0)).x()
        destra_elenco = sinistra_elenco + elenco.width()
        if destra_elenco + 12 + larghezza <= area.right():
            x = destra_elenco + 12
        elif sinistra_elenco - 12 - larghezza >= area.left():
            x = sinistra_elenco - 12 - larghezza
        y = cursore.y() - altezza // 2

    x = max(area.left() + 4, min(x, area.right() - larghezza - 4))
    y = max(area.top() + 4, min(y, area.bottom() - altezza - 4))
    dialogo.move(x, y)
