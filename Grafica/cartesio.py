"""Piano cartesiano, rette, parabole, funzioni e sistemi del motore grafico V7."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Iterable

from Motore.nodi import Funzione, Gruppo, Numero, Operazione, Radice, Variabile
from Motore.parser import parse

from .svg import SVG

_CLIP_COUNTER = itertools.count(1)


def _passo_griglia(ampiezza: float, max_tacche: int = 16) -> float:
    """Sceglie un passo intero/pulito per non affollare griglia e numerazioni."""
    if ampiezza <= max_tacche:
        return 1.0
    grezzo = ampiezza / max_tacche
    potenza = 10 ** math.floor(math.log10(grezzo))
    for mult in (1, 2, 5, 10):
        passo = mult * potenza
        if ampiezza / passo <= max_tacche:
            return float(passo)
    return float(10 * potenza)


@dataclass
class _Tela:
    svg: SVG
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    sx: float
    sy: float
    bx: float
    by: float
    margine_x: float = 46.0
    margine_y: float = 38.0
    clip_id: str = ""

    def px(self, x: Any) -> float:
        return self.bx + float(x) * self.sx

    def py(self, y: Any) -> float:
        return self.by - float(y) * self.sy

    def visibile(self, x: Any, y: Any) -> bool:
        return self.xmin <= float(x) <= self.xmax and self.ymin <= float(y) <= self.ymax

    def clampa_testo_x(self, px: float, margine: float = 28.0) -> float:
        return max(self.margine_x + margine, min(self.svg.larghezza - self.margine_x - margine, px))

    def clampa_testo_y(self, py: float, margine: float = 14.0) -> float:
        return max(self.margine_y + margine, min(self.svg.altezza - self.margine_y - margine, py))


def _formatta_tacca(valore: float) -> str:
    if abs(valore - round(valore)) < 1e-9:
        return str(int(round(valore)))
    return f"{valore:g}"


def piano_cartesiano(
    xmin: float = -6, xmax: float = 6, ymin: float = -5, ymax: float = 5,
    *, larghezza: int = 640, altezza: int = 420, titolo: str = "",
) -> _Tela:
    """Crea assi graduati e griglia; restituisce la tela per le primitive."""
    if xmax <= xmin:
        xmax = xmin + 2
    if ymax <= ymin:
        ymax = ymin + 2
    margine_x, margine_y = 46, 38
    sx = (larghezza - 2 * margine_x) / (xmax - xmin)
    sy = (altezza - 2 * margine_y) / (ymax - ymin)
    bx = margine_x - xmin * sx
    by = margine_y + ymax * sy
    clip_id = f"clip-cartesio-{next(_CLIP_COUNTER)}"
    svg = SVG(larghezza, altezza, f"Piano cartesiano: {titolo or 'grafici'}")
    svg.aggiungi_clip_rettangolo(
        clip_id, margine_x, margine_y,
        larghezza - 2 * margine_x, altezza - 2 * margine_y,
    )
    tela = _Tela(svg, xmin, xmax, ymin, ymax, sx, sy, bx, by, margine_x, margine_y, clip_id)
    svg.rettangolo(margine_x, margine_y, larghezza - 2 * margine_x,
                   altezza - 2 * margine_y, riempimento="#ffffff")

    passo_x = _passo_griglia(xmax - xmin)
    k_x0 = math.ceil((xmin - 1e-9) / passo_x)
    k_x1 = math.floor((xmax + 1e-9) / passo_x)
    for k in range(k_x0, k_x1 + 1):
        x = k * passo_x
        if abs(x) < 1e-9:
            continue
        px = tela.px(x)
        svg.linea(px, margine_y, px, altezza - margine_y, colore="#e8e8e8", spessore=0.7)
        svg.testo(px, altezza - margine_y + 15, _formatta_tacca(x), dimensione=9, colore="#777777")

    passo_y = _passo_griglia(ymax - ymin, max_tacche=14)
    k_y0 = math.ceil((ymin - 1e-9) / passo_y)
    k_y1 = math.floor((ymax + 1e-9) / passo_y)
    for k in range(k_y0, k_y1 + 1):
        y = k * passo_y
        if abs(y) < 1e-9:
            continue
        py = tela.py(y)
        svg.linea(margine_x, py, larghezza - margine_x, py, colore="#e8e8e8", spessore=0.7)
        svg.testo(margine_x - 8, py + 3, _formatta_tacca(y), dimensione=9, colore="#777777",
                  ancoraggio="end")

    y_asse = tela.py(0) if ymin <= 0 <= ymax else (altezza - margine_y if 0 < ymin else margine_y)
    x_asse = tela.px(0) if xmin <= 0 <= xmax else (margine_x if 0 < xmin else larghezza - margine_x)
    svg.freccia(margine_x - 10, y_asse, larghezza - margine_x + 8, y_asse,
                colore="#333333", spessore=1.3, punta=7)
    svg.freccia(x_asse, altezza - margine_y + 10, x_asse, margine_y - 8,
                colore="#333333", spessore=1.3, punta=7)
    svg.testo(min(larghezza - 12, larghezza - margine_x + 14), y_asse + 4, "x", dimensione=11)
    svg.testo(min(larghezza - 16, x_asse + 10), max(14, margine_y - 6), "y", dimensione=11)
    if xmin <= 0 <= xmax and ymin <= 0 <= ymax:
        svg.testo(max(margine_x + 6, x_asse - 8), min(altezza - 8, y_asse + 13), "0",
                  dimensione=9, colore="#777777")
    if titolo:
        svg.testo(larghezza / 2, 20, titolo, dimensione=13, colore="#111111")
    return tela


def valuta_nodo(nodo: Any, valore: float, variabile: str = "x") -> float:
    """Valutazione numerica limitata ai nodi supportati dal motore."""
    if isinstance(nodo, Gruppo):
        return valuta_nodo(nodo.nodo, valore, variabile)
    if isinstance(nodo, Numero):
        return float(nodo.valore)
    if isinstance(nodo, Variabile):
        if nodo.nome != variabile:
            raise ValueError(f"Variabile non supportata: {nodo.nome}")
        return valore
    if isinstance(nodo, Radice):
        indice = valuta_nodo(nodo.indice, valore, variabile)
        radicando = valuta_nodo(nodo.radicando, valore, variabile)
        return math.copysign(abs(radicando) ** (1 / indice), radicando)
    if isinstance(nodo, Funzione):
        if len(nodo.argomenti) != 1:
            raise ValueError("Funzione non supportata nel grafico")
        argomento = valuta_nodo(nodo.argomenti[0], valore, variabile)
        funzioni = {"sen": math.sin, "cos": math.cos, "tan": math.tan,
                    "log": math.log, "ln": math.log}
        if nodo.nome not in funzioni:
            raise ValueError(f"Funzione non supportata nel grafico: {nodo.nome}")
        return funzioni[nodo.nome](argomento)
    if isinstance(nodo, Operazione):
        figli = [valuta_nodo(f, valore, variabile) for f in nodo.figli]
        if nodo.unario and nodo.operatore == "-":
            return -figli[0]
        if nodo.unario and nodo.operatore == "+":
            return figli[0]
        if nodo.operatore == "+":
            return sum(figli)
        if nodo.operatore == "-":
            return figli[0] - figli[1]
        if nodo.operatore == "*":
            risultato = 1
            for figlio in figli:
                risultato *= figlio
            return risultato
        if nodo.operatore == "/":
            return figli[0] / figli[1]
        if nodo.operatore == "^":
            return figli[0] ** figli[1]
    raise ValueError("Nodo non supportato nel grafico")


def curva(tela: _Tela, espressione: str, *, colore: str = "#1f5aa6",
          spessore: float = 2, variabile: str = "x", campioni: int = 320) -> _Tela:
    """Disegna una funzione generica campionandone l'espressione strutturata."""
    nodo = parse(espressione) if isinstance(espressione, str) else espressione
    margine_y = (tela.ymax - tela.ymin) * 0.5
    segmento: list[tuple[float, float]] = []
    for i in range(campioni + 1):
        x = tela.xmin + (tela.xmax - tela.xmin) * i / campioni
        try:
            y = valuta_nodo(nodo, x, variabile)
            if not math.isfinite(y):
                raise ValueError("valore non finito")
        except (ValueError, ZeroDivisionError, OverflowError):
            if len(segmento) > 1:
                tela.svg.polilinea(segmento, colore=colore, spessore=spessore,
                                   clip_path=tela.clip_id or None)
            segmento = []
            continue
        if tela.ymin - margine_y <= y <= tela.ymax + margine_y:
            segmento.append((tela.px(x), tela.py(y)))
        elif len(segmento) > 1:
            tela.svg.polilinea(segmento, colore=colore, spessore=spessore,
                               clip_path=tela.clip_id or None)
            segmento = []
    if len(segmento) > 1:
        tela.svg.polilinea(segmento, colore=colore, spessore=spessore,
                           clip_path=tela.clip_id or None)
    return tela


