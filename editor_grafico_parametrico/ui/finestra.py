"""Finestra principale dell'editor grafico parametrico."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QListWidget, QMainWindow, QMessageBox, QPushButton, QSplitter,
    QStatusBar, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.composti import (
    converti_generato_nativo, converti_nativo_generato, duplica, raggruppa,
)
from core.geometria import Punto
from core.importatori import importa_da_verifichissimo
from core.modello import (
    Documento, Oggetto, Parametro, Riferimento, Vincolo, nuovo_id,
)
from core.motore import MotoreParametrico
from core.primitive import (
    FABBRICHE_NATIVE, nuovo_ellisse, nuovo_rettangolo, nuovo_segmento,
    nuovo_sistema_riferimento, nuovo_vettore,
)
from core.serializzazione import (
    carica_documento, carica_libreria, salva_documento, salva_libreria,
)
from core.vincoli import tipi_vincolo_supportati

from .cronologia import Cronologia, esegui_con_annullamento
from .ponte import PonteEditor
from .proprieta import PannelloProprieta

RADICE_PROGETTO = Path(__file__).resolve().parent.parent
LIBRERIA = RADICE_PROGETTO / "Dati" / "libreria_generati.json"
VERIFICHISSIMO_PREDEFINITO = Path(
    r"C:\Users\ghiso\OneDrive\Documents\verifichissimo")


def documento_iniziale() -> Documento:
    documento = Documento("Disegno parametrico")
    documento.aggiungi_parametro("angolo_inclinazione", 25.0)
    documento.aggiungi_parametro("angolo_normale", espressione="angolo_inclinazione + 90")
    piano = nuovo_segmento(Punto(80.0, 280.0), 220.0, -25.0, "Piano inclinato")
    piano.parametri["angolo"] = {"tipo": "parametro", "nome": "angolo_inclinazione"}
    blocco = nuovo_rettangolo(Punto(190.0, 240.0), 70.0, 48.0, -25.0, "Blocco")
    blocco.parametri["rotazione"] = {"tipo": "parametro", "nome": "angolo_inclinazione"}
    normale = nuovo_vettore(Punto(190.0, 240.0), 90.0, 65.0, "Reazione normale")
    normale.parametri["angolo"] = {"tipo": "parametro", "nome": "angolo_normale"}
    normale.parametri["origine"] = {
        "tipo": "ancoraggio", "oggetto": blocco.id, "ancoraggio": "centro"}
    assi = nuovo_sistema_riferimento(Punto(60.0, 60.0), 90.0, 70.0, 0.0, "Assi")
    ellisse = nuovo_ellisse(Punto(360.0, 120.0), 65.0, 40.0, 15.0, "Ellisse")
    documento.oggetti = [piano, blocco, normale, assi, ellisse]
    return documento


class FinestraEditor(QMainWindow):
    def __init__(self, documento: Documento | None = None):
        super().__init__()
        self.documento = documento or documento_iniziale()
        self.motore = MotoreParametrico(self.documento)
        self.cronologia = Cronologia(self.documento)
        self.selezionato: str | None = None
        self.pending_ancora: dict[str, str] | None = None
        self.libreria: list[Oggetto] = []

        self.setWindowTitle("Editor grafico parametrico — Verifichissimo")
        self.resize(1280, 800)
        self.setStyleSheet(self._foglio_stile())
        self._costruisci_interfaccia()
        self._collega_segnali()
        self._carica_libreria()
        self._aggiorna_ora()

    # ------------------------------------------------------------------
    # Interfaccia
    # ------------------------------------------------------------------
    def _foglio_stile(self) -> str:
        return """
        QMainWindow, QWidget { background:#f5f7fa; color:#263238; font-size:10pt; }
        QToolBar { background:#ffffff; border:0; padding:4px; spacing:4px; }
        QToolBar QToolButton { padding:5px 8px; border-radius:4px; }
        QToolBar QToolButton:hover { background:#e3f2fd; }
        QTreeWidget, QListWidget { background:#ffffff; border:1px solid #d7dee7; border-radius:4px; }
        QGroupBox { border:1px solid #d7dee7; border-radius:4px; margin-top:8px; font-weight:600; }
        QGroupBox::title { subcontrol-origin:margin; left:8px; padding:0 4px; }
        QPushButton { padding:5px 9px; border:1px solid #90a4ae; border-radius:4px; background:#ffffff; }
        QPushButton:hover { background:#e3f2fd; }
        QDoubleSpinBox, QLineEdit, QComboBox { padding:3px; border:1px solid #b0bec5; border-radius:3px; background:#ffffff; }
        QStatusBar { background:#eceff1; }
        """

    def _costruisci_interfaccia(self) -> None:
        barra = QToolBar("Strumenti principali", self)
        barra.setMovable(False)
        self.addToolBar(barra)
        for testo, slot, scorciatoia in (
            ("Nuovo", self._nuovo, QKeySequence.New),
            ("Apri", self._apri, QKeySequence.Open),
            ("Salva", self._salva, QKeySequence.Save),
            ("Esporta HTML", self._esporta_html, None),
        ):
            azione = QAction(testo, self)
            azione.triggered.connect(slot)
            if scorciatoia:
                azione.setShortcut(scorciatoia)
            barra.addAction(azione)
        barra.addSeparator()
        self.azione_annulla = QAction("Annulla", self)
        self.azione_annulla.setShortcut(QKeySequence.Undo)
        self.azione_annulla.triggered.connect(self._annulla)
        barra.addAction(self.azione_annulla)
        self.azione_ripristina = QAction("Ripristina", self)
        self.azione_ripristina.setShortcut(QKeySequence.Redo)
        self.azione_ripristina.triggered.connect(self._ripristina)
        barra.addAction(self.azione_ripristina)

        menu = self.menuBar().addMenu("Modifica")
        for testo, slot in (
            ("Duplica oggetto", self._duplica),
            ("Raggruppa selezionati", self._raggruppa),
            ("Converti a generato", self._converti_generato),
            ("Converti a nativo", self._converti_nativo),
            ("Salva nella libreria", self._salva_nella_libreria),
            ("Importa da Verifichissimo", self._importa_da_verifichissimo),
        ):
            azione = QAction(testo, self)
            azione.triggered.connect(slot)
            menu.addAction(azione)

        self.libreria_widget = QTreeWidget()
        self.libreria_widget.setHeaderLabel("Libreria oggetti")
        self.libreria_widget.setMinimumWidth(210)
        self._popola_libreria_nativi()

        self.ponte = PonteEditor()
        self.canale = QWebChannel(self)
        self.canale.registerObject("editor", self.ponte)
        self.preview = QWebEngineView()
        pagina = self.preview.page()
        pagina.setWebChannel(self.canale)
        self._installa_qwebchannel(pagina)

        self.pannello_proprieta = PannelloProprieta(self.documento)

        self.lista_relazioni = QListWidget()
        riga_relazioni = QHBoxLayout()
        rimuovi_relazione = QPushButton("Rimuovi")
        rimuovi_relazione.clicked.connect(self._rimuovi_relazione)
        aggiungi_vincolo = QPushButton("Aggiungi vincolo")
        aggiungi_vincolo.clicked.connect(self._aggiungi_vincolo)
        riga_relazioni.addWidget(rimuovi_relazione)
        riga_relazioni.addWidget(aggiungi_vincolo)
        gruppo_relazioni = QGroupBox("Collegamenti e vincoli")
        layout_relazioni = QVBoxLayout(gruppo_relazioni)
        layout_relazioni.addWidget(self.lista_relazioni)
        layout_relazioni.addLayout(riga_relazioni)

        destro = QWidget()
        layout_destro = QVBoxLayout(destro)
        layout_destro.setContentsMargins(0, 0, 0, 0)
        layout_destro.addWidget(self.pannello_proprieta, 3)
        layout_destro.addWidget(gruppo_relazioni, 1)

        divisore = QSplitter(Qt.Horizontal)
        divisore.addWidget(self.libreria_widget)
        divisore.addWidget(self.preview)
        divisore.addWidget(destro)
        divisore.setStretchFactor(0, 1)
        divisore.setStretchFactor(1, 4)
        divisore.setStretchFactor(2, 2)
        self.setCentralWidget(divisore)

        self.stato = QStatusBar()
        self.etichetta_stato = QLabel("Pronto")
        self.stato.addWidget(self.etichetta_stato)
        self.setStatusBar(self.stato)

        self.timer_aggiornamento = QTimer(self)
        self.timer_aggiornamento.setSingleShot(True)
        self.timer_aggiornamento.setInterval(80)
        self.timer_aggiornamento.timeout.connect(self._aggiorna_ora)

    def _installa_qwebchannel(self, pagina) -> None:
        from PySide6.QtCore import QFile, QIODevice

        file_js = QFile(":/qtwebchannel/qwebchannel.js")
        if file_js.open(QIODevice.ReadOnly):
            sorgente = bytes(file_js.readAll()).decode("utf-8")
            file_js.close()
        else:
            sorgente = ""
        inizializzazione = """
        if (window.qt && window.qt.webChannelTransport) {
          new QWebChannel(window.qt.webChannelTransport, function (canale) {
            window.v8cad = canale.objects.editor;
          });
        }
        """
        script = QWebEngineScript()
        script.setName("v8cad-bridge")
        script.setSourceCode(sorgente + "\n" + inizializzazione)
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        pagina.profile().scripts().insert(script)

    def _popola_libreria_nativi(self) -> None:
        self.libreria_widget.clear()
        nativi = QTreeWidgetItem(["Oggetti nativi"])
        nativi.setFlags(Qt.ItemIsEnabled)
        for nome in FABBRICHE_NATIVE:
            figlio = QTreeWidgetItem([nome.replace("_", " ").title()])
            figlio.setData(0, Qt.UserRole, {"categoria": "nativo", "tipo": nome})
            nativi.addChild(figlio)
        generati = QTreeWidgetItem(["Oggetti generati"])
        generati.setFlags(Qt.ItemIsEnabled)
        for indice, oggetto in enumerate(self.libreria):
            figlio = QTreeWidgetItem([oggetto.nome or oggetto.tipo])
            figlio.setData(0, Qt.UserRole, {"categoria": "generato", "indice": indice})
            generati.addChild(figlio)
        self.libreria_widget.addTopLevelItem(nativi)
        self.libreria_widget.addTopLevelItem(generati)
        nativi.setExpanded(True)
        generati.setExpanded(True)

    def _collega_segnali(self) -> None:
        self.libreria_widget.itemDoubleClicked.connect(self._usa_libreria)
        self.ponte.oggettoSelezionato.connect(self._seleziona_per_id)
        self.ponte.ancoraggioSelezionato.connect(self._seleziona_ancoraggio)
        self.pannello_proprieta.segnaleModifica.connect(self._richiedi_aggiornamento)

    def _carica_libreria(self) -> None:
        if LIBRERIA.exists():
            try:
                _, self.libreria = carica_libreria(LIBRERIA)
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                self.etichetta_stato.setText(f"Libreria non caricata: {exc}")
        self._popola_libreria_nativi()

    # ------------------------------------------------------------------
    # Aggiornamento e selezione
    # ------------------------------------------------------------------
    def _richiedi_aggiornamento(self) -> None:
        self.timer_aggiornamento.start(80)

    def _aggiorna_ora(self) -> None:
        try:
            report = self.motore.aggiorna()
        except Exception as exc:  # noqa: BLE001 - errore visibile all'utente
            self.etichetta_stato.setText(f"Errore geometrico: {exc}")
            return
        if self.selezionato and self.documento.trova(self.selezionato) is None:
            self.selezionato = None
        oggetto = self.documento.trova(self.selezionato) if self.selezionato else None
        geometria = self.motore.geometrie.get(self.selezionato)
        html = self.motore.forma_html(self.selezionato, True, self.documento.nome)
        self.preview.setHtml(html)
        self.pannello_proprieta.imposta_oggetto(
            oggetto, geometria.ancoraggi if geometria else {})
        self._aggiorna_relazioni()
        self.azione_annulla.setEnabled(self.cronologia.puo_annullare)
        self.azione_ripristina.setEnabled(self.cronologia.puo_ripristinare)
        avvisi = len(report.avvisi)
        stato = (f"Oggetti: {len(self.documento.oggetti)} | "
                 f"parametri: {len(self.documento.parametri)} | "
                 f"collegamenti: {len(self.documento.tutti_collegamenti())} | "
                 f"avvisi: {avvisi}")
        if self.pending_ancora:
            stato += f" | ancoraggio di partenza: {self.pending_ancora['oggetto']}.{self.pending_ancora['ancora']}"
        self.etichetta_stato.setText(stato)

    def _aggiorna_relazioni(self) -> None:
        self.lista_relazioni.clear()
        if not self.selezionato:
            return
        oggetto = self.documento.trova(self.selezionato)
        if oggetto is None:
            return
        for collegamento in oggetto.collegamenti:
            self.lista_relazioni.addItem(
                f"Collegamento → {collegamento.destinazione.oggetto}.{collegamento.destinazione.ancoraggio}")
        for vincolo in oggetto.vincoli:
            destinazione = (f"{vincolo.destinazione.oggetto}.{vincolo.destinazione.ancoraggio}"
                            if vincolo.destinazione else "—")
            self.lista_relazioni.addItem(
                f"Vincolo {vincolo.tipo} → {destinazione} ({vincolo.valore})")

    @Slot(str)
    def _seleziona_per_id(self, identificativo: str) -> None:
        self.selezionato = identificativo
        self._aggiorna_ora()

    @Slot(str)
    def _seleziona_ancoraggio(self, dati: str) -> None:
        letto = json.loads(dati)
        riferimento = {"oggetto": letto["oggetto"], "ancora": letto["ancora"]}
        if self.pending_ancora is None:
            self.pending_ancora = riferimento
            self.etichetta_stato.setText(
                f"Partenza: {riferimento['oggetto']}.{riferimento['ancora']} — scegli l'ancoraggio di arrivo")
            return
        if (self.pending_ancora["oggetto"] == riferimento["oggetto"]
                and self.pending_ancora["ancora"] == riferimento["ancora"]):
            self.pending_ancora = None
            self._aggiorna_ora()
            return
        origine = self.pending_ancora
        self.pending_ancora = None
        oggetto = self.documento.trova(origine["oggetto"])
        if oggetto is None:
            self._aggiorna_ora()
            return

        def azione() -> None:
            from core.modello import Collegamento
            oggetto.collegamenti.append(Collegamento(
                Riferimento(origine["oggetto"], origine["ancora"]),
                Riferimento(riferimento["oggetto"], riferimento["ancora"]),
            ))

        esegui_con_annullamento(self.cronologia, azione)
        self.selezionato = origine["oggetto"]
        self._aggiorna_ora()

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------
    def _usa_libreria(self, elemento, _colonna: int) -> None:
        dati = elemento.data(0, Qt.UserRole) or {}
        if dati.get("categoria") == "nativo":
            tipo = str(dati["tipo"])
            offset = len(self.documento.oggetti) * 18
            posizione = Punto(90.0 + offset, 90.0 + offset)
            fabbrica = FABBRICHE_NATIVE[tipo]
            if tipo == "vettore":
                oggetto = fabbrica(posizione, 70.0, 0.0)
            elif tipo == "segmento":
                oggetto = fabbrica(posizione, 80.0, 0.0)
            elif tipo == "rettangolo":
                oggetto = fabbrica(posizione, 90.0, 60.0, 0.0)
            elif tipo == "ellisse":
                oggetto = fabbrica(posizione, 60.0, 40.0, 0.0)
            else:
                oggetto = fabbrica(posizione, 90.0, 70.0, 0.0)
        else:
            indice = int(dati["indice"])
            if indice >= len(self.libreria):
                return
            oggetto = self.libreria[indice].clona(nuovo=True)
        esegui_con_annullamento(
            self.cronologia, lambda: self.documento.oggetti.append(oggetto))
        self.selezionato = oggetto.id
        self._aggiorna_ora()

    def _nuovo(self) -> None:
        if self.documento.oggetti and QMessageBox.question(
                self, "Nuovo disegno", "Creare un nuovo disegno vuoto?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self.documento = Documento("Disegno parametrico")
        self.motore = MotoreParametrico(self.documento)
        self.cronologia = Cronologia(self.documento)
        self.pannello_proprieta.documento = self.documento
        self.selezionato = None
        self.pending_ancora = None
        self._aggiorna_ora()

    def _apri(self) -> None:
        percorso, _ = QFileDialog.getOpenFileName(
            self, "Apri disegno", str(RADICE_PROGETTO), "JSON (*.json)")
        if not percorso:
            return
        try:
            documento = carica_documento(percorso)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Caricamento", str(exc))
            return
        self.documento = documento
        self.motore = MotoreParametrico(documento)
        self.cronologia = Cronologia(documento)
        self.pannello_proprieta.documento = documento
        self.selezionato = None
        self._aggiorna_ora()

    def _salva(self) -> None:
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva disegno", str(RADICE_PROGETTO / "Disegni" / "disegno.json"),
            "JSON (*.json)")
        if not percorso:
            return
        salva_documento(self.documento, percorso)
        self.etichetta_stato.setText(f"Salvato: {percorso}")

    def _esporta_html(self) -> None:
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Esporta HTML", str(RADICE_PROGETTO / "Output" / "disegno.html"),
            "HTML (*.html)")
        if not percorso:
            return
        html = self.motore.forma_html(None, True, self.documento.nome)
        destinazione = Path(percorso)
        destinazione.parent.mkdir(parents=True, exist_ok=True)
        destinazione.write_text(html, encoding="utf-8")
        self.etichetta_stato.setText(f"HTML esportato: {percorso}")

    def _annulla(self) -> None:
        if self.cronologia.annulla():
            self.motore = MotoreParametrico(self.documento)
            self._aggiorna_ora()

    def _ripristina(self) -> None:
        if self.cronologia.ripristina():
            self.motore = MotoreParametrico(self.documento)
            self._aggiorna_ora()

    def _con_selezionato(self, azione) -> None:
        if not self.selezionato:
            self.etichetta_stato.setText("Selezionare prima un oggetto")
            return
        esegui_con_annullamento(self.cronologia, azione)
        self._aggiorna_ora()

    def _duplica(self) -> None:
        identificativo = self.selezionato
        if not identificativo:
            return

        def azione() -> None:
            copia = duplica(self.documento, identificativo)
            if copia:
                self.selezionato = copia.id

        self._con_selezionato(azione)

    def _raggruppa(self) -> None:
        if not self.selezionato:
            self.etichetta_stato.setText("Selezionare un oggetto da raggruppare con un altro")
            return
        testo, accettato = QInputDialog.getText(
            self, "Raggruppa", "Identificativo del secondo oggetto:")
        if not accettato or not testo.strip():
            return
        secondo = testo.strip()
        primo = self.selezionato

        def azione() -> None:
            composto = raggruppa(self.documento, [primo, secondo], "Oggetto composto")
            if composto:
                self.selezionato = composto.id
            else:
                self.etichetta_stato.setText("Raggruppamento non possibile")

        self._con_selezionato(azione)

    def _converti_generato(self) -> None:
        identificativo = self.selezionato
        if not identificativo:
            return

        def azione() -> None:
            esito = converti_nativo_generato(self.documento, identificativo)
            self.etichetta_stato.setText("; ".join(esito.avvisi) or "Convertito in generato")

        self._con_selezionato(azione)

    def _converti_nativo(self) -> None:
        identificativo = self.selezionato
        if not identificativo:
            return

        def azione() -> None:
            esito = converti_generato_nativo(self.documento, identificativo)
            self.etichetta_stato.setText("; ".join(esito.avvisi) or "Convertito in nativo")

        self._con_selezionato(azione)

    def _salva_nella_libreria(self) -> None:
        oggetto = self.documento.trova(self.selezionato) if self.selezionato else None
        if oggetto is None:
            return
        self.libreria.append(oggetto.clona(nuovo=True))
        salva_libreria(self.libreria, LIBRERIA)
        self._popola_libreria_nativi()
        self.etichetta_stato.setText(f"Salvato nella libreria: {oggetto.nome}")

    def _importa_da_verifichissimo(self) -> None:
        radice = QFileDialog.getExistingDirectory(
            self, "Cartella Verifichissimo", str(VERIFICHISSIMO_PREDEFINITO))
        if not radice:
            return

        def azione() -> None:
            esito = importa_da_verifichissimo(radice)
            for nome, (valore, espressione) in esito.parametri.items():
                if nome not in self.documento.parametri:
                    self.documento.aggiungi_parametro(nome, valore, espressione)
            self.documento.oggetti.extend(esito.oggetti)
            self.libreria.extend(o.clona(nuovo=True) for o in esito.oggetti)
            salva_libreria(self.libreria, LIBRERIA)
            self.etichetta_stato.setText(
                f"Importati {len(esito.oggetti)} oggetti da {len(esito.candidati)} candidati")

        esegui_con_annullamento(self.cronologia, azione)
        self._popola_libreria_nativi()
        self._aggiorna_ora()

    def _rimuovi_relazione(self) -> None:
        elemento = self.lista_relazioni.currentItem()
        oggetto = self.documento.trova(self.selezionato) if self.selezionato else None
        if elemento is None or oggetto is None:
            return
        testo = elemento.text()

        def azione() -> None:
            if testo.startswith("Collegamento"):
                oggetto.collegamenti = [c for c in oggetto.collegamenti
                                        if f"{c.destinazione.oggetto}.{c.destinazione.ancoraggio}" not in testo]
            elif testo.startswith("Vincolo"):
                oggetto.vincoli = [v for v in oggetto.vincoli if v.tipo not in testo]

        self._con_selezionato(azione)

    def _aggiungi_vincolo(self) -> None:
        oggetto = self.documento.trova(self.selezionato) if self.selezionato else None
        if oggetto is None:
            return
        tipi = tipi_vincolo_supportati()
        tipo, accettato = QInputDialog.getItem(
            self, "Nuovo vincolo", "Tipo di vincolo:", list(tipi), 0, False)
        if not accettato:
            return
        destinazione, accettato = QInputDialog.getText(
            self, "Nuovo vincolo", "Oggetto.ancoraggio di destinazione:")
        if not accettato or "." not in destinazione:
            return
        id_destinazione, ancora_destinazione = destinazione.rsplit(".", 1)
        valore_testo, accettato = QInputDialog.getText(
            self, "Nuovo vincolo", "Valore opzionale (distanza o angolo):", text="")
        valore = None
        if accettato and valore_testo.strip():
            try:
                valore = float(valore_testo)
            except ValueError:
                valore = valore_testo
        origine_ancora = "centro"
        geometria = self.motore.geometrie.get(oggetto.id)
        if geometria and geometria.ancoraggi:
            origine_ancora = sorted(geometria.ancoraggi)[0]

        def azione() -> None:
            oggetto.vincoli.append(Vincolo(
                tipo, Riferimento(oggetto.id, origine_ancora),
                Riferimento(id_destinazione, ancora_destinazione), valore))

        self._con_selezionato(azione)
