from __future__ import annotations

import json
import re
from functools import partial
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from shiboken6 import isValid

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.librerie_vlib import genera_contesto_ai
from Configurazione.modelli import AssegnazioneVerifica, ConfigurazioneGenerazione, InfoEsercizio
from Impaginazione.generatore_pdf import genera_pdf_verifiche, salva_html_verifiche
from Impaginazione.layout_anteprima import genera_anteprima_esercizio
from Impaginazione.layout_soluzioni import genera_file_soluzioni_html
from Impaginazione.riepilogo_facilitati import genera_pdf_riepilogo
from core.paths import BACKUP_DIR, CLASSI, LIBRERIE, MISURE_FILE, ROOT
from layout.adattamento_gui import (
    FinestraProporzionale,
    configura_controlli_selezione,
    riduci_vincoli_interni,
)
from layout.configurazione import CONFIG_PATH, carica_configurazione, profilo_per_schermo
from layout.motore import MotoreLayout
from services.generazione import (
    conta_alunni_facilitati,
    costruisci_assegnazioni,
    genera_verifiche_da_assegnazioni,
    verifica_spazio,
)
from services.services import V2Services
from ui.anteprima_hover import crea_anteprima, posiziona_anteprima
from ui.classes_tab import ClassesTab
from ui.costruttori_interfaccia import costruisci_pagine
from ui.disposizione_finestre import compatta_form
from ui.exercises_tab import ExercisesTab
from ui.facilitation_dialog import PersonalizzazioneVerificheDialog
from services.livelli import (
    gruppi_da_elementi,
    pianifica_verifiche_livelli_per_assegnazioni,
)
from ui.levels_position import LevelGroupWidget
from ui.ui_caricamento import carica_ui, w
from ui.widgets import (
    ElementoComposizioneRiga,
    EsercizioRiga,
    GroupBox,
    NamesSelector,
    NamesSelectorGenera,
    OutputSelector,
)


