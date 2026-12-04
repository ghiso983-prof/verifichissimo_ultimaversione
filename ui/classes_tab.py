from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.ordinamento import indici_ordinati_alunni
from services.services import V2Services
from ui.ui_caricamento import carica_ui, w

TIPOLOGIE = ["NO", "DSA", "PDP", "DSA/PDP", "BES", "PEI"]


class MeasuresDialog(QDialog):
    """Finestra autonoma per selezionare le misure di un alunno."""

    def __init__(
        self,
        parent: QWidget,
        services: V2Services,
        alunno: dict,
        catalogo: dict,
    ) -> None:
        super().__init__(parent)
        self.services = services
        self.catalogo = catalogo
        self.originale = copy.deepcopy(alunno)
        carica_ui(self, "MeasuresDialog")
        self.setWindowTitle(f"Misure — {alunno.get('cognome', '')} {alunno.get('nome', '')}".strip())
        self.resize(620, 700)

        self.checks: dict[str, dict[str, QCheckBox]] = {"compensative": {}, "dispensative": {}}
        elenchi = self.findChildren(QVBoxLayout, "elenco")
        if len(elenchi) != 2:
            raise KeyError(f"MeasuresDialog: attesi 2 layout 'elenco', trovati {len(elenchi)}")
        for tipo, elenco in zip(("compensative", "dispensative"), elenchi):
            # Il .ui contiene soltanto lo spacer iniziale: si ricostruiscono le
            # righe come nel codice originale, senza dati serializzati residui.
            while elenco.count():
                elemento = elenco.takeAt(0)
                riga_serializzata = elemento.widget()
                if riga_serializzata is not None:
                    riga_serializzata.deleteLater()
            for codice, misura in catalogo[tipo].items():
                riga = QWidget()
                riga.setObjectName("riga")
                disposizione = QHBoxLayout(riga)
                disposizione.setObjectName("disposizione")
                disposizione.setContentsMargins(0, 0, 0, 0)
                check = QCheckBox(codice)
                check.setObjectName("check")
                check.setChecked(codice in (alunno.get(tipo, []) or []))
                descrizione = QLabel(
                    f"{misura.get('nome', '')}: {misura.get('descrizione', '')}"
                )
                descrizione.setObjectName("descrizione")
                descrizione.setWordWrap(True)
                disposizione.addWidget(check)
                disposizione.addWidget(descrizione, 1)
                self.checks[tipo][codice] = check
                elenco.addWidget(riga)
            elenco.addStretch(1)

        # Le proprietà dinamiche dei pulsanti non sono serializzate.
        salva = w(self, "salva", QPushButton)
        salva.setProperty("primary", True)
        annulla = w(self, "annulla", QPushButton)
        annulla.setProperty("danger", True)
        salva.clicked.connect(self.accept)
        annulla.clicked.connect(self.reject)

        # I fattori di stretch delle due aree non sono persistiti nel .ui.
        root = self.layout()
        for area in self.findChildren(QScrollArea, "area"):
            root.setStretch(root.indexOf(area), 1)

    def applica(self, alunno: dict) -> None:
        for tipo in ("compensative", "dispensative"):
            alunno[tipo] = [
                codice for codice, check in self.checks[tipo].items() if check.isChecked()
            ]


