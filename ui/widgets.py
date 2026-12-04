from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QLineF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QFontMetrics,
    QIcon,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.paths import OUTPUT
from services.services import V2Services
from ui.ui_caricamento import carica_ui, w


def _icona_cerchio_piu(taglia: int = 26) -> QIcon:
    """Icona «⊕» disegnata con QPainter, coerente con il tema di Qt."""
    pixmap = QPixmap(taglia, taglia)
    pixmap.fill(Qt.transparent)
    pittore = QPainter(pixmap)
    pittore.setRenderHint(QPainter.Antialiasing)
    penna = QPen(QApplication.palette().color(QPalette.WindowText))
    penna.setWidthF(1.6)
    pittore.setPen(penna)
    margine = 4.0
    pittore.drawEllipse(
        QRectF(margine, margine, taglia - 2 * margine, taglia - 2 * margine)
    )
    centro = taglia / 2
    braccio = taglia * 0.22
    pittore.drawLine(QLineF(centro - braccio, centro, centro + braccio, centro))
    pittore.drawLine(QLineF(centro, centro - braccio, centro, centro + braccio))
    pittore.end()
    return QIcon(pixmap)


class GroupBox(QGroupBox):
    """Contenitore leggero con titolo, usato per raggruppare i parametri.

    È un ``QGroupBox`` true così che il titolo e il layout siano proprietà
    standard, modificabili direttamente in Qt Designer. Il costruttore accetta
    anche il solo ``parent`` passato da ``QUiLoader``.
    """

    def __init__(self, titolo: str = "", parent: QWidget | None = None) -> None:
        if isinstance(titolo, QWidget):
            titolo, parent = "", titolo
        super().__init__(titolo, parent)
        self.inner = QVBoxLayout(self)
        self.inner.setObjectName("inner")

    def addLayout(self, layout) -> None:
        self.inner.addLayout(layout)

    def addWidget(self, widget) -> None:
        self.inner.addWidget(widget)

    def addRow(self, etichetta: str, widget) -> None:
        form = QFormLayout()
        form.addRow(etichetta, widget)
        self.inner.addLayout(form)


