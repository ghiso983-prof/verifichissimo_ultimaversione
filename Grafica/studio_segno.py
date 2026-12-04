"""Tabelle e diagramma del segno del motore grafico comune V7.

Entrambe le rappresentazioni leggono lo stesso oggetto ``StudioSegno``:
la tabella compatta e il diagramma sul piano cartesiano non effettuano
valutazioni indipendenti, quindi non possono dissonare.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from .svg import SVG, scala

# Colori scuri e ad alto contrasto, leggibili anche in bianco e nero.
COLORE_POSITIVO = "#0b3d16"
COLORE_NEGATIVO = "#7a1410"
COLORE_CRITICO = "#111111"


def _notazione_utente(testo: str) -> str:
    """Il prodotto mostrato all'utente usa sempre ``⋅``."""
    return str(testo).replace("*", "⋅")


def _segno(valore: Any) -> int:
    v = Fraction(valore) if not isinstance(valore, Fraction) else valore
    return (v > 0) - (v < 0)


def segno_fattore(zeri: tuple[Any, ...], segno_riferimento: Any, valore: Any) -> int:
    """Segno di un fattore lineare noto per radici e segno in un campione."""
    riferimento = Fraction(1) if not zeri else Fraction(zeri[0]) + 1
    contatore = sum(1 for z in zeri if riferimento < Fraction(z) <= Fraction(valore))
    parita = -1 if contatore % 2 else 1
    return _segno(segno_riferimento) * parita


def _colonne(studio: Any) -> list[tuple[str, Any, str, Any]]:
    """Colonne ordinate: punto critico e intervallo campione successivo."""
    intervalli = list(studio.intervalli)
    punti = list(studio.punti)
    colonne: list[tuple[str, Any, str, Any]] = []
    for indice, intervallo in enumerate(intervalli):
        inizio = (None if intervallo.inizio is None
                  else Fraction(intervallo.inizio))
        fine = None if intervallo.fine is None else Fraction(intervallo.fine)
        sinistra = inizio if inizio is not None else (fine - 1 if fine is not None else Fraction(-2))
        destra = fine if fine is not None else (inizio + 1 if inizio is not None else Fraction(2))
        colonne.append((str(intervallo), (sinistra + destra) / 2,
                        "intervallo", intervallo))
        if indice < len(punti):
            colonne.append((str(punti[indice]), Fraction(punti[indice]), "punto", None))
    return colonne


def _segno_frazione(studio: Any, valore: Any) -> int:
    """Segno esatto letto dai dati già calcolati dallo studio dei segni."""
    frazione = Fraction(valore)
    for intervallo in studio.intervalli:
        inizio, fine = intervallo.inizio, intervallo.fine
        if inizio is not None and frazione < Fraction(inizio):
            continue
        if inizio is not None and frazione == Fraction(inizio) and intervallo.aperto_inizio:
            continue
        if fine is not None and frazione > Fraction(fine):
            continue
        if fine is not None and frazione == Fraction(fine) and intervallo.aperto_fine:
            continue
        return int(intervallo.segno_frazione)
    for intervallo in studio.intervalli:
        if (intervallo.inizio is None and intervallo.fine is None):
            return int(intervallo.segno_frazione)
    return 0


