"""Costruzione dei vettori casuali per la generazione «Verifiche per livelli».

Il modulo non genera documenti e non tocca la composizione ordinaria: prepara
soltanto la pianificazione degli esercizi da passare al compositore esistente.
Ogni verifica riceve un vettore nuovo, costruito dagli esercizi verdi dei
gruppi selezionati, senza ripetizioni dentro la verifica e senza combinazioni
uguali tra verifiche numerate.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Sequence

from Configurazione.modelli import ElementoComposizione, InfoEsercizio

# Una riga di pianificazione: (posizione, esercizi estratti per quella posizione).
RigaPianificazione = list[tuple[ElementoComposizione, list[InfoEsercizio]]]
# Una pianificazione completa: una riga per ciascuna verifica.
Pianificazione = list[RigaPianificazione]


@dataclass(frozen=True)
class GruppoLivello:
    """Un gruppo aggiunto nella pagina «Verifiche per livelli»."""

    materia: str
    libreria: str
    livello: str
    esercizi_verdi: tuple[InfoEsercizio, ...]
    quantita: int

    @property
    def chiave(self) -> str:
        return (
            f"{self.materia.casefold()}|"
            f"{self.libreria.casefold()}|"
            f"{self.livello.casefold()}"
        )

    @property
    def descrizione(self) -> str:
        return f"{self.materia} / {self.libreria} / {self.livello}"


def _elementi(gruppi: Sequence[GruppoLivello]) -> list[ElementoComposizione]:
    """Crea le posizioni del compositore nell'ordine dei gruppi."""
    elementi: list[ElementoComposizione] = []
    for indice, gruppo in enumerate(gruppi, start=1):
        elementi.append(ElementoComposizione(
            id_posizione=indice,
            candidati=list(gruppo.esercizi_verdi),
            punteggio=2.0,
            numero_estrazioni=gruppo.quantita,
        ))
    return elementi


def valida_gruppi(gruppi: Sequence[GruppoLivello]) -> None:
    """Verifica che la selezione sia completa prima di costruire i vettori."""
    if not gruppi:
        raise ValueError("Nessun livello aggiunto alla lista.")

    visti: set[str] = set()
    for gruppo in gruppi:
        if gruppo.chiave in visti:
            raise ValueError(f"Livello duplicato: {gruppo.descrizione}.")
        visti.add(gruppo.chiave)
        if not gruppo.esercizi_verdi:
            raise ValueError(
                f"Nessun esercizio verde nel livello {gruppo.descrizione}."
            )
        if gruppo.quantita < 1:
            raise ValueError(
                f"Il numero di esercizi richiesto per {gruppo.descrizione} "
                "deve essere almeno 1."
            )
        if gruppo.quantita > len(gruppo.esercizi_verdi):
            raise ValueError(
                f"Il livello {gruppo.descrizione} ha "
                f"{len(gruppo.esercizi_verdi)} esercizi verdi, ma ne sono "
                f"richiesti {gruppo.quantita}."
            )


def massime_combinazioni(gruppi: Sequence[GruppoLivello]) -> int:
    """Stima ottimistica delle combinazioni distinguibili disponibili."""
    totale = 1
    for gruppo in gruppi:
        if gruppo.quantita < 1 or gruppo.quantita > len(gruppo.esercizi_verdi):
            return 0
        totale *= math.comb(len(gruppo.esercizi_verdi), gruppo.quantita)
    return totale


def _chiave_combinazione(scelti: Sequence[str]) -> tuple[str, ...]:
    """Chiave indipendente dall'ordine: contano gli esercizi, non la sequenza."""
    return tuple(sorted(scelti))


def _nuova_riga(
    gruppi: Sequence[GruppoLivello],
    elementi: Sequence[ElementoComposizione],
    generatore: random.Random,
) -> RigaPianificazione | None:
    """Estrae una riga senza ripetizioni; None se non è più possibile."""
    usati: set[str] = set()
    riga: RigaPianificazione = []

    for gruppo, elemento in zip(gruppi, elementi):
        disponibili = [
            esercizio for esercizio in gruppo.esercizi_verdi
            if esercizio.chiave_univoca not in usati
        ]
        if len(disponibili) < gruppo.quantita:
            return None
        estratti = generatore.sample(disponibili, gruppo.quantita)
        for esercizio in estratti:
            usati.add(esercizio.chiave_univoca)
        riga.append((elemento, list(estratti)))

    return riga


