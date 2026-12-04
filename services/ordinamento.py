"""Criterio alfabetico comune per alunni e nominativi della classe.

Le funzioni restituiscono sempre copie o chiavi: i dati originali degli
alunni non vengono mai riordinati sul posto.
"""

from __future__ import annotations

import unicodedata
from typing import Iterable, Sequence


def normalizza_testo(testo: object) -> str:
    """Testo minuscolo, senza spazi ridondanti e senza accenti."""
    valore = " ".join(str(testo or "").split()).casefold()
    decomposto = unicodedata.normalize("NFD", valore)
    return "".join(
        carattere for carattere in decomposto
        if not unicodedata.combining(carattere)
    )


def chiave_ordinamento_alunno(alunno: dict) -> tuple[str, str]:
    """Cognome e poi nome, usando esclusivamente i campi strutturati."""
    return (
        normalizza_testo(alunno.get("cognome", "")),
        normalizza_testo(alunno.get("nome", "")),
    )


def chiave_ordinamento_nominativo(nominativo: object) -> str:
    """Ordinamento di un nominativo già composto come 'Cognome Nome'."""
    return normalizza_testo(nominativo)


def ordina_alunni(alunni: Iterable[dict]) -> list[dict]:
    """Copie degli alunni ordinate per cognome e, in caso di parità, nome."""
    return sorted(
        (dict(alunno) for alunno in alunni or []),
        key=chiave_ordinamento_alunno,
    )


def indici_ordinati_alunni(alunni: Sequence[dict]) -> list[int]:
    """Indici originali in ordine alfabetico, per non perdere le associazioni."""
    return sorted(
        range(len(alunni)),
        key=lambda indice: chiave_ordinamento_alunno(alunni[indice]),
    )