def area_scorrevole(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setObjectName("area")
    area.setWidgetResizable(True)
    area.setWidget(widget)
    return area


def conferma_spazio(parent: QWidget, verifiche: list, cfg: ConfigurazioneGenerazione) -> bool:
    _, messaggi, problemi = verifica_spazio(verifiche, cfg)
    testo = "\n".join(messaggi)
    if problemi:
        risposta = QMessageBox.question(
            parent,
            "Verifiche fuori pagina",
            "ATTENZIONE: una o più verifiche superano lo spazio della pagina.\n\n"
            + testo
            + "\n\nProcedere comunque alla generazione?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return risposta == QMessageBox.Yes
    return True


def convalida_conteggi(parent: QWidget, totale: int, semplificate: int) -> bool:
    """Impedisce che le semplificate superino il totale delle verifiche."""
    if totale < 1:
        QMessageBox.warning(
            parent, "Verifiche", "Il numero totale delle verifiche deve essere almeno 1."
        )
        return False
    if semplificate > totale:
        QMessageBox.warning(
            parent,
            "Verifiche semplificate",
            "Il numero di verifiche semplificate non può superare il numero "
            f"totale di verifiche ({totale}).",
        )
        return False
    return True


def chiedi_personalizzazione(
    parent: QWidget,
    assegnazioni: list[AssegnazioneVerifica],
    compositore: CompositoreVerifiche,
) -> dict[str, set[int]] | None:
    """Mostra un'unica finestra; None significa che l'utente ha annullato."""
    if not any(assegnazione.semplificata for assegnazione in assegnazioni):
        return {}
    if not compositore.elementi:
        raise ValueError("Impossibile personalizzare una composizione vuota.")
    dialogo = PersonalizzazioneVerificheDialog(parent, assegnazioni, compositore)
    if dialogo.exec() != QDialog.Accepted:
        return None
    return dialogo.personalizzazioni()


def esporta(
    parent: QWidget,
    services: V2Services,
    verifiche: list,
    cfg: ConfigurazioneGenerazione,
    assegnazioni: list[AssegnazioneVerifica] | None = None,
) -> None:
    output = services.cartella_output()
    valida, errore = services.valida_cartella_output()
    if not valida:
        raise ValueError(errore)
    pdfs = genera_pdf_verifiche(verifiche, cfg, output, False)
    html = salva_html_verifiche(verifiche, cfg, output)
    soluzioni = genera_file_soluzioni_html(
        verifiche, cfg.nome_verifica, output / f"soluzioni_{cfg.nome_verifica}.html"
    )
    creati = [*pdfs, html, soluzioni]
    facilitati = [
        assegnazione for assegnazione in (assegnazioni or [])
        if assegnazione.semplificata
    ]
    if facilitati:
        creati.append(
            genera_pdf_riepilogo(facilitati, output, services=services)
        )
    QMessageBox.information(
        parent,
        "Generazione completata",
        f"File creati in:\n{output}\n\n" + "\n".join(str(p) for p in creati),
    )


class GenerateTab(QWidget):
    # Punteggio iniziale delle nuove posizioni. Non è più selezionabile nella
    # libreria: il punteggio si modifica solo nella riga della composizione.
    PUNTI_INIZIALI = 2.0

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.compositore = CompositoreVerifiche()
        self.verifiche_generate: list = []
        self.ultime_assegnazioni: list[AssegnazioneVerifica] = []
        self.personalizzazioni_alunni: dict[str, set[int]] = {}
        self.ultima_anteprima = ""
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        carica_ui(self, "GenerateTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.exercise_list = w(self, "exercise_list", QListWidget)
        self.description = w(self, "description", QLabel)
        self.posizione_alternativa = w(self, "posizione_alternativa", QComboBox)
        self.composition = w(self, "composition", QListWidget)
        self.name = w(self, "name", QLineEdit)
        self.versions = w(self, "versions", QSpinBox)
        self.semplificate = w(self, "semplificate", QSpinBox)
        self.conteggio_classe = w(self, "conteggio_classe", QLabel)
        self.font_size = w(self, "font_size", QSpinBox)
        self.format = w(self, "format", QComboBox)
        self.font_family = w(self, "font_family", QComboBox)
        self.shuffle = w(self, "shuffle", QCheckBox)
        self.names = w(self, "names", NamesSelectorGenera)
        self.names.services = services
        self._righe_composizione: dict[int, ElementoComposizioneRiga] = {}

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        if self.format.count() == 0:
            self.format.addItems(["A4", "Letter", "Legal"])
        if self.font_family.count() == 0:
            self.font_family.addItems(["Arial", "Verdana", "Times"])
        self.exercise_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.exercise_list.clear()
        self.composition.clear()
        self.description.setText("Descrizione: -")
        self.posizione_alternativa.setToolTip("Posizione di destinazione di Aggiungi alternative")
        self.versions.setRange(0, 1000)
        self.versions.setValue(28)
        self.semplificate.setRange(0, 1000)
        self.semplificate.setValue(0)
        self.font_size.setRange(8, 72)
        self.font_size.setValue(20)

        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.generate)
        w(self, "svuota", QPushButton).clicked.connect(self.clear_composition)
        splitter = w(self, "splitter", QSplitter)
        # Il .ui usa lo SplitterProporzionale dell'originale: la quota 40/60
        # va impostata sul widget, non con setSizes() in pixel.
        if hasattr(splitter, "imposta_proporzioni"):
            splitter.imposta_proporzioni(40, 60)
        else:
            splitter.setSizes([400, 600])

        self._sincronizzazione_posizione = False
        self.composition.currentItemChanged.connect(
            self._seleziona_posizione_da_composizione
        )
        self.posizione_alternativa.currentIndexChanged.connect(
            self._seleziona_posizione_da_menu
        )

        self.materia.currentTextChanged.connect(self.update_libraries)
        self.library.currentTextChanged.connect(self.update_livelli)
        self.livello.currentIndexChanged.connect(self.update_exercises)
        self.exercise_list.itemSelectionChanged.connect(self.update_description)
        self.exercise_list.viewport().setMouseTracking(True)
        self.exercise_list.viewport().installEventFilter(self)
        self.exercise_list.itemEntered.connect(self.mostra_anteprima_esercizio)
        self.names.modalitaChanged.connect(self.sincronizza_con_classe)
        self.names.classeChanged.connect(self.sincronizza_con_classe)
        self.update_libraries()
        self.sincronizza_con_classe()
        self.refresh_composition()
        combo_compatte = (
            self.format,
            self.font_family,
            self.names.sorgente,
            self.names.classe,
            self.names.assegnazione,
        )
        politiche = {combo: combo.sizePolicy() for combo in combo_compatte}
        compatta_form(self)
        # compatta_form rende tutte le combo Ignored in orizzontale: le combo
        # compatte devono conservare la larghezza impostata nel file .ui.
        for combo, politica in politiche.items():
            combo.setSizePolicy(politica)

    def sincronizza_con_classe(self) -> None:
        """In modalità classe i conteggi sono automatici e non modificabili."""
        if self.names.modalita() == "classe":
            alunni = self.names.alunni()
            self.versions.setValue(len(alunni))
            self.semplificate.setValue(conta_alunni_facilitati(alunni, self.services))
            self.versions.setEnabled(False)
            self.semplificate.setEnabled(False)
            self.conteggio_classe.setText(
                f"Automatico dalla classe: {len(alunni)} alunni, "
                f"{self.semplificate.value()} verifiche semplificate"
            )
        else:
            self.versions.setEnabled(True)
            self.semplificate.setEnabled(True)
            self.conteggio_classe.setText("Inserimento manuale")

    def update_libraries(self) -> None:
        materia = self.materia.currentText()
        libs = [lib for lib in self.services.gestore.librerie if lib.materia == materia]
        self.library.blockSignals(True)
        try:
            self.library.clear()
            self.library.addItems([lib.nome for lib in libs])
        finally:
            self.library.blockSignals(False)
        self.update_livelli()

    def update_livelli(self) -> None:
        """Popola il selettore del livello con i dati già presenti nella libreria."""
        lib = next(
            (x for x in self.services.gestore.librerie if x.nome == self.library.currentText()),
            None,
        )
        self.livello.blockSignals(True)
        try:
            self.livello.clear()
            if lib is not None:
                for chiave, esercizi in lib.livelli.items():
                    etichetta = esercizi[0].etichetta_livello if esercizi else chiave
                    self.livello.addItem(str(etichetta), chiave)
        finally:
            self.livello.blockSignals(False)
        self.update_exercises()

    def _pulisci_righe_esercizi(self) -> None:
        """Rimuove le vecchie righe prima di ricaricare la libreria."""
        for indice in range(self.exercise_list.count()):
            elemento = self.exercise_list.item(indice)
            riga = self.exercise_list.itemWidget(elemento)
            if riga is not None:
                self.exercise_list.setItemWidget(elemento, None)
                riga.deleteLater()
        self.exercise_list.clear()

    def update_exercises(self) -> None:
        # Le righe referenziate dall'anteprima stanno per essere distrutte.
        self._chiudi_anteprima_hover()
        self._pulisci_righe_esercizi()
        lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
        if not lib:
            return
        chiave_livello = self.livello.currentData()
        esercizi = lib.livelli.get(chiave_livello, []) if chiave_livello is not None else []
        for esercizio in esercizi:
            # Il nome è disegnato da EsercizioRiga: se lo si mette anche
            # nell'item, il delegate della lista lo disegna una seconda volta
            # sotto il widget e le due scritte si sovrappongono.
            item = QListWidgetItem()
            item.setData(Qt.UserRole, esercizio)
            item.setSizeHint(QSize(10, 44))
            riga = EsercizioRiga()
            riga.impostaNome(esercizio.nome_visualizzato)
            riga.aggiungi.connect(partial(self._aggiungi_da_riga, item))
            riga.alternativa.connect(partial(self._aggiungi_alternativa_da_riga, item))
            riga.doppioClic.connect(partial(self._aggiungi_da_riga, item))
            riga.hover.connect(partial(self.mostra_anteprima_esercizio, item))
            self.exercise_list.addItem(item)
            self.exercise_list.setItemWidget(item, riga)

    def _seleziona_esercizio_da_riga(self, item: QListWidgetItem) -> None:
        self.exercise_list.clearSelection()
        item.setSelected(True)
        self.exercise_list.setCurrentItem(item)

    def _aggiungi_da_riga(self, item: QListWidgetItem) -> None:
        self._seleziona_esercizio_da_riga(item)
        self.add_exercise(False)

    def _aggiungi_alternativa_da_riga(self, item: QListWidgetItem) -> None:
        self._seleziona_esercizio_da_riga(item)
        if self._id_posizione_selezionata() is None and self.compositore.elementi:
            # Se la combo non è ancora stata popolata, la destinazione è
            # l'ultima posizione occupata, cioè quella inserita per prima.
            id_precedente = self.compositore.elementi[-1].id_posizione
            indice = self.posizione_alternativa.findData(id_precedente)
            if indice >= 0:
                self.posizione_alternativa.setCurrentIndex(indice)
        self.add_exercise(True)

    def update_description(self) -> None:
        items = self.exercise_list.selectedItems()
        if not items:
            self.description.setText("Descrizione: -")
            return
        exercise = items[0].data(Qt.UserRole)
        self.description.setText(
            f"Descrizione: {exercise.descrizione}\nPunteggio consigliato: {exercise.punteggio:g}"
            if hasattr(exercise, "punteggio")
            else f"Descrizione: {exercise.descrizione}"
        )

    def _id_posizione_selezionata(self) -> int | None:
        dato = self.posizione_alternativa.currentData()
        return int(dato) if dato is not None else None

    def _popola_menu_posizioni(self, preferito: int | None) -> None:
        """Elenca solo le posizioni occupate, mantenendo la selezione corrente."""
        self.posizione_alternativa.clear()
        for elemento in self.compositore.elementi:
            if elemento.candidati:
                self.posizione_alternativa.addItem(
                    f"Posizione {elemento.id_posizione}", elemento.id_posizione
                )
        indice = (
            self.posizione_alternativa.findData(preferito)
            if preferito is not None
            else -1
        )
        if indice < 0 and self.posizione_alternativa.count():
            indice = 0
        self.posizione_alternativa.setCurrentIndex(indice)

    def _seleziona_posizione_da_composizione(self, corrente, _precedente) -> None:
        if self._sincronizzazione_posizione or corrente is None:
            return
        id_posizione = corrente.data(Qt.UserRole)
        if id_posizione is None:
            return
        self._sincronizzazione_posizione = True
        try:
            indice = self.posizione_alternativa.findData(id_posizione)
            if indice >= 0:
                self.posizione_alternativa.setCurrentIndex(indice)
        finally:
            self._sincronizzazione_posizione = False

    def _seleziona_posizione_da_menu(self, _indice: int) -> None:
        if self._sincronizzazione_posizione:
            return
        id_posizione = self._id_posizione_selezionata()
        if id_posizione is None:
            return
        self._sincronizzazione_posizione = True
        try:
            for riga in range(self.composition.count()):
                if self.composition.item(riga).data(Qt.UserRole) == id_posizione:
                    self.composition.setCurrentRow(riga)
                    break
        finally:
            self._sincronizzazione_posizione = False

    def add_exercise(self, alternative: bool) -> None:
        selezionati = [item.data(Qt.UserRole) for item in self.exercise_list.selectedItems()]
        if not selezionati:
            QMessageBox.warning(self, "Composizione", "Seleziona almeno un esercizio.")
            return

        if alternative:
            id_destinazione = self._id_posizione_selezionata()
            elemento = next(
                (
                    elem for elem in self.compositore.elementi
                    if elem.id_posizione == id_destinazione
                ),
                None,
            )
            if elemento is None:
                QMessageBox.warning(
                    self,
                    "Composizione",
                    "Seleziona una posizione già occupata per aggiungere alternative.",
                )
                return
            for esercizio in selezionati:
                elemento.candidati.append(esercizio)
            self.refresh_composition(id_destinazione)
            return

        selezionati = selezionati[:1]
        elemento = self.compositore.aggiungi_posizione(
            selezionati, self.PUNTI_INIZIALI
        )
        self.refresh_composition(elemento.id_posizione)

    @staticmethod
    def _nome_breve_esercizio(esercizio) -> str:
        """Nome breve dell'esercizio, con fallback per dati senza nome."""
        nome = str(getattr(esercizio, "nome_visualizzato", "") or "").strip()
        if nome:
            return nome
        nome = str(getattr(esercizio, "libreria", "")).replace("_", " ").strip()
        return nome[:1].upper() + nome[1:] if nome else "Esercizio"

    @staticmethod
    def _numeri_esercizio(esercizio) -> tuple[str, str]:
        """Restituisce (livello, numero) dai metadati reali dell'esercizio."""
        livello = ""
        numero = getattr(esercizio, "numero", None)
        for valore in (
            getattr(esercizio, "etichetta_livello", ""),
            getattr(esercizio, "livello", ""),
        ):
            trovato = re.search(r"\d+", str(valore))
            if trovato:
                livello = trovato.group(0)
                break
        numero_testo = str(numero) if numero not in (None, "") else ""
        if not numero_testo:
            trovato = re.search(r"\d+", str(getattr(esercizio, "id_esercizio", "")))
            numero_testo = trovato.group(0) if trovato else "?"
        return livello or "?", numero_testo

    @classmethod
    def _etichetta_breve_esercizio(cls, esercizio) -> str:
        livello, numero = cls._numeri_esercizio(esercizio)
        return f"{cls._nome_breve_esercizio(esercizio)} ({livello},{numero})"

    @classmethod
    def _testo_posizione(cls, elemento) -> str:
        """Etichetta visibile: una riga per ciascuna alternativa."""
        if not elemento.candidati:
            return f"P{elemento.id_posizione}: [Vuota]"
        righe = [
            f"P{elemento.id_posizione}: "
            f"{cls._etichetta_breve_esercizio(elemento.candidati[0])}"
        ]
        righe.extend(
            f"  • {cls._etichetta_breve_esercizio(esercizio)}"
            for esercizio in elemento.candidati[1:]
        )
        if elemento.numero_estrazioni > 1:
            righe.append(f"  {elemento.numero_estrazioni} estrazioni")
        return "\n".join(righe)

    def refresh_composition(self, id_selezionato: int | None = None) -> None:
        preferito = (
            self._id_posizione_selezionata()
            if id_selezionato is None
            else id_selezionato
        )
        self._sincronizzazione_posizione = True
        try:
            self._righe_composizione.clear()
            self.composition.clear()
            for elemento in self.compositore.elementi:
                id_posizione = elemento.id_posizione
                # Il testo va solo nel widget: l'item resta senza testo per
                # evitare il doppio disegno (delegate + widget) sovrapposto.
                etichetta = self._testo_posizione(elemento)
                elemento_list = QListWidgetItem(self.composition)
                elemento_list.setData(Qt.UserRole, id_posizione)
                elemento_list.setSizeHint(QSize(10, 56))
                riga = ElementoComposizioneRiga()
                riga.impostaNome(etichetta)
                riga.altezzaCambiata.connect(
                    self._aggiorna_altezze_composizione
                )
                riga.impostaPunteggio(elemento.punteggio)
                riga.rimuovi.connect(partial(self.remove_position, id_posizione))
                riga.su.connect(partial(self.move_position, id_posizione, -1))
                riga.giu.connect(partial(self.move_position, id_posizione, 1))
                riga.punteggioCambiato.connect(
                    partial(self.imposta_punteggio, id_posizione)
                )
                self.composition.setItemWidget(elemento_list, riga)
                self._righe_composizione[id_posizione] = riga
            self._popola_menu_posizioni(preferito)
            attuale = self._id_posizione_selezionata()
            if attuale is not None:
                for riga in range(self.composition.count()):
                    if self.composition.item(riga).data(Qt.UserRole) == attuale:
                        self.composition.setCurrentRow(riga)
                        break
        finally:
            self._sincronizzazione_posizione = False
        self._aggiorna_altezze_composizione()

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._aggiorna_altezze_composizione()

    def _aggiorna_altezze_composizione(self) -> None:
        """Ricalcola le righe quando cambia la larghezza disponibile."""
        larghezza = max(self.composition.viewport().width() - 2, 220)
        for indice in range(self.composition.count()):
            elemento = self.composition.item(indice)
            riga = self.composition.itemWidget(elemento)
            if riga is None:
                continue
            dimensione = QSize(larghezza, riga.altezza_per_larghezza(larghezza))
            if elemento.sizeHint() != dimensione:
                elemento.setSizeHint(dimensione)

    def imposta_punteggio(self, id_posizione: int, valore: float) -> None:
        elemento = next(
            (
                elem for elem in self.compositore.elementi
                if elem.id_posizione == id_posizione
            ),
            None,
        )
        if elemento is None:
            return
        elemento.punteggio = float(valore)
        riga = self._righe_composizione.get(id_posizione)
        if riga is not None:
            riga.impostaNome(self._testo_posizione(elemento))

    def remove_position(self, id_posizione: int | None = None) -> None:
        if id_posizione is None:
            corrente = self.composition.currentItem()
            if corrente is None:
                return
            id_posizione = corrente.data(Qt.UserRole)
        if id_posizione is None:
            return
        self.compositore.rimuovi_posizione(int(id_posizione))
        self.refresh_composition()

    def move_position(self, id_posizione: int, delta: int) -> None:
        indice = next(
            (
                i for i, elem in enumerate(self.compositore.elementi)
                if elem.id_posizione == id_posizione
            ),
            None,
        )
        if indice is None:
            return
        destinazione = indice + delta
        if 0 <= destinazione < len(self.compositore.elementi):
            self.compositore.sposta_posizione(indice, destinazione)
            self.refresh_composition(id_posizione)
            self.composition.setCurrentRow(destinazione)

    def clear_composition(self) -> None:
        self.compositore.svuota()
        self.refresh_composition()

    def configuration(self) -> ConfigurazioneGenerazione:
        self.sincronizza_con_classe()
        return self.services.configurazione(
            nome_verifica=self.name.text().strip() or "verifica",
            numero_versioni=self.versions.value(),
            font_size=self.font_size.value(),
            formato_pagina=self.format.currentText(),
            mescola_esercizi=self.shuffle.isChecked(),
        )

    def assegnazioni(self) -> list[AssegnazioneVerifica]:
        return costruisci_assegnazioni(
            modalita=self.names.modalita(),
            alunni=self.names.alunni(),
            totale_manuale=self.versions.value(),
            numero_semplificate=self.semplificate.value(),
            tipo_assegnazione=self.names.modalita_assegnazione(),
            nomi_manuali=self.names.nomi(),
            services=self.services,
        )

    def genera_verifiche(self, cfg: ConfigurazioneGenerazione) -> list | None:
        assegnazioni = self.assegnazioni()
        if not convalida_conteggi(
            self, self.versions.value(), self.semplificate.value()
        ):
            return None
        if not assegnazioni:
            QMessageBox.warning(
                self, "Generazione", "Nessuna verifica da generare."
            )
            return None

        personalizzazioni = chiedi_personalizzazione(
            self, assegnazioni, self.compositore
        )
        if personalizzazioni is None:
            return None
        self.personalizzazioni_alunni = personalizzazioni

        verifiche = genera_verifiche_da_assegnazioni(
            self.compositore, cfg, assegnazioni, personalizzazioni, self.services,
            tipo_assegnazione=self.names.modalita_assegnazione(),
        )
        self.verifiche_generate = verifiche
        self.ultime_assegnazioni = assegnazioni
        return verifiche

    def _chiudi_anteprima_hover(self) -> None:
        # La finestra di anteprima è unica e viene riutilizzata: nasconderla
        # evita di distruggere il QWebEngineView durante la consegna degli
        # eventi Enter/Leave del mouse.
        if self._anteprima_hover is not None:
            try:
                self._anteprima_hover.hide()
            except RuntimeError:
                self._anteprima_hover = None
                self._anteprima_view = None
        self._anteprima_id = None

    def hideEvent(self, evento) -> None:  # noqa: N802
        # Cambiando pagina l'anteprima non deve restare sopra la nuova vista.
        self._chiudi_anteprima_hover()
        super().hideEvent(evento)

    def eventFilter(self, oggetto, evento) -> bool:
        # Durante la distruzione PySide6 può ricreare il wrapper Python senza
        # attributi: in quel caso non c'è più anteprima da chiudere.
        exercise_list = getattr(self, "exercise_list", None)
        if exercise_list is not None and not isValid(exercise_list):
            return False
        viewport = exercise_list.viewport() if exercise_list is not None else None
        if oggetto is viewport and evento.type() == QEvent.Leave:
            self._chiudi_anteprima_hover()
        return super().eventFilter(oggetto, evento)

    def mostra_anteprima_esercizio(self, item: QListWidgetItem) -> None:
        """Mostra l'esempio stabile al passaggio del mouse, senza modali."""
        esercizio = item.data(Qt.UserRole)
        if not isinstance(esercizio, InfoEsercizio):
            return
        identificativo = str(esercizio.id_esercizio)
        # itemEntered e l'event filter della riga possono segnalare lo stesso
        # ingresso: in quel caso non rifacciamo nulla.
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            return

        self.ultima_anteprima = genera_anteprima_esercizio(
            esercizio,
            self.PUNTI_INIZIALI,
            self.font_size.value(),
            mostra_punteggio=False,
        )

        # Una sola QWebEngineView per tutta la sessione: crearla e distruggerla
        # a ogni movimento del mouse provocava un crash nativo in Qt6Core.
        if (
            self._anteprima_hover is None
            or self._anteprima_view is None
            or not isValid(self._anteprima_hover)
        ):
            self._anteprima_hover, self._anteprima_view = crea_anteprima(self)
            self._anteprima_id = None

        if self._anteprima_id != identificativo:
            self._anteprima_view.setHtml(self.ultima_anteprima)
            self._anteprima_id = identificativo

        posiziona_anteprima(self._anteprima_hover, self.exercise_list)
        self._anteprima_hover.show()

    def generate_singles(self) -> None:
        try:
            from motore_esercizi import genera_raccolta_da_dati
            esercizi = self.compositore.genera_esercizi_singoli(1)
            percorso = genera_raccolta_da_dati(
                esercizi, self.font_size.value(), self.services.cartella_output(),
                f"{self.name.text()}_esercizi.html",
            )
            QMessageBox.information(self, "Generazione", f"File creato:\n{percorso}")
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))

    def generate(self) -> None:
        try:
            cfg = self.configuration()
            verifiche = self.genera_verifiche(cfg)
            if verifiche is None:
                return
            if not conferma_spazio(self, verifiche, cfg):
                return
            esporta(self, self.services, verifiche, cfg, self.ultime_assegnazioni)
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))