def _intersezioni_retta_rettangolo(
    a: float, b: float, c: float, xmin: float, xmax: float, ymin: float, ymax: float,
) -> list[tuple[float, float]]:
    """Restituisce i due punti di intersezione di a*x + b*y + c = 0 con il rettangolo."""
    candidati: list[tuple[float, float]] = []
    eps = 1e-9
    if abs(b) > eps:
        for x in (xmin, xmax):
            y = -(a * x + c) / b
            if ymin - eps <= y <= ymax + eps:
                candidati.append((x, max(ymin, min(ymax, y))))
    if abs(a) > eps:
        for y in (ymin, ymax):
            x = -(b * y + c) / a
            if xmin - eps <= x <= xmax + eps:
                candidati.append((max(xmin, min(xmax, x)), y))
    unici: list[tuple[float, float]] = []
    for px, py in candidati:
        if not any(abs(px - ux) < 1e-6 and abs(py - uy) < 1e-6 for ux, uy in unici):
            unici.append((px, py))
    return unici


def retta(tela: _Tela, a: Any, b: Any, c: Any, *, colore: str = "#1f5aa6",
          etichetta: str = "") -> _Tela:
    """Disegna la retta a*x + b*y + c = 0 ritagliata nell'area del grafico."""
    a, b, c = float(a), float(b), float(c)
    if abs(a) < 1e-12 and abs(b) < 1e-12:
        return tela
    estremi = _intersezioni_retta_rettangolo(a, b, c, tela.xmin, tela.xmax, tela.ymin, tela.ymax)
    if len(estremi) >= 2:
        p1, p2 = estremi[0], estremi[-1]
        tela.svg.linea(
            tela.px(p1[0]), tela.py(p1[1]),
            tela.px(p2[0]), tela.py(p2[1]),
            colore=colore, spessore=2, clip_path=tela.clip_id or None,
        )
        if etichetta:
            t_pos = 0.78
            xm = p1[0] + (p2[0] - p1[0]) * t_pos
            ym = p1[1] + (p2[1] - p1[1]) * t_pos
            tela.svg.testo(
                tela.clampa_testo_x(tela.px(xm), 36),
                tela.clampa_testo_y(tela.py(ym) - 8, 14),
                etichetta, colore=colore, dimensione=11,
            )
    return tela


