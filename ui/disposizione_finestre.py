"""Disposizione delle tre finestre principali indicate dalle istruzioni.

Il modulo contiene solo vincoli geometrici: non tocca i dati, i segnali, i
contenuti delle liste né la logica di generazione. Viene importato esclusivamente
dalle pagine ``GenerateTab``, ``LevelsTab`` ed ``ExercisesTab``.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QSizePolicy,
    QSplitter,
    QWidget,
)


class SplitterProporzionale(QSplitter):
    """Splitter orizzontale che conserva la ripartizione tra i due pannelli.

    I widget mantengono le dimensioni dei singoli controlli: vengono attenuati
    soltanto i minimi imposti dai layout, così il pannello può restringersi
    senza nascondere controlli né generare scrollbar dell'intera pagina.
    """

    def __init__(
        self,
        prima: int | QWidget = 40,
        seconda: int = 60,
        genitore: QWidget | None = None,
    ) -> None:
        if isinstance(prima, QWidget):
            prima, seconda, genitore = 40, 60, prima
        super().__init__(Qt.Horizontal, genitore)
        self._in_correzione = False
        self._inizializzato = False
        self._ultima_larghezza = 0
        self.imposta_proporzioni(prima, seconda)

    def imposta_proporzioni(self, prima: int, seconda: int) -> None:
        """Imposta il rapporto larghezza:larghezza dei due pannelli."""

        self._prima = max(1, int(prima))
        self._seconda = max(1, int(seconda))
        self._inizializzato = False
        self._applica()

    def addWidget(self, widget: QWidget) -> None:  # noqa: N802
        """Aggiunge un pannello permettendone la riduzione proportionale.

        Il minimo del contenitore non deve imporre una quota diversa da quella
        richiesta: i singoli controlli restano invariati.
        """

        super().addWidget(widget)
        politica = widget.sizePolicy()
        widget.setSizePolicy(QSizePolicy.Ignored, politica.verticalPolicy())

    def _applica(self) -> None:
        if self.count() != 2 or self.width() <= 0 or self._in_correzione:
            return
        totale = self._prima + self._seconda
        larghezza = int(round(self.width() * self._prima / totale))
        larghezza = max(0, min(self.width(), larghezza))
        self._in_correzione = True
        try:
            self.setSizes([larghezza, self.width() - larghezza])
        finally:
            self._in_correzione = False
            self._ultima_larghezza = self.width()
            self._inizializzato = True

    def _applica_una_volta(self) -> None:
        # La pagina può essere mostrata quando è ancora stretta e ricevere la
        # larghezza definitiva solo dopo: in quel caso la ripartizione va
        # ricalcolata, altrimenti le colonne restano compresse.
        if not self._inizializzato or abs(
            self.width() - self._ultima_larghezza
        ) > 2:
            self._applica()

    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        self._applica_una_volta()

    def showEvent(self, evento) -> None:  # noqa: N802
        super().showEvent(evento)
        self._applica_una_volta()


def compatta_form(radice: QWidget) -> None:
    """Consente ai form di restringersi senza cambiare font o controlli.

    Le etichette e le combo restano delle loro dimensioni quando c'è spazio;
    quando la colonna è stretta il layout può ridistribuirlo, invece di
    imporre una larghezza minima pari alla somma di tutte le etichette.
    """

    if radice is None or radice.property("disposizioneFormAdattata"):
        return
    radice.setProperty("disposizioneFormAdattata", True)

    for layout in radice.findChildren(QFormLayout):
        for riga in range(layout.rowCount()):
            elemento = layout.itemAt(riga, QFormLayout.LabelRole)
            if elemento is None:
                continue
            etichetta = elemento.widget()
            if isinstance(etichetta, QLabel):
                politica = etichetta.sizePolicy()
                etichetta.setSizePolicy(
                    QSizePolicy.Ignored, politica.verticalPolicy()
                )

    for combo in radice.findChildren(QComboBox):
        politica = combo.sizePolicy()
        combo.setSizePolicy(QSizePolicy.Ignored, politica.verticalPolicy())

    # Le etichette usate come campo (per esempio «Inserimento manuale») non
    # devono fissare la larghezza della colonna: vanno a capo se serve, senza
    # cambiare il carattere né il testo.
    for etichetta in radice.findChildren(QLabel):
        testo = etichetta.text()
        if len(testo) > 24 and not etichetta.wordWrap():
            etichetta.setWordWrap(True)
        politica = etichetta.sizePolicy()
        etichetta.setSizePolicy(QSizePolicy.Ignored, politica.verticalPolicy())
