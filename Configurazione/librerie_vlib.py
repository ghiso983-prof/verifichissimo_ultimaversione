"""Parser ed esecutore delle librerie nel formato VLB."""

from __future__ import annotations

import ast
import hashlib
import importlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from Configurazione.modelli import InfoEsercizio, InfoLibreria
from Configurazione.sicurezza_librerie import (
    builtins_limitati,
    modulo_consentito,
    percorso_consentito,
)


class ErroreLibreriaVlb(ValueError):
    pass


@dataclass
class MetodoEsterno:
    nome: str
    modulo: str


@dataclass
class EsercizioVlb:
    nome: str
    descrizione: str
    livello: str
    dati: dict[str, Any]
    codice: str


@dataclass
class LibreriaVlb:
    identificativo: str
    nome: str
    descrizione: str
    versione: int
    esterni: list[MetodoEsterno]
    esercizi: list[EsercizioVlb]
    percorso: Path
    impronta: str


def _testo(resto: str) -> str:
    resto = resto.strip()
    if len(resto) >= 2 and resto[0] == '"' and resto[-1] == '"':
        try:
            valore = ast.literal_eval(resto)
            return valore if isinstance(valore, str) else str(valore)
        except (ValueError, SyntaxError):
            return resto[1:-1]
    return resto


def _dato(resto: str) -> Any:
    testo = resto.strip()
    if testo in ("true", "True"):
        return True
    if testo in ("false", "False"):
        return False
    try:
        return ast.literal_eval(testo)
    except (ValueError, SyntaxError):
        return testo


def analizza_testo(testo: str, percorso: Path) -> LibreriaVlb:
    righe = testo.splitlines()
    indice = 0
    if not righe:
        raise ErroreLibreriaVlb("file vuoto")

    prima = righe[0].strip()
    if not prima.startswith("LIBRERIA "):
        raise ErroreLibreriaVlb("attesa intestazione LIBRERIA")
    identificativo = prima.split(None, 1)[1].strip()
    nome = ""
    descrizione = ""
    versione = 1
    esterni: list[MetodoEsterno] = []
    esercizi: list[EsercizioVlb] = []

    while indice < len(righe):
        riga = righe[indice].strip()
        indice += 1
        if not riga or riga.startswith("#"):
            continue
        if riga == "FINE LIBRERIA":
            break
        if riga.startswith("NOME "):
            nome = _testo(riga[5:])
        elif riga.startswith("DESCRIZIONE "):
            descrizione = _testo(riga[len("DESCRIZIONE "):])
        elif riga.startswith("VERSIONE "):
            versione = int(riga.split(None, 1)[1])
        elif riga == "METODI ESTERNI":
            while indice < len(righe):
                s = righe[indice].strip()
                indice += 1
                if s == "FINE METODI ESTERNI":
                    break
                if s.startswith("METODO "):
                    parti = s.split()
                    if len(parti) == 4 and parti[2] == "DA":
                        esterno = MetodoEsterno(parti[1], parti[3])
                        if not modulo_consentito(esterno.modulo):
                            raise ErroreLibreriaVlb("modulo esterno non consentito: " + esterno.modulo)
                        esterni.append(esterno)
                    else:
                        raise ErroreLibreriaVlb("sintassi METODO esterno non valida")
        elif riga.startswith("ESERCIZIO "):
            nome_es = riga[len("ESERCIZIO "):].strip()
            desc_es = ""
            livello = ""
            dati: dict[str, Any] = {}
            codice_righe: list[str] = []
            while indice < len(righe):
                s = righe[indice].strip()
                indice += 1
                if s == "FINE ESERCIZIO":
                    break
                if s.startswith("DESCRIZIONE "):
                    desc_es = _testo(s[len("DESCRIZIONE "):])
                elif s.startswith("LIVELLO "):
                    livello = s.split(None, 1)[1].strip()
                elif s == "DATI":
                    while indice < len(righe):
                        ds = righe[indice]
                        indice += 1
                        if ds.strip() == "FINE DATI":
                            break
                        if ds.strip() and "=" in ds:
                            chiave, valore = ds.split("=", 1)
                            dati[chiave.strip()] = _dato(valore)
                elif s == "CODICE":
                    while indice < len(righe):
                        cs = righe[indice]
                        indice += 1
                        if cs == "FINE CODICE":
                            break
                        codice_righe.append(cs)
            if not nome_es or not desc_es or not livello or not codice_righe:
                raise ErroreLibreriaVlb("metadati o codice esercizio mancanti")
            esercizi.append(EsercizioVlb(nome_es, desc_es, livello, dati, "\n".join(codice_righe)))
        elif riga.startswith("METODI INTERNI"):
            raise ErroreLibreriaVlb("METODI INTERNI non ammessi in una libreria VLB pulita")

    if versione != 1:
        raise ErroreLibreriaVlb("versione VLB non supportata")
    if not nome or not descrizione:
        raise ErroreLibreriaVlb("NOME o DESCRIZIONE mancanti")
    if not esercizi:
        raise ErroreLibreriaVlb("nessun ESERCIZIO definito")

    nomi = set()
    for esercizio in esercizi:
        chiave = esercizio.nome.casefold()
        if chiave in nomi:
            raise ErroreLibreriaVlb("esercizio duplicato: " + esercizio.nome)
        nomi.add(chiave)
        try:
            ast.parse(esercizio.codice)
        except SyntaxError as exc:
            raise ErroreLibreriaVlb("codice esercizio non compilabile: " + str(exc))

    return LibreriaVlb(
        identificativo, nome, descrizione, versione, esterni, esercizi,
        percorso, hashlib.sha256(testo.encode("utf-8")).hexdigest(),
    )


