"""Forma normale strutturata di un'espressione simbolica.

Raccoglie i termini simili in un dizionario ``chiave -> coefficiente``.
La chiave è quella prodotta da :func:`Motore.nodi.chiave`, quindi comprende
anche le funzioni: due ``sen(x)`` hanno la stessa chiave, mentre ``sen(x)``
e ``cos(x)`` no.

La classe non risolve equazioni e non valuta funzioni: stabilisce soltanto
la forma ridotta utile per riconoscere polinomi di grado 1 o 2. Le funzioni
con argomenti contenenti la variabile richiesta rendono l'espressione non
polinomiale; le funzioni con argomenti costanti contano come fattori costanti.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from .nodi import chiave


def _contiene_variabile(parte: Any, variabile: str) -> bool:
    if not isinstance(parte, tuple):
        return False
    if parte and parte[0] == "var" and len(parte) > 1 and parte[1] == variabile:
        return True
    return any(_contiene_variabile(figlio, variabile) for figlio in parte
               if isinstance(figlio, tuple))


def _grado_parte(parte: Any, variabile: str) -> int | None:
    """Grado della parte letterale rispetto a ``variabile``.

    Restituisce ``None`` quando la parte non è un monomio polinomiale.
    """
    if not isinstance(parte, tuple) or not parte:
        return 0
    tag = parte[0]
    if tag == "costante" or tag == "num":
        return 0
    if tag == "var":
        return 1 if len(parte) > 1 and parte[1] == variabile else 0
    if tag == "prodotto":
        gradi = [_grado_parte(figlio, variabile) for figlio in parte[1]]
        if any(grado is None for grado in gradi):
            return None
        return sum(gradi)
    if tag == "quoziente":
        return None
    if tag == "op" and len(parte) >= 4:
        operatore = parte[1]
        figli = parte[3]
        if operatore in ("+", "-"):
            gradi = [_grado_parte(figlio, variabile) for figlio in figli]
            if any(grado is None for grado in gradi):
                return None
            return max(gradi, default=0)
        if operatore == "*":
            gradi = [_grado_parte(figlio, variabile) for figlio in figli]
            if any(grado is None for grado in gradi):
                return None
            return sum(gradi)
        if operatore == "/" and not parte[2]:
            return None
        if operatore == "^" and not parte[2] and len(figli) == 2:
            base = _grado_parte(figli[0], variabile)
            esponente = figli[1]
            if base is None or not isinstance(esponente, tuple) or esponente[0] != "num":
                return None
            valore = esponente[1]
            if valore.denominator != 1 or valore < 0:
                return None
            return base * int(valore)
        return 0
    if tag in ("fun", "rad"):
        # Funzione/radice con la variabile dentro: non è un monomio in x.
        # Senza la variabile è un fattore costante, pur restando simbolico.
        return None if _contiene_variabile(parte, variabile) else 0
    return 0


def _funzioni_con_variabile(parte: Any, variabile: str) -> bool:
    if not isinstance(parte, tuple) or not parte:
        return False
    if parte[0] in ("fun", "rad") and _contiene_variabile(parte, variabile):
        return True
    return any(_funzioni_con_variabile(figlio, variabile) for figlio in parte
               if isinstance(figlio, tuple))


def _chiave_monominio(grado: int) -> tuple:
    if grado == 0:
        return ("costante",)
    from .nodi import Numero, Operazione, Variabile
    if grado == 1:
        return ("var", "x")
    return chiave(Operazione("^", (Variabile("x"), Numero(grado))))


@dataclass
class FormaNormale:
    """Termini simili già sommati, indicizzati dalla chiave strutturale."""

    termini: dict[tuple, Fraction] = field(default_factory=dict)
    origine: str = "ast"

    def __post_init__(self) -> None:
        normalizzati: dict[tuple, Fraction] = {}
        for chiave_lettera, valore in self.termini.items():
            coefficiente = Fraction(valore)
            if coefficiente != 0:
                normalizzati[chiave_lettera] = coefficiente
        self.termini = normalizzati

    @property
    def is_zero(self) -> bool:
        return not self.termini

    def sottrai(self, altro: "FormaNormale") -> "FormaNormale":
        termini = dict(self.termini)
        for chiave_lettera, valore in altro.termini.items():
            risultato = termini.get(chiave_lettera, Fraction(0)) - valore
            if risultato == 0:
                termini.pop(chiave_lettera, None)
            else:
                termini[chiave_lettera] = risultato
        return FormaNormale(termini, origine="espressioni")

    def contiene_funzioni_variabili(self, variabile: str = "x") -> bool:
        return any(_funzioni_con_variabile(chiave_lettera, variabile)
                   for chiave_lettera in self.termini)

    def grado(self, variabile: str = "x") -> int | None:
        if self.is_zero:
            return 0
        gradi: list[int] = []
        for chiave_lettera in self.termini:
            grado = _grado_parte(chiave_lettera, variabile)
            if grado is None:
                return None
            gradi.append(grado)
        return max(gradi)

    def coefficienti(self, variabile: str = "x") -> list[Fraction]:
        grado = self.grado(variabile)
        if grado is None:
            return []
        risultato = [Fraction(0)] * (grado + 1)
        for chiave_lettera, valore in self.termini.items():
            indice = _grado_parte(chiave_lettera, variabile)
            if indice is not None and 0 <= indice <= grado:
                risultato[indice] += valore
        return risultato

    def classifica(self, variabile: str = "x") -> str:
        """Classifica la forma normale rispetto a ``variabile``."""
        if self.is_zero:
            return "identita"
        coefficienti = self.coefficienti(variabile)
        if not coefficienti:
            return "non_polinomiale"
        grado = self.grado(variabile)
        if grado is None or self.contiene_funzioni_variabili(variabile):
            return "non_polinomiale"
        a = coefficienti[2] if len(coefficienti) > 2 else Fraction(0)
        b = coefficienti[1] if len(coefficienti) > 1 else Fraction(0)
        if grado == 2 and a != 0:
            return "secondo_grado"
        if grado == 1 and b != 0:
            return "primo_grado"
        if grado == 0:
            return "costante"
        return "generica"


def da_termini(termini: dict[tuple, Fraction], origine: str = "ast") -> FormaNormale:
    """Costruisce una :class:`FormaNormale`, scartando i coefficienti nulli."""
    return FormaNormale(termini, origine=origine)


def monomio_x(grado: int) -> tuple:
    """Chiave strutturale del monomio ``x^grado``."""
    return _chiave_monominio(grado)
