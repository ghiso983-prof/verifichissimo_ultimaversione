"""Frazioni algebriche, condizioni di esistenza e risolutori fratti."""

from .frazione import (
    FrazioneAlgebrica, elimina_denominatori, elimina_denominatori_strutturato,
)
from .polynomial import (
    McmStrutturato, Scomposizione, da_nodo, fattori_da_barrare, mcd, mcm,
    mcm_strutturato, nodo_fattore, scomponi, Polinomio,
)
from .risolutori import (
    Intervallo, RisultatoRisoluzione, RisultatoSistema, StudioSegno,
    confronto_numerico, interseconda_condizioni, intersezione_condizioni,
    risolvi_equazione_fratta, risolvi_sistema, risolvi_sistema_disequazioni,
    studia_segno,
)

__all__ = [
    "FrazioneAlgebrica", "elimina_denominatori", "elimina_denominatori_strutturato",
    "Polinomio", "da_nodo", "mcd", "mcm", "McmStrutturato", "Scomposizione",
    "mcm_strutturato", "scomponi", "nodo_fattore", "fattori_da_barrare",
    "RisultatoRisoluzione", "StudioSegno", "Intervallo",
    "RisultatoSistema", "risolvi_equazione_fratta", "studia_segno",
    "confronto_numerico", "interseconda_condizioni", "intersezione_condizioni",
    "risolvi_sistema", "risolvi_sistema_disequazioni",
]