class OutputSelector(QWidget):
    """Unico punto dell'interfaccia per scegliere la cartella di destinazione."""

    def __init__(self, services: V2Services | QWidget | None = None, parent: QWidget | None = None) -> None:
        if isinstance(services, QWidget):
            services, parent = None, services
        super().__init__(parent)
        self.services = services or V2Services()
        carica_ui(self, "OutputSelector")
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.path = w(self, "path", QLabel)
        w(self, "scegli", QPushButton).clicked.connect(self.scegli)
        w(self, "ripristina", QPushButton).clicked.connect(self.ripristina)
        self.aggiorna()

    def cartella(self) -> Path:
        return self.services.cartella_output()

    def aggiorna(self) -> None:
        # Rilegge il widget per objectName: quando l'istanza è creata da
        # QUiLoader i wrapper dei figli del .ui annidato possono essere
        # sostituiti dopo il riparentaggio.
        etichetta = w(self, "path", QLabel)
        percorso = str(self.cartella())
        limite = etichetta.maximumWidth()
        if limite <= 0:
            limite = etichetta.width() or 260
        etichetta.setText(
            etichetta.fontMetrics().elidedText(percorso, Qt.ElideMiddle, limite)
        )
        etichetta.setToolTip(percorso)

    def scegli(self) -> None:
        scelta = QFileDialog.getExistingDirectory(self, "Seleziona cartella di destinazione", str(self.cartella()))
        if not scelta:
            return
        try:
            self.services.imposta_cartella_output(scelta)
            self.aggiorna()
        except Exception as exc:
            QMessageBox.critical(self, "Destinazione", str(exc))

    def ripristina(self) -> None:
        self.services.ripristina_cartella_output()
        self.aggiorna()
        QMessageBox.information(self, "Destinazione", f"Destinazione predefinita ripristinata:\n{OUTPUT}")

    def controlla(self) -> bool:
        valido, messaggio = self.services.valida_cartella_output()
        if valido:
            return True
        risposta = QMessageBox.question(
            self,
            "Destinazione non valida",
            messaggio + "\n\nRipristinare la cartella predefinita?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if risposta == QMessageBox.Yes:
            self.ripristina()
            return True
        return False


class NamesSelector(QWidget):
    """Sorgente dei nominativi condivisa da generazione normale e per livelli."""

    classeChanged = Signal(object)
    modalitaChanged = Signal(str)

    # Il form può essere sostituito dalle singole pagine senza cambiare la
    # logica: gli objectName e l'ordine delle opzioni restano identici.
    FORM = "NamesSelector"
    SORGENTI = ("Nessun nominativo", "Classe selezionata")
    ASSEGNAZIONI = ("Numerazione crescente", "Per nome")

    def __init__(self, services: V2Services | QWidget | None = None, parent: QWidget | None = None) -> None:
        if isinstance(services, QWidget):
            services, parent = None, services
        super().__init__(parent)
        self.services = services or V2Services()
        carica_ui(self, self.FORM)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.sorgente = w(self, "sorgente", QComboBox)
        self.classe = w(self, "classe", QComboBox)
        self.assegnazione = w(self, "assegnazione", QComboBox)
        if self.sorgente.count() == 0:
            self.sorgente.addItems(list(self.SORGENTI))
        if self.classe.count() == 0:
            self.classe.addItem("— selezionare classe —", None)
            for dato in self.services.classi():
                self.classe.addItem(str(dato.get("nome", Path(dato["percorso"]).stem)), dato)
        if self.assegnazione.count() == 0:
            self.assegnazione.addItems(list(self.ASSEGNAZIONI))
        self.sorgente.currentIndexChanged.connect(self._aggiorna_visibilita)
        self.classe.currentIndexChanged.connect(self._classe_cambiata)
        self._aggiorna_visibilita()

    def _aggiorna_visibilita(self) -> None:
        indice = self.sorgente.currentIndex()
        self.classe.setVisible(indice == 1)
        self.assegnazione.setVisible(indice == 1)
        self.modalitaChanged.emit(self.modalita())

    def _classe_cambiata(self) -> None:
        self.classeChanged.emit(self.classe_selezionata())

    def modalita(self) -> str:
        return "nessuno" if self.sorgente.currentIndex() == 0 else "classe"

    def modalita_assegnazione(self) -> str:
        return "per nome" if self.assegnazione.currentIndex() == 1 else "crescente"

    def classe_selezionata(self) -> dict | None:
        return self.classe.currentData()

    def alunni(self) -> list[dict]:
        """Copie ordinate per cognome e nome, senza toccare i dati originali."""
        if self.modalita() != "classe":
            return []
        from services.ordinamento import ordina_alunni

        dato = self.classe_selezionata() or {}
        return [
            alunno for alunno in ordina_alunni(dato.get("alunni", []) or [])
            if str(alunno.get("nome", "")).strip() or str(alunno.get("cognome", "")).strip()
        ]

    def nomi(self) -> list[str]:
        if self.modalita() == "nessuno":
            return []
        risultato = []
        for alunno in self.alunni():
            nome = (
                f"{str(alunno.get('cognome', '')).strip()} "
                f"{str(alunno.get('nome', '')).strip()}"
            ).strip()
            if nome:
                risultato.append(nome)
        return risultato

    def alunni_facilitabili(self) -> list[dict]:
        from services.generazione import alunni_facilitati

        if self.modalita() != "classe":
            return []
        return alunni_facilitati(self.alunni(), self.services)


class NamesSelectorGenera(NamesSelector):
    """Tre selettori in orizzontale, usati solo da «Genera verifica»."""

    FORM = "NamesSelectorGenera"
    SORGENTI = ("Enumerazione", "Classe")
    ASSEGNAZIONI = ("Numeri", "Nomi")


class EsercizioRiga(QWidget):
    """Riga di un esercizio disponibile: nome, pulsante + e alternativa."""

    aggiungi = Signal()
    alternativa = Signal()
    doppioClic = Signal()
    hover = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        carica_ui(self, "EsercizioRiga")
        self.nome = w(self, "nome", QLabel)
        self._testo_pieno = ""
        self.piu = w(self, "piu", QToolButton)
        self.pulsante_alternativa = w(self, "alternativa", QToolButton)
        self.pulsante_alternativa.setIcon(_icona_cerchio_piu())
        self.pulsante_alternativa.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.piu.clicked.connect(self.aggiungi.emit)
        self.pulsante_alternativa.clicked.connect(self.alternativa.emit)
        # Le righe con widget coprono l'item del QListWidget: intercettiamo
        # doppio clic e ingresso del mouse direttamente sul widget.
        self.nome.installEventFilter(self)
        self.installEventFilter(self)

    def eventFilter(self, oggetto, evento) -> bool:
        if oggetto in (self, self.nome):
            if evento.type() == QEvent.MouseButtonDblClick:
                self.doppioClic.emit()
                return True
            if evento.type() == QEvent.Enter:
                self.hover.emit()
        return super().eventFilter(oggetto, evento)

    def impostaNome(self, testo: str) -> None:
        self._testo_pieno = str(testo)
        self.nome.setWordWrap(False)
        self._aggiorna_testo()

    def _aggiorna_testo(self) -> None:
        """Nome su una sola riga, troncato con ... senza toccare i pulsanti."""
        disponibile = max(40, self.nome.width() or 80)
        self.nome.setText(
            QFontMetrics(self.nome.font()).elidedText(
                self._testo_pieno, Qt.ElideRight, disponibile
            )
        )

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        # compatta_form attiva il word wrap sulle etichette lunghe: qui viene
        # disattivato per mantenere altezze uniformi.
        self.nome.setWordWrap(False)
        self._aggiorna_testo()


class ElementoComposizioneRiga(QWidget):
    """Riga di una posizione della verifica, con controlli dedicati."""

    rimuovi = Signal()
    su = Signal()
    giu = Signal()
    punteggioCambiato = Signal(float)
    altezzaCambiata = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        carica_ui(self, "ElementoComposizioneRiga")
        # Tutto lo spazio in eccesso va al testo; i controlli mantengono la
        # loro area, anche con nomi lunghi o con molte alternative.
        self.layout().setStretch(0, 1)
        self.layout().setStretch(1, 0)
        # L'allineamento degli elementi di un layout non è esprimibile nel
        # file .ui: i controlli restano centrati su tutto il gruppo di
        # alternative, mentre il testo parte dall'alto.
        self.layout().itemAt(0).setAlignment(Qt.AlignTop)
        self.layout().itemAt(1).setAlignment(Qt.AlignVCenter)
        self.nome = w(self, "nome", QLabel)
        self._testo_pieno = ""
        self.nome.setWordWrap(False)
        self.pulsante_rimuovi = w(self, "rimuovi", QToolButton)
        self.pulsante_su = w(self, "su", QToolButton)
        self.pulsante_giu = w(self, "giu", QToolButton)
        self.punti = w(self, "punti", QSpinBox)
        for pulsante, icona in (
            (self.pulsante_rimuovi, QStyle.StandardPixmap.SP_TrashIcon),
            (self.pulsante_su, QStyle.StandardPixmap.SP_ArrowUp),
            (self.pulsante_giu, QStyle.StandardPixmap.SP_ArrowDown),
        ):
            pulsante.setIcon(self.style().standardIcon(icona))
            pulsante.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.punti.setRange(0, 100)
        self.punti.setValue(2)
        self.pulsante_rimuovi.clicked.connect(self.rimuovi.emit)
        self.pulsante_su.clicked.connect(self.su.emit)
        self.pulsante_giu.clicked.connect(self.giu.emit)
        self.punti.valueChanged.connect(self.punteggioCambiato.emit)

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        self._aggiorna_testo()
        self.altezzaCambiata.emit()

    def _aggiorna_testo(self) -> None:
        """Una riga per alternativa, troncata con ... senza andare a capo."""
        controlli = w(self, "area_controlli", QWidget)
        occupato = controlli.sizeHint().width() + self.layout().spacing() + 6
        disponibile = max(80, self.width() - occupato)
        metriche = QFontMetrics(self.nome.font())
        righe = [
            metriche.elidedText(riga, Qt.ElideRight, disponibile)
            for riga in self._testo_pieno.split("\n")
        ]
        self.nome.setText("\n".join(righe))

    def altezza_per_larghezza(self, larghezza: int) -> int:
        """Altezza necessaria al testo, dato lo spazio utile della lista."""
        metriche = QFontMetrics(self.nome.font())
        righe = max(1, self._testo_pieno.count("\n") + 1)
        return max(56, metriche.lineSpacing() * righe + 16)

    def impostaNome(self, testo: str) -> None:
        self._testo_pieno = str(testo)
        self.nome.setWordWrap(False)
        self._aggiorna_testo()
        self.altezzaCambiata.emit()

    def impostaPunteggio(self, valore: float) -> None:
        bloccato = self.punti.blockSignals(True)
        try:
            self.punti.setValue(int(round(float(valore))))
        finally:
            self.punti.blockSignals(bloccato)