def pianifica_verifiche_livelli(
    gruppi: Sequence[GruppoLivello],
    numero_verifiche: int,
    seed: int | None = None,
) -> list[Pianificazione]:
    """Restituisce una pianificazione indipendente per ogni verifica.

    Ogni pianificazione contiene una sola riga, perché il sistema esistente
    genera una verifica per ciascuna assegnazione. Vengono scartate le righe la
    cui combinazione di esercizi sia già stata usata: cambiare solo l'ordine
    non produce una combinazione nuova.
    """
    if numero_verifiche < 1:
        return []

    gruppi_lista = list(gruppi)
    valida_gruppi(gruppi_lista)

    disponibili = massime_combinazioni(gruppi_lista)
    if disponibili < numero_verifiche:
        raise ValueError(
            "Le combinazioni disponibili sono "
            f"{disponibili}, ma servono {numero_verifiche} verifiche con "
            "combinazioni differenti. Modifica i livelli o riduci il numero "
            "di verifiche."
        )

    elementi = _elementi(gruppi_lista)
    generatore = random.Random(seed)
    combinazioni_viste: set[tuple[str, ...]] = set()
    risultato: list[Pianificazione] = []
    tentativi_max = min(50000, max(200, disponibili * 60))

    for numero in range(1, numero_verifiche + 1):
        riga: RigaPianificazione | None = None
        for _ in range(tentativi_max):
            candidata = _nuova_riga(gruppi_lista, elementi, generatore)
            if candidata is None:
                continue
            chiave = _chiave_combinazione(
                esercizio.chiave_univoca
                for _elemento, scelti in candidata
                for esercizio in scelti
            )
            if chiave in combinazioni_viste:
                continue
            combinazioni_viste.add(chiave)
            riga = candidata
            break

        if riga is None:
            raise ValueError(
                "Non è possibile generare abbastanza combinazioni differenti "
                f"per {numero_verifiche} verifiche. La verifica {numero} "
                "ripeterebbe una combinazione già usata: la generazione è "
                "stata interrotta."
            )
        risultato.append([riga])

    return risultato


def pianifica_verifiche_livelli_per_assegnazioni(
    gruppi: Sequence[GruppoLivello],
    posizioni_per_verifica: Sequence[set[int] | None],
    seed: int | None = None,
) -> list[Pianificazione]:
    """Costruisce un vettore nuovo per ogni assegnazione.

    ``posizioni_per_verifica`` contiene, per ciascuna verifica, le posizioni
    ammesse (``None`` significa tutte). La traccia delle combinazioni è
    condivisa tra tutte le verifiche, anche quando usano posizioni diverse.
    """
    numero_verifiche = len(posizioni_per_verifica)
    if numero_verifiche < 1:
        return []

    gruppi_lista = list(gruppi)
    valida_gruppi(gruppi_lista)

    elementi = _elementi(gruppi_lista)
    coppie = list(zip(gruppi_lista, elementi))
    sottoinsiemi: list[tuple[list[GruppoLivello], list[ElementoComposizione]]] = []
    disponibili = 0
    for indice, ammesse in enumerate(posizioni_per_verifica, start=1):
        selezionati = [
            (gruppo, elemento)
            for posizione, (gruppo, elemento) in enumerate(coppie, start=1)
            if ammesse is None or posizione in ammesse
        ]
        if not selezionati:
            raise ValueError(
                f"La verifica {indice} non ha posizioni attive disponibili."
            )
        sotto_gruppi = [gruppo for gruppo, _ in selezionati]
        sotto_elementi = [elemento for _, elemento in selezionati]
        valida_gruppi(sotto_gruppi)
        sottoinsiemi.append((sotto_gruppi, sotto_elementi))
        disponibili += massime_combinazioni(sotto_gruppi)

    if disponibili < numero_verifiche:
        raise ValueError(
            "Le combinazioni disponibili sono "
            f"{disponibili}, ma servono {numero_verifiche} verifiche con "
            "combinazioni differenti. Modifica i livelli o riduci il numero "
            "di verifiche."
        )

    generatore = random.Random(seed)
    combinazioni_viste: set[tuple[str, ...]] = set()
    risultato: list[Pianificazione] = []
    tentativi_max = min(50000, max(200, disponibili * 60))

    for indice, (sotto_gruppi, sotto_elementi) in enumerate(sottoinsiemi, start=1):
        riga: RigaPianificazione | None = None
        for _ in range(tentativi_max):
            candidata = _nuova_riga(sotto_gruppi, sotto_elementi, generatore)
            if candidata is None:
                continue
            chiave = _chiave_combinazione(
                esercizio.chiave_univoca
                for _elemento, scelti in candidata
                for esercizio in scelti
            )
            if chiave in combinazioni_viste:
                continue
            combinazioni_viste.add(chiave)
            riga = candidata
            break

        if riga is None:
            raise ValueError(
                "Non è possibile generare abbastanza combinazioni differenti "
                f"per {numero_verifiche} verifiche. La verifica {indice} "
                "ripeterebbe una combinazione già usata: la generazione è "
                "stata interrotta."
            )
        risultato.append([riga])

    return risultato


def gruppi_da_elementi(
    elementi: Sequence[ElementoComposizione],
    posizioni_ammesse: set[int] | None = None,
) -> list[GruppoLivello]:
    """Converte posizioni del compositore in gruppi per i test e i casi semplici."""
    gruppi: list[GruppoLivello] = []
    for elemento in elementi:
        if posizioni_ammesse is not None and elemento.id_posizione not in posizioni_ammesse:
            continue
        candidati = elemento.candidati
        if not candidati:
            continue
        primo = candidati[0]
        gruppi.append(GruppoLivello(
            materia=primo.materia,
            libreria=primo.libreria,
            livello=f"{primo.etichetta_livello} (posizione {elemento.id_posizione})",
            esercizi_verdi=tuple(candidati),
            quantita=max(1, int(elemento.numero_estrazioni)),
        ))
    return gruppi
