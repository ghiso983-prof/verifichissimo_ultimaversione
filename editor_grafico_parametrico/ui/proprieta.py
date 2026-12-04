"""Pannello delle proprietà e dei parametri condivisi."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout,
    QWidget,
)

from core.geometria import Punto
from core.modello import (
    Documento, Oggetto, e_riferimento_ancoraggio, e_riferimento_parametro,
)

ETICHETTE = {
    "origine": "Origine",
    "lunghezza": "Lunghezza",
    "angolo": "Angolo (gradi)",
    "fine": "Estremità",
    "estremita_2": "Seconda estremità",
    "dimensione_punta": "Dimensione punta",
    "larghezza": "Larghezza",
    "altezza": "Altezza",
    "rotazione": "Rotazione (gradi)",
    "semiasse_x": "Semiasse X",
    "semiasse_y": "Semiasse Y",
    "lunghezza_asse_x": "Lunghezza asse x",
    "lunghezza_asse_y": "Lunghezza asse y",
    "etichetta_x": "Etichetta asse x",
    "etichetta_y": "Etichetta asse y",
    "t": "Posizione lungo l'elemento",
    "modalita": "Modalità",
    "massa_kg": "Massa (kg)",
    "angolo_sorgente_gradi": "Angolo sorgente (gradi)",
    "forze": "Mostra forze",
    "attrito": "Mostra attrito",
}


class PannelloProprieta(QWidget):
    segnaleModifica = Signal()
    segnaleSelezioneAncoraggio = Signal(str, str)

    def __init__(self, documento: Documento, parent: QWidget | None = None):
        super().__init__(parent)
        self.documento = documento
        self.oggetto: Oggetto | None = None
        self.ancoraggi: dict[str, Punto] = {}
        self._blocca = False

        radice = QVBoxLayout(self)
        radice.setContentsMargins(10, 10, 10, 10)
        radice.setSpacing(10)

        self.intestazione = QLabel("Nessun oggetto selezionato")
        self.intestazione.setStyleSheet("font-weight:600; font-size:11pt;")
        radice.addWidget(self.intestazione)

        self.form = QFormLayout()
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        radice.addLayout(self.form)

        self.gruppo_parametri = QGroupBox("Parametri condivisi")
        layout_parametri = QVBoxLayout(self.gruppo_parametri)
        self.lista_parametri = QListWidget()
        self.lista_parametri.itemDoubleClicked.connect(self._modifica_parametro)
        layout_parametri.addWidget(self.lista_parametri)
        riga_parametri = QHBoxLayout()
        aggiungi = QPushButton("Aggiungi parametro")
        aggiungi.clicked.connect(self._aggiungi_parametro)
        elimina = QPushButton("Elimina")
        elimina.clicked.connect(self._elimina_parametro)
        riga_parametri.addWidget(aggiungi)
        riga_parametri.addWidget(elimina)
        layout_parametri.addLayout(riga_parametri)
        radice.addWidget(self.gruppo_parametri)
        radice.addStretch(1)

    def imposta_oggetto(self, oggetto: Oggetto | None,
                        ancoraggi: dict[str, Punto] | None = None) -> None:
        self._blocca = True
        self.oggetto = oggetto
        self.ancoraggi = ancoraggi or {}
        while self.form.count():
            elemento = self.form.takeAt(0)
            widget = elemento.widget()
            if widget:
                widget.deleteLater()
            layout = elemento.layout()
            if layout:
                while layout.count():
                    figlio = layout.takeAt(0)
                    if figlio.widget():
                        figlio.widget().deleteLater()
        if oggetto is None:
            self.intestazione.setText("Nessun oggetto selezionato")
            self._blocca = False
            self.aggiorna_parametri()
            return
        self.intestazione.setText(f"{oggetto.nome or oggetto.tipo} — {oggetto.categoria}")
        self._aggiungi_riga("Identificativo", QLabel(oggetto.id))
        self._aggiungi_riga("Tipo", QLabel(oggetto.tipo))
        self._aggiungi_riga("Categoria", QLabel(oggetto.categoria))
        if oggetto.provenienza:
            origine = oggetto.provenienza.get("percorso", "")
            self._aggiungi_riga("Provenienza", QLabel(origine))
        nome = QLineEdit(oggetto.nome)
        nome.editingFinished.connect(lambda: self._cambia_nome(nome.text()))
        self._aggiungi_riga("Nome", nome)
        self._aggiungi_punto_rotazione(oggetto)
        for chiave, valore in oggetto.parametri.items():
            self._aggiungi_parametro_oggetto(oggetto, chiave, valore)
        self._blocca = False
        self.aggiorna_parametri()

    def _aggiungi_riga(self, etichetta: str, widget: QWidget) -> None:
        self.form.addRow(QLabel(etichetta), widget)

    def _cambia_nome(self, testo: str) -> None:
        if self._blocca or self.oggetto is None:
            return
        self.oggetto.nome = testo
        self.segnaleModifica.emit()

    def _aggiungi_punto_rotazione(self, oggetto: Oggetto) -> None:
        scelta = QComboBox()
        opzioni = ["centro"] + sorted(self.ancoraggi)
        corrente = oggetto.punto_rotazione if isinstance(oggetto.punto_rotazione, str) else "personalizzato"
        scelta.addItems(opzioni)
        if corrente in opzioni:
            scelta.setCurrentText(corrente)
        scelta.currentTextChanged.connect(self._cambia_rotazione)
        self._aggiungi_riga("Punto di rotazione", scelta)

    def _cambia_rotazione(self, testo: str) -> None:
        if self._blocca or self.oggetto is None:
            return
        self.oggetto.punto_rotazione = testo
        self.segnaleModifica.emit()

    def _aggiungi_parametro_oggetto(self, oggetto: Oggetto, chiave: str,
                                    valore: Any) -> None:
        if chiave in ("masse", "__tipo_geometrico__", "firma_sorgente",
                      "valori_default"):
            return
        etichetta = ETICHETTE.get(chiave, chiave)
        if e_riferimento_parametro(valore):
            scelta = QComboBox()
            nomi = sorted(self.documento.parametri)
            scelta.addItems(nomi)
            scelta.setCurrentText(str(valore.get("nome", "")))
            scelta.currentTextChanged.connect(
                lambda nome, k=chiave: self._cambia_riferimento_parametro(k, nome))
            self._aggiungi_riga(etichetta, scelta)
            return
        if e_riferimento_ancoraggio(valore):
            scelta = QComboBox()
            opzioni = [f"{o.id}.{a}" for o in self.documento.oggetti
                       for a in (self.ancoraggi if o.id == oggetto.id else
                                 self._ancoraggi_di(o))]
            opzioni += [f"{c.id}.{a}" for c in oggetto.componenti
                        for a in self._ancoraggi_di(c)]
            scelta.addItems(sorted(set(opzioni)))
            corrente = f"{valore.get('oggetto')}.{valore.get('ancoraggio')}"
            if corrente in opzioni:
                scelta.setCurrentText(corrente)
            scelta.currentTextChanged.connect(
                lambda testo, k=chiave: self._cambia_riferimento_ancoraggio(k, testo))
            self._aggiungi_riga(etichetta, scelta)
            return
        if isinstance(valore, Punto) or (isinstance(valore, dict) and
                                         "x" in valore and "y" in valore):
            punto = valore if isinstance(valore, Punto) else Punto.da_dato(valore)
            riga = QHBoxLayout()
            x = QDoubleSpinBox()
            y = QDoubleSpinBox()
            for spinbox, etichetta_coordinata in ((x, "x"), (y, "y")):
                spinbox.setRange(-100000.0, 100000.0)
                spinbox.setDecimals(3)
                spinbox.setPrefix(etichetta_coordinata + ": ")
            x.setValue(punto.x)
            y.setValue(punto.y)
            x.valueChanged.connect(lambda _v, k=chiave, yy=y: self._cambia_punto(k, yy.value(), None))
            y.valueChanged.connect(lambda _v, k=chiave, xx=x: self._cambia_punto(k, None, xx.value()))
            riga.addWidget(x)
            riga.addWidget(y)
            self.form.addRow(QLabel(etichetta), riga)
            return
        if isinstance(valore, bool):
            casella = QCheckBox()
            casella.setChecked(valore)
            casella.stateChanged.connect(
                lambda _stato, k=chiave, c=casella: self._cambia_valore(k, c.isChecked()))
            self._aggiungi_riga(etichetta, casella)
            return
        if isinstance(valore, (int, float)):
            spinbox = QDoubleSpinBox()
            spinbox.setRange(-100000.0, 100000.0)
            spinbox.setDecimals(3)
            spinbox.setValue(float(valore))
            spinbox.valueChanged.connect(
                lambda _v, k=chiave, s=spinbox: self._cambia_valore(k, s.value()))
            self._aggiungi_riga(etichetta, spinbox)
            return
        campo = QLineEdit(str(valore))
        campo.editingFinished.connect(
            lambda k=chiave, c=campo: self._cambia_valore(k, c.text()))
        self._aggiungi_riga(etichetta, campo)

    def _ancoraggi_di(self, oggetto: Oggetto) -> list[str]:
        if oggetto.tipo in ("vettore", "segmento", "rettangolo", "ellisse",
                            "sistema_riferimento"):
            return ["origine", "centro", "fine", "punto_medio", "personalizzato"]
        if oggetto.tipo == "composto":
            return ["centro"]
        return ["centro"]

    def _cambia_valore(self, chiave: str, valore: Any) -> None:
        if self._blocca or self.oggetto is None:
            return
        self.oggetto.parametri[chiave] = valore
        self.segnaleModifica.emit()

    def _cambia_punto(self, chiave: str, x: float | None, y: float | None) -> None:
        if self._blocca or self.oggetto is None:
            return
        corrente = self.oggetto.parametri.get(chiave, Punto(0.0, 0.0))
        punto = corrente if isinstance(corrente, Punto) else Punto.da_dato(corrente)
        self.oggetto.parametri[chiave] = Punto(
            punto.x if x is None else x, punto.y if y is None else y)
        self.segnaleModifica.emit()

    def _cambia_riferimento_parametro(self, chiave: str, nome: str) -> None:
        if self._blocca or self.oggetto is None or nome not in self.documento.parametri:
            return
        self.oggetto.parametri[chiave] = {"tipo": "parametro", "nome": nome}
        self.segnaleModifica.emit()

    def _cambia_riferimento_ancoraggio(self, chiave: str, testo: str) -> None:
        if self._blocca or self.oggetto is None or "." not in testo:
            return
        oggetto, ancora = testo.rsplit(".", 1)
        self.oggetto.parametri[chiave] = {
            "tipo": "ancoraggio", "oggetto": oggetto, "ancoraggio": ancora,
        }
        self.segnaleModifica.emit()

    def aggiorna_parametri(self) -> None:
        self.lista_parametri.clear()
        self.lista_parametri.addItems([
            f"{nome} = {parametro.espressione or parametro.valore}"
            for nome, parametro in sorted(self.documento.parametri.items())
        ])

    def _aggiungi_parametro(self) -> None:
        nome, accettato = QInputDialog.getText(
            self, "Nuovo parametro", "Nome del parametro:")
        if not accettato or not nome.strip():
            return
        if nome in self.documento.parametri:
            return
        self.documento.aggiungi_parametro(nome.strip(), 0.0)
        self.aggiorna_parametri()
        self.segnaleModifica.emit()

    def _elimina_parametro(self) -> None:
        elemento = self.lista_parametri.currentItem()
        if elemento is None:
            return
        nome = elemento.text().split(" = ", 1)[0]
        self.documento.parametri.pop(nome, None)
        self.aggiorna_parametri()
        self.segnaleModifica.emit()

    def _modifica_parametro(self, elemento) -> None:
        nome = elemento.text().split(" = ", 1)[0]
        parametro = self.documento.parametri.get(nome)
        if parametro is None:
            return
        testo, accettato = QInputDialog.getText(
            self, "Parametro condiviso", "Valore o espressione:",
            text=parametro.espressione or str(parametro.valore))
        if not accettato:
            return
        testo = testo.strip()
        if not testo:
            return
        try:
            valore = float(testo)
            parametro.espressione = None
            parametro.valore = valore
        except ValueError:
            parametro.espressione = testo
        self.aggiorna_parametri()
        self.segnaleModifica.emit()