class ClassesTab(QWidget):
    """Gestione grafica di classi, alunni, tipologie e misure."""

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.classe_corrente: dict | None = None
        self.percorso_corrente: Path | None = None
        self.iniziale: dict | None = None
        self.lavoro: dict | None = None
        self._righe_alunni: list[int] = []

        carica_ui(self, "ClassesTab")
        self.classi = w(self, "classi", QComboBox)
        self.tabella = w(self, "tabella", QTableWidget)

        # Il .ui conserva una classe e 20 righe di esempio: si riparte da dati vuoti.
        self.classi.clear()
        for dato in services.classi():
            self.classi.addItem(str(dato.get("nome", Path(dato["percorso"]).stem)), dato)

        self.tabella.setHorizontalHeaderLabels([
            "Cognome", "Nome", "Tipologia", "Misure (sigle)", "Azioni"
        ])
        self.tabella.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabella.horizontalHeader().setMinimumSectionSize(110)
        self.tabella.verticalHeader().setMinimumSectionSize(36)
        self.tabella.verticalHeader().setDefaultSectionSize(44)
        self.tabella.setMinimumHeight(240)
        self.tabella.setRowCount(0)
        self.tabella.itemChanged.connect(self._modificato)

        # Le proprietà dinamiche dei pulsanti non sono serializzate.
        salva = w(self, "salva", QPushButton)
        salva.setProperty("primary", True)
        annulla = w(self, "annulla", QPushButton)
        annulla.setProperty("danger", True)
        w(self, "aggiungi", QPushButton).clicked.connect(self.aggiungi_alunno)
        w(self, "rimuovi", QPushButton).clicked.connect(self.rimuovi_alunno)
        salva.clicked.connect(self.salva_modifiche)
        annulla.clicked.connect(self.annulla_modifiche)

        # Il fattore di stretch della tabella non è persistito nel .ui.
        root = self.layout()
        root.setStretch(root.indexOf(self.tabella), 1)

        self.classi.currentIndexChanged.connect(self.carica_classe)
        if self.classi.count():
            self.carica_classe(0)

    # ------------------------------------------------------------------
    def ha_modifiche(self) -> bool:
        return self.lavoro is not None and self.lavoro != self.iniziale

    def carica_classe(self, _indice: int | None = None) -> None:
        if self.ha_modifiche():
            risposta = QMessageBox.question(
                self,
                "Modifiche non salvate",
                "Ci sono modifiche non salvate. Cosa vuoi fare?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if risposta == QMessageBox.Save:
                if not self.salva_modifiche():
                    return
            elif risposta == QMessageBox.Discard:
                self.annulla_modifiche(silent=True)
            else:
                return
        dato = self.classi.currentData()
        if not dato:
            self.tabella.setRowCount(0)
            return
        self.percorso_corrente = Path(dato["percorso"])
        self.classe_corrente = self.services.classe(self.percorso_corrente)
        self.iniziale = self.services.copia_classe(self.classe_corrente)
        self.lavoro = copy.deepcopy(self.iniziale)
        self._popola_tabella()

    def _indice_alunno(self, riga: int) -> int | None:
        """Riga visualizzata -> posizione nei dati originali della classe."""
        if 0 <= riga < len(self._righe_alunni):
            return self._righe_alunni[riga]
        return None

    def _popola_tabella(self) -> None:
        self.tabella.blockSignals(True)
        self.tabella.setRowCount(0)
        self._righe_alunni = []
        alunni = self.lavoro.get("alunni", []) or []
        for indice_originale in indici_ordinati_alunni(alunni):
            alunno = alunni[indice_originale]
            riga = self.tabella.rowCount()
            self.tabella.insertRow(riga)
            self.tabella.setRowHeight(riga, 44)
            self._righe_alunni.append(indice_originale)
            self.tabella.setItem(riga, 0, QTableWidgetItem(str(alunno.get("cognome", ""))))
            self.tabella.setItem(riga, 1, QTableWidgetItem(str(alunno.get("nome", ""))))
            tipo = QComboBox()
            tipo.setObjectName("tipo")
            tipo.addItems(TIPOLOGIE)
            tipo.setMinimumHeight(36)
            tipo.setToolTip("Tipologia BES/DSA/PDP/PEI dell'alunno")
            tipo.setCurrentText(self.services.normalizza_categoria(alunno.get("categoria", "NO")))
            tipo.currentTextChanged.connect(lambda valore, r=riga: self._cambia_tipologia(r, valore))
            self.tabella.setCellWidget(riga, 2, tipo)
            sigle = self.services.sigle_misura(alunno.get("compensative", []) + alunno.get("dispensative", []))
            item = QTableWidgetItem(sigle)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.tabella.setItem(riga, 3, item)
            modifica = QPushButton("Modifica")
            modifica.setObjectName("modifica")
            modifica.clicked.connect(lambda _checked=False, r=riga: self.modifica_misure(r))
            self.tabella.setCellWidget(riga, 4, modifica)
            self._aggiorna_riga(riga)
        self.tabella.blockSignals(False)

    def _aggiorna_riga(self, riga: int) -> None:
        indice = self._indice_alunno(riga)
        if indice is None or self.lavoro is None:
            return
        alunno = self.lavoro["alunni"][indice]
        tipo = self.tabella.cellWidget(riga, 2)
        if isinstance(tipo, QComboBox):
            attivo = tipo.currentText() != "NO"
            tipo.setEnabled(True)
            pulsante = self.tabella.cellWidget(riga, 4)
            if isinstance(pulsante, QPushButton):
                pulsante.setEnabled(attivo)
                pulsante.setVisible(attivo)
            sigle = self.services.sigle_misura(
                alunno.get("compensative", []) + alunno.get("dispensative", [])
            ) if attivo else ""
            self.tabella.item(riga, 3).setText(sigle)

    def _modificato(self, item: QTableWidgetItem) -> None:
        if self.lavoro is None or item.column() not in (0, 1):
            return
        indice = self._indice_alunno(item.row())
        if indice is None:
            return
        chiave = "nome" if item.column() == 1 else "cognome"
        self.lavoro["alunni"][indice][chiave] = item.text()

    def _cambia_tipologia(self, riga: int, valore: str) -> None:
        indice = self._indice_alunno(riga)
        if indice is None or self.lavoro is None:
            return
        # Le misure restano memorizzate anche quando la tipologia torna a NO.
        self.lavoro["alunni"][indice]["categoria"] = valore
        self._aggiorna_riga(riga)

    def aggiungi_alunno(self) -> None:
        if self.lavoro is None:
            return
        self.lavoro.setdefault("alunni", []).append({
            "nome": "Nuovo", "cognome": "Alunno", "categoria": "NO",
            "compensative": [], "dispensative": [],
        })
        self._popola_tabella()

    def rimuovi_alunno(self) -> None:
        riga = self.tabella.currentRow()
        indice = self._indice_alunno(riga)
        if self.lavoro is None or indice is None:
            QMessageBox.warning(self, "Alunni", "Seleziona un alunno.")
            return
        self.lavoro["alunni"].pop(indice)
        self._popola_tabella()

    def modifica_misure(self, riga: int) -> None:
        indice = self._indice_alunno(riga)
        if indice is None or self.lavoro is None:
            return
        alunno = self.lavoro["alunni"][indice]
        dialogo = MeasuresDialog(self, self.services, alunno, self.services.carica_misure())
        if dialogo.exec() == QDialog.Accepted:
            dialogo.applica(alunno)
            self._popola_tabella()

    def salva_modifiche(self) -> bool:
        if not self.ha_modifiche() or self.percorso_corrente is None:
            return True
        for alunno in self.lavoro.get("alunni", []):
            if not str(alunno.get("nome", "")).strip() or not str(alunno.get("cognome", "")).strip():
                QMessageBox.warning(self, "Classi", "Ogni alunno deve avere nome e cognome.")
                return False
            alunno["categoria"] = self.services.normalizza_categoria(alunno.get("categoria", "NO"))
        try:
            self.services.crea_backup("Modifica classe", [self.percorso_corrente])
            self.services.salva_classe(self.percorso_corrente, self.lavoro)
        except Exception as exc:
            QMessageBox.critical(self, "Classi", f"Salvataggio non riuscito:\n{exc}")
            return False
        self.iniziale = copy.deepcopy(self.lavoro)
        return True

    def annulla_modifiche(self, silent: bool = False) -> None:
        if self.iniziale is not None:
            self.lavoro = copy.deepcopy(self.iniziale)
            self._popola_tabella()
        if not silent and self.lavoro is not None:
            QMessageBox.information(self, "Classi", "Stato iniziale ripristinato.")
