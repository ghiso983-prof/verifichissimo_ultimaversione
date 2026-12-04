"""Frazioni algebriche costruite sull'AST del motore V7.

La frazione non duplica le espressioni: numeratore e denominatore sono
``espressioni``. Le viste polinomiali servono solo per fattori, zeri e MCM.
Le condizioni di esistenza originarie non vengono mai cancellate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable

from Motore import espressioni
from Motore.nodi import Numero, Operazione

from .polynomial import Polinomio, da_nodo, mcd, mcm, mcm_strutturato


def _condizione_zero(polinomio: Polinomio | None, etichetta: str, variabile: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if polinomio is None:
        return (f"{etichetta}≠0",), ("zeros_non_determinati",)
    radici = polinomio.radici_razionali()
    if polinomio.grado > 0 and len(radici) < polinomio.grado:
        return (f"{etichetta}≠0",), ("zeros_parzialmente_determinati",)
    condizioni = tuple(f"{variabile}≠{radice}" for radice in sorted(radici))
    return condizioni or (f"{etichetta}≠0",), ()


def _unione(*gruppi: Iterable[str]) -> tuple[str, ...]:
    risultato: list[str] = []
    for gruppo in gruppi:
        for condizione in gruppo:
            if condizione not in risultato:
                risultato.append(condizione)
    return tuple(risultato)


@dataclass(frozen=True)
class FrazioneAlgebrica:
    """n(x)/d(x) con condizioni di esistenza conservate."""

    numeratore: espressioni
    denominatore: espressioni
    condizioni: tuple[str, ...] = ()
    variabile: str = "x"
    limiti: tuple[str, ...] = ()
    spiegazione: str = ""

    @classmethod
    def da_testo(cls, numeratore: str, denominatore: str, *, variabile: str = "x",
                 condizioni: Iterable[str] = ()) -> "FrazioneAlgebrica":
        n = espressioni(numeratore)
        d = espressioni(denominatore)
        pol_d = da_nodo(d.radice, variabile)
        if pol_d is not None and pol_d.grado == 0 and pol_d.coefficienti[0] == 0:
            raise ZeroDivisionError("Denominatore identicamente nullo nella frazione algebrica")
        cond, limiti = _condizione_zero(pol_d, str(denominatore), variabile)
        return cls(n, d, _unione(condizioni, cond), variabile, limiti,
                   f"Costruzione di {numeratore}/{denominatore}")

    @property
    def polinomio_n(self) -> Polinomio | None:
        return da_nodo(self.numeratore.radice, self.variabile)

    @property
    def polinomio_d(self) -> Polinomio | None:
        return da_nodo(self.denominatore.radice, self.variabile)

    def zeri_numeratore(self) -> tuple[Fraction, ...]:
        polinomio = self.polinomio_n
        return tuple(sorted(polinomio.radici_razionali())) if polinomio is not None else ()

    def zeri_denominatore(self) -> tuple[Fraction, ...]:
        polinomio = self.polinomio_d
        return tuple(sorted(polinomio.radici_razionali())) if polinomio is not None else ()

    def condizioni_testo(self) -> str:
        return ", ".join(self.condizioni) if self.condizioni else "nessuna condizione aggiuntiva"

    def _nuova(self, numeratore: Any, denominatore: Any, condizioni: Iterable[str],
               spiegazione: str, limiti: Iterable[str] = ()) -> "FrazioneAlgebrica":
        return FrazioneAlgebrica(
            numeratore if isinstance(numeratore, espressioni) else espressioni.da_nodo(numeratore),
            denominatore if isinstance(denominatore, espressioni) else espressioni.da_nodo(denominatore),
            _unione(condizioni), self.variabile, _unione(limiti, self.limiti), spiegazione,
        )

    def somma(self, altra: "FrazioneAlgebrica") -> "FrazioneAlgebrica":
        n1, d1 = self.numeratore.radice, self.denominatore.radice
        n2, d2 = altra.numeratore.radice, altra.denominatore.radice
        numeratore = Operazione("+", (
            Operazione("*", (n1, d2)),
            Operazione("*", (n2, d1)),
        ))
        denominatore = Operazione("*", (d1, d2))
        return self._nuova(numeratore, denominatore,
                           _unione(self.condizioni, altra.condizioni),
                           f"Somma di {self} e {altra}")

    def sottrazione(self, altra: "FrazioneAlgebrica") -> "FrazioneAlgebrica":
        n1, d1 = self.numeratore.radice, self.denominatore.radice
        n2, d2 = altra.numeratore.radice, altra.denominatore.radice
        numeratore = Operazione("-", (
            Operazione("*", (n1, d2)),
            Operazione("*", (n2, d1)),
        ))
        denominatore = Operazione("*", (d1, d2))
        return self._nuova(numeratore, denominatore,
                           _unione(self.condizioni, altra.condizioni),
                           f"Sottrazione di {altra} da {self}")

    def prodotto(self, altra: "FrazioneAlgebrica") -> "FrazioneAlgebrica":
        numeratore = Operazione("*", (self.numeratore.radice, altra.numeratore.radice))
        denominatore = Operazione("*", (self.denominatore.radice, altra.denominatore.radice))
        return self._nuova(numeratore, denominatore,
                           _unione(self.condizioni, altra.condizioni),
                           f"Prodotto di {self} e {altra}")

    def divisione(self, altra: "FrazioneAlgebrica") -> "FrazioneAlgebrica":
        numeratore = Operazione("*", (self.numeratore.radice, altra.denominatore.radice))
        denominatore = Operazione("*", (self.denominatore.radice, altra.numeratore.radice))
        condizioni, limiti = _condizione_zero(
            altra.polinomio_n, str(altra.numeratore), self.variabile)
        return self._nuova(numeratore, denominatore,
                           _unione(self.condizioni, altra.condizioni, condizioni),
                           f"Divisione di {self} per {altra}; il numeratore del divisore deve essere non nullo",
                           limiti)

    def fattori_comuni(self) -> tuple[Any, ...]:
        n, d = self.polinomio_n, self.polinomio_d
        if n is None or d is None:
            return ()
        divisore = mcd(n, d)
        if divisore.grado == 0 and divisore.coefficienti[0] == 1:
            return ()
        return divisore.fattori()

    def semplifica(self) -> "FrazioneAlgebrica":
        """Cancella solo fattori comuni; le condizioni originarie restano."""
        n, d = self.polinomio_n, self.polinomio_d
        if n is None or d is None:
            return self._nuova(self.numeratore.radice, self.denominatore.radice,
                               self.condizioni, "Semplificazione non supportata: struttura non polinomiale",
                               ("semplificazione_non_supportata",))
        divisore = mcd(n, d)
        qn, qd = n.dividi(divisore), d.dividi(divisore)
        if qn is None or qd is None:
            return self._nuova(self.numeratore.radice, self.denominatore.radice,
                               self.condizioni, "Semplificazione non esatta: nessuna cancellazione applicata",
                               ("semplificazione_non_supportata",))
        return self._nuova(qn.a_nodo(), qd.a_nodo(), self.condizioni,
                           f"Semplificazione di {self} tramite il fattore comune {divisore}")

    def mcm_con(self, altra: "FrazioneAlgebrica") -> Any:
        n, d = self.polinomio_d, altra.polinomio_d
        if n is None or d is None:
            return None
        return mcm([n, d])

    def mcm_strutturato_con(self, altra: "FrazioneAlgebrica") -> Any:
        """MCM con coefficiente, fattori distinti ed esponenti massimi."""
        n, d = self.polinomio_d, altra.polinomio_d
        if n is None or d is None:
            return None
        return mcm_strutturato([n, d])

    def a_mathml(self) -> str:
        return ("<math><mfrac>" + self.numeratore.a_mathml().removeprefix("<math>").removesuffix("</math>")
                + self.denominatore.a_mathml().removeprefix("<math>").removesuffix("</math>")
                + "</mfrac></math>")

    def __str__(self) -> str:
        return f"({self.numeratore})/({self.denominatore})"

    def __eq__(self, altro: object) -> bool:
        if not isinstance(altro, FrazioneAlgebrica):
            return NotImplemented
        return (self.numeratore == altro.numeratore
                and self.denominatore == altro.denominatore
                and self.condizioni == altro.condizioni)


def elimina_denominatori(frazioni: Iterable[FrazioneAlgebrica],
                         variabile: str = "x") -> Polinomio | None:
    """MCM esplicito dei denominatori; mai richiamato automaticamente."""
    polinomi = [f.polinomio_d for f in frazioni]
    if any(p is None for p in polinomi):
        return None
    return mcm([p for p in polinomi if p is not None])


def elimina_denominatori_strutturato(frazioni: Iterable[FrazioneAlgebrica],
                                     variabile: str = "x") -> Any:
    """MCM dei denominatori con la struttura necessaria ai passaggi."""
    polinomi = [f.polinomio_d for f in frazioni]
    if any(p is None for p in polinomi):
        return None
    return mcm_strutturato([p for p in polinomi if p is not None])
