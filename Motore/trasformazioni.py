"""Trasformazioni configurabili e registrazione dei passaggi.

Le quattro categorie (calcolo aritmetico, cancellazione, riduzione dei
termini simili, trasformazioni algebriche) restano distinte e attivabili
separatamente. La granularità decide quante trasformazioni vengono mostrate
in un passaggio, senza mai modificarne la validità matematica.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable

from . import mathml as mml
from .nodi import (
    Gruppo, Numero, Operazione, coefficiente_e_lettera, chiave, figli,
    iter_nodi, rimuovi_coefficiente, sostituisci, somma_termini,
    termina_con_coefficiente, testo, termini_somma, valore_esatto,
)

CATEGORIE = ("calcolo", "cancellazione", "simili", "algebrica")


@dataclass(frozen=True)
class Granularita:
    """Configurazione della granularità dei passaggi mostrati."""

    modalita: str = "uno"          # uno | massimo | raggruppati | tutto
    massimo: int = 1
    categorie: tuple[str, ...] = CATEGORIE
    seed: int = 0
    ordine: str = "profondita"     # profondita | larghezza
    etichetta: str = ""

    def __post_init__(self) -> None:
        if self.modalita not in ("uno", "massimo", "raggruppati", "tutto"):
            raise ValueError(f"Modalità di granularità non valida: {self.modalita}")
        if self.modalita == "massimo" and self.massimo < 1:
            raise ValueError("Il massimo di trasformazioni deve essere almeno 1")
        if any(c not in CATEGORIE for c in self.categorie):
            raise ValueError("Categoria di trasformazione non valida")

    @classmethod
    def uno(cls, categorie: tuple[str, ...] = CATEGORIE) -> "Granularita":
        return cls("uno", 1, categorie, etichetta="uno alla volta")

    @classmethod
    def massimo(cls, n: int, categorie: tuple[str, ...] = CATEGORIE) -> "Granularita":
        return cls("massimo", n, categorie, etichetta=f"massimo {n} per passaggio")

    @classmethod
    def raggruppati(cls, categorie: tuple[str, ...] = CATEGORIE) -> "Granularita":
        return cls("raggruppati", 0, categorie, etichetta="operazioni indipendenti raggruppate")

    @classmethod
    def tutto(cls, categorie: tuple[str, ...] = CATEGORIE) -> "Granularita":
        return cls("tutto", 0, categorie, etichetta="tutto in un unico passaggio")

    def con_seed(self, seed: int) -> "Granularita":
        return Granularita(self.modalita, self.massimo, self.categorie,
                           seed, self.ordine, f"{self.etichetta}, seed {seed}")

    def con_ordine(self, ordine: str) -> "Granularita":
        return Granularita(self.modalita, self.massimo, self.categorie,
                           self.seed, ordine, f"{self.etichetta}, ordine {ordine}")

    @property
    def massimo_effettivo(self) -> int | None:
        if self.modalita == "uno":
            return 1
        if self.modalita == "massimo":
            return self.massimo
        return None


@dataclass
class Candidato:
    categoria: str
    descrizione: str
    percorso: tuple[int, ...]
    profondita: int
    indice: int
    elementi: tuple[str, ...]
    annotazioni: dict[tuple[int, ...], str] = field(default_factory=dict)
    trasforma: Callable[[Any], Any] | None = None
    precedenza: int = 0  # 1 per prodotti/potenze, da eseguire prima delle somme

    def applica(self, radice: Any) -> Any:
        if self.trasforma is None:
            raise RuntimeError("Trasformazione non disponibile")
        return self.trasforma(radice)


@dataclass
class Passaggio:
    indice: int
    prima: Any
    dopo: Any
    operazioni: tuple[str, ...]
    categoria: str
    elementi: tuple[str, ...] = ()
    annotazioni: dict[tuple[int, ...], str] = field(default_factory=dict)
    condizioni: tuple[str, ...] = ()
    descrizione: str = ""
    mathml_prima: str = ""
    mathml_dopo: str = ""
    testo_prima: str = ""
    testo_dopo: str = ""
    valore_prima: Fraction | None = None
    valore_dopo: Fraction | None = None

    @property
    def epsilon(self) -> str:
        if self.valore_prima is None or self.valore_dopo is None:
            return "non numerico"
        return "equivalente" if self.valore_prima == self.valore_dopo else "NON EQUIVALENTE"


def _valore_sicuro(nodo: Any) -> Fraction | None:
    try:
        return valore_esatto(nodo)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _candidati_calcolo(radice: Any) -> list[Candidato]:
    risultato: list[Candidato] = []
    nodi = sorted(iter_nodi(radice), key=lambda coppia: (-len(coppia[0]), coppia[0]))
    conta = 0
    for percorso, nodo in nodi:
        if not isinstance(nodo, Operazione) or nodo.unario:
            continue
        if (
            nodo.operatore == "/"
            and len(nodo.figli) == 2
            and isinstance(nodo.figli[0], Numero)
            and isinstance(nodo.figli[1], Numero)
            and nodo.figli[0].valore.denominator == 1
            and nodo.figli[1].valore.denominator == 1
            and nodo.figli[0].valore.numerator >= 0
            and nodo.figli[1].valore.numerator > 1
            and math.gcd(nodo.figli[0].valore.numerator, nodo.figli[1].valore.numerator) == 1
        ):
            # Frazione già irriducibile (es. 3/4): nessun calcolo da mostrare.
            continue
        valore = _valore_sicuro(nodo)
        if valore is not None:
            # Un nodo che è già il proprio valore calcolato (per esempio una
            # frazione irriducibile come -4/7) non produce alcuna trasformazione:
            # mostrare «-4/7 = -4/7» è un passaggio inutile e non didattico.
            testo_nodo = testo(nodo).replace(" ", "")
            valore_testo = str(valore)
            if testo_nodo in (valore_testo, f"({valore_testo})"):
                continue
            def trasforma(r: Any, p: tuple[int, ...] = percorso, v: Fraction = valore) -> Any:
                return sostituisci(r, p, Numero(v))
            risultato.append(Candidato(
                "calcolo", f"Calcolo aritmetico: {testo(nodo)} = {valore}",
                percorso, len(percorso), conta, (testo(nodo),), {}, trasforma,
                1 if nodo.operatore in ("*", "/", "^") else 0,
            ))
            conta += 1
            continue
        figli_nodo = figli(nodo)
        if nodo.operatore == "*":
            indici = [i for i, f in enumerate(figli_nodo) if isinstance(f, Numero)]
            if len(indici) >= 2:
                prodotto = Fraction(1)
                for i in indici:
                    prodotto *= figli_nodo[i].valore
                nuovi = [f for i, f in enumerate(figli_nodo) if i not in indici]
                nuovi.insert(0, Numero(prodotto))

                def trasforma_prod(r: Any, p: tuple[int, ...] = percorso,
                                   n: tuple[Any, ...] = tuple(nuovi)) -> Any:
                    return sostituisci(r, p, Operazione("*", n))

                risultato.append(Candidato(
                    "calcolo", f"Calcolo dei fattori numerici: {testo(nodo)}",
                    percorso, len(percorso), conta, tuple(testo(figli_nodo[i]) for i in indici),
                    {}, trasforma_prod, 1,
                ))
                conta += 1
        elif nodo.operatore == "+":
            indici = [
                i for i, f in enumerate(figli_nodo)
                if isinstance(f, Numero)
                or (isinstance(f, Operazione) and f.unario and f.operatore == "-"
                    and isinstance(f.figli[0], Numero))
            ]
            if len(indici) >= 2:
                somma = Fraction(0)
                for i in indici:
                    f = figli_nodo[i]
                    somma += f.valore if isinstance(f, Numero) else -f.figli[0].valore
                nuovi = [f for i, f in enumerate(figli_nodo) if i not in indici]
                nuovi.insert(0, Numero(somma))

                def trasforma_somma(r: Any, p: tuple[int, ...] = percorso,
                                    n: tuple[Any, ...] = tuple(nuovi)) -> Any:
                    return sostituisci(r, p, Operazione("+", n))

                risultato.append(Candidato(
                    "calcolo", f"Calcolo dei termini numerici: {testo(nodo)}",
                    percorso, len(percorso), conta, tuple(testo(figli_nodo[i]) for i in indici),
                    {}, trasforma_somma,
                ))
                conta += 1
    return risultato


def _candidati_cancellazione(radice: Any) -> list[Candidato]:
    risultato: list[Candidato] = []
    conta = 0
    for percorso, nodo in iter_nodi(radice):
        if isinstance(nodo, Gruppo):
            continue
        if not (isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "+"):
            continue
        figli_nodo = list(figli(nodo))
        for i in range(len(figli_nodo)):
            for j in range(i + 1, len(figli_nodo)):
                try:
                    coeff_i, lettera_i = coefficiente_e_lettera(figli_nodo[i])
                    coeff_j, lettera_j = coefficiente_e_lettera(figli_nodo[j])
                except (ValueError, ZeroDivisionError):
                    continue
                if lettera_i != lettera_j or coeff_i + coeff_j != 0 or coeff_i == 0:
                    continue
                nuovi = [f for k, f in enumerate(figli_nodo) if k not in (i, j)]
                nuovi.insert(min(i, j), Numero(0))
                annotazioni = {
                    percorso + (i,): mml.ANN_BARRATO,
                    percorso + (j,): mml.ANN_BARRATO,
                }

                def trasforma(r: Any, p: tuple[int, ...] = percorso,
                              n: tuple[Any, ...] = tuple(nuovi)) -> Any:
                    return sostituisci(r, p, somma_termini(list(n)))

                risultato.append(Candidato(
                    "cancellazione",
                    f"Cancellazione di {testo(figli_nodo[i])} e {testo(figli_nodo[j])}",
                    percorso, len(percorso), conta,
                    (testo(figli_nodo[i]), testo(figli_nodo[j])), annotazioni, trasforma,
                ))
                conta += 1
    return risultato


def _candidati_simili(radice: Any) -> list[Candidato]:
    risultato: list[Candidato] = []
    conta = 0
    for percorso, nodo in iter_nodi(radice):
        if not (isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "+"):
            continue
        figli_nodo = list(figli(nodo))
        # Parentesi strutturali: assimilazione di un gruppo di somma.
        for i, figlio in enumerate(figli_nodo):
            if isinstance(figlio, Gruppo) and isinstance(figlio.nodo, Operazione) \
                    and not figlio.nodo.unario and figlio.nodo.operatore == "+":
                nuovi = list(figli_nodo)
                nuovi[i:i + 1] = list(figli(figlio.nodo))

                def trasforma_gruppo(r: Any, p: tuple[int, ...] = percorso,
                                     n: tuple[Any, ...] = tuple(nuovi)) -> Any:
                    return sostituisci(r, p, somma_termini(list(n)))

                risultato.append(Candidato(
                    "simili", f"Rimozione delle parentesi in {testo(figlio)}",
                    percorso, len(percorso), conta, (testo(figlio),), {}, trasforma_gruppo,
                ))
                conta += 1
        # Raggruppamento per parte letterale identica.
        gruppi: dict[tuple, list[int]] = {}
        coeff: dict[tuple, Fraction] = {}
        for i, figlio in enumerate(figli_nodo):
            try:
                c, lettera = coefficiente_e_lettera(figlio)
            except (ValueError, ZeroDivisionError):
                continue
            if lettera == ("costante",):
                continue  # i numeri sono competenza del calcolo aritmetico
            gruppi.setdefault(lettera, []).append(i)
            coeff[lettera] = coeff.get(lettera, Fraction(0)) + c
        for lettera, indici in gruppi.items():
            if len(indici) < 2:
                continue
            base = rimuovi_coefficiente(figli_nodo[indici[0]])
            nuovo_termine = termina_con_coefficiente(coeff[lettera], base)
            nuovi = [f for k, f in enumerate(figli_nodo) if k not in indici]
            nuovi.insert(min(indici), nuovo_termine)

            def trasforma_simili(r: Any, p: tuple[int, ...] = percorso,
                                 n: tuple[Any, ...] = tuple(nuovi)) -> Any:
                return sostituisci(r, p, somma_termini(list(n)))

            risultato.append(Candidato(
                "simili",
                "Riduzione dei termini simili: "
                + " + ".join(testo(figli_nodo[i]) for i in indici)
                + f" = {testo(nuovo_termine)}",
                percorso, len(percorso), conta,
                tuple(testo(figli_nodo[i]) for i in indici), {}, trasforma_simili,
            ))
            conta += 1
    return risultato


def _nega_termine(termine: Any) -> Any:
    """Cambia il segno di un termine di somma senza introdurre doppi segni."""
    if isinstance(termine, Operazione) and termine.unario and termine.operatore == "-":
        return termine.figli[0]
    if isinstance(termine, Numero):
        return Numero(-termine.valore)
    return Operazione("-", (termine,), unario=True)


def _prodotto_fattori(fattori: list[Any]) -> Any:
    """Prodotto dei fattori dati, senza many-fattori inutili."""
    utili = [f for f in fattori if not (isinstance(f, Numero) and f.valore == 1)]
    if not utili:
        return Numero(1)
    if len(utili) == 1:
        return utili[0]
    return Operazione("*", tuple(utili))


def _candidati_algebrica(radice: Any) -> list[Candidato]:
    """Sviluppo effettivo delle parentesi annidate.

    Vengono generate due trasformazioni reali, entrambe a diminuire il numero
    di gruppi: il prodotto di una somma e una somma con un gruppo preceduto da
    segno meno. È la parte che mancava per risolvere le equazioni con più
    livelli di parentesi senza saltare alla soluzione finale.
    """
    risultato: list[Candidato] = []
    conta = 0
    for percorso, nodo in iter_nodi(radice):
        if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "+":
            for indice, figlio in enumerate(nodo.figli):
                if not (isinstance(figlio, Operazione) and figlio.unario
                        and figlio.operatore == "-"
                        and isinstance(figlio.figli[0], Gruppo)):
                    continue
                parti = termini_somma(figlio.figli[0].nodo)
                if len(parti) < 2:
                    continue
                nuovi = (list(nodo.figli[:indice])
                         + [_nega_termine(parte) for parte in parti]
                         + list(nodo.figli[indice + 1:]))
                nuovo = somma_termini(nuovi)

                def trasforma_meno(r: Any, p: tuple[int, ...] = percorso,
                                   n: Any = nuovo) -> Any:
                    return sostituisci(r, p, n)

                risultato.append(Candidato(
                    "algebrica",
                    f"Sviluppo delle parentesi precedute dal segno meno: {testo(figlio)}",
                    percorso, len(percorso), conta, (testo(figlio),), {}, trasforma_meno,
                ))
                conta += 1
        if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "*":
            for indice, figlio in enumerate(nodo.figli):
                if not isinstance(figlio, Gruppo):
                    continue
                interno = figlio.nodo
                if not (isinstance(interno, Operazione) and not interno.unario
                        and interno.operatore in ("+", "-")):
                    continue
                parti = termini_somma(interno)
                if len(parti) < 2:
                    continue
                altri = [f for k, f in enumerate(nodo.figli) if k != indice]
                termine_nuovi = [_prodotto_fattori(altri + [parte]) for parte in parti]
                nuovo = somma_termini(termine_nuovi)

                def trasforma_prodotto(r: Any, p: tuple[int, ...] = percorso,
                                       n: Any = nuovo) -> Any:
                    return sostituisci(r, p, n)

                risultato.append(Candidato(
                    "algebrica",
                    f"Sviluppo del prodotto {testo(nodo)}",
                    percorso, len(percorso), conta, (testo(nodo),), {}, trasforma_prodotto,
                ))
                conta += 1
    return risultato


def trova_candidati(radice: Any, categorie: tuple[str, ...] = CATEGORIE) -> list[Candidato]:
    risultato: list[Candidato] = []
    if "calcolo" in categorie:
        risultato.extend(_candidati_calcolo(radice))
    if "cancellazione" in categorie:
        risultato.extend(_candidati_cancellazione(radice))
    if "simili" in categorie:
        risultato.extend(_candidati_simili(radice))
    if "algebrica" in categorie:
        risultato.extend(_candidati_algebrica(radice))
    return risultato


PRIORITA_CATEGORIA = {"cancellazione": 0, "simili": 1, "algebrica": 2, "calcolo": 3}


def _indipendenti(p: tuple[int, ...], q: tuple[int, ...]) -> bool:
    """Due trasformazioni sono indipendenti se nessuna è dentro l'altra."""
    return p[:len(q)] != q and q[:len(p)] != p


