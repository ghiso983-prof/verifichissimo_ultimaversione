"""Retta numerica e insiemi soluzione del motore grafico V7."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Iterable

from .svg import SVG, estremi, scala


@dataclass(frozen=True)
class PuntoRetta:
    """Punto critico sulla retta, con significato matematico esplicito."""

    valore: Any
    tipo: str = "critico"
    etichetta: str = ""

    def __post_init__(self) -> None:
        if self.tipo not in ("soluzione", "escluso", "zero_numeratore",
                             "zero_denominatore", "critico"):
            raise ValueError(f"Tipo di punto non supportato: {self.tipo}")


@dataclass(frozen=True)
class IntervalloGrafico:
    """Intervallo aperto o chiuso da disegnare sulla retta."""

    inizio: Any | None
    fine: Any | None
    aperto_inizio: bool = True
    aperto_fine: bool = True
    tipo: str = "soluzione"

    def __post_init__(self) -> None:
        if self.tipo not in ("soluzione", "esclusione"):
            raise ValueError(f"Tipo di intervallo non supportato: {self.tipo}")

    def __str__(self) -> str:
        sinistra = "-∞" if self.inizio is None else str(self.inizio)
        destra = "+∞" if self.fine is None else str(self.fine)
        a = "(" if self.aperto_inizio else "["
        b = ")" if self.aperto_fine else "]"
        return f"{a}{sinistra}; {destra}{b}"


_COLORI = {
    "soluzione": "#16853b",
    "esclusione": "#b3261e",
    "escluso": "#b3261e",
    "zero_numeratore": "#1f5aa6",
    "zero_denominatore": "#8e24aa",
    "critico": "#555555",
}


def _riferimenti_asse(minimo: float, massimo: float) -> list[float]:
    ampiezza = massimo - minimo
    if ampiezza <= 0:
        return [0.0]
    import math
    grezzo = ampiezza / 8.0
    potenza = 10 ** math.floor(math.log10(grezzo))
    passo = potenza
    for mult in (1, 2, 5, 10):
        if ampiezza / (mult * potenza) <= 9:
            passo = mult * potenza
            break
    k0 = math.ceil((minimo - 1e-9) / passo)
    k1 = math.floor((massimo + 1e-9) / passo)
    return [k * passo for k in range(k0, k1 + 1)]


def _a_float(valore: Any) -> float:
    if hasattr(valore, "valore_approssimato"):
        return float(valore.valore_approssimato())
    return float(Fraction(valore))


def retta_numerica(
    punti: Iterable[PuntoRetta] = (),
    intervalli: Iterable[IntervalloGrafico] = (),
    *,
    titolo: str = "",
    larghezza: int = 680,
    altezza: int = 230,
) -> SVG:
    """Genera una retta graduata con punti critici e insiemi soluzione."""
    punti = tuple(sorted(punti, key=lambda p: _a_float(p.valore)))
    intervalli = tuple(intervalli)
    numeri = [p.valore for p in punti]
    for intervallo in intervalli:
        if intervallo.inizio is not None:
            numeri.append(intervallo.inizio)
        if intervallo.fine is not None:
            numeri.append(intervallo.fine)
    minimo, massimo = estremi(numeri or [Fraction(-1), Fraction(1)], 0.18)
    x0, x1 = 54, larghezza - 42
    y0 = 96
    svg = SVG(larghezza, altezza, f"Retta numerica: {titolo or 'insieme soluzione'}")

    def px(valore: Any) -> float:
        return scala(valore, minimo, massimo, x0, x1)

    if titolo:
        svg.testo(larghezza / 2, 22, titolo, colore="#111111", dimensione=12.5)

    svg.asse(x0 - 14, y0, x1 + 16, y0)
    posizioni_critiche = [px(p.valore) for p in punti]
    for intervallo in intervalli:
        for estremo in (intervallo.inizio, intervallo.fine):
            if estremo is not None:
                posizioni_critiche.append(px(estremo))
    # Tacchetta ed etichetta sono disegnate insieme: una tacca senza numero
    # (o un numero ripetuto sopra un punto critico) non è più possibile.
    for riferimento in _riferimenti_asse(minimo, massimo):
        x = px(riferimento)
        if not all(abs(x - xc) > 22 for xc in posizioni_critiche):
            continue
        svg.linea(x, y0 - 5, x, y0 + 5, colore="#888888", spessore=1)
        etichetta_num = str(int(round(riferimento))) if abs(riferimento - round(riferimento)) < 1e-9 else f"{riferimento:g}"
        svg.testo(x, y0 + 16, etichetta_num, colore="#666666", dimensione=9.5)

    poli_valori = {_a_float(p.valore) for p in punti if p.tipo == "zero_denominatore"}
    for intervallo in intervalli:
        y = y0 - 28 if intervallo.tipo == "soluzione" else y0 + 44
        colore = _COLORI[intervallo.tipo]
        sinistra = x0 if intervallo.inizio is None else px(intervallo.inizio)
        destra = x1 if intervallo.fine is None else px(intervallo.fine)
        svg.linea(sinistra, y, destra, y, colore=colore, spessore=4.8,
                  tratteggio="5 4" if intervallo.tipo == "esclusione" else None)
        segno_txt = "+" if intervallo.tipo == "soluzione" else "−"
        if destra - sinistra > 24:
            svg.testo((sinistra + destra) / 2, y - 8, segno_txt, colore=colore, dimensione=11)
        for estremo, x, aperto in (
            (intervallo.inizio, sinistra, intervallo.aperto_inizio),
            (intervallo.fine, destra, intervallo.aperto_fine),
        ):
            if estremo is None:
                continue
            is_polo = any(abs(_a_float(estremo) - pv) < 1e-12 for pv in poli_valori)
            if is_polo:
                svg.poligono([(x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)],
                             riempimento="#ffffff", colore=_COLORI["zero_denominatore"], spessore=1.8)
            elif aperto:
                svg.cerchio(x, y, 4.5, riempimento="#ffffff", colore=colore, spessore=1.7)
            else:
                svg.cerchio(x, y, 4.5, riempimento=colore, colore=colore)

    livelli_y: list[float] = []
    ultimo_x_per_livello: list[float] = []
    for punto in punti:
        x = px(punto.valore)
        colore = _COLORI[punto.tipo]
        svg.linea(x, y0 - 6, x, y0 + 6, colore=colore, spessore=1.5)
        if punto.tipo == "soluzione":
            svg.cerchio(x, y0, 5.5, riempimento=colore, colore=colore)
        elif punto.tipo == "escluso":
            svg.cerchio(x, y0, 5.5, riempimento="#ffffff", colore=colore, spessore=2)
        elif punto.tipo == "zero_numeratore":
            svg.poligono([(x, y0 - 7), (x - 6, y0 + 5), (x + 6, y0 + 5)],
                         riempimento=colore, colore=colore, spessore=0.5)
        elif punto.tipo == "zero_denominatore":
            svg.poligono([(x, y0 - 6), (x + 6, y0), (x, y0 + 6), (x - 6, y0)],
                         riempimento="#ffffff", colore=colore, spessore=1.8)
        else:
            svg.cerchio(x, y0, 3.2, riempimento=colore, colore=colore)

        etichetta = punto.etichetta or str(punto.valore)
        livello = 0
        while livello < len(ultimo_x_per_livello) and x - ultimo_x_per_livello[livello] < 120:
            livello += 1
        if livello == len(ultimo_x_per_livello):
            ultimo_x_per_livello.append(x)
        else:
            ultimo_x_per_livello[livello] = x
        y_lbl = y0 + 72 + livello * 16
        livelli_y.append(y_lbl)
        x_txt = max(65.0, min(larghezza - 65.0, x))
        svg.testo(x_txt, y_lbl, etichetta, colore=colore, dimensione=10.5)

    y_legenda = altezza - 12
    svg.testo(44, y_legenda, "━━ soluzione (+)", colore=_COLORI["soluzione"], dimensione=10, ancoraggio="start")
    svg.testo(178, y_legenda, "- - escluso (−)", colore=_COLORI["escluso"], dimensione=10, ancoraggio="start")
    svg.testo(302, y_legenda, "▲ zero numeratore", colore=_COLORI["zero_numeratore"], dimensione=10, ancoraggio="start")
    svg.testo(452, y_legenda, "◆ zero denominatore (∄)", colore=_COLORI["zero_denominatore"], dimensione=10, ancoraggio="start")
    return svg


def da_studio_segno(studio: Any, *, titolo: str = "") -> SVG:
    """Costruisce la retta direttamente da uno studio del segno del motore."""
    punti = [PuntoRetta(v, "zero_numeratore", f"zero numeratore {v}")
             for v in studio.zeri_numeratore]
    punti += [PuntoRetta(v, "zero_denominatore", f"zero denominatore {v}")
              for v in studio.zeri_denominatore]
    intervalli = [
        IntervalloGrafico(i.inizio, i.fine, i.aperto_inizio, i.aperto_fine,
                          "soluzione" if i.soluzione else "esclusione")
        for i in studio.intervalli
    ]
    return retta_numerica(punti, intervalli, titolo=titolo or studio.frazione)
