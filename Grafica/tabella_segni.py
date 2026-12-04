"""Tabella semplice e generica dello studio del segno.

Il componente riceve uno o più insiemi soluzione (insiemi di intervalli con
estremi esatti) e costruisce automaticamente:

* i valori critici distinti, ordinati, ricavati dagli estremi e dai poli;
* una sola riga di numeri e pallini in alto;
* una riga di segni per insieme soluzione;
* le linee verticali dai pallini verso il basso.

Non disegna parabole, aree colorate né tratteggi: è una tabella di segni,
riutilizzabile da qualsiasi generatore.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any, Iterable, Sequence

from .svg import SVG


def _frazione(valore: Any) -> Fraction:
    """Converte in frazione esatta senza passare per numeri approssimati."""
    if isinstance(valore, Fraction):
        return valore
    return Fraction(str(valore))


def _intervalli_insiemi(insiemi: Any) -> list[list[Any]]:
    """Normalizza un insieme solo o una sequenza di insiemi."""
    if hasattr(insiemi, "inizio") or hasattr(insiemi, "start"):
        return [[insiemi]]
    sequenza = list(insiemi)
    if not sequenza:
        return []
    primo = sequenza[0]
    if hasattr(primo, "inizio") or hasattr(primo, "start"):
        return [sequenza]
    return [list(insieme) for insieme in sequenza]


def _dati_intervallo(intervallo: Any) -> tuple[Any, Any, bool, bool]:
    inizio = getattr(intervallo, "inizio", getattr(intervallo, "start", None))
    fine = getattr(intervallo, "fine", getattr(intervallo, "end", None))
    aperto_inizio = bool(getattr(intervallo, "aperto_inizio",
                                 getattr(intervallo, "open_start", True)))
    aperto_fine = bool(getattr(intervallo, "aperto_fine",
                               getattr(intervallo, "open_end", True)))
    return inizio, fine, aperto_inizio, aperto_fine


def _contiene(intervallo: Any, campione: Fraction) -> bool:
    inizio, fine, aperto_inizio, aperto_fine = _dati_intervallo(intervallo)
    if inizio is not None:
        sinistra = _frazione(inizio)
        if campione < sinistra or (campione == sinistra and aperto_inizio):
            return False
    if fine is not None:
        destra = _frazione(fine)
        if campione > destra or (campione == destra and aperto_fine):
            return False
    return True


def tabella_segni_insiemi(
    insiemi: Any,
    *,
    poli: Iterable[Any] = (),
    nomi: Sequence[str] | None = None,
    titolo: str = "Studio del segno",
    larghezza: int = 760,
) -> SVG:
    """Costruisce la tabella dei segni di uno o più insiemi soluzione.

    ``insiemi`` è un intervallo/sequenza di intervalli (un solo insieme) oppure
    una sequenza di insiemi. Ogni intervallo deve esporre ``inizio``, ``fine``,
    ``aperto_inizio`` e ``aperto_fine``; ``poli`` sono punti esclusi dal dominio.
    """
    gruppi = _intervalli_insiemi(insiemi)
    valori_critici: set[Fraction] = set()
    for gruppo in gruppi:
        for intervallo in gruppo:
            inizio, fine, _, _ = _dati_intervallo(intervallo)
            if inizio is not None:
                valori_critici.add(_frazione(inizio))
            if fine is not None:
                valori_critici.add(_frazione(fine))
    poli_esatti = {_frazione(p) for p in poli}
    valori_critici.update(poli_esatti)
    critici = sorted(valori_critici)

    # Un valore critico che divide una soluzione senza esserne estremo lascia
    # lo stesso segno nelle due colonne: il campione di ogni colonna basta.
    if critici:
        campioni = [critici[0] - 1] + [
            (sinistra + destra) / 2 for sinistra, destra in zip(critici, critici[1:])
        ] + [critici[-1] + 1]
    else:
        campioni = [Fraction(0)]

    righe: list[tuple[str, list[str]]] = []
    for indice, gruppo in enumerate(gruppi):
        nome = nomi[indice] if nomi and indice < len(nomi) else f"S{indice + 1}"
        segni = [
            "+" if any(_contiene(intervallo, campione) for intervallo in gruppo) else "−"
            for campione in campioni
        ]
        righe.append((nome, segni))

    etichette_pallini: list[tuple[Fraction, bool]] = []
    for valore in critici:
        chiusi = [
            not aperto
            for gruppo in gruppi for intervallo in gruppo
            for inizio, fine, aperto_inizio, aperto_fine in [_dati_intervallo(intervallo)]
            for estremo, aperto in ((inizio, aperto_inizio), (fine, aperto_fine))
            if estremo is not None and _frazione(estremo) == valore
        ]
        pieno = bool(chiusi) and all(chiusi) and valore not in poli_esatti
        etichette_pallini.append((valore, pieno))

    numero_colonne = len(critici) + 1
    larghezza_etichette = 104
    x_sinistra = larghezza_etichette + 16
    x_destra = larghezza - 16
    passo = (x_destra - x_sinistra) / numero_colonne
    y_numero = 30 if titolo else 19
    y_pallino = y_numero + 16
    y_inizio_tabella = y_pallino + 14
    altezza_riga = 26
    y_fine = y_inizio_tabella + max(1, len(righe)) * altezza_riga + 8

    svg = SVG(larghezza, y_fine + 6, titolo)
    if titolo:
        svg.testo(larghezza / 2, 14, titolo, dimensione=12.5, colore="#111111")

    # Numeri e pallini: una sola volta, in alto, mai ripetuti nelle righe.
    for indice, (valore, pieno) in enumerate(etichette_pallini, start=1):
        x = x_sinistra + indice * passo
        svg.testo(x, y_numero, str(valore), dimensione=10.5, colore="#222222")
        svg.cerchio(x, y_pallino, 5,
                    riempimento="#111111" if pieno else "#ffffff",
                    colore="#111111", spessore=1.5)

    # Linee verticali: partono sotto i pallini e attraversano la tabella.
    for indice in range(1, numero_colonne):
        x = x_sinistra + indice * passo
        svg.linea(x, y_pallino + 6, x, y_fine - 4, colore="#777777", spessore=1)

    # Linee orizzontali: una in più rispetto al numero di insiemi soluzione.
    for indice in range(len(righe) + 1):
        y = y_inizio_tabella + indice * altezza_riga
        svg.linea(x_sinistra, y, x_destra, y, colore="#333333", spessore=1.1)

    for indice_riga, (nome, segni) in enumerate(righe):
        y_testo = y_inizio_tabella + (indice_riga + 1) * altezza_riga - 8
        svg.testo(12, y_testo + 4, nome, ancoraggio="start", dimensione=11,
                  colore="#0b4f9c")
        for indice_colonna, segno in enumerate(segni):
            x = x_sinistra + (indice_colonna + 0.5) * passo
            svg.testo(x, y_testo + 4, segno, dimensione=14,
                      colore="#16853b" if segno == "+" else "#b3261e")
    return svg


__all__ = ["tabella_segni_insiemi"]
