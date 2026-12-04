"""Annulla/ripristino basato su snapshot strutturati del documento."""

from __future__ import annotations

import json
from typing import Callable

from core.modello import Documento


class Cronologia:
    def __init__(self, documento: Documento, limite: int = 60):
        self.documento = documento
        self.limite = limite
        self.snapshot = json.dumps(documento.come_dato(), ensure_ascii=False)
        self.precedenti: list[str] = []
        self.successivi: list[str] = []

    def registra(self, prima: str | None = None) -> None:
        stato = prima if prima is not None else self.snapshot
        self.precedenti.append(stato)
        if len(self.precedenti) > self.limite:
            self.precedenti.pop(0)
        self.successivi.clear()

    def _carica(self, stato: str) -> None:
        dati = json.loads(stato)
        self.documento.parametri.clear()
        self.documento.oggetti.clear()
        self.documento.metadati.clear()
        ricostruito = Documento.da_dato(dati)
        self.documento.nome = ricostruito.nome
        self.documento.parametri.update(ricostruito.parametri)
        self.documento.oggetti.extend(ricostruito.oggetti)
        self.documento.metadati.update(ricostruito.metadati)
        self.snapshot = json.dumps(self.documento.come_dato(), ensure_ascii=False)

    def annulla(self) -> bool:
        if not self.precedenti:
            return False
        self.successivi.append(self.snapshot)
        self._carica(self.precedenti.pop())
        return True

    def ripristina(self) -> bool:
        if not self.successivi:
            return False
        self.precedenti.append(self.snapshot)
        self._carica(self.successivi.pop())
        return True

    @property
    def puo_annullare(self) -> bool:
        return bool(self.precedenti)

    @property
    def puo_ripristinare(self) -> bool:
        return bool(self.successivi)


def esegui_con_annullamento(cronologia: Cronologia, azione: Callable[[], None]) -> None:
    """Registra lo stato prima dell'azione ed esegue l'aggiornamento."""
    cronologia.registra()
    azione()
    cronologia.snapshot = json.dumps(cronologia.documento.come_dato(), ensure_ascii=False)