class LevelsTab(QWidget):
    """Generazione per livelli con selezione indipendente degli esercizi."""

    PUNTI_INIZIALI = 2.0

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.verifiche_generate: list = []
        self.ultime_assegnazioni: list[AssegnazioneVerifica] = []
        self.personalizzazioni_alunni: dict[str, set[int]] = {}
        # Stessa anteprima al passaggio del mouse usata dalle altre pagine.
        self.ultima_anteprima = ""
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        carica_ui(self, "LevelsTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.quantita = w(self, "quantita", QSpinBox)
        self.cartella = self.materia  # nome usato nelle istruzioni
        self.contenitore_posizioni = self.findChild(QLayout, "layout")
        self.name = w(self, "name", QLineEdit)
        self.versions = w(self, "versions", QSpinBox)
        self.semplificate = w(self, "semplificate", QSpinBox)
        self.conteggio_classe = w(self, "conteggio_classe", QLabel)
        self.font_size = w(self, "font_size", QSpinBox)
        self.font = self.font_size  # compatibilità con il vecchio attributo
        self.format = w(self, "format", QComboBox)
        # Selettore del carattere: presente come nella pagina «Genera verifiche»,
        # ma per ora senza collegamenti funzionali.
        self.font_family = w(self, "font_family", QComboBox)
        self.shuffle = w(self, "shuffle", QCheckBox)
        self.names = w(self, "names", NamesSelector)
        self.names.services = services

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        if self.format.count() == 0:
            self.format.addItems(["A4", "Letter", "Legal"])
        self.livello.clear()
        self.quantita.setRange(1, 1000)
        self.quantita.setValue(1)
        self.versions.setRange(0, 1000)
        self.versions.setValue(28)
        self.semplificate.setRange(0, 1000)
        self.semplificate.setValue(0)
        self.font_size.setRange(8, 72)
        self.font_size.setValue(20)
        self.contenitore_posizioni.setAlignment(Qt.AlignTop)
        self.contenitore_posizioni.setContentsMargins(4, 4, 4, 4)

        aggiungi = w(self, "aggiungi", QPushButton)
        aggiungi.setProperty("primary", True)
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.generate)
        splitter = w(self, "splitter", QSplitter)
        # Con il tema applicato la pagina «Genera verifiche» lascia circa il
        # 36% della larghezza alla colonna sinistra: usare la stessa quota fa
        # coincidere la posizione dei parametri.
        if hasattr(splitter, "imposta_proporzioni"):
            splitter.imposta_proporzioni(36, 64)
        else:
            splitter.setSizes([360, 640])

        self.posizioni: list[LevelGroupWidget] = []
        self.materia.currentTextChanged.connect(self._carica_librerie)
        self.library.currentTextChanged.connect(self._carica_livelli)
        aggiungi.clicked.connect(self.aggiungi_gruppo)
        self.names.modalitaChanged.connect(self.sincronizza_con_classe)
        self.names.classeChanged.connect(self.sincronizza_con_classe)
        self._carica_librerie()
        self.sincronizza_con_classe()
        combo_compatte = (
            self.format,
            self.font_family,
            self.names.sorgente,
            self.names.classe,
            self.names.assegnazione,
        )
        politiche = {combo: combo.sizePolicy() for combo in combo_compatte}
        compatta_form(self)
        # Come nella pagina «Genera verifiche», le combo compatte conservano
        # la larghezza impostata nel file .ui.
        for combo, politica in politiche.items():
            combo.setSizePolicy(politica)

    def _libreria_corrente(self):
        nome = self.library.currentText()
        return next(
            (
                lib for lib in self.services.gestore.librerie
                if lib.nome == nome and lib.materia == self.materia.currentText()
            ),
            None,
        )

    def _carica_librerie(self) -> None:
        materia = self.materia.currentText()
        nomi = sorted({
            lib.nome for lib in self.services.gestore.librerie
            if lib.materia == materia
        })
        self.library.blockSignals(True)
        self.library.clear()
        self.library.addItems(nomi)
        self.library.blockSignals(False)
        self._carica_livelli()

    def _carica_livelli(self) -> None:
        self.livello.clear()
        lib = self._libreria_corrente()
        if lib is None:
            return
        if lib.errore:
            self.livello.addItem(f"Libreria non caricabile: {lib.errore}", None)
            return
        disponibili = [
            (etichetta, esercizi)
            for etichetta, esercizi in lib.livelli.items()
            if esercizi
        ]
        if not disponibili:
            self.livello.addItem("Nessun livello con esercizi", None)
            return
        for etichetta, esercizi in disponibili:
            self.livello.addItem(etichetta, list(esercizi))

    def aggiungi_gruppo(self) -> None:
        lib = self._libreria_corrente()
        if lib is None:
            QMessageBox.warning(
                self, "Livelli", "La libreria selezionata non è caricabile."
            )
            return
        indice = self.livello.currentIndex()
        esercizi = self.livello.itemData(indice)
        livello = self.livello.currentText()
        if not isinstance(esercizi, list) or not esercizi:
            QMessageBox.warning(
                self, "Livelli", "Il livello selezionato non contiene esercizi."
            )
            return
        if any(
            widget.chiave_gruppo() == (
                self.materia.currentText().casefold(),
                lib.nome.casefold(),
                livello.casefold(),
            )
            for widget in self.posizioni
        ):
            QMessageBox.information(
                self, "Livelli",
                f"Il livello {lib.nome} / {livello} è già presente nella lista.",
            )
            return

        widget = LevelGroupWidget(
            self.materia.currentText(), lib.nome, livello,
            esercizi, self.quantita.value(), self,
        )
        widget.cestino.clicked.connect(
            lambda _checked=False, w=widget: self.rimuovi_gruppo(w)
        )
        self._collega_anteprima(widget)
        self.posizioni.append(widget)
        self.contenitore_posizioni.addWidget(widget)

    def rimuovi_gruppo(self, widget: LevelGroupWidget) -> None:
        if widget not in self.posizioni:
            return
        self._scollega_anteprima(widget)
        self.posizioni.remove(widget)
        self.contenitore_posizioni.removeWidget(widget)
        widget.hide()
        widget.deleteLater()

    # -------------------------------------------------------------- Anteprima

    def _collega_anteprima(self, widget: LevelGroupWidget) -> None:
        vista = widget.lista.viewport()
        vista.setMouseTracking(True)
        vista.installEventFilter(self)
        for pulsante in widget._pulsanti.values():
            pulsante.installEventFilter(self)

    def _scollega_anteprima(self, widget: LevelGroupWidget) -> None:
        if isValid(widget):
            widget.lista.viewport().removeEventFilter(self)
            for pulsante in widget._pulsanti.values():
                pulsante.removeEventFilter(self)
        self._chiudi_anteprima_hover()

    def _chiudi_anteprima_hover(self) -> None:
        # La finestra di anteprima è unica e viene riutilizzata: nasconderla
        # evita di distruggere il QWebEngineView durante la consegna degli
        # eventi Enter/Leave del mouse.
        if self._anteprima_hover is not None:
            try:
                self._anteprima_hover.hide()
            except RuntimeError:
                self._anteprima_hover = None
                self._anteprima_view = None
        self._anteprima_id = None

    def hideEvent(self, evento) -> None:  # noqa: N802
        # Cambiando pagina l'anteprima non deve restare sopra la nuova vista.
        self._chiudi_anteprima_hover()
        super().hideEvent(evento)

    def eventFilter(self, oggetto, evento) -> bool:
        if evento.type() == QEvent.Enter and isinstance(oggetto, QPushButton):
            esercizio = oggetto.property("esercizio")
            if isinstance(esercizio, InfoEsercizio):
                self.mostra_anteprima_esercizio(esercizio)
                return True
        if evento.type() == QEvent.Leave:
            for widget in getattr(self, "posizioni", ()):
                if not isValid(widget):
                    continue
                if oggetto is widget.lista.viewport():
                    self._chiudi_anteprima_hover()
                    break
                # Uscire da un pulsante verso un altro pulsante della stessa
                # lista non deve nascondere l'anteprima: la mostrerà il nuovo
                # Enter. Se invece il cursore non è più su alcun pulsante, la
                # anteprima sparisce subito.
                if isinstance(oggetto, QPushButton) and oggetto in widget._pulsanti.values():
                    if not self._cursore_su_pulsante():
                        self._chiudi_anteprima_hover()
                    break
        return super().eventFilter(oggetto, evento)

    def _cursore_su_pulsante(self) -> bool:
        posizione = QCursor.pos()
        for widget in getattr(self, "posizioni", ()):
            if not isValid(widget):
                continue
            for pulsante in widget._pulsanti.values():
                if isValid(pulsante) and pulsante.isVisible():
                    punto = pulsante.mapFromGlobal(posizione)
                    if pulsante.rect().contains(punto):
                        return True
        return False

    def mostra_anteprima_esercizio(self, esercizio: InfoEsercizio) -> None:
        """Mostra l'esempio stabile al passaggio del mouse, senza modali."""
        if not isinstance(esercizio, InfoEsercizio):
            return
        # Chiave univoca: in librerie diverse l'id «es1» si ripete, quindi
        # usarlo come identificativo mostrerebbe l'anteprima sbagliata.
        identificativo = str(esercizio.chiave_univoca)
        # L'event filter della lista e quello del pulsante possono segnalare
        # lo stesso ingresso: in quel caso non rifacciamo nulla.
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            return

        self.ultima_anteprima = genera_anteprima_esercizio(
            esercizio,
            self.PUNTI_INIZIALI,
            self.font_size.value(),
            mostra_punteggio=False,
        )

        # Una sola QWebEngineView per tutta la sessione: crearla e distruggerla
        # a ogni movimento del mouse provocava un crash nativo in Qt6Core.
        if (
            self._anteprima_hover is None
            or self._anteprima_view is None
            or not isValid(self._anteprima_hover)
        ):
            self._anteprima_hover, self._anteprima_view = crea_anteprima(self)
            self._anteprima_id = None

        if self._anteprima_id != identificativo:
            self._anteprima_view.setHtml(self.ultima_anteprima)
            self._anteprima_id = identificativo

        posiziona_anteprima(self._anteprima_hover, None)
        self._anteprima_hover.show()

    def sincronizza_con_classe(self) -> None:
        """In modalità classe i conteggi sono automatici e non modificabili."""
        if self.names.modalita() == "classe":
            alunni = self.names.alunni()
            self.versions.setValue(len(alunni))
            self.semplificate.setValue(conta_alunni_facilitati(alunni, self.services))
            self.versions.setEnabled(False)
            self.semplificate.setEnabled(False)
            self.conteggio_classe.setText(
                f"Automatico dalla classe: {len(alunni)} alunni, "
                f"{self.semplificate.value()} verifiche semplificate"
            )
        else:
            self.versions.setEnabled(True)
            self.semplificate.setEnabled(True)
            self.conteggio_classe.setText("Inserimento manuale")

    def configuration(self) -> ConfigurazioneGenerazione:
        self.sincronizza_con_classe()
        return self.services.configurazione(
            nome_verifica=self.name.text().strip() or "verifica_livelli",
            numero_versioni=self.versions.value(),
            font_size=self.font_size.value(),
            formato_pagina=self.format.currentText(),
            mescola_esercizi=self.shuffle.isChecked(),
        )

    def compositore(self) -> CompositoreVerifiche:
        compositore = CompositoreVerifiche()
        for widget in self.posizioni:
            widget.aggiungi_a_compositore(compositore)
        return compositore

    def assegnazioni(self) -> list[AssegnazioneVerifica]:
        return costruisci_assegnazioni(
            modalita=self.names.modalita(),
            alunni=self.names.alunni(),
            totale_manuale=self.versions.value(),
            numero_semplificate=self.semplificate.value(),
            tipo_assegnazione=self.names.modalita_assegnazione(),
            nomi_manuali=self.names.nomi(),
            services=self.services,
        )

    def _posizioni_per_verifica(
        self,
        assegnazioni: list[AssegnazioneVerifica],
        personalizzazioni: dict[str, set[int]],
        compositore: CompositoreVerifiche,
    ) -> list[set[int] | None]:
        valide = {elemento.id_posizione for elemento in compositore.elementi}
        risultato: list[set[int] | None] = []
        for assegnazione in assegnazioni:
            if not assegnazione.semplificata:
                risultato.append(None)
                continue
            scelte = personalizzazioni.get(assegnazione.chiave_personalizzazione)
            risultato.append(valide if scelte is None else set(scelte) & valide)
        return risultato

    def genera_verifiche(
        self,
        cfg: ConfigurazioneGenerazione,
        compositore: CompositoreVerifiche | None = None,
    ) -> list | None:
        if compositore is None:
            compositore = self.compositore()
        if not compositore.elementi:
            QMessageBox.warning(
                self, "Livelli", "Aggiungi almeno un livello con esercizi verdi."
            )
            return None

        assegnazioni = self.assegnazioni()
        if not convalida_conteggi(
            self, self.versions.value(), self.semplificate.value()
        ):
            return None
        if not assegnazioni:
            QMessageBox.warning(
                self, "Generazione", "Nessuna verifica da generare."
            )
            return None

        personalizzazioni = chiedi_personalizzazione(
            self, assegnazioni, compositore
        )
        if personalizzazioni is None:
            return None
        self.personalizzazioni_alunni = personalizzazioni

        gruppi = gruppi_da_elementi(compositore.elementi)
        posizioni_per_verifica = self._posizioni_per_verifica(
            assegnazioni, personalizzazioni, compositore
        )
        pianificazioni = pianifica_verifiche_livelli_per_assegnazioni(
            gruppi, posizioni_per_verifica, seed=cfg.seed
        )

        verifiche = genera_verifiche_da_assegnazioni(
            compositore, cfg, assegnazioni, personalizzazioni, self.services,
            tipo_assegnazione=self.names.modalita_assegnazione(),
            pianificazioni=pianificazioni,
        )
        self.verifiche_generate = verifiche
        self.ultime_assegnazioni = assegnazioni
        return verifiche

    def generate(self) -> None:
        try:
            errori = [
                f"{widget.title()}: {widget.errore()}"
                for widget in self.posizioni
                if widget.errore()
            ]
            if errori:
                QMessageBox.warning(self, "Livelli", "\n".join(errori))
                return
            cfg = self.configuration()
            verifiche = self.genera_verifiche(cfg)
            if verifiche is None:
                return
            if not conferma_spazio(self, verifiche, cfg):
                return
            esporta(self, self.services, verifiche, cfg, self.ultime_assegnazioni)
        except ValueError as exc:
            QMessageBox.warning(self, "Verifiche per livelli", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))

class TestLibraryTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "TestLibraryTab")
        self.library = w(self, "library", QComboBox)
        self.levels = w(self, "levels", QListWidget)
        self.variants = w(self, "variants", QSpinBox)
        self.levels.setSelectionMode(QAbstractItemView.MultiSelection)
        self.levels.clear()
        self.variants.setRange(1, 1000)
        self.variants.setValue(10)
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.generate)
        self.library.currentTextChanged.connect(self.update_levels)
        self.update_libraries()

    def update_libraries(self) -> None:
        self.library.clear()
        self.library.addItems(sorted({lib.nome for lib in self.services.gestore.librerie}))
        self.update_levels()

    def update_levels(self) -> None:
        lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
        self.levels.clear()
        if lib:
            for level, exercises in lib.livelli.items():
                self.levels.addItem(f"{level} ({len(exercises)} esercizi)")

    def generate(self) -> None:
        try:
            lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
            if not lib:
                raise ValueError("Nessuna libreria selezionata.")
            selezionati = {item.text().split(" (", 1)[0] for item in self.levels.selectedItems()}
            esercizi = []
            for level, items in lib.livelli.items():
                if not selezionati or level in selezionati:
                    esercizi.extend(items)
            generatori = {
                f"{lib.nome}_{es.id_esercizio}_{indice}": es.funzione
                for indice, es in enumerate(esercizi)
            }
            quantita = {nome: self.variants.value() for nome in generatori}
            from motore_esercizi import genera_esercizi
            percorso = genera_esercizi(
                generatori, quantita, 20, self.services.cartella_output(), f"test_{lib.nome}.html"
            )
            QMessageBox.information(self, "Test libreria", f"File creato:\n{percorso}")
        except Exception as exc:
            QMessageBox.critical(self, "Test libreria", str(exc))