def parabola(tela: _Tela, a: Any = 1, b: Any = 0, c: Any = 0, *,
             colore: str = "#b3261e", etichetta: str = "") -> _Tela:
    """Disegna y = a*x² + b*x + c."""
    curva(tela, f"({a})*x^2+({b})*x+({c})", colore=colore)
    if etichetta:
        a_f, b_f, c_f = float(a), float(b), float(c)
        xv = -b_f / (2 * a_f) if a_f != 0 else 0.0
        x = max(tela.xmin + 0.5, min(tela.xmax - 0.5, xv))
        y = a_f * x * x + b_f * x + c_f
        tela.svg.testo(
            tela.clampa_testo_x(tela.px(x), 36),
            tela.clampa_testo_y(tela.py(y) - 10, 14),
            etichetta, colore=colore, dimensione=11,
        )
    return tela


def funzione_a_tratti(tela: _Tela, pezzi: Iterable[dict[str, Any]], *,
                      colore: str = "#00897b") -> _Tela:
    """Disegna una funzione a tratti definita da intervalli ed espressioni."""
    for pezzo in pezzi:
        # Il dominio richiesto non può essere superato: si interseca sempre
        # con la finestra visibile della tela.
        inizio = max(tela.xmin, float(pezzo.get("da", tela.xmin)))
        fine = min(tela.xmax, float(pezzo.get("a", tela.xmax)))
        if fine <= inizio:
            continue
        aperto_i = bool(pezzo.get("aperto_inizio", False))
        aperto_f = bool(pezzo.get("aperto_fine", False))
        campioni = max(8, int((fine - inizio) * 24))
        segmento: list[tuple[float, float]] = []
        nodo = parse(str(pezzo["espressione"]))
        for i in range(campioni + 1):
            if (i == 0 and aperto_i) or (i == campioni and aperto_f):
                continue
            x = inizio + (fine - inizio) * i / campioni
            try:
                y = valuta_nodo(nodo, x)
                if not math.isfinite(y):
                    continue
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            segmento.append((tela.px(x), tela.py(y)))
        if len(segmento) > 1:
            tela.svg.polilinea(
                segmento, colore=colore, spessore=2.2,
                clip_path=tela.clip_id or None,
            )
        for x, aperto in ((inizio, aperto_i), (fine, aperto_f)):
            if x < tela.xmin or x > tela.xmax:
                continue
            try:
                y = valuta_nodo(nodo, x)
                if not math.isfinite(y):
                    continue
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            tela.svg.cerchio(tela.px(x), tela.py(y), 4.5,
                             riempimento="#ffffff" if aperto else colore,
                             colore=colore, spessore=1.7,
                             clip_path=tela.clip_id or None)
    return tela


