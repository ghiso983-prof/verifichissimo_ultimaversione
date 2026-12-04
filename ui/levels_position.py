"""Gruppo di livello per la pagina «Verifiche per livelli».

Ogni gruppo mostra materia, libreria, livello, tutti gli esercizi del livello,
il numero di esercizi da estrarre e il pulsante per eliminare il gruppo.
Gli esercizi sono pulsanti verdi (disponibili) o rossi (esclusi): lo stato è
indipendente per ciascun gruppo. I pulsanti sono disposti due per riga e il
contenitore cresce in altezza quando aumentano le righe.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGroupBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QListView,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from Configurazione.modelli import InfoEsercizio
from services.livelli import GruppoLivello
from ui.ui_caricamento import carica_ui, w

# La dimensione impostata via stylesheet non modifica QWidget.font(): per
# troncare il nome con QFontMetrics serve leggere lo stesso font impostato
# esplicitamente sui pulsanti. Il padding laterale deve coincidere con
# quello usato negli stili qui sotto.
DIMENSIONE_CARATTERE = 12  # punti, usato quando non è applicato il tema
DIMENSIONE_CARATTERE_PX = 15  # px, impostato negli stili e usato per il taglio
PADDING_LATERALE = 14      # px
MARGINE_INTERNO = 4        # px: bordo e spazio interno del pulsante
ALTEZZA_MINIMA = 38        # px, uguale per tutti i pulsanti verde/rosso
COLONNE = 2                # due pulsanti per riga
SPAZIATURA_LISTA = 6       # px tra pulsanti e tra righe
# Il tema applica `QListWidget::item { padding: 8px 10px }`: il pulsante viene
# messo dentro quest'area, quindi l'item deve essere più alto del pulsante di
# 8 px sopra e 8 px sotto. I valori vanno tenuti allineati a stile_moderno.qss.
PADDING_ITEM_VERTICALE = 8
PADDING_ITEM_LATERALE = 10
LARGHEZZA_INIZIALE = 640   # usata prima che il layout assegni la larghezza
CESTINO_CARATTERE = "\U0001F5D1"  # 🗑 wastebasket, senza variation selector

VERDE = """
QPushButton {
    background-color: #16a34a;
    color: #ffffff;
    border: 1px solid #15803d;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 15px;
    font-weight: 700;
    text-align: left;
}
QPushButton:hover { background-color: #15803d; }
"""

ROSSO = """
QPushButton {
    background-color: #dc2626;
    color: #ffffff;
    border: 1px solid #b91c1c;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 15px;
    font-weight: 700;
    text-align: left;
}
QPushButton:hover { background-color: #b91c1c; }
"""


class PulsanteEsercizio(QPushButton):
    """Pulsante verde/rosso con testo su una sola riga, troncato se necessario."""

    def __init__(self, testo: str, parent: QWidget | None = None) -> None:
        super().__init__(testo, parent)
        self._testo_pieno = testo
        self._larghezza = 220
        self.setObjectName("pulsante")
        carattere = QFont(self.font())
        carattere.setPointSize(DIMENSIONE_CARATTERE)
        carattere.setBold(True)
        self.setFont(carattere)
        self.setMinimumHeight(ALTEZZA_MINIMA)
        self.setCheckable(True)
        self.setChecked(True)

    def imposta_testo(self, testo: str) -> None:
        self._testo_pieno = testo
        self.aggiorna_testo(self._larghezza)

    def aggiorna_testo(self, larghezza: int) -> None:
        # Una sola riga: il nome lungo viene troncato con i puntini invece di
        # andare a capo, così tutti i pulsanti conservano la stessa altezza.
        self._larghezza = max(120, int(larghezza))
        utile = max(
            40, self._larghezza - 2 * (PADDING_LATERALE + MARGINE_INTERNO)
        )
        # Lo stylesheet imposta 15 px, mentre QWidget.font() può restare su
        # la dimensione del tema: le metriche devono usare la stessa misura
        # del testo realmente disegnato.
        carattere = QFont(self.font())
        carattere.setPixelSize(DIMENSIONE_CARATTERE_PX)
        testo = QFontMetrics(carattere).elidedText(
            self._testo_pieno, Qt.ElideRight, utile
        )
        self.setText(testo)

    def sizeHint(self) -> QSize:  # noqa: N802
        base = super().sizeHint()
        # La larghezza assegnata è quella della cella: se si usasse la
        # larghezza del testo, QListView disporrebbe più di due pulsanti
        # per riga e i riquadri si sovrapporrebbero.
        larghezza = max(120, self._larghezza)
        altezza = max(base.height(), ALTEZZA_MINIMA)
        return QSize(larghezza, altezza)


class LevelGroupWidget(QGroupBox):
    """Un livello aggiunto alla lista, con i propri esercizi indipendenti."""

    def __init__(
        self,
        materia: str | QWidget | None = "",
        libreria: str = "",
        livello: str = "",
        esercizi: list[InfoEsercizio] | tuple[InfoEsercizio, ...] = (),
        quantita: int = 1,
        parent: QWidget | None = None,
    ) -> None:
        # QUiLoader istanzia il custom widget con il solo parent: stessa
        # compatibilità di GroupBox in ui/widgets.py.
        if isinstance(materia, QWidget) or materia is None:
            genitore = materia if isinstance(materia, QWidget) else None
            materia, libreria, livello = "", "", ""
            esercizi, quantita, parent = (), 1, genitore
        super().__init__("", parent)
        self.materia = str(materia)
        self.libreria = str(libreria)
        self.esercizi: tuple[InfoEsercizio, ...] = tuple(esercizi)
        self.quantita = max(1, int(quantita))
        if self.esercizi:
            self.quantita = min(self.quantita, len(self.esercizi))
        else:
            self.quantita = 0
        self._stati: dict[str, bool] = {
            esercizio.chiave_univoca: True for esercizio in self.esercizi
        }
        self._pulsanti: dict[str, PulsanteEsercizio] = {}
        self._elementi: dict[str, QListWidgetItem] = {}
        self._etichette: dict[str, str] = {}

        carica_ui(self, "LevelGroupWidget")
        # Il titolo non è tra le proprietà del widget radice copiate da carica_ui.
        self.setTitle(f"{materia} · {libreria} · {livello}")

        self.livello = w(self, "livello", QComboBox)
        self.cestino = w(self, "cestino", QPushButton)
        self.lista = w(self, "lista", QListWidget)
        self.conteggio = w(self, "conteggio", QLabel)

        # Proprietà non serializzabili e dati segnaposto presenti nel .ui.
        self.livello.clear()
        self.livello.addItem(livello)
        self.livello.setEnabled(False)
        self.livello.setToolTip("Livello del gruppo")
        # Il font Sans Serif del .ui non contiene il wastebasket U+1F5D1 e
        # disegnava un glifo incomprensibile: lo si impone esplicitamente,
        # senza variation selector, usando un font che lo contenga davvero.
        carattere_cestino = QFont("Segoe UI Emoji")
        carattere_cestino.setFamilies(
            ["Segoe UI Emoji", "Segoe UI Symbol", "Segoe UI"]
        )
        carattere_cestino.setPointSize(DIMENSIONE_CARATTERE)
        self.cestino.setFont(carattere_cestino)
        self.cestino.setStyleSheet(
            "QPushButton { font-family: 'Segoe UI Emoji', 'Segoe UI Symbol', "
            "'Segoe UI'; font-size: 14px; padding: 0px; }"
        )
        self.cestino.setText(CESTINO_CARATTERE)
        self.cestino.setProperty("danger", True)
        self.cestino.setToolTip("Elimina il gruppo")
        self.cestino.setFixedSize(42, ALTEZZA_MINIMA)
        self.lista.clear()
        self.lista.setSelectionMode(QAbstractItemView.NoSelection)
        # IconMode + wrapping: due pulsanti per riga, poi si va a capo.
        self.lista.setViewMode(QListView.IconMode)
        self.lista.setFlow(QListView.LeftToRight)
        self.lista.setWrapping(True)
        self.lista.setResizeMode(QListView.Adjust)
        self.lista.setMovement(QListView.Static)
        self.lista.setSpacing(SPAZIATURA_LISTA)
        self.lista.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for esercizio in self.esercizi:
            chiave = esercizio.chiave_univoca
            testo = esercizio.nome_visualizzato
            self._etichette[chiave] = testo
            pulsante = PulsanteEsercizio(f"✓ {testo}")
            # La pagina «Verifiche per livelli» usa questo riferimento per
            # mostrare l'anteprima al passaggio del mouse sul pulsante.
            pulsante.setProperty("esercizio", esercizio)
            pulsante.setStyleSheet(VERDE)
            pulsante.clicked.connect(
                lambda _checked=False, c=chiave: self._alterna(c)
            )
            elemento = QListWidgetItem()
            elemento.setData(Qt.UserRole, esercizio)
            elemento.setSizeHint(pulsante.sizeHint())
            self.lista.addItem(elemento)
            self.lista.setItemWidget(elemento, pulsante)
            self._pulsanti[chiave] = pulsante
            self._elementi[chiave] = elemento
        self._aggiorna_testo_pulsanti()
        self._aggiorna_conteggio()
        # Al momento della costruzione il layout non ha ancora assegnato la
        # larghezza definitiva: questo aggiornamento differito evita i puntini
        # visibili alla prima generazione del livello.
        self._timer_layout = QTimer(self)
        self._timer_layout.setSingleShot(True)
        self._timer_layout.timeout.connect(self._aggiorna_testo_pulsanti)
        self._timer_layout.start(0)

    def _alterna(self, chiave: str) -> None:
        if chiave not in self._stati:
            return
        disponibile = not self._stati[chiave]
        self._stati[chiave] = disponibile
        pulsante = self._pulsanti[chiave]
        pulsante.setChecked(disponibile)
        pulsante.setStyleSheet(VERDE if disponibile else ROSSO)
        pulsante.imposta_testo(
            f"{'✓' if disponibile else '✗'} {self._etichette[chiave]}"
        )
        self._aggiorna_conteggio()

    def _aggiorna_conteggio(self) -> None:
        verdi = len(self.esercizi_verdi())
        rossi = len(self.esercizi) - verdi
        self.conteggio.setText(f"Disponibili: {verdi} — esclusi: {rossi}")

    def _aggiorna_testo_pulsanti(self) -> None:
        larghezza_lista = (
            self.lista.viewport().width()
            or self.lista.width()
            or LARGHEZZA_INIZIALE
        )
        spaziatura = self.lista.spacing()
        # QListView lascia una spaziatura anche ai margini della viewport:
        # due celle devono stare dentro con due spazi laterali e uno centrale.
        margini = spaziatura * (COLONNE + 1) + 2 * self.lista.frameWidth()
        larghezza_cella = max(
            160, (larghezza_lista - margini) // COLONNE
        )
        # Evita ricalcoli inutili durante updateGeometry/resizeEvent.
        firma = (larghezza_cella, len(self._pulsanti))
        if getattr(self, "_firma_layout", None) == firma:
            return
        self._firma_layout = firma

        altezza_riga = ALTEZZA_MINIMA + 2 * PADDING_ITEM_VERTICALE
        larghezza_pulsante = max(
            120, larghezza_cella - 2 * PADDING_ITEM_LATERALE
        )
        for chiave, pulsante in self._pulsanti.items():
            pulsante.aggiorna_testo(larghezza_pulsante)
            elemento = self._elementi.get(chiave)
            if elemento is not None:
                elemento.setSizeHint(QSize(larghezza_cella, altezza_riga))

        righe = (len(self._pulsanti) + COLONNE - 1) // COLONNE
        if righe:
            altezza_lista = (
                righe * altezza_riga
                + (righe - 1) * spaziatura
                + 2 * self.lista.frameWidth()
                # QListView lascia `spaziatura` px liberi sopra la prima riga:
                # riservare lo stesso spazio sotto l'ultima evita che il bordo
                # arrotondato del rettangolo bianco tagli i pulsanti.
                + 2 * spaziatura
            )
        else:
            altezza_lista = 0
        self.lista.setMinimumHeight(altezza_lista)
        self.lista.setMaximumHeight(altezza_lista)
        # Senza questo aggiornamento i pulsanti mantengono la geometria
        # iniziale e QListView ne mette più di due per riga.
        self.lista.doItemsLayout()
        self.lista.updateGeometry()
        # Il QScrollArea ridimensiona il contenitore usando i minimi dei figli:
        # senza questo limite l'ultimo gruppo restava tagliato di qualche
        # pixel anche con la barra di scorrimento in fondo.
        self.setMinimumHeight(self.sizeHint().height())
        self.updateGeometry()

    def showEvent(self, evento: QShowEvent) -> None:  # noqa: N802
        super().showEvent(evento)
        # Prima mostratura: qui la larghezza della viewport è finale.
        self._aggiorna_testo_pulsanti()

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        self._aggiorna_testo_pulsanti()

    def chiave_gruppo(self) -> tuple[str, str, str]:
        return (
            self.materia.casefold(),
            self.libreria.casefold(),
            self.livello.currentText().casefold(),
        )

    def esercizi_verdi(self) -> list[InfoEsercizio]:
        return [
            esercizio for esercizio in self.esercizi
            if self._stati[esercizio.chiave_univoca]
        ]

    def esercizi_selezionati(self) -> list[InfoEsercizio]:
        """Compatibilità con il vecchio nome usato dai test."""
        return self.esercizi_verdi()

    def errore(self) -> str:
        verdi = self.esercizi_verdi()
        quantita = self.quantita
        if not verdi:
            return "Nessun esercizio verde in questo livello."
        if quantita > len(verdi):
            return (
                f"Sono richiesti {quantita} esercizi, ma solo {len(verdi)} "
                "sono disponibili (verdi)."
            )
        return ""

    def gruppo(self) -> GruppoLivello:
        return GruppoLivello(
            materia=self.materia,
            libreria=self.libreria,
            livello=self.livello.currentText(),
            esercizi_verdi=tuple(self.esercizi_verdi()),
            quantita=self.quantita,
        )

    def aggiungi_a_compositore(self, compositore) -> None:
        compositore.aggiungi_posizione(
            list(self.esercizi_verdi()), 2.0, self.quantita
        )


# Nome storico mantenuto per eventuali riferimenti esterni.
LevelPositionWidget = LevelGroupWidget
