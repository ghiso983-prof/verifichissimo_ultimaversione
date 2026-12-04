"""Parser ricorsivo da testo matematico ad albero sintattico (AST).

Supporta numeri esatti, variabili, funzioni, radici, potenze, parentesi,
moltiplicazione implicita (``2x``, ``3(x+1)``, ``2sen(x)``) e le precedenze
standard. Non usa ``eval`` e non produce mai numeri floating point.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

from .nodi import Funzione, Gruppo, Numero, Operazione, Radice, Variabile

_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>\d+(?:\.\d+)?)"
    r"|(?P<id>[A-Za-zÀ-ÖØ-öø-ÿ_][A-Za-z0-9À-ÖØ-öø-ÿ_]*)"
    r"|(?P<sup>[⁰¹²³⁴⁵⁶⁷⁸⁹])"
    r"|(?P<rad>√)"
    r"|(?P<op>\*\*|≥|≤|[-+*/^(),=><])"
    r")"
)

_SUP = {"⁰": 0, "¹": 1, "²": 2, "³": 3, "⁴": 4, "⁵": 5, "⁶": 6, "⁷": 7, "⁸": 8, "⁹": 9}


class ErroreParsing(ValueError):
    pass


def _tokenizza(testo: str) -> list[tuple[str, str]]:
    risultato: list[tuple[str, str]] = []
    posizione = 0
    while posizione < len(testo):
        corrispondenza = _TOKEN.match(testo, posizione)
        if not corrispondenza:
            raise ErroreParsing(f"Carattere non riconosciuto in posizione {posizione}: {testo[posizione]!r}")
        tipo = corrispondenza.lastgroup or ""
        risultato.append((tipo, corrispondenza.group(tipo)))
        posizione = corrispondenza.end()
        if posizione == corrispondenza.start():
            raise ErroreParsing("Il parser non è avanzato: token non valido")
    risultato.append(("fine", ""))
    return risultato


class Parser:
    def __init__(self, testo: str):
        self.testo = testo
        self.tokeni = _tokenizza(testo)
        self.indice = 0

    @property
    def corrente(self) -> tuple[str, str]:
        return self.tokeni[self.indice]

    def _accetta(self, valore: str) -> bool:
        if self.corrente[1] == valore:
            self.indice += 1
            return True
        return False

    def _attendi(self, valore: str) -> None:
        if not self._accetta(valore):
            raise ErroreParsing(f"Atteso {valore!r}, trovato {self.corrente[1]!r}")

    def analizza(self) -> Any:
        if self.corrente[0] == "fine":
            raise ErroreParsing("Espressione vuota")
        nodo = self.espressione()
        if self.corrente[0] != "fine":
            raise ErroreParsing(f"Token inatteso: {self.corrente[1]!r}")
        return nodo

    def espressione(self) -> Any:
        nodo = self.termine()
        while self.corrente[1] in ("+", "-"):
            operatore = self.corrente[1]
            self.indice += 1
            destro = self.termine()
            if operatore == "-":
                destro = Operazione("-", (destro,), unario=True)
            nodo = Operazione("+", (nodo, destro))
        return nodo

    def _inizia_primario(self) -> bool:
        return self.corrente[0] in ("num", "id", "rad") or self.corrente[1] == "("

    def termine(self) -> Any:
        nodo = self.fattore()
        while True:
            if self.corrente[1] in ("*", "/"):
                operatore = self.corrente[1]
                self.indice += 1
                nodo = Operazione(operatore, (nodo, self.fattore()))
            elif self._inizia_primario():
                # Moltiplicazione implicita: 2x, 3(x+1), 2sen(x), 5√2.
                nodo = Operazione("*", (nodo, self.fattore()))
            else:
                break
        return nodo

    def fattore(self) -> Any:
        segno = 1
        while self.corrente[1] in ("+", "-"):
            if self.corrente[1] == "-":
                segno *= -1
            self.indice += 1
        nodo = self.potenza()
        if segno < 0:
            nodo = Operazione("-", (nodo,), unario=True)
        return nodo

    def potenza(self) -> Any:
        base = self.primario()
        if self.corrente[1] in ("^", "**"):
            self.indice += 1
            return Operazione("^", (base, self.fattore()))
        if self.corrente[0] == "sup":
            esponente = Numero(_SUP[self.corrente[1]])
            self.indice += 1
            return Operazione("^", (base, esponente))
        return base

    def primario(self) -> Any:
        tipo, valore = self.corrente
        if tipo == "num":
            self.indice += 1
            return Numero(Fraction(valore), testo=valore)
        if tipo == "rad":
            self.indice += 1
            if self.corrente[1] == "(":
                self.indice += 1
                radicando = self.espressione()
                self._attendi(")")
                return Radice(Numero(2), radicando)
            return Radice(Numero(2), self.fattore())
        if tipo == "id":
            self.indice += 1
            if self.corrente[1] == "(":
                self.indice += 1
                argomenti: list[Any] = []
                if self.corrente[1] != ")":
                    argomenti.append(self.espressione())
                    while self._accetta(","):
                        argomenti.append(self.espressione())
                self._attendi(")")
                return Funzione(valore, tuple(argomenti))
            return Variabile(valore)
        if valore == "(":
            self.indice += 1
            interno = self.espressione()
            self._attendi(")")
            return Gruppo(interno)
        if tipo == "sup":
            self.indice += 1
            return Numero(_SUP[valore])
        raise ErroreParsing(f"Primario non valido: {valore!r}")


def parse(testo: str) -> Any:
    """Analizza un'espressione e restituisce la radice dell'AST."""
    return Parser(str(testo)).analizza()
