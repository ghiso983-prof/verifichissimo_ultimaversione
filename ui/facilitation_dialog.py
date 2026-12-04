"""Finestra unica di personalizzazione delle verifiche semplificate."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.modelli import AssegnazioneVerifica
from ui.ui_caricamento import carica_ui, w


class PersonalizzazioneVerificheDialog(QDialog):
    """Una sezione per verifica, una casella per posizione, scelte indipendenti."""

    def __init__(
        self,
        parent: QWidget,
        assegnazioni: list[AssegnazioneVerifica],
        compositore: CompositoreVerifiche,
    ) -> None:
        super().__init__(parent)
        self.assegnazioni = [
            assegnazione for assegnazione in assegnazioni
            if assegnazione.semplificata
        ]
        self.elementi = list(compositore.elementi)
        self.sezioni: dict[str, QGroupBox] = {}
        self.checks: dict[str, dict[int, QCheckBox]] = {}

        carica_ui(self, "PersonalizzazioneVerificheDialog")
        # La geometry iniziale non è serializzata nel .ui.
        self.resize(820, 660)
        self.setMinimumSize(520, 420)

        elenco = self.findChild(QVBoxLayout, "elenco")
        if elenco is None:
            raise KeyError("Layout elenco (QVBoxLayout) non trovato")
        # Il .ui contiene uno stretch segnaposto: lo elimina e lo ricrea in fondo.
        while elenco.count() and elenco.itemAt(elenco.count() - 1).spacerItem():
            elenco.takeAt(elenco.count() - 1)
        for assegnazione in self.assegnazioni:
            sezione = QGroupBox(self._titolo(assegnazione))
            sezione.setObjectName("sezione")
            disposizione = QVBoxLayout(sezione)
            disposizione.setObjectName("disposizione")
            checks: dict[int, QCheckBox] = {}
            for elemento in self.elementi:
                check = QCheckBox(elemento.etichetta)
                check.setObjectName("check")
                check.setChecked(True)
                check.setToolTip(
                    f"Posizione {elemento.id_posizione}: se disattivata, "
                    "nessuna alternativa di questa posizione viene generata."
                )
                checks[elemento.id_posizione] = check
                disposizione.addWidget(check)
            if not self.elementi:
                disposizione.addWidget(QLabel("Nessuna posizione disponibile."))
            self.sezioni[assegnazione.chiave_personalizzazione] = sezione
            self.checks[assegnazione.chiave_personalizzazione] = checks
            elenco.addWidget(sezione)
        elenco.addStretch(1)

        pulsanti = w(self, "pulsanti", QDialogButtonBox)
        conferma = w(self, "QPushButton_1", QPushButton)
        annulla = w(self, "QPushButton_2", QPushButton)
        conferma.setProperty("primary", True)
        annulla.setProperty("danger", True)
        pulsanti.addButton(conferma, QDialogButtonBox.AcceptRole)
        pulsanti.addButton(annulla, QDialogButtonBox.RejectRole)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)

    @staticmethod
    def _titolo(assegnazione: AssegnazioneVerifica) -> str:
        if assegnazione.nome:
            return (
                f"{assegnazione.nome} — verifica n. {assegnazione.numero_verifica}"
            )
        return f"Verifica semplificata {assegnazione.numero_verifica}"

    def personalizzazioni(self) -> dict[str, set[int]]:
        """Restituisce le posizioni attive per ogni singola verifica."""
        return {
            chiave: {
                posizione for posizione, check in checks.items()
                if check.isChecked()
            }
            for chiave, checks in self.checks.items()
        }


# Nome breve mantenuto per compatibilità con eventuali riferimenti esterni.
PersonalizzazioneDialog = PersonalizzazioneVerificheDialog