def _righe(studio: Any, colonne: list[tuple[str, Any, str, Any]]) -> list[tuple[str, list[str]]]:
    """Righe della tabella: fattori, numeratore, denominatore, frazione, soluzione."""
    from Frazioni.risolutori import da_espressione
    from Motore.parser import parse

    espressione = da_espressione(parse(studio.frazione))
    polinomio_n = espressione.numeratore if espressione else None
    polinomio_d = espressione.denominatore if espressione else None

    def segno_polinomio(polinomio: Any, valore: Any) -> int:
        return _segno(polinomio.valuta(Fraction(valore))) if polinomio else 0

    righe: list[tuple[str, list[str]]] = []
    for nome, (zeri, segni) in studio.fattori.items():
        segno_riferimento = segni[0] if segni else Fraction(1)
        valori: list[str] = []
        for _, valore, _, _ in colonne:
            if Fraction(valore) in [Fraction(z) for z in zeri]:
                valori.append("0")
            else:
                segno = segno_fattore(zeri, segno_riferimento, valore)
                valori.append("+" if segno > 0 else "−")
        righe.append((nome, valori))
    valori_n: list[str] = []
    valori_d: list[str] = []
    valori_f: list[str] = []
    valori_s: list[str] = []
    for etichetta, valore, tipo, intervallo in colonne:
        sn = segno_polinomio(polinomio_n, valore) if polinomio_n else 0
        sd = segno_polinomio(polinomio_d, valore) if polinomio_d else 1
        valori_n.append("0" if sn == 0 else ("+" if sn > 0 else "−"))
        if sd == 0:
            valori_d.append("∥")
            valori_f.append("∥")
        else:
            valori_d.append("+" if sd > 0 else "−")
            sf = sn * sd
            valori_f.append("0" if sf == 0 else ("+" if sf > 0 else "−"))
        if tipo == "punto":
            ammesso = any(
                abs(Fraction(valore) - Fraction(estremo)) <= 0
                for finale in studio.soluzione
                for estremo in (finale.inizio, finale.fine) if estremo is not None
            ) and Fraction(valore) not in [Fraction(z) for z in studio.zeri_denominatore]
            valori_s.append("✓" if ammesso else "")
        else:
            valori_s.append("✓" if intervallo and intervallo.soluzione else "")
    righe += [
        ("numeratore", valori_n), ("denominatore", valori_d),
        ("frazione", valori_f), ("soluzione", valori_s),
    ]
    return righe


def tabella_segno(studio: Any, *, larghezza: int = 760, altezza: int | None = None) -> SVG:
    """Tabella compatta dei fattori, del segno finale e della soluzione."""
    colonne = _colonne(studio)
    righe = _righe(studio, colonne)
    passo_riga = 22
    alt = altezza or max(146, 38 + len(righe) * passo_riga + 16)
    svg = SVG(larghezza, alt, f"Studio del segno di {_notazione_utente(studio.frazione)}")
    larghezza_etichetta = 104
    passo = (larghezza - larghezza_etichetta - 20) / max(1, len(colonne))
    y_intestazione = 27
    for indice, (etichetta, _, _, _) in enumerate(colonne):
        x = larghezza_etichetta + 10 + (indice + 0.5) * passo
        svg.testo(x, y_intestazione, etichetta, dimensione=11)
        svg.linea(x, y_intestazione + 5, x, alt - 17, colore="#d8dde3", spessore=0.7)
    svg.linea(larghezza_etichetta, y_intestazione + 7,
              larghezza - 10, y_intestazione + 7, colore="#333333", spessore=1.1)
    for nr, (nome, valori) in enumerate(righe):
        y = y_intestazione + 19 + nr * passo_riga
        evidenziato = nome in ("frazione", "soluzione")
        svg.testo(8, y + 5, nome, ancoraggio="start", dimensione=12,
                  colore="#0b4f9c" if evidenziato else "#222222")
        for ic, valore in enumerate(valori):
            x = larghezza_etichetta + 10 + (ic + 0.5) * passo
            colore = {
                "0": "#5b2a86", "∥": COLORE_NEGATIVO, "✓": COLORE_POSITIVO,
                "+": COLORE_POSITIVO, "−": COLORE_NEGATIVO,
            }.get(valore, "#222222")
            svg.testo(x, y + 5, valore or "⋅", dimensione=18 if valore in ("+", "−") else 13,
                      colore=colore, grassetto=valore in ("+", "−"))
        svg.linea(8, y + 13, larghezza - 8, y + 13, colore="#eceff2", spessore=0.7)
    svg.testo(8, alt - 5, f"{_notazione_utente(studio.frazione)} {studio.operatore} 0 — "
              f"condizioni: {', '.join(studio.condizioni) or 'nessuna'}",
              ancoraggio="start", dimensione=11, colore="#555555")
    return svg


