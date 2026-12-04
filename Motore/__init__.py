"""Motore matematico simbolico autonomo di Verifichissimo V7.

API principale::

    from Motore import espressioni, equazioni, Granularita

    e = espressioni("2*5-6+7*4-21")
    passaggi = e.semplifica_passaggi(Granularita.uno())
    risultato = e.risultato()          # Fraction(11, 1)

    eq = equazioni.da_testo("3x+5=2x+5")
    sequenza = eq.passaggi()
    soluzione = eq.risolvi()
"""

from .espressioni import espressioni
from .equazioni import equazioni, PassaggioEquazione
from .forma_normale import FormaNormale
from .trasformazioni import CATEGORIE, Granularita, Passaggio, trova_semplificazioni
from .nodi import (
    DefinizioneFunzione, Funzione, Gruppo, Numero, Operazione, Radice, Variabile,
)
from .compatibilita import da_frac
from .parser import parse, ErroreParsing
from .mathml import sistema, mathml_equazione

__all__ = [
    "espressioni", "equazioni", "PassaggioEquazione", "Granularita", "Passaggio",
    "CATEGORIE", "trova_semplificazioni", "Numero", "Variabile", "Funzione",
    "Radice", "Operazione", "Gruppo", "DefinizioneFunzione", "FormaNormale", "parse",
    "ErroreParsing", "da_frac",
    "sistema", "mathml_equazione",
]
