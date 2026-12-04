"""Adattamento grafico condiviso delle finestre e dei controlli di selezione.

Il modulo contiene solo vincoli geometrici e di presentazione: non modifica la
logica delle pagine, i contenuti delle liste né la gestione dei dati.
"""

from __future__ import annotations

from typing import Iterable

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QResizeEvent, QMoveEvent
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QLabel,
    QListWidget,
    QMainWindow,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QWidget,
)


def area_disponibile(finestra: QWidget | None = None) -> QRect:
    """Area utilizzabile, escluse barra delle applicazioni e aree di sistema."""

    schermo = None
    if finestra is not None:
        schermo = finestra.screen()
    if schermo is None:
        schermo = QGuiApplication.primaryScreen()
    if schermo is not None:
        return schermo.availableGeometry()
    return QRect(0, 0, 1024, 768)


def _limita(valore: int, minimo: int, massimo: int) -> int:
    return max(minimo, min(massimo, valore))


class AdattatoreFinestra:
    """Mantiene ratio, limiti e posizione di una finestra principale.

    PySide6/QMainWindow non espone un aspect ratio nativo. La correzione è
    eseguita in ``resizeEvent`` della finestra (non con un event filter) e un
    flag di rientranza evita cicli di ridimensionamento.
    """

    def __init__(self, finestra: QMainWindow) -> None:
        self.finestra = finestra
        self.rapporto: float | None = None
        self.originale = QSize(1320, 860)
        self.frazione = 0.82
        self.minimo_richiesto = QSize(720, 450)
        self._ultima_dimensione = QSize()
        self._in_correzione = False
        self._in_mossa = False

    # ------------------------------------------------------------------
    # Configurazione iniziale
    # ------------------------------------------------------------------
    def inizializza(
        self,
        larghezza: int,
        altezza: int,
        frazione: float = 0.82,
        minimo: tuple[int, int] = (720, 450),
    ) -> None:
        larghezza, altezza = max(1, int(larghezza)), max(1, int(altezza))
        self.rapporto = larghezza / altezza
        self.originale = QSize(larghezza, altezza)
        self.frazione = _limita(frazione, 0.50, 0.95)
        self.minimo_richiesto = QSize(max(1, int(minimo[0])), max(1, int(minimo[1])))
        self._ultima_dimensione = QSize()

        massimo = self._limiti_massimi()
        minimo_effettivo = self._limiti_minimi(massimo)
        self.finestra.setMinimumSize(minimo_effettivo)
        self.finestra.setMaximumSize(massimo)

        area = area_disponibile(self.finestra)
        larghezza_iniziale = min(
            massimo.width(), max(minimo_effettivo.width(), int(area.width() * self.frazione))
        )
        altezza_iniziale = int(round(larghezza_iniziale / self.rapporto))
        if altezza_iniziale > massimo.height():
            altezza_iniziale = massimo.height()
            larghezza_iniziale = int(round(altezza_iniziale * self.rapporto))
        dimensione = QSize(larghezza_iniziale, altezza_iniziale)

        self._in_correzione = True
        self.finestra.resize(dimensione)
        self._in_correzione = False
        self._ultima_dimensione = self.finestra.size()
        self.centra()

    def adatta_ora(self) -> None:
        """Rinormalizza una geometria ripristinata da configurazione."""

        if self.rapporto is None:
            return
        massimo = self._limiti_massimi()
        self.finestra.setMinimumSize(self._limiti_minimi(massimo))
        self.finestra.setMaximumSize(massimo)
        obiettivo = self._correggi_dimensione(self.finestra.size())
        self._ultima_dimensione = obiettivo
        self._limita_posizione()

    def centra(self) -> None:
        area = area_disponibile(self.finestra)
        geometria = self.finestra.frameGeometry()
        if geometria.isEmpty():
            geometria = self.finestra.geometry()
        larghezza = min(geometria.width(), area.width())
        altezza = min(geometria.height(), area.height())
        x = area.x() + max(0, (area.width() - larghezza) // 2)
        y = area.y() + max(0, (area.height() - altezza) // 2)
        self._sposta(x, y)

    # ------------------------------------------------------------------
    # Calcoli
    # ------------------------------------------------------------------
    def _limiti_massimi(self) -> QSize:
        if self.rapporto is None:
            return QSize(16777215, 16777215)
        area = area_disponibile(self.finestra)
        margine = 8
        larghezza_area = max(200, area.width() - margine * 2)
        altezza_area = max(160, area.height() - margine * 2)
        larghezza = min(larghezza_area, int(altezza_area * self.rapporto))
        altezza = max(160, int(round(larghezza / self.rapporto)))
        if altezza > altezza_area:
            altezza = altezza_area
            larghezza = int(round(altezza * self.rapporto))
        return QSize(max(200, larghezza), max(160, altezza))

    def _limiti_minimi(self, massimo: QSize) -> QSize:
        if self.rapporto is None:
            return QSize(320, 240)
        altezza = max(
            self.minimo_richiesto.height(),
            int(round(self.minimo_richiesto.width() / self.rapporto)),
        )
        larghezza = int(round(altezza * self.rapporto))
        if larghezza > massimo.width():
            larghezza = massimo.width()
            altezza = int(round(larghezza / self.rapporto))
        if altezza > massimo.height():
            altezza = massimo.height()
            larghezza = int(round(altezza * self.rapporto))
        return QSize(max(200, larghezza), max(160, altezza))

    def _correggi_dimensione(self, dimensione: QSize) -> QSize:
        if self.rapporto is None or dimensione.isEmpty():
            return dimensione
        massimo = self._limiti_massimi()
        minimo = self._limiti_minimi(massimo)
        precedente = self._ultima_dimensione
        if precedente.isEmpty():
            precedente = dimensione
        variazione_larghezza = abs(dimensione.width() - precedente.width())
        variazione_altezza = abs(dimensione.height() - precedente.height())

        if variazione_larghezza >= variazione_altezza:
            larghezza = _limita(dimensione.width(), minimo.width(), massimo.width())
            altezza = int(round(larghezza / self.rapporto))
            if altezza < minimo.height():
                altezza = minimo.height()
                larghezza = int(round(altezza * self.rapporto))
            elif altezza > massimo.height():
                altezza = massimo.height()
                larghezza = int(round(altezza * self.rapporto))
        else:
            altezza = _limita(dimensione.height(), minimo.height(), massimo.height())
            larghezza = int(round(altezza * self.rapporto))
            if larghezza < minimo.width():
                larghezza = minimo.width()
                altezza = int(round(larghezza / self.rapporto))
            elif larghezza > massimo.width():
                larghezza = massimo.width()
                altezza = int(round(larghezza / self.rapporto))

        obiettivo = QSize(larghezza, altezza)
        if obiettivo != dimensione and not self._in_correzione:
            self._in_correzione = True
            self.finestra.resize(obiettivo)
            self._in_correzione = False
        return obiettivo

    def _sposta(self, x: int, y: int) -> None:
        if self._in_mossa or (x, y) == (self.finestra.x(), self.finestra.y()):
            return
        self._in_mossa = True
        self.finestra.move(x, y)
        self._in_mossa = False

    def _limita_posizione(self) -> None:
        area = area_disponibile(self.finestra)
        geometria = self.finestra.frameGeometry()
        if geometria.isEmpty():
            geometria = self.finestra.geometry()
        x = _limita(geometria.x(), area.x(), max(area.x(), area.right() - geometria.width()))
        y = _limita(geometria.y(), area.y(), max(area.y(), area.bottom() - geometria.height()))
        if (x, y) != (geometria.x(), geometria.y()):
            self._sposta(x, y)

    # ------------------------------------------------------------------
    # Eventi della finestra
    # ------------------------------------------------------------------
    def resize_event(self, evento: QResizeEvent) -> None:
        if (
            self._in_correzione
            or self.rapporto is None
            or self.finestra.isMaximized()
            or self.finestra.isFullScreen()
        ):
            return
        obiettivo = self._correggi_dimensione(self.finestra.size())
        self._ultima_dimensione = obiettivo
        self._limita_posizione()

    def move_event(self, evento: QMoveEvent) -> None:
        if not self._in_mossa:
            self._limita_posizione()


class FinestraProporzionale(QMainWindow):
    """Base minima per le tre finestre principali dell'intervento."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.adattatore = AdattatoreFinestra(self)

    def configura_dimensioni(
        self,
        larghezza: int,
        altezza: int,
        frazione: float = 0.82,
        minimo: tuple[int, int] = (720, 450),
    ) -> None:
        self.adattatore.inizializza(larghezza, altezza, frazione, minimo)

    def centra_finestra(self) -> None:
        self.adattatore.centra()

    def adatta_dopo_configurazione(self) -> None:
        self.adattatore.adatta_ora()

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        if hasattr(self, "adattatore"):
            self.adattatore.resize_event(evento)

    def moveEvent(self, evento: QMoveEvent) -> None:  # noqa: N802
        super().moveEvent(evento)
        if hasattr(self, "adattatore"):
            self.adattatore.move_event(evento)


def configura_controlli_selezione(radice: QWidget) -> None:
    """Rende leggibili e navigabili combo e liste senza cambiarne i contenuti."""

    if radice is None or radice.property("adattamentoSelezione"):
        return
    radice.setProperty("adattamentoSelezione", True)
    area = area_disponibile(radice)
    larghezza_popup = _limita(int(area.width() * 0.34), 260, 520)
    altezza_popup = _limita(int(area.height() * 0.42), 220, 380)
    visibili = _limita(altezza_popup // 28, 8, 14)

    for combo in radice.findChildren(QComboBox):
        if combo.property("adattamentoCombo"):
            continue
        vista = combo.view()
        vista.setMinimumWidth(min(larghezza_popup, max(160, area.width() - 24)))
        vista.setMinimumHeight(altezza_popup)
        vista.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        combo.setMaxVisibleItems(visibili)
        combo.setProperty("adattamentoCombo", True)

    for lista in radice.findChildren(QListWidget):
        if lista.property("adattamentoLista"):
            continue
        lista.setMinimumWidth(min(160, max(80, area.width() // 4)))
        lista.setMinimumHeight(min(180, max(120, area.height() // 3)))
        lista.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        lista.setProperty("adattamentoLista", True)


def riduci_vincoli_interni(radice: QWidget) -> None:
    """Impedisce che sizeHint di testi lunghi e contenitori impongano finestre enormi."""

    if radice is None or radice.property("vincoliInterniAdattati"):
        return
    radice.setProperty("vincoliInterniAdattati", True)
    contenitori: tuple[type[QWidget], ...] = (
        QGroupBox,
        QScrollArea,
        QSplitter,
        QStackedWidget,
        QTableWidget,
        QPlainTextEdit,
    )
    for widget in [radice] + radice.findChildren(QWidget):
        if isinstance(widget, QLabel):
            testo = widget.text()
            if testo and len(testo) > 40 and not widget.wordWrap():
                widget.setWordWrap(True)
            widget.setMinimumWidth(0)
            if widget.wordWrap():
                politica = widget.sizePolicy()
                widget.setSizePolicy(QSizePolicy.Ignored, politica.verticalPolicy())
        elif isinstance(widget, contenitori):
            widget.setMinimumWidth(0)
            politica = widget.sizePolicy()
            widget.setSizePolicy(QSizePolicy.Expanding, politica.verticalPolicy())
        elif isinstance(widget, (QComboBox, QListWidget)):
            widget.setMinimumWidth(0)


def adatta_pagine(pagine: Iterable[QWidget]) -> None:
    """Applica gli adattamenti a pagine già costruite."""

    for pagina in pagine:
        riduci_vincoli_interni(pagina)
        configura_controlli_selezione(pagina)
