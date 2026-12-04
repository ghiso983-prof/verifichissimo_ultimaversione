"""Pagina «Genera esercizi»: ospita solo StudioEspressioni.

Le sezioni di raccolta/composizione PDF (ex A/B) sono state rimosse dalla UI
su richiesta: la pagina mostra esclusivamente lo Studio (C), che occupa tutto
lo spazio disponibile. La logica di generazione Studio resta nel modulo
`studio_espressioni` / `generatore grafico librerie.py`.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMessageBox, QVBoxLayout, QWidget

from services.services import V2Services

# Import lazy-friendly: il modulo carica il monolite storico.
try:
    from studio_espressioni import StudioEspressioniWidget
except Exception:  # pragma: no cover - dipende dall'ambiente GUI
    StudioEspressioniWidget = None  # type: ignore[assignment]


class ExercisesTab(QWidget):
    """Pagina «Genera esercizi»: solo StudioEspressioni (sezione C)."""

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.studio: StudioEspressioniWidget | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if StudioEspressioniWidget is None:
            avviso = QLabel(
                "Studio espressioni non disponibile (modulo non caricato).",
                self,
            )
            avviso.setWordWrap(True)
            layout.addWidget(avviso)
            return

        try:
            self.studio = StudioEspressioniWidget(self)
        except Exception as exc:
            avviso = QLabel("Studio espressioni non disponibile: " + str(exc), self)
            avviso.setWordWrap(True)
            layout.addWidget(avviso)
            self.studio = None
            return

        cartella = self.services.gestore.cartella_librerie / "Matematica"
        self.studio.imposta_cartella_librerie(cartella)
        self.studio.pannello_librerie.btn_salva_modifiche.clicked.connect(
            self._dopo_salvataggio_studio
        )
        layout.addWidget(self.studio, 1)

    def _dopo_salvataggio_studio(self) -> None:
        """Dopo il salvataggio VLIB ricarica il catalogo app e la lista Studio."""
        if self.studio is None:
            return
        try:
            self.services.ricarica_librerie()
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Librerie",
                "Libreria salvata, ma non è stato possibile ricaricare l'elenco:\n"
                + str(exc),
            )
        try:
            self.studio.pannello_librerie._ricarica_librerie_esistenti()
        except Exception:
            pass

    # Compatibilità: MainWindow chiama questo metodo quando cambia pagina.
    def _chiudi_anteprima_hover(self) -> None:
        return None



__all__ = ["ExercisesTab"]