def punto(tela: _Tela, x: Any, y: Any, *, etichetta: str = "",
          pieno: bool = True, colore: str = "#16853b") -> _Tela:
    px, py = tela.px(x), tela.py(y)
    tela.svg.cerchio(px, py, 5,
                     riempimento=colore if pieno else "#ffffff",
                     colore=colore, spessore=2, clip_path=tela.clip_id or None)
    if etichetta:
        presso_bordo_dx = px > tela.svg.larghezza - tela.margine_x - 70
        ancoraggio = "end" if presso_bordo_dx else "start"
        tx = px - 8 if presso_bordo_dx else px + 8
        ty = tela.clampa_testo_y(py - 8, 12)
        tela.svg.testo(tx, ty, etichetta,
                       ancoraggio=ancoraggio, colore=colore, dimensione=11)
    return tela


def segmento(tela: _Tela, x1: Any, y1: Any, x2: Any, y2: Any, *,
             colore: str = "#333333", spessore: float = 1.6) -> _Tela:
    tela.svg.linea(tela.px(x1), tela.py(y1), tela.px(x2), tela.py(y2),
                   colore=colore, spessore=spessore, clip_path=tela.clip_id or None)
    return tela


def poligono(tela: _Tela, vertici: Iterable[tuple[Any, Any]], *,
             riempimento: str = "none", colore: str = "#333333") -> _Tela:
    tela.svg.poligono([(tela.px(x), tela.py(y)) for x, y in vertici],
                      riempimento=riempimento, colore=colore, clip_path=tela.clip_id or None)
    return tela


def vettore(tela: _Tela, x1: Any, y1: Any, x2: Any, y2: Any, *,
            colore: str = "#1f5aa6", etichetta: str = "") -> _Tela:
    tela.svg.freccia(tela.px(x1), tela.py(y1), tela.px(x2), tela.py(y2), colore=colore)
    if etichetta:
        tela.svg.testo(tela.px(x2) + 6, tela.py(y2) - 6, etichetta,
                       ancoraggio="start", colore=colore, dimensione=11)
    return tela


