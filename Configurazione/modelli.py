"""Modelli di dati per il generatore di verifiche ed esercizi."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass
class InfoEsercizio:
    """Metadati e riferimento alla funzione generatrice di un esercizio."""
    id_esercizio: str          # es. 'es1'
    numero: int                # es. 1
    livello: str               # es. 'livellobase', 'livello1'
    etichetta_livello: str     # es. 'Livello Base', 'Livello 1'
    funzione: Callable[[], Any]
    materia: str               # es. 'Matematica', 'Fisica'
    libreria: str              # es. 'disequazioni_primo'
    percorso_file: Path
    descrizione: str = "Descrizione non disponibile"
    nome: str = ""                     # nome breve mostrato nell'interfaccia

    @property
    def chiave_univoca(self) -> str:
        return f"{self.materia}:{self.libreria}:{self.livello}:{self.id_esercizio}"

    @property
    def nome_visualizzato(self) -> str:
        """Nome breve da mostrare all'utente, con fallback per librerie vecchie."""
        nome = str(self.nome or "").strip()
        if nome:
            return nome
        descrizione = str(self.descrizione or "").strip()
        if descrizione and descrizione.casefold() != "descrizione non disponibile":
            prima_frase = descrizione.split(".", 1)[0].strip()
            if prima_frase:
                return prima_frase
        return str(self.id_esercizio).upper()


@dataclass
class InfoLibreria:
    """Informazioni su una libreria di esercizi caricata."""
    nome: str
    materia: str
    percorso: Path
    livelli: dict[str, list[InfoEsercizio]] = field(default_factory=dict)
    errore: str | None = None

    @property
    def totale_esercizi(self) -> int:
        return sum(len(es_list) for es_list in self.livelli.values())


@dataclass
class ElementoComposizione:
    """Rappresenta una posizione nella verifica: può contenere 1 o più candidati alternativi."""
    id_posizione: int
    candidati: list[InfoEsercizio]
    punteggio: float = 2.0
    inclusa_facilitata: bool = True
    numero_estrazioni: int = 1

    @property
    def is_alternativa(self) -> bool:
        return len(self.candidati) > 1

    @property
    def etichetta(self) -> str:
        if not self.candidati:
            return f"Posizione {self.id_posizione}: [Vuota]"
        suffisso = (
            f" — {self.numero_estrazioni} estrazioni"
            if self.numero_estrazioni > 1
            else ""
        )
        if len(self.candidati) == 1:
            c = self.candidati[0]
            return f"Posizione {self.id_posizione}: {c.nome_visualizzato} ({c.etichetta_livello}) [{self.punteggio:g} pt]{suffisso}"
        nomi = ", ".join(c.nome_visualizzato for c in self.candidati)
        return f"Posizione {self.id_posizione}: Scelta tra [{nomi}] [{self.punteggio:g} pt]{suffisso}"


@dataclass
class DatoEsercizioGenerato:
    """Rappresenta l'esito della generazione di un singolo esercizio per una verifica."""
    id_esercizio: str
    numero_esercizio: int      # Numero d'ordine nella verifica (1, 2, ...)
    materia: str
    libreria: str
    livello: str
    etichetta_livello: str
    posizione_originale: int   # Posizione nella composizione
    punteggio: float
    testo: str
    soluzione: str
    numero_versione: int
    descrizione: str = ""
    nome: str = ""

    @property
    def nome_visualizzato(self) -> str:
        nome = str(self.nome or "").strip()
        if nome:
            return nome
        descrizione = str(self.descrizione or "").strip()
        if descrizione:
            return descrizione.split(".", 1)[0].strip() or descrizione
        return str(self.id_esercizio).upper()


@dataclass
class AssegnazioneVerifica:
    """Collegamento stabile tra un alunno (o una verifica manuale) e la sua verifica."""
    chiave: str
    numero_verifica: int
    semplificata: bool = False
    nome: str = ""
    categoria: str = ""
    posizione_classe: int = 0
    misure: str = ""
    codici_misure: tuple[str, ...] = ()
    # Dati della scheda alunno usati dal riepilogo delle verifiche facilitate.
    classificazioni: tuple[str, ...] = ()
    compensative: tuple[str, ...] = ()
    dispensative: tuple[str, ...] = ()

    @property
    def chiave_personalizzazione(self) -> str:
        return self.chiave or f"verifica-{self.numero_verifica}"

    @property
    def etichetta_riepilogo(self) -> str:
        return self.nome or f"Verifica {self.numero_verifica}"


@dataclass
class VerificaGenerata:
    """Una singola versione di verifica con i suoi esercizi generati."""
    numero_versione: int
    esercizi: list[DatoEsercizioGenerato]
    # Quando l'utente attiva "Stampa cognome e nome", questa etichetta
    # sostituisce la dicitura "Verifica numero N" nelle intestazioni HTML.
    etichetta_studente: str = ""
    # Misure applicate alla verifica facilitata, mostrate sotto l'intestazione.
    note_facilitate: str = ""
    # Nella modalità "Per fila" ogni verifica appartiene a un file/fila.
    fila: str = ""
    indice_fila: int = 0
    totale_fila: int = 0
    # Nuova orchestrazione delle verifiche semplificate.
    semplificata: bool = False
    chiave_alunno: str = ""
    categoria_alunno: str = ""

    @property
    def punteggio_totale(self) -> float:
        return sum(e.punteggio for e in self.esercizi)

    @property
    def titolo_fila(self) -> str:
        """Etichetta delle intestazioni: la fila al posto del numero progressivo.

        Senza fila mantiene la storica "Verifica numero N", così i file e i
        testi esistenti restano invariati in modalità individuale.
        """
        fila = str(getattr(self, "fila", "") or "").strip()
        if not fila:
            return f"Verifica numero {self.numero_versione}"
        indice = int(getattr(self, "indice_fila", 0) or 0)
        totale = int(getattr(self, "totale_fila", 0) or 0)
        if indice > 0 and totale > 0:
            return f"{fila} - verifica {indice} di {totale}"
        return fila


@dataclass
class ConfigurazioneGenerazione:
    """Parametri per la generazione delle verifiche."""
    nome_verifica: str = "verifica"
    numero_versioni: int = 28
    # 0 = calcolo automatico in base al formato pagina e allo spazio occupato.
    versioni_per_pagina: int = 0
    font_size: int = 20
    altezza_pagina: int = 1180
    formato_pagina: str = "A4"
    mescola_esercizi: bool = False
    quantita_per_esercizio: int = 10
    cartella_output: Path = field(default_factory=lambda: Path("Output"))
    # Seed opzionale: quando impostato, rende stabile la generazione di una
    # fila senza modificare lo stato globale di random.
    seed: int | None = None
