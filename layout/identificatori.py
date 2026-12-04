"""Identificativi stabili delle pagine e dei pannelli dell'interfaccia."""

from __future__ import annotations

ID_PAGINE = (
    "genera_verifiche",
    "verifiche_per_livelli",
    "genera_esercizi",
    "testa_libreria",
    "gestisci_classi",
    "gestisci_misure",
    "librerie_ia",
    "modifica_generale",
)

VOCI_PAGINE = (
    "Genera verifiche",
    "Verifiche per livelli",
    "Genera esercizi",
    "Testa libreria",
    "Gestisci classi",
    "Gestisci misure",
    "Librerie / IA",
    "Modifica generale",
)

# La pagina classi è l'unica, nel programma originale, senza QScrollArea.
PAGINE_SCROLLABILI = frozenset(ID_PAGINE) - {"gestisci_classi"}


def id_pagina(indice: int) -> str:
    return ID_PAGINE[indice]


def indice_pagina(identificativo: str) -> int:
    return ID_PAGINE.index(identificativo)


def nome_widget_pagina(identificativo: str) -> str:
    return f"pagina_{identificativo}"


def nome_dock(identificativo: str) -> str:
    return f"dock_{identificativo}"


def titolo_dock(identificativo: str) -> str:
    return VOCI_PAGINE[indice_pagina(identificativo)]
