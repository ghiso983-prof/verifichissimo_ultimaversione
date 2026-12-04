"""Nodi ricorsivi del motore simbolico di Verifichissimo V7.

La struttura è un albero sintattico (AST): ogni nodo conserva la propria
gerarchia, quindi le parentesi e le precedenze non sono mai dedotte da un
confronto testuale. I nodi sono immutabili: le trasformazioni costruiscono
nuovi alberi e non modificano mai l'espressione di partenza.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Iterator

Nodo = Any


def _frazione(valore: Any) -> Fraction:
    if isinstance(valore, Fraction):
        return valore
    if isinstance(valore, Numero):
        return valore.valore
    return Fraction(valore)


@dataclass(frozen=True)
class Numero:
    """Numero esatto (razionale). Nessun arrotondamento floating point."""

    valore: Fraction
    testo: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "valore", _frazione(self.valore))


@dataclass(frozen=True)
class Variabile:
    nome: str


@dataclass(frozen=True)
class Funzione:
    nome: str
    argomenti: tuple[Nodo, ...] = ()


@dataclass(frozen=True)
class Radice:
    indice: Nodo
    radicando: Nodo


@dataclass(frozen=True)
class Operazione:
    operatore: str
    figli: tuple[Nodo, ...]
    unario: bool = False


@dataclass(frozen=True)
class Gruppo:
    """Parentesi strutturali: conservano la gerarchia delle operazioni."""

    nodo: Nodo
    esplicito: bool = True


@dataclass(frozen=True)
class DefinizioneFunzione:
    """Definizione esplicita ``f(x) = ...``, distinta dalla sua applicazione."""

    nome: str
    parametro: str
    espressione: Nodo


# ---------------------------------------------------------------------------
# Navigazione
# ---------------------------------------------------------------------------


def figli(nodo: Nodo) -> tuple[Nodo, ...]:
    if isinstance(nodo, (Operazione, Funzione)):
        return nodo.figli if isinstance(nodo, Operazione) else nodo.argomenti
    if isinstance(nodo, Gruppo):
        return (nodo.nodo,)
    if isinstance(nodo, Radice):
        return (nodo.indice, nodo.radicando)
    return ()


def nodo_in(nodo: Nodo, percorso: tuple[int, ...]) -> Nodo:
    corrente = nodo
    for indice in percorso:
        corrente = figli(corrente)[indice]
    return corrente


def sostituisci(nodo: Nodo, percorso: tuple[int, ...], nuovo: Nodo) -> Nodo:
    if not percorso:
        return nuovo
    indice, *resto = percorso
    figli_attuali = list(figli(nodo))
    figli_attuali[indice] = sostituisci(figli_attuali[indice], tuple(resto), nuovo)
    if isinstance(nodo, Operazione):
        return Operazione(nodo.operatore, tuple(figli_attuali), nodo.unario)
    if isinstance(nodo, Funzione):
        return Funzione(nodo.nome, tuple(figli_attuali))
    if isinstance(nodo, Gruppo):
        return Gruppo(figli_attuali[0], nodo.esplicito)
    if isinstance(nodo, Radice):
        return Radice(figli_attuali[0], figli_attuali[1])
    raise TypeError(f"Nodo non composto: {nodo!r}")


def iter_nodi(nodo: Nodo, percorso: tuple[int, ...] = ()) -> Iterator[tuple[tuple[int, ...], Nodo]]:
    yield percorso, nodo
    for indice, figlio in enumerate(figli(nodo)):
        yield from iter_nodi(figlio, percorso + (indice,))


def profondita(percorso: tuple[int, ...]) -> int:
    return len(percorso)


# ---------------------------------------------------------------------------
# Chiavi strutturali
# ---------------------------------------------------------------------------


def chiave(nodo: Nodo) -> tuple:
    """Chiave di uguaglianza strutturale, indipendente dal testo stampato."""
    if isinstance(nodo, Numero):
        return ("num", nodo.valore)
    if isinstance(nodo, Variabile):
        return ("var", nodo.nome)
    if isinstance(nodo, Funzione):
        return ("fun", nodo.nome, tuple(chiave(a) for a in nodo.argomenti))
    if isinstance(nodo, Radice):
        return ("rad", chiave(nodo.indice), chiave(nodo.radicando))
    if isinstance(nodo, Gruppo):
        return chiave(nodo.nodo)
    if isinstance(nodo, Operazione):
        return ("op", nodo.operatore, nodo.unario, tuple(chiave(f) for f in nodo.figli))
    return ("grezzo", repr(nodo))


def uguali(a: Nodo, b: Nodo) -> bool:
    return chiave(a) == chiave(b)


def _chiave_non_numerica(nodo: Nodo) -> tuple:
    if isinstance(nodo, Numero):
        return ("costante",)
    if isinstance(nodo, Gruppo):
        return _chiave_non_numerica(nodo.nodo)
    if isinstance(nodo, Operazione) and nodo.operatore == "*" and not nodo.unario:
        parti = [_chiave_non_numerica(f) for f in nodo.figli]
        parti = [p for p in parti if p != ("costante",)]
        return ("prodotto", tuple(sorted(parti, key=repr))) if parti else ("costante",)
    if isinstance(nodo, Operazione) and nodo.operatore == "/" and not nodo.unario and len(nodo.figli) == 2:
        n = _chiave_non_numerica(nodo.figli[0])
        d = _chiave_non_numerica(nodo.figli[1])
        if d == ("costante",):
            return n
        return ("quoziente", n, d)
    if isinstance(nodo, Operazione) and nodo.operatore == "-" and nodo.unario:
        return _chiave_non_numerica(nodo.figli[0])
    return chiave(nodo)


def coefficiente_e_lettera(nodo: Nodo) -> tuple[Fraction, tuple]:
    """Separa il coefficiento razionale dalla parte letterale di un termine."""
    coefficiente = Fraction(1)
    parti: list[tuple] = []

    def raccogli(corrente: Nodo, inverso: bool = False) -> None:
        nonlocal coefficiente
        if isinstance(corrente, Gruppo):
            raccogli(corrente.nodo, inverso)
            return
        if isinstance(corrente, Numero):
            coefficiente = coefficiente / corrente.valore if inverso else coefficiente * corrente.valore
            return
        if isinstance(corrente, Operazione) and not corrente.unario and corrente.operatore == "*":
            for figlio in corrente.figli:
                raccogli(figlio, inverso)
            return
        if isinstance(corrente, Operazione) and not corrente.unario and corrente.operatore == "/":
            if len(corrente.figli) != 2:
                raise ValueError("Divisione non binaria")
            raccogli(corrente.figli[0], inverso)
            raccogli(corrente.figli[1], not inverso)
            return
        if isinstance(corrente, Operazione) and corrente.unario and corrente.operatore == "-":
            coefficiente = -coefficiente if not inverso else -coefficiente
            raccogli(corrente.figli[0], inverso)
            return
        parti.append(_chiave_non_numerica(corrente))

    raccogli(nodo)
    parti = [p for p in parti if p != ("costante",)]
    if not parti:
        return coefficiente, ("costante",)
    return coefficiente, ("prodotto", tuple(sorted(parti, key=repr)))


def parte_letterale(nodo: Nodo) -> tuple:
    return coefficiente_e_lettera(nodo)[1]


def rimuovi_coefficiente(nodo: Nodo) -> Nodo:
    """Restituisce il termine privo di fattori numerici (coefficiente 1)."""
    if isinstance(nodo, Numero):
        return Numero(1)
    if isinstance(nodo, Gruppo):
        return Gruppo(rimuovi_coefficiente(nodo.nodo), nodo.esplicito)
    if isinstance(nodo, Operazione) and nodo.operatore == "*" and not nodo.unario:
        residui = [rimuovi_coefficiente(f) for f in nodo.figli]
        residui = [r for r in residui if not (isinstance(r, Numero) and r.valore == 1)]
        if not residui:
            return Numero(1)
        if len(residui) == 1:
            return residui[0]
        return Operazione("*", tuple(residui))
    if isinstance(nodo, Operazione) and nodo.operatore == "/" and not nodo.unario and len(nodo.figli) == 2:
        numeratore, denominatore = nodo.figli
        if isinstance(denominatore, Numero):
            return rimuovi_coefficiente(numeratore)
        return Operazione("/", (rimuovi_coefficiente(numeratore), denominatore))
    if isinstance(nodo, Operazione) and nodo.unario and nodo.operatore == "-":
        return rimuovi_coefficiente(nodo.figli[0])
    return nodo


def termina_con_coefficiente(coefficiente: Fraction, base: Nodo) -> Nodo:
    if isinstance(base, Numero) and base.valore == 1:
        return Numero(coefficiente)
    if coefficiente == 1:
        return base
    if coefficiente == -1:
        return Operazione("-", (base,), unario=True)
    return Operazione("*", (Numero(coefficiente), base))


# ---------------------------------------------------------------------------
# Valutazione esatta e testo
# ---------------------------------------------------------------------------


def valore_esatto(nodo: Nodo) -> Fraction:
    """Valuta le sole parti numeriche; solleva ValueError se ci sono simboli."""
    if isinstance(nodo, Numero):
        return nodo.valore
    if isinstance(nodo, Gruppo):
        return valore_esatto(nodo.nodo)
    if isinstance(nodo, Operazione):
        valori = [valore_esatto(f) for f in nodo.figli]
        if nodo.operatore == "+":
            return sum(valori, Fraction(0))
        if nodo.operatore == "-":
            if nodo.unario:
                return -valori[0]
            risultato = valori[0]
            for valore in valori[1:]:
                risultato -= valore
            return risultato
        if nodo.operatore == "*":
            risultato = Fraction(1)
            for valore in valori:
                risultato *= valore
            return risultato
        if nodo.operatore == "/":
            risultato = valori[0]
            for valore in valori[1:]:
                risultato /= valore
            return risultato
        if nodo.operatore == "^" and len(valori) == 2:
            base, esponente = valori
            if esponente.denominator != 1:
                raise ValueError("Esponente non intero")
            return base ** int(esponente)
    raise ValueError(f"Espressione non numerica: {testo(nodo)}")


def testo(nodo: Nodo) -> str:
    if isinstance(nodo, Numero):
        if nodo.testo:
            return nodo.testo
        if nodo.valore.denominator == 1:
            return str(nodo.valore.numerator)
        return f"{nodo.valore.numerator}/{nodo.valore.denominator}"
    if isinstance(nodo, Variabile):
        return nodo.nome
    if isinstance(nodo, Funzione):
        return f"{nodo.nome}({','.join(testo(a) for a in nodo.argomenti)})"
    if isinstance(nodo, Radice):
        return f"radice({testo(nodo.indice)},{testo(nodo.radicando)})"
    if isinstance(nodo, Gruppo):
        return f"({testo(nodo.nodo)})"
    if isinstance(nodo, Operazione):
        if nodo.unario:
            segno = "-" if nodo.operatore == "-" else "+"
            return segno + testo(nodo.figli[0])
        if nodo.operatore == "^":
            return f"{testo(nodo.figli[0])}^{testo(nodo.figli[1])}"
        if nodo.operatore == "/" and len(nodo.figli) == 2:
            return f"{testo(nodo.figli[0])}/{testo(nodo.figli[1])}"
        return "(" + nodo.operatore.join(testo(f) for f in nodo.figli) + ")"
    return str(nodo)


def sostituisci_variabile(nodo: Nodo, nome: str, valore: Nodo) -> Nodo:
    """Sostituisce tutte le occorrenze di una variabile con un argomento."""
    if isinstance(nodo, Variabile):
        return valore if nodo.nome == nome else nodo
    if isinstance(nodo, Numero):
        return nodo
    if isinstance(nodo, Gruppo):
        return Gruppo(sostituisci_variabile(nodo.nodo, nome, valore), nodo.esplicito)
    if isinstance(nodo, Funzione):
        return Funzione(nodo.nome, tuple(sostituisci_variabile(a, nome, valore) for a in nodo.argomenti))
    if isinstance(nodo, Radice):
        return Radice(sostituisci_variabile(nodo.indice, nome, valore),
                      sostituisci_variabile(nodo.radicando, nome, valore))
    if isinstance(nodo, Operazione):
        return Operazione(nodo.operatore,
                          tuple(sostituisci_variabile(f, nome, valore) for f in nodo.figli),
                          nodo.unario)
    return nodo


def contiene_variabile(nodo: Nodo, nome: str) -> bool:
    return any(isinstance(n, Variabile) and n.nome == nome for _, n in iter_nodi(nodo))


def termini_somma(nodo: Nodo) -> list[Nodo]:
    """Appiattisce somme e sottrazioni mantenendo i segni nei termini."""
    if isinstance(nodo, Gruppo):
        return termini_somma(nodo.nodo)
    if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore in ("+", "-"):
        risultato: list[Nodo] = []
        for indice, figlio in enumerate(nodo.figli):
            parti = termini_somma(figlio)
            if nodo.operatore == "-" and indice > 0:
                parti = [Operazione("-", (p,), unario=True) if not (
                    isinstance(p, Operazione) and p.unario and p.operatore == "-"
                ) else p.figli[0] for p in parti]
            risultato.extend(parti)
        return risultato
    if isinstance(nodo, Numero) and nodo.valore == 0:
        return []
    return [nodo]


def somma_termini(termini: list[Nodo]) -> Nodo:
    utili = [t for t in termini if not (isinstance(t, Numero) and t.valore == 0)]
    if not utili:
        return Numero(0)
    if len(utili) == 1:
        return utili[0]
    return Operazione("+", tuple(utili))
