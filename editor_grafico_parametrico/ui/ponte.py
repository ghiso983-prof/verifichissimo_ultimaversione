"""Ponte QWebChannel: l'HTML segnala le selezioni, Python fa il resto."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Signal, Slot


class PonteEditor(QObject):
    """Espone al browser solo due azioni di interfaccia, mai calcoli geometrici."""

    oggettoSelezionato = Signal(str)
    ancoraggioSelezionato = Signal(str)

    @Slot(str)
    def selezionaOggetto(self, dati: str) -> None:
        try:
            letto = json.loads(dati)
        except (TypeError, ValueError):
            return
        identificativo = str(letto.get("oggetto", ""))
        if identificativo:
            self.oggettoSelezionato.emit(identificativo)

    @Slot(str)
    def selezionaAncoraggio(self, dati: str) -> None:
        try:
            letto = json.loads(dati)
        except (TypeError, ValueError):
            return
        oggetto = str(letto.get("oggetto", ""))
        ancora = str(letto.get("ancoraggio", ""))
        if oggetto and ancora:
            self.ancoraggioSelezionato.emit(json.dumps(
                {"oggetto": oggetto, "ancora": ancora}, ensure_ascii=False))