def analizza_file(percorso: Path) -> LibreriaVlb:
    try:
        testo = percorso.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ErroreLibreriaVlb("Impossibile leggere " + percorso.name) from exc
    return analizza_testo(testo, percorso)


class EsecutoreLibrerieVlb:
    def __init__(self):
        self._namespace: dict[tuple[str, str], dict[str, Any]] = {}

    def ottieni_namespace(self, libreria: LibreriaVlb) -> dict[str, Any]:
        chiave = (str(libreria.percorso), libreria.impronta)
        if chiave in self._namespace:
            return self._namespace[chiave]
        namespace = {
            "__name__": "_libreria_vlib_" + libreria.percorso.stem,
            "__file__": str(libreria.percorso),
            "__builtins__": builtins_limitati(),
        }
        for esterno in libreria.esterni:
            try:
                modulo = importlib.import_module(esterno.modulo)
            except Exception as exc:
                raise ErroreLibreriaVlb(
                    "modulo esterno non importabile: " + esterno.modulo
                ) from exc
            oggetto = getattr(modulo, esterno.nome, None)
            if not callable(oggetto):
                raise ErroreLibreriaVlb(
                    "metodo esterno assente o non richiamabile: "
                    + esterno.modulo + "." + esterno.nome
                )
            namespace[esterno.nome] = oggetto
        self._namespace[chiave] = namespace
        return namespace

    def funzione(
        self, libreria: LibreriaVlb, esercizio: EsercizioVlb
    ) -> Callable[[], Any]:
        namespace = dict(self.ottieni_namespace(libreria))
        try:
            exec(compile(esercizio.codice, str(libreria.percorso), "exec"), namespace)
        except Exception as exc:
            raise ErroreLibreriaVlb(
                "errore nel generatore " + esercizio.nome
            ) from exc
        genera = namespace.get("genera")
        if not callable(genera):
            raise ErroreLibreriaVlb("funzione genera(dati) mancante")
        dati = dict(esercizio.dati)

        def genera_esercizio():
            return genera(dati)

        genera_esercizio.__name__ = "genera"
        genera_esercizio.__doc__ = esercizio.descrizione
        return genera_esercizio


ESECUTORE_VLIB = EsecutoreLibrerieVlb()


def genera_contesto_ai(radice: Path, librerie: Any = None) -> str:
    """Genera il prontuario statico per la creazione di librerie VLB."""
    from Configurazione.guida_ai_librerie import leggi_guida_ai_librerie

    return leggi_guida_ai_librerie(radice)


def carica_libreria_vlib(
    materia: str, percorso: Path, gestore: Any,
    radici: tuple[Path, ...],
) -> InfoLibreria:
    if not percorso_consentito(percorso, radici):
        raise ErroreLibreriaVlb("Libreria fuori dalle cartelle consentite")
    libreria = analizza_file(percorso)
    info = InfoLibreria(
        nome=libreria.nome,
        materia=materia,
        percorso=percorso,
    )
    raggruppati: dict[str, list[EsercizioVlb]] = {}
    for esercizio in libreria.esercizi:
        raggruppati.setdefault(esercizio.livello.lower(), []).append(esercizio)
    for livello, elementi in raggruppati.items():
        ordine = sorted(raggruppati, key=lambda n: (-1 if "base" in n else 999))
        etichetta = "Livello Base" if "base" in livello else "Livello " + livello
        lista: list[InfoEsercizio] = []
        for indice, esercizio in enumerate(elementi, start=1):
            id_es = f"es{indice}"
            info_es = InfoEsercizio(
                id_esercizio=id_es,
                numero=indice,
                livello=livello,
                etichetta_livello=etichetta,
                funzione=ESECUTORE_VLIB.funzione(libreria, esercizio),
                materia=materia,
                libreria=libreria.identificativo,
                percorso_file=percorso,
                descrizione=esercizio.descrizione,
                nome=esercizio.nome,
            )
            lista.append(info_es)
        info.livelli[livello] = lista
    return info
