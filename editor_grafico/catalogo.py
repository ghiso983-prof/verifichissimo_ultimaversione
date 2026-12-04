"""Catalogo di sola lettura mostrato dall'editor grafico.

Non chiama generatori di esercizi/verifiche e non apre PDF: mostra solo
metadati già caricati dai servizi reali.
"""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.ui_caricamento import carica_ui, w


class CatalogoDatiSolaLettura(QWidget):
    def __init__(self, services=None, parent=None) -> None:
        if isinstance(services, QWidget):
            services, parent = None, services
        super().__init__(parent)
        self.setObjectName("catalogo_dati_sola_lettura")
        self.services = services
        carica_ui(self, "CatalogoDatiSolaLettura")
        self.setObjectName("catalogo_dati_sola_lettura")
        self.riepilogo = w(self, "riepilogo", QLabel)
        self.albero = w(self, "albero", QTreeWidget)
        self.dettagli = w(self, "dettagli_catalogo", QTextBrowser)
        self.layout().setStretch(1, 2)
        self.layout().setStretch(2, 1)
        self.albero.currentItemChanged.connect(self._mostra_dettagli)
        if self.services is not None:
            self._popola()

    def _aggiungi(self, genitore, testo, dati=None):
        voce = QTreeWidgetItem([testo])
        voce.setData(0, Qt.UserRole, dati)
        if genitore is None:
            self.albero.addTopLevelItem(voce)
        else:
            genitore.addChild(voce)
        return voce

    def _popola(self) -> None:
        self.albero.clear()
        librerie = list(getattr(self.services.gestore, "librerie", []))
        classi = list(self.services.classi())
        misure = self.services.carica_misure()
        self.riepilogo.setText(
            f"{len(librerie)} librerie — {len(classi)} classi — "
            f"{len(misure['compensative'])} misure compensative — "
            f"{len(misure['dispensative'])} misure dispensative. "
            "Nessun GENERATORE di verifiche/esercizi/PDF viene eseguito."
        )

        nodo_librerie = self._aggiungi(None, f"Librerie ({len(librerie)})")
        for lib in librerie:
            figlio = self._aggiungi(
                nodo_librerie,
                f"{lib.materia} — {lib.nome} ({lib.totale_esercizi} esercizi)",
                ("libreria", lib),
            )
            for livello, esercizi in sorted(lib.livelli.items()):
                self._aggiungi(
                    figlio,
                    f"{livello} ({len(esercizi)} esercizi)",
                    ("livello", livello, lib),
                )

        nodo_classi = self._aggiungi(None, f"Classi ({len(classi)})")
        for dato in classi:
            alunni = dato.get("alunni", []) or []
            self._aggiungi(
                nodo_classi,
                f"{dato.get('nome', Path(dato['percorso']).stem)} ({len(alunni)} alunni)",
                ("classe", dato),
            )

        for tipo, titolo in (("compensative", "Misure compensative"),
                             ("dispensative", "Misure dispensative")):
            nodo = self._aggiungi(None, f"{titolo} ({len(misure[tipo])})")
            for codice, misura in sorted(misure[tipo].items()):
                self._aggiungi(
                    nodo,
                    f"{codice} — {misura.get('nome', '')}",
                    ("misura", tipo, codice, misura),
                )

        if self.albero.topLevelItemCount():
            self.albero.setCurrentItem(self.albero.topLevelItem(0))

    def _mostra_dettagli(self, corrente, _precedente) -> None:
        if corrente is None:
            self.dettagli.setHtml("<p>Seleziona una risorsa per i dettagli.</p>")
            return
        dati = corrente.data(0, Qt.UserRole)
        if dati is None:
            self.dettagli.setHtml(
                "<p><b>Sola lettura.</b> I dati dell'editor non vengono mai salvati "
                "su classi, misure o librerie.</p>"
            )
            return

        tipo = dati[0]
        if tipo == "libreria":
            lib = dati[1]
            righe = [
                f"<b>Libreria:</b> {html.escape(str(lib.nome))}",
                f"<b>Materia:</b> {html.escape(str(lib.materia))}",
                f"<b>Percorso:</b> {html.escape(str(lib.percorso))}",
                f"<b>Esercizi:</b> {lib.totale_esercizi}",
            ]
            if lib.errore:
                righe.append(f"<b>Errore:</b> {html.escape(str(lib.errore))}")
        elif tipo == "livello":
            livello, lib = dati[1], dati[2]
            esercizi = lib.livelli.get(livello, [])
            righe = [
                f"<b>Livello:</b> {html.escape(str(livello))}",
                f"<b>Libreria:</b> {html.escape(str(lib.nome))}",
                f"<b>Esercizi:</b> {len(esercizi)}",
            ]
            righe.extend(
                f"— {html.escape(str(es.nome_visualizzato))}: "
                f"{html.escape(str(es.descrizione))}"
                for es in esercizi[:20]
            )
        elif tipo == "classe":
            classe = dati[1]
            righe = [
                f"<b>Classe:</b> {html.escape(str(classe.get('nome', '')))}",
                f"<b>Percorso:</b> {html.escape(str(classe.get('percorso', '')))}",
            ]
            righe.extend(
                f"— {html.escape(str(a.get('cognome', '')))} "
                f"{html.escape(str(a.get('nome', '')))} "
                f"({html.escape(str(a.get('categoria', 'NO')))}))"
                for a in (classe.get("alunni", []) or [])
            )
        else:
            _, tipo_misura, codice, misura = dati
            righe = [
                f"<b>Codice:</b> {html.escape(str(codice))}",
                f"<b>Tipo:</b> {html.escape(tipo_misura)}",
                f"<b>Nome:</b> {html.escape(str(misura.get('nome', '')))}",
                f"<b>Descrizione:</b> {html.escape(str(misura.get('descrizione', '')))}",
            ]
        self.dettagli.setHtml("<br>".join(righe))