def _ordina(candidati: list[Candidato], granularita: Granularita) -> list[Candidato]:
    inverso = granularita.ordine != "larghezza"
    chiave_ordine = lambda c: (
        -c.profondita if inverso else c.profondita,
        PRIORITA_CATEGORIA.get(c.categoria, 9),
        -c.precedenza,
        c.indice,
    )
    candidati = sorted(candidati, key=chiave_ordine)
    if granularita.seed:
        rng = random.Random(granularita.seed)
        gruppi: dict[tuple[int, str], list[Candidato]] = {}
        for candidato in candidati:
            gruppi.setdefault((candidato.profondita, candidato.categoria), []).append(candidato)
        ordinati: list[Candidato] = []
        for chiave_gruppo in sorted(gruppi, key=lambda k: (-k[0] if inverso else k[0],
                                                        PRIORITA_CATEGORIA.get(k[1], 9))):
            gruppo = gruppi[chiave_gruppo][:]
            rng.shuffle(gruppo)
            ordinati.extend(gruppo)
        return ordinati
    return candidati


def esegui_un_passaggio(radice: Any, granularita: Granularita,
                        categorie: tuple[str, ...] | None = None,
                        condizioni: tuple[str, ...] = ()) -> Passaggio | None:
    """Applica una o più trasformazioni valide e restituisce il passaggio.

    Non modifica mai ``radice``: tutto viene ricostruito con nuovi nodi.
    """
    categorie = categorie or granularita.categorie
    limite = granularita.massimo_effettivo
    corrente = radice
    operazioni: list[Candidato] = []
    annotazioni: dict[tuple[int, ...], str] = {}
    categoria_raggruppata: str | None = None
    percorsi_raggruppati: list[tuple[int, ...]] = []
    iterazioni = 0
    while limite is None or len(operazioni) < limite:
        iterazioni += 1
        if iterazioni > 200:
            break
        candidati = _ordina(trova_candidati(corrente, categorie), granularita)
        if not candidati:
            break
        if granularita.modalita == "raggruppati":
            if categoria_raggruppata is None:
                categoria_raggruppata = candidati[0].categoria
            # Raggruppa operazioni indipendenti della stessa categoria anche a
            # profondità diverse, purché non siano annidate l'una nell'altra.
            candidati = [
                c for c in candidati
                if c.categoria == categoria_raggruppata
                and all(_indipendenti(c.percorso, p) for p in percorsi_raggruppati)
            ]
            if not candidati:
                break
        scelto = candidati[0]
        nuovo = scelto.applica(corrente)
        if chiave(nuovo) == chiave(corrente) or (
            not scelto.annotazioni and mml.mathml(nuovo) == mml.mathml(corrente)
        ):
            # Evita trasformazioni che non cambiano la struttura o la rappresentazione.
            if len(candidati) == 1:
                break
            for alternativa in candidati[1:]:
                prova = alternativa.applica(corrente)
                if chiave(prova) != chiave(corrente) and (
                    alternativa.annotazioni or mml.mathml(prova) != mml.mathml(corrente)
                ):
                    scelto, nuovo = alternativa, prova
                    break
            else:
                break
        corrente = nuovo
        operazioni.append(scelto)
        annotazioni.update(scelto.annotazioni)
        percorsi_raggruppati.append(scelto.percorso)
        if granularita.modalita == "uno":
            break
    if not operazioni:
        return None
    categoria = operazioni[0].categoria
    descrizioni = tuple(op.descrizione for op in operazioni)
    prima_valore = _valore_sicuro(radice)
    dopo_valore = _valore_sicuro(corrente)
    return Passaggio(
        indice=0,
        prima=radice,
        dopo=corrente,
        operazioni=descrizioni,
        categoria=categoria,
        elementi=tuple(e for op in operazioni for e in op.elementi),
        annotazioni=annotazioni,
        condizioni=condizioni,
        descrizione="; ".join(descrizioni),
        mathml_prima=mml.mathml(radice, annotazioni),
        mathml_dopo=mml.mathml(corrente),
        testo_prima=testo(radice),
        testo_dopo=testo(corrente),
        valore_prima=prima_valore,
        valore_dopo=dopo_valore,
    )


def trova_semplificazioni(radice: Any, categorie: tuple[str, ...] = CATEGORIE) -> list[dict[str, Any]]:
    """Elenco leggibile delle trasformazioni attualmente applicabili."""
    return [
        {
            "categoria": c.categoria,
            "descrizione": c.descrizione,
            "elementi": list(c.elementi),
            "percorso": c.percorso,
        }
        for c in trova_candidati(radice, categorie)
    ]