def _pattern_tratteggio(svg: SVG, identificativo: str, angolo: int) -> str:
    """Aggiunge un tratteggio diagonale leggibile anche in stampa."""
    svg.definizioni.append(
        f"<pattern id='{identificativo}' width='7' height='7' "
        f"patternUnits='userSpaceOnUse' patternTransform='rotate({angolo})'>"
        f"<line x1='0' y1='0' x2='0' y2='7' stroke='#7c8896' stroke-width='1.5'/>"
        f"</pattern>"
    )
    return f"url(#{identificativo})"


def _esclusi_condizioni(studio: Any) -> set[Fraction]:
    """Legge i punti esclusi dalle condizioni di esistenza del problema."""
    import re

    risultato: set[Fraction] = set()
    for condizione in studio.condizioni:
        corrispondenza = re.fullmatch(
            r"\s*[A-Za-z_]\w*\s*(?:≠|!=)\s*(.+?)\s*", str(condizione))
        if not corrispondenza:
            continue
        try:
            risultato.add(Fraction(corrispondenza.group(1).replace(" ", "")))
        except (ValueError, ZeroDivisionError):
            continue
    return risultato


def diagramma_segno(studio: Any, *, larghezza: int = 760,
                    altezza: int | None = None) -> SVG:
    """Diagramma cartesiano del segno, tratteggiato sopra/sotto l'asse x.

    I segni e i punti critici provengono esclusivamente da ``studio``, la
    stessa struttura dati usata dalla tabella: non viene effettuata alcuna
    seconda valutazione della funzione.
    """
    zeri = {Fraction(z) for z in studio.zeri_numeratore}
    poli = {Fraction(z) for z in studio.zeri_denominatore}
    esclusi = _esclusi_condizioni(studio)
    esclusi.update(p for p in studio.punti if p not in zeri and p not in poli)
    critici = sorted({Fraction(p) for p in studio.punti} | esclusi)

    valori = critici + [Fraction(0)]
    minimo, massimo = min(valori), max(valori)
    margine = max(Fraction(1), (massimo - minimo) / 8)
    minimo -= margine
    massimo += margine

    sx, dx = 40, larghezza - 34
    posizioni = {p: scala(p, minimo, massimo, sx, dx) for p in critici}

    # Le etichette vengono distribuite su più livelli solo quando servono:
    # in questo modo non si sovrappongono nemmeno con sei o più punti critici.
    ultimi_x: list[float] = []
    livelli: dict[Fraction, int] = {}
    for punto in critici:
        x = posizioni[punto]
        livello = 0
        while livello < len(ultimi_x) and x - ultimi_x[livello] < 92:
            livello += 1
        if livello == len(ultimi_x):
            ultimi_x.append(x)
        else:
            ultimi_x[livello] = x
        livelli[punto] = livello
    massimo_livello = max(livelli.values(), default=0)
    y0 = 94 + massimo_livello * 14
    alt = altezza or y0 + 64

    svg = SVG(larghezza, alt, f"Diagramma del segno di {_notazione_utente(studio.frazione)}")
    positivo = _pattern_tratteggio(svg, "segno_hatch_pos", 45)
    negativo = _pattern_tratteggio(svg, "segno_hatch_neg", -45)
    asse_y = scala(0, minimo, massimo, sx, dx)

    # Assi e frecce.
    svg.freccia(sx - 6, y0, dx + 10, y0, colore=COLORE_CRITICO, spessore=1.4, punta=8)
    if sx <= asse_y <= dx:
        svg.freccia(asse_y, y0 + 50, asse_y, 20, colore=COLORE_CRITICO,
                    spessore=1.2, punta=7)
        svg.testo(asse_y + 6, y0 + 15, "O", ancoraggio="start", dimensione=12,
                  colore=COLORE_CRITICO)
    svg.testo(dx + 12, y0 + 4, "x", ancoraggio="start", dimensione=12,
              colore=COLORE_CRITICO, grassetto=True)

    # Linee verticali dei valori critici, dietro le regioni tratteggiate.
    for punto in critici:
        x = posizioni[punto]
        svg.linea(x, y0 - 37, x, y0 + 48, colore="#9aa3ad", spessore=1,
                  tratteggio="3,3")

    # Regioni di segno: la stessa struttura intervalli usata dalla tabella.
    for intervallo in studio.intervalli:
        segno = int(intervallo.segno_frazione)
        if segno == 0:
            continue
        xi = sx if intervallo.inizio is None else scala(
            intervallo.inizio, minimo, massimo, sx, dx)
        xf = dx if intervallo.fine is None else scala(
            intervallo.fine, minimo, massimo, sx, dx)
        if xf <= xi:
            continue
        if segno > 0:
            y_top, altezza_regione = y0 - 29, 26
            tratteggio, simbolo, colore = positivo, "+", COLORE_POSITIVO
        else:
            y_top, altezza_regione = y0 + 17, 26
            tratteggio, simbolo, colore = negativo, "−", COLORE_NEGATIVO
        svg.rettangolo(xi, y_top, xf - xi, altezza_regione,
                       riempimento="#f4f6f8", colore="none", spessore=0)
        svg.rettangolo(xi, y_top, xf - xi, altezza_regione,
                       riempimento=tratteggio, colore="#aeb7c1", spessore=0.7)
        svg.testo((xi + xf) / 2, y_top + altezza_regione / 2 + 6, simbolo,
                  dimensione=18, colore=colore, grassetto=True)
        if intervallo.inizio is None:
            svg.freccia(xi + 14, y_top + altezza_regione / 2,
                        xi + 2, y_top + altezza_regione / 2,
                        colore="#8c96a1", spessore=1, punta=5)
        if intervallo.fine is None:
            svg.freccia(xf - 14, y_top + altezza_regione / 2,
                        xf - 2, y_top + altezza_regione / 2,
                        colore="#8c96a1", spessore=1, punta=5)

    # Marcatori: croce = polo, cerchio vuoto = punto escluso, cerchio pieno =
    # zero appartenente alla soluzione (estremo chiuso).
    for punto in critici:
        x = posizioni[punto]
        x_etichetta = max(46.0, min(larghezza - 46.0, x))
        if sx <= asse_y <= dx and abs(x_etichetta - asse_y) < 15:
            x_etichetta += 17 if x_etichetta <= asse_y else -17
        y_etichetta = y0 - 43 - livelli[punto] * 14
        svg.testo(x_etichetta, y_etichetta, str(punto), dimensione=12,
                  colore=COLORE_CRITICO)
        if punto in poli:
            svg.linea(x - 4, y0 - 4, x + 4, y0 + 4, colore=COLORE_NEGATIVO, spessore=1.8)
            svg.linea(x - 4, y0 + 4, x + 4, y0 - 4, colore=COLORE_NEGATIVO, spessore=1.8)
        else:
            chiuso = any(
                finale.soluzione and
                ((finale.inizio is not None and Fraction(finale.inizio) == punto
                  and not finale.aperto_inizio) or
                 (finale.fine is not None and Fraction(finale.fine) == punto
                  and not finale.aperto_fine))
                for finale in studio.soluzione
            )
            if punto in esclusi:
                svg.cerchio(x, y0, 4.5, riempimento="#ffffff", colore="#35618f", spessore=2)
            else:
                svg.cerchio(x, y0, 4, riempimento=COLORE_CRITICO if chiuso else "#ffffff",
                            colore=COLORE_CRITICO if punto in zeri else "#35618f",
                            spessore=1.6)
    svg.testo(sx, alt - 7,
              "Sopra l'asse: segno + (tratteggio /) — "
              "sotto l'asse: segno − (tratteggio \\) — ✕ polo — ○ punto escluso",
              ancoraggio="start", dimensione=11, colore="#555555")
    return svg


__all__ = ["segno_fattore", "tabella_segno", "diagramma_segno"]
