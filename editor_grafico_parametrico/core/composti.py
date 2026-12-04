"""Raggruppamento, duplicazione e conversioni tra categorie.

Le conversioni sono esplicite e verificabili: quando una conversione esatta
non è possibile viene rifiutata e viene restituito il motivo, senza trasformare
l'oggetto in un'immagine statica.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .geometria import Punto
from .modello import (
    Documento, Oggetto, Riferimento, nuovo_id,
    e_riferimento_ancoraggio,
)
from .primitive import FABBRICHE_NATIVE


@dataclass
class EsitoConversione:
    riuscita: bool
    oggetti: list[Oggetto] = field(default_factory=list)
    avvisi: list[str] = field(default_factory=list)


def _rimappa_riferimento(riferimento: Riferimento, mappa: dict[str, str]) -> None:
    riferimento.oggetto = mappa.get(riferimento.oggetto, riferimento.oggetto)


def _rimappa_oggetto(oggetto: Oggetto, mappa: dict[str, str]) -> None:
    for collegamento in oggetto.collegamenti:
        _rimappa_riferimento(collegamento.origine, mappa)
        _rimappa_riferimento(collegamento.destinazione, mappa)
    for vincolo in oggetto.vincoli:
        _rimappa_riferimento(vincolo.origine, mappa)
        if vincolo.destinazione is not None:
            _rimappa_riferimento(vincolo.destinazione, mappa)
    for chiave, valore in list(oggetto.parametri.items()):
        if e_riferimento_ancoraggio(valore):
            valore["oggetto"] = mappa.get(str(valore["oggetto"]), str(valore["oggetto"]))
        elif isinstance(valore, dict):
            for sottochiave, sottovalore in list(valore.items()):
                if e_riferimento_ancoraggio(sottovalore):
                    valore[sottochiave] = dict(sottovalore)
                    valore[sottochiave]["oggetto"] = mappa.get(
                        str(sottovalore["oggetto"]), str(sottovalore["oggetto"]))
    for figlio in oggetto.componenti:
        _rimappa_oggetto(figlio, mappa)


def duplica(documento: Documento, identificativo: str) -> Oggetto | None:
    originale = documento.trova(identificativo)
    if originale is None:
        return None
    copia = originale.clona(nuovo=True)
    documento.oggetti.append(copia)
    return copia


def raggruppa(documento: Documento, identificativi: Iterable[str],
              nome: str = "Oggetto composto") -> Oggetto | None:
    selezionati = [o for o in documento.oggetti if o.id in set(identificativi)]
    if len(selezionati) < 2:
        return None
    mappa: dict[str, str] = {}

    def registra(oggetto: Oggetto) -> None:
        mappa[oggetto.id] = nuovo_id(oggetto.tipo[:3] or "og")
        for figlio in oggetto.componenti:
            registra(figlio)

    for oggetto in selezionati:
        registra(oggetto)
    cloni: list[Oggetto] = []
    for oggetto in selezionati:
        copia = oggetto.clona(nuovo=False)
        copia.id = mappa[oggetto.id]
        _rimappa_oggetto(copia, mappa)
        cloni.append(copia)
    composto = Oggetto(
        id=nuovo_id("grp"), tipo="composto", categoria="generato", nome=nome,
        parametri={"masse": {c.id: 1.0 for c in cloni}},
        componenti=cloni,
        provenienza={
            "tipo": "raggruppamento",
            "componenti_originali": [o.id for o in selezionati],
        },
        stile={},
    )
    documento.oggetti = [o for o in documento.oggetti if o.id not in {s.id for s in selezionati}]
    documento.oggetti.append(composto)
    return composto


def converti_nativo_generato(documento: Documento, identificativo: str) -> EsitoConversione:
    oggetto = documento.trova(identificativo)
    if oggetto is None:
        return EsitoConversione(False, avvisi=["Oggetto non trovato"])
    if oggetto.categoria == "generato":
        return EsitoConversione(False, avvisi=["L'oggetto è già generato"])
    if oggetto.tipo == "composto":
        return EsitoConversione(False, avvisi=["Usare Raggruppa per creare un composto"])
    originale = oggetto.tipo
    oggetto.parametri["__tipo_geometrico__"] = originale
    oggetto.tipo = "generato"
    oggetto.categoria = "generato"
    oggetto.provenienza = {
        **(oggetto.provenienza or {}),
        "conversione": f"nativo→generato da {originale}",
    }
    return EsitoConversione(True, [oggetto], [
        f"Geometria {originale} conservata come tipo geometrico interno"
    ])


def converti_generato_nativo(documento: Documento, identificativo: str) -> EsitoConversione:
    """Scompone un generato nei nativi equivalenti, solo se la conversione è esatta."""
    oggetto = documento.trova(identificativo)
    if oggetto is None:
        return EsitoConversione(False, avvisi=["Oggetto non trovato"])
    if oggetto.categoria != "generato":
        return EsitoConversione(False, avvisi=["L'oggetto non è generato"])

    if oggetto.componenti:
        for figlio in oggetto.componenti:
            tipo_interno = figlio.parametri.get("__tipo_geometrico__", figlio.tipo)
            if tipo_interno not in FABBRICHE_NATIVE and figlio.componenti:
                return EsitoConversione(False, avvisi=[
                    "Il composto contiene parti non convertibili esattamente: "
                    f"{figlio.nome or figlio.id}"
                ])
        convertiti: list[Oggetto] = []
        for figlio in oggetto.componenti:
            tipo_interno = figlio.parametri.get("__tipo_geometrico__", figlio.tipo)
            if tipo_interno in FABBRICHE_NATIVE:
                figlio.tipo = tipo_interno
                figlio.categoria = "nativo"
                figlio.parametri.pop("__tipo_geometrico__", None)
            convertiti.append(figlio)
        documento.oggetti = [o for o in documento.oggetti if o.id != oggetto.id]
        documento.oggetti.extend(convertiti)
        return EsitoConversione(True, convertiti, [
            f"{len(convertiti)} componenti riportati a oggetti nativi"
        ])

    tipo_interno = oggetto.parametri.get("__tipo_geometrico__", oggetto.tipo)
    if tipo_interno in FABBRICHE_NATIVE:
        oggetto.tipo = str(tipo_interno)
        oggetto.categoria = "nativo"
        oggetto.parametri.pop("__tipo_geometrico__", None)
        return EsitoConversione(True, [oggetto], [
            f"Conversione esatta: tipo geometrico {tipo_interno} ripristinato"
        ])

    if oggetto.svg_statico or oggetto.tipo == "statico":
        return EsitoConversione(False, avvisi=[
            "Oggetto statico importato: nessuna conversione esatta disponibile; "
            "l'SVG verrebbe appiattito, quindi la conversione è rifiutata"
        ])
    return EsitoConversione(False, avvisi=[
        f"Tipo '{tipo_interno}' non convertibile esattamente in nativo"
    ])


def baricentro_composto(oggetto: Oggetto) -> Punto | None:
    """Baricentro pesato dei centri dei componenti (masse eventuali)."""
    centri = [c for c in (f.parametri.get("centro") for f in oggetto.componenti)
              if isinstance(c, Punto)]
    if not centri:
        return None
    masse = oggetto.parametri.get("masse") or {}
    pesi = [float(masse.get(f.id, 1.0)) for f in oggetto.componenti
            if isinstance(f.parametri.get("centro"), Punto)]
    totale = sum(pesi)
    if totale == 0:
        return None
    return Punto(sum(c.x * m for c, m in zip(centri, pesi)) / totale,
                 sum(c.y * m for c, m in zip(centri, pesi)) / totale)