def coefficienti_retta(testo: str, *, x: str = "x", y: str = "y") -> tuple[Fraction, Fraction, Fraction]:
    """Converte 'a*x+b*y=c' nei coefficienti (a, b, c) di a*x+b*y+c=0."""
    from Motore import equazioni
    from Frazioni.risolutori import sostituisci_variabili
    from Motore.nodi import valore_esatto, Operazione

    eq = equazioni.da_testo(testo)
    nodo = Operazione("-", (eq.sinistra.radice, eq.destra.radice))
    costante = valore_esatto(sostituisci_variabili(nodo, {x: Fraction(0), y: Fraction(0)}))
    ax = valore_esatto(sostituisci_variabili(nodo, {x: Fraction(1), y: Fraction(0)})) - costante
    by = valore_esatto(sostituisci_variabili(nodo, {x: Fraction(0), y: Fraction(1)})) - costante
    # Qui c è il termine noto di a*x + b*y + c = 0.
    return ax, by, costante


def intersezione_rette(prima: tuple[Any, Any, Any],
                       seconda: tuple[Any, Any, Any]) -> tuple[Fraction, Fraction] | None:
    """Intersezione esatta di due rette, o None se parallele."""
    a, b, c = (Fraction(v) for v in prima)
    d, e, f = (Fraction(v) for v in seconda)
    determinante = a * e - b * d
    if determinante == 0:
        return None
    return ((b * f - c * e) / determinante, (c * d - a * f) / determinante)


def sistema_lineare(equazioni_testo: Iterable[str], *, larghezza: int = 640,
                    altezza: int = 420, titolo: str = "Sistema lineare") -> SVG:
    """Disegna un sistema di due rette con intersezione evidenziata."""
    testi = tuple(equazioni_testo)
    if len(testi) != 2:
        raise ValueError("Il sistema grafico supporta due equazioni")
    coefficienti = [coefficienti_retta(t) for t in testi]
    soluzione = intersezione_rette(*coefficienti)
    valori_x = [float(-c / a) for a, b, c in coefficienti if b == 0 and a != 0]
    valori_y = [float(-c / b) for a, b, c in coefficienti if a == 0 and b != 0]
    if soluzione is not None:
        valori_x.append(float(soluzione[0]))
        valori_y.append(float(soluzione[1]))
    centro_x = sum(valori_x) / len(valori_x) if valori_x else 0.0
    centro_y = sum(valori_y) / len(valori_y) if valori_y else 0.0
    # Includi l'origine se vicina al centro così gli assi restano ben visibili.
    if abs(centro_x) <= 5:
        centro_x = 0.0
    if abs(centro_y) <= 4:
        centro_y = 0.0
    dx = max([abs(v - centro_x) for v in valori_x] + [0.0])
    dy = max([abs(v - centro_y) for v in valori_y] + [0.0])
    raggio_x = max(6.0, min(24.0, max(3.5 + dx * 1.4, (3.5 + dy * 1.4) / 0.75)))
    raggio_y = max(4.5, raggio_x * 0.75)
    tela = piano_cartesiano(
        centro_x - raggio_x, centro_x + raggio_x,
        centro_y - raggio_y, centro_y + raggio_y,
        larghezza=larghezza, altezza=altezza, titolo=titolo,
    )
    for indice, ((a, b, c), testo) in enumerate(zip(coefficienti, testi)):
        retta(tela, a, b, c, colore=("#1f5aa6", "#b3261e")[indice], etichetta=testo)
    if soluzione is not None:
        punto(tela, *soluzione, etichetta=f"({soluzione[0]}; {soluzione[1]})")
    else:
        tela.svg.testo(tela.svg.larghezza / 2, altezza - 10,
                       "Retta parallela o coincidente: nessuna intersezione unica",
                       colore="#b3261e", dimensione=11)
    return tela.svg