class EditorDescrizioneMisure(QStyledItemDelegate):
    """Editor multiriga per le descrizioni delle misure.

    Mantiene la modifica in cella, ma impedisce che il testo lungo venga
    tagliato dal padding dei item o dall'editor predefinito a riga singola.
    """

    def createEditor(self, genitore, opzione, indice):  # noqa: N802
        editor = QPlainTextEdit(genitore)
        editor.setObjectName("editor")
        editor.setWordWrap(True)
        editor.setMinimumHeight(96)
        return editor

    def setEditorData(self, editor, indice) -> None:  # noqa: N802
        editor.setPlainText(str(indice.data(Qt.EditRole) or ""))

    def setModelData(self, editor, modello, indice) -> None:  # noqa: N802
        modello.setData(indice, editor.toPlainText(), Qt.EditRole)

    def updateEditorGeometry(self, editor, opzione, indice) -> None:  # noqa: N802
        rettangolo = opzione.rect
        rettangolo.setHeight(max(rettangolo.height(), 96))
        rettangolo.setWidth(max(rettangolo.width(), 320))
        editor.setGeometry(rettangolo)


class MeasuresTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "MeasuresTab")
        self.layout().setContentsMargins(12, 12, 12, 12)
        self.layout().setSpacing(8)
        w(self, "riga", QLayout).setSpacing(8)
        self.type = w(self, "type", QComboBox)
        self.table = w(self, "table", QTableWidget)
        if self.type.count() == 0:
            self.type.addItems(["compensative", "dispensative"])

        # Stessi vincoli geometrici di «Gestisci classi», applicati solo a
        # questa finestra: la tabella riceve lo spazio e dichiara un minimo.
        self.table.setHorizontalHeaderLabels(["Codice", "Nome", "Descrizione"])
        intestazione = self.table.horizontalHeader()
        intestazione.setMinimumSectionSize(110)
        intestazione.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        intestazione.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        intestazione.setSectionResizeMode(2, QHeaderView.Stretch)
        verticale = self.table.verticalHeader()
        verticale.setMinimumSectionSize(36)
        verticale.setDefaultSectionSize(72)
        self.table.setMinimumHeight(240)
        self.table.setWordWrap(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table.setRowCount(0)
        self.table.setItemDelegateForColumn(2, EditorDescrizioneMisure(self.table))

        w(self, "aggiungi", QPushButton).clicked.connect(self.add_measure)
        w(self, "rimuovi", QPushButton).clicked.connect(self.remove_measure)
        salva = w(self, "salva", QPushButton)
        salva.setProperty("primary", True)
        salva.clicked.connect(self.save)
        self.type.currentTextChanged.connect(self.reload)
        self.reload()

    def reload(self) -> None:
        catalogo = self.services.carica_misure()
        tipo = self.type.currentText()
        self.table.setRowCount(0)
        for codice, misura in catalogo[tipo].items():
            riga = self.table.rowCount()
            self.table.insertRow(riga)
            self.table.setRowHeight(riga, 72)
            for colonna, valore in enumerate((codice, misura["nome"], misura["descrizione"])):
                item = QTableWidgetItem(valore)
                if colonna:
                    item.setFlags(item.flags() | Qt.ItemIsEditable)
                allineamento = (
                    Qt.AlignHCenter if colonna == 0 else Qt.AlignLeft
                ) | Qt.AlignVCenter
                item.setTextAlignment(allineamento)
                item.setToolTip(valore)
                self.table.setItem(riga, colonna, item)

    def add_measure(self) -> None:
        try:
            catalogo = self.services.carica_misure()
            codice = self.services.nuovo_codice_misura(catalogo)
            tipo = self.type.currentText()
            catalogo[tipo][codice] = {"nome": "Nuova misura", "descrizione": ""}
            self.services.crea_backup("Aggiunta misura", [MISURE_FILE])
            self.services.salva_misure(catalogo)
            self.reload()
        except Exception as exc:
            QMessageBox.critical(self, "Misure", str(exc))

    def remove_measure(self) -> None:
        riga = self.table.currentRow()
        if riga < 0:
            return
        codice = self.table.item(riga, 0).text()
        catalogo = self.services.carica_misure()
        catalogo[self.type.currentText()].pop(codice, None)
        self.services.crea_backup("Eliminazione misura", [MISURE_FILE])
        self.services.salva_misure(catalogo)
        self.reload()

    def save(self) -> None:
        catalogo = self.services.carica_misure()
        tipo = self.type.currentText()
        aggiornato = {}
        for riga in range(self.table.rowCount()):
            codice = self.table.item(riga, 0).text().strip().upper()
            nome = self.table.item(riga, 1).text().strip()
            descrizione = self.table.item(riga, 2).text().strip()
            if codice:
                aggiornato[codice] = {"nome": nome, "descrizione": descrizione}
        catalogo[tipo] = aggiornato
        self.services.crea_backup("Modifica misure", [MISURE_FILE])
        self.services.salva_misure(catalogo)
        QMessageBox.information(self, "Misure", "Misure salvate.")


class LibrariesTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "LibrariesTab")
        self.folders = w(self, "folders", QListWidget)
        self.libraries = w(self, "libraries", QListWidget)
        self.context = w(self, "context", QPlainTextEdit)
        self.folders.clear()
        self.libraries.clear()
        self.context.clear()

        w(self, "aggiungi", QPushButton).clicked.connect(self.add_folder)
        w(self, "rimuovi", QPushButton).clicked.connect(self.remove_folder)
        w(self, "ricarica", QPushButton).clicked.connect(self.reload)
        w(self, "crea", QPushButton).clicked.connect(self.create_library)
        w(self, "genera_contesto", QPushButton).clicked.connect(self.generate_context)
        w(self, "splitter", QSplitter).setSizes([400, 700])
        self.reload()

    def reload(self) -> None:
        self.services.ricarica_librerie()
        self.folders.clear()
        for cartella in self.services.cartelle_esterne():
            self.folders.addItem(cartella["percorso"])
        self.libraries.clear()
        for lib in self.services.gestore.librerie:
            stato = "OK" if not lib.errore else lib.errore
            self.libraries.addItem(f"{lib.materia} / {lib.nome} - {stato}")

    def add_folder(self) -> None:
        cartella = QFileDialog.getExistingDirectory(self, "Seleziona cartella librerie")
        if not cartella:
            return
        try:
            self.services.aggiungi_cartella_estera(cartella)
            self.reload()
        except Exception as exc:
            QMessageBox.critical(self, "Cartelle librerie", str(exc))

    def remove_folder(self) -> None:
        item = self.folders.currentItem()
        if item:
            self.services.rimuovi_cartella_estera(item.text())
            self.reload()

    def create_library(self) -> None:
        dialogo = QDialog(self)
        dialogo.setObjectName("dialogo")
        dialogo.setWindowTitle("Crea libreria")
        form = QFormLayout(dialogo)
        form.setObjectName("form")
        materia = QComboBox()
        materia.setObjectName("materia")
        materia.addItems(["Matematica", "Fisica"])
        tipo = QComboBox()
        tipo.setObjectName("tipo")
        tipo.addItems(["Numeri casuali", "Numeri fissi"])
        nome = QLineEdit("NuovaLibreria")
        nome.setObjectName("nome")
        form.addRow("Materia", materia)
        form.addRow("Tipo", tipo)
        form.addRow("Nome", nome)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.setObjectName("box")
        box.accepted.connect(dialogo.accept)
        box.rejected.connect(dialogo.reject)
        form.addRow(box)
        if dialogo.exec() == QDialog.Accepted:
            safe = re.sub(r"[^A-Za-z0-9_]+", "_", nome.text().strip()) or "NuovaLibreria"
            percorso = LIBRERIE / materia.currentText() / tipo.currentText() / f"{safe}.vlib"
            percorso.parent.mkdir(parents=True, exist_ok=True)
            if not percorso.exists():
                percorso.write_text(
                    'LIBRERIA ' + safe + '\n'
                    '  NOME "' + nome.text().strip() + '"\n'
                    '  DESCRIZIONE "Nuova libreria matematica"\n'
                    '  VERSIONE 1\n'
                    '  METODI ESTERNI\n'
                    '  FINE METODI ESTERNI\n'
                    '  ESERCIZIO "Nuovo esercizio"\n'
                    '    DESCRIZIONE "Descrizione dell’esercizio"\n'
                    '    LIVELLO livellobase\n'
                    '    DATI\n'
                    '    FINE DATI\n'
                    '    CODICE\n'
                    'def genera(dati):\n'
                    '    return ["Calcola 1 + 1.", "Risultato: 2", "2"]\n'
                    'FINE CODICE\n'
                    '  FINE ESERCIZIO\n'
                    'FINE LIBRERIA\n',
                    encoding="utf-8",
                )
            self.reload()

    def generate_context(self) -> None:
        valide = [lib for lib in self.services.gestore.librerie if not lib.errore]
        self.context.setPlainText(genera_contesto_ai(ROOT, valide))


class ModifyTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "ModifyTab")
        self.files = w(self, "files", QListWidget)
        self.backups = w(self, "backups", QListWidget)
        self.editor = w(self, "editor", QPlainTextEdit)
        self.files.clear()
        self.backups.clear()

        w(self, "ricarica", QPushButton).clicked.connect(self.reload_files)
        w(self, "ripristina", QPushButton).clicked.connect(self.restore_backup)
        w(self, "crea", QPushButton).clicked.connect(self.create_backup)
        w(self, "apri", QPushButton).clicked.connect(self.load_file)
        w(self, "salva", QPushButton).clicked.connect(self.save_file)
        w(self, "valida", QPushButton).clicked.connect(self.validate_vlib)
        w(self, "splitter", QSplitter).setSizes([320, 700])
        self.reload_files()
        self.reload_backups()

    def reload_files(self) -> None:
        self.files.clear()
        candidati = []
        radice_librerie = ROOT / "Dati" / "Librerie"
        candidati += sorted(radice_librerie.rglob("*.vlib"))
        for percorso in candidati:
            if percorso.is_file():
                self.files.addItem(str(percorso))

    def reload_backups(self) -> None:
        self.backups.clear()
        for backup in self.services.backup_elenco():
            self.backups.addItem(
                f"{backup['percorso'].name} - {backup.get('descrizione', '')}"
            )

    def load_file(self) -> None:
        item = self.files.currentItem()
        if not item:
            return
        try:
            self.current_path = Path(item.text())
            self.editor.setPlainText(self.current_path.read_text(encoding="utf-8"))
        except Exception as exc:
            QMessageBox.critical(self, "Modifica generale", str(exc))

    def save_file(self) -> None:
        percorso = getattr(self, "current_path", None)
        if percorso is None:
            item = self.files.currentItem()
            percorso = Path(item.text()) if item else None
        if percorso is None:
            QMessageBox.warning(self, "Modifica generale", "Seleziona un file.")
            return
        try:
            backup = self.services.crea_backup("Modifica generale", [percorso])
            self.services.salva_testo(percorso, self.editor.toPlainText())
            self.reload_backups()
            QMessageBox.information(self, "Modifica generale", f"File salvato.\nBackup: {backup.name}")
        except Exception as exc:
            QMessageBox.critical(self, "Modifica generale", str(exc))

    def validate_vlib(self) -> None:
        try:
            from Configurazione.librerie_vlib import analizza_testo
            percorso = getattr(self, "current_path", Path("libreria.vlib"))
            analizza_testo(self.editor.toPlainText(), Path(percorso))
            QMessageBox.information(self, "Validazione", "Libreria VLB valida.")
        except Exception as exc:
            QMessageBox.critical(self, "Validazione VLB", str(exc))

    def create_backup(self) -> None:
        item = self.files.currentItem()
        if not item:
            QMessageBox.warning(self, "Backup", "Seleziona un file.")
            return
        backup = self.services.crea_backup("Backup manuale", [Path(item.text())])
        self.reload_backups()
        QMessageBox.information(self, "Backup", f"Backup creato:\n{backup}")

    def restore_backup(self) -> None:
        item = self.backups.currentItem()
        if not item:
            return
        nome = item.text().split(" - ", 1)[0]
        if QMessageBox.question(
            self, "Ripristina", f"Ripristinare il backup {nome}?",
            QMessageBox.Yes | QMessageBox.No,
        ) == QMessageBox.Yes:
            try:
                ripristinati = self.services.ripristina_backup(BACKUP_DIR / nome)
                QMessageBox.information(self, "Ripristino", "\n".join(ripristinati))
            except Exception as exc:
                QMessageBox.critical(self, "Ripristino", str(exc))


