"""API pubbliche dei quattro moduli matematici condivisi."""

from .calcoli import (
    calcolo_totale,
    frazione_nodo,
    gruppo,
    numero,
    prodotto,
    valore_elemento,
)
from .generazione import (
    casuale_intero,
    crea_esercizio,
    denominatori_ammessi,
    genera_annidata,
    genera_denominatore,
    genera_espressione,
    genera_frazione,
    genera_intero,
    genera_prodotto_frazioni,
    genera_prodotto_interi,
    shuffle_espressione,
)
from .svolgimento import svolgimento_passo_passo, svolgimento_stesso_livello
from .visualizzazione import (
    barrato,
    frazione,
    mat,
    mn,
    mo,
    mostra_espressione,
    normalizza_matematica_html,
    parentesi,
    riga,
)

__all__ = [
    "numero", "frazione_nodo", "prodotto", "gruppo",
    "valore_elemento", "calcolo_totale",
    "casuale_intero", "denominatori_ammessi", "genera_denominatore",
    "genera_frazione", "genera_prodotto_frazioni",
    "genera_intero", "genera_prodotto_interi",
    "genera_espressione", "genera_annidata", "crea_esercizio",
    "shuffle_espressione",
    "svolgimento_passo_passo", "svolgimento_stesso_livello",
    "mn", "mo", "mat", "riga", "parentesi", "frazione", "barrato",
    "normalizza_matematica_html", "mostra_espressione",
]