class MainWindow(FinestraProporzionale):
    def __init__(self, percorso_configurazione=CONFIG_PATH) -> None:
        super().__init__()
        self.setWindowTitle("Verifichissimo v2")
        self.configura_dimensioni(1320, 860, frazione=0.95)
        self.services = V2Services()

        carica_ui(self, "MainWindow")
        centrale = w(self, "centrale", QWidget)
        self.output = w(self, "output", OutputSelector)
        self.output.services = self.services
        self.output.aggiorna()
        self.output.controlla()

        self.nav = w(self, "navList", QListWidget)
        self.nav.clear()
        self.nav.setFixedWidth(160)
        self.interfaccia = costruisci_pagine(self.services)
        self.nav.addItems(list(self.interfaccia.voci))

        self.pages = w(self, "pages", QStackedWidget)
        while self.pages.count():
            vecchia = self.pages.widget(0)
            self.pages.removeWidget(vecchia)
            vecchia.deleteLater()
        for identificativo in self.interfaccia.ids:
            self.pages.addWidget(self.interfaccia.widgets[identificativo])
        self.generate_tab = self.interfaccia.istanze["genera_verifiche"]
        self.levels_tab = self.interfaccia.istanze["verifiche_per_livelli"]
        self.exercises_tab = self.interfaccia.istanze["genera_esercizi"]
        self.classes_tab = self.interfaccia.istanze["gestisci_classi"]
        riduci_vincoli_interni(self)
        configura_controlli_selezione(self)

        messaggio = (
            f"{len(self.services.gestore.librerie)} librerie caricate — "
            f"destinazione: {self.services.cartella_output()}"
        )
        if self.services.avvisi:
            messaggio += (
                f" — {len(self.services.avvisi)} avvisi: "
                + self.services.avvisi[0]
            )
        self.statusBar().showMessage(messaggio)

        # La disposizione grafica è un dato di configurazione, non di editor:
        # il programma legge direttamente il file prodotto dall'editor senza
        # importare alcun modulo di editor_grafico.
        configurazione, avvisi, _valido = carica_configurazione(
            percorso_configurazione
        )
        profilo = profilo_per_schermo(configurazione, self)
        configurazione["ultimo_profilo"] = profilo["id"]
        self.layout_engine = MotoreLayout(
            self,
            pages=self.pages,
            nav=self.nav,
            centrale=centrale,
            configurazione=configurazione,
        )
        self.layout_engine.avvisi.extend(avvisi)
        self.layout_engine.applica()
        if avvisi:
            self.statusBar().showMessage(f"{messaggio} — {avvisi[0]}")

        self.nav.currentRowChanged.connect(self._mostra_pagina)
        self.nav.setCurrentRow(0)
        self.adatta_dopo_configurazione()
        self.centra_finestra()
        self.installEventFilter(self)

    def _chiudi_anteprime(self) -> None:
        """Nasconde tutte le anteprime: nessuna deve sopravvivere alla pagina."""
        for pagina in (self.generate_tab, self.levels_tab, self.exercises_tab):
            pagina._chiudi_anteprima_hover()

    def eventFilter(self, oggetto, evento) -> bool:
        if oggetto is self and evento.type() in (
            QEvent.WindowDeactivate,
            QEvent.Hide,
        ):
            self._chiudi_anteprime()
        return super().eventFilter(oggetto, evento)

    def _mostra_pagina(self, indice: int) -> None:
        """Navigazione compatibile con il layout classico e con i dock."""
        self._chiudi_anteprime()
        motore = getattr(self, "layout_engine", None)
        if motore is not None and motore.modalita_dock:
            motore.mostra_pagina(indice)
        else:
            self.pages.setCurrentIndex(indice)

    def closeEvent(self, event) -> None:
        self._chiudi_anteprime()
        if self.classes_tab.ha_modifiche():
            risposta = QMessageBox.question(
                self,
                "Modifiche non salvate",
                "Le modifiche alle classi non sono state salvate. Cosa vuoi fare?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if risposta == QMessageBox.Cancel:
                event.ignore()
                return
            if risposta == QMessageBox.Save:
                if not self.classes_tab.salva_modifiche():
                    event.ignore()
                    return
            else:
                self.classes_tab.annulla_modifiche(silent=True)
        event.accept()
