"""Figure fisiche riutilizzabili costruite sulle primitive comuni V7."""

from __future__ import annotations

import math
from typing import Any, Iterable, Mapping

from .svg import SVG


def freccia_da_centro(
    svg: SVG,
    centro: tuple[float, float],
    dx: float,
    dy: float,
    etichetta: str,
    colore: str,
    *,
    spessore: float = 2.1,
    dimensione: float = 11,
) -> tuple[float, float]:
    """Disegna una forza dal centro del corpo e ne posiziona l'etichetta."""
    cx, cy = centro
    x2, y2 = cx + dx, cy + dy
    svg.freccia(cx, cy, x2, y2, colore=colore, spessore=spessore)
    if dx > 1:
        x_testo, ancoraggio = x2 + 8, "start"
        # Una freccia che arriva vicino al bordo deve cambiare ancoraggio:
        # l'etichetta resta dentro del SVG, senza tagli né sovrapposizioni.
        if x2 + 8 + len(etichetta) * dimensione * 0.58 > svg.larghezza - 10:
            x_testo, ancoraggio = x2 - 8, "end"
    elif dx < -1:
        x_testo, ancoraggio = x2 - 8, "end"
        if x2 - 8 - len(etichetta) * dimensione * 0.58 < 10:
            x_testo, ancoraggio = x2 + 8, "start"
    else:
        x_testo, ancoraggio = x2, "middle"
    y_testo = y2 - 7 if dy <= 0 else y2 + 14
    x_testo = max(12.0, min(svg.larghezza - 12.0, x_testo))
    y_testo = max(14.0, min(svg.altezza - 8.0, y_testo))
    svg.testo(x_testo, y_testo, etichetta, colore=colore,
              ancoraggio=ancoraggio, dimensione=dimensione)
    return x2, y2


def diagramma_corpo_libero(
    *,
    titolo: str,
    corpi: Iterable[Mapping[str, Any]],
    forze: Iterable[Mapping[str, Any]],
    assi: Mapping[str, Any] | None = None,
    note: Iterable[str] = (),
    larghezza: int = 660,
    altezza: int = 350,
) -> SVG:
    """Costruisce un diagramma del corpo libero con vettori dal centro.

    Ogni corpo è un rettangolo con ``centro``, ``etichetta`` e dimensioni
    opzionali. Ogni forza specifica ``centro``, ``dx``, ``dy``, ``etichetta``
    e ``colore``: tutte partono esattamente dal centro indicato.
    """
    svg = SVG(larghezza, altezza, titolo)
    if assi:
        centro = assi.get("centro", (larghezza / 2, altezza / 2))
        cx, cy = centro
        vx, vy = assi.get("x", (1.0, 0.0))
        wx, wy = assi.get("y", (0.0, -1.0))
        lunghezza = float(assi.get("lunghezza", 130))
        svg.linea(cx - lunghezza * vx, cy - lunghezza * vy,
                  cx + lunghezza * vx, cy + lunghezza * vy,
                  colore="#c7c7c7", spessore=1)
        svg.linea(cx - lunghezza * wx, cy - lunghezza * wy,
                  cx + lunghezza * wx, cy + lunghezza * wy,
                  colore="#c7c7c7", spessore=1)
        svg.testo(cx + lunghezza * vx + 10, cy + lunghezza * vy + 4,
                  assi.get("etichetta_x", "x"), dimensione=10, colore="#777777")
        svg.testo(cx + lunghezza * wx + 8, cy + lunghezza * wy - 4,
                  assi.get("etichetta_y", "y"), dimensione=10, colore="#777777")
    for corpo in corpi:
        cx, cy = corpo["centro"]
        larghezza_corpo = float(corpo.get("larghezza", 76))
        altezza_corpo = float(corpo.get("altezza", 56))
        svg.rettangolo(cx - larghezza_corpo / 2, cy - altezza_corpo / 2,
                       larghezza_corpo, altezza_corpo,
                       riempimento="#d9e8f7", colore="#1f5aa6", spessore=1.6)
        svg.testo(cx, cy + 4, corpo.get("etichetta", ""), colore="#1f5aa6",
                  dimensione=11)
    for forza in forze:
        freccia_da_centro(
            svg, tuple(forza["centro"]), float(forza["dx"]), float(forza["dy"]),
            str(forza["etichetta"]), str(forza["colore"]),
            spessore=float(forza.get("spessore", 2.1)),
            dimensione=float(forza.get("dimensione", 11)),
        )
    for indice, nota in enumerate(note):
        svg.testo(larghezza / 2, altezza - 12 - indice * 15, nota,
                  dimensione=10, colore="#555555")
    return svg


def vettore_componenti(
    x: float = 4, y: float = 3, *, scala: float = 32, origine: tuple[int, int] = (90, 250),
    larghezza: int = 520, altezza: int = 330, etichetta: str = "v",
) -> SVG:
    """Vettore con scomposizione nelle componenti cartesiane."""
    ox, oy = origine
    fine = (ox + x * scala, oy - y * scala)
    svg = SVG(larghezza, altezza, "Vettore e componenti cartesiane")
    svg.linea(24, oy, larghezza - 24, oy, colore="#333333", spessore=1)
    svg.linea(ox, altezza - 24, ox, 24, colore="#333333", spessore=1)
    svg.freccia(ox, oy, fine[0], oy, colore="#777777", spessore=1.4)
    svg.freccia(fine[0], oy, fine[0], fine[1], colore="#777777", spessore=1.4)
    svg.linea(fine[0], fine[1], ox, oy, colore="#bbbbbb", spessore=1, tratteggio="4 3")
    svg.freccia(ox, oy, *fine, colore="#1f5aa6", spessore=2.4)
    svg.testo(fine[0] + 8, fine[1] - 8, etichetta, colore="#1f5aa6",
              ancoraggio="start", dimensione=13)
    svg.testo((ox + fine[0]) / 2, oy + 18, f"{x}", dimensione=12, colore="#777777")
    svg.testo(fine[0] + 12, (oy + fine[1]) / 2, f"{y}", dimensione=12, colore="#777777")
    return svg


def piano_inclinato(
    angolo: float = 30, massa: float = 1.0, *, forze: bool = True,
    attrito: bool = False, larghezza: int = 640, altezza: int = 420,
) -> SVG:
    """Piano inclinato con corpo e forze applicate, da primitive comuni."""
    angolo = max(1.0, min(60.0, float(angolo)))
    radianti = math.radians(angolo)
    svg = SVG(larghezza, altezza, f"Piano inclinato di {angolo:g}° con corpo e forze")
    sin_a, cos_a = math.sin(radianti), math.cos(radianti)
    inizio = (70, 330)
    lunghezza = 455
    fine = (inizio[0] + lunghezza * cos_a, inizio[1] - lunghezza * sin_a)
    svg.linea(24, inizio[1], larghezza - 24, inizio[1], colore="#333333", spessore=1.4)
    svg.poligono([inizio, fine, (fine[0], inizio[1])], riempimento="#f3f3f3",
                 colore="#555555", spessore=1.4)
    # Corpo: rettangolo ruotato sulla diagonale del piano.
    centro = (inizio[0] + 0.55 * (fine[0] - inizio[0]) - 14 * sin_a,
              inizio[1] + 0.55 * (fine[1] - inizio[1]) - 14 * cos_a)
    vertici = [
        (centro[0] + dx * cos_a - dy * sin_a, centro[1] - dx * sin_a - dy * cos_a)
        for dx, dy in ((-24, -16), (24, -16), (24, 16), (-24, 16))
    ]
    svg.poligono(vertici, riempimento="#d9e8f7", colore="#1f5aa6", spessore=1.6)
    svg.testo(centro[0], centro[1] + 4, f"m={massa:g} kg", dimensione=11, colore="#1f5aa6")
    if not forze:
        return svg
    # Peso, normale e componenti: frecce costruite con la primitiva comune.
    peso = 105
    svg.freccia(centro[0], centro[1], centro[0], centro[1] + peso,
                colore="#b3261e", spessore=2.2)
    svg.testo(centro[0] + 8, centro[1] + peso - 6, "P=mg", colore="#b3261e",
              ancoraggio="start", dimensione=11)
    normale = 72
    svg.freccia(centro[0], centro[1],
                centro[0] - normale * sin_a, centro[1] - normale * cos_a,
                colore="#16853b", spessore=2.2)
    svg.testo(centro[0] - normale * sin_a - 12, centro[1] - normale * cos_a - 6,
              "N", colore="#16853b", dimensione=11)
    parallela = 78
    # Componente parallela del peso: diretta verso il basso lungo il piano inclinato.
    px_par = centro[0] - parallela * cos_a
    py_par = centro[1] + parallela * sin_a
    svg.freccia(centro[0], centro[1], px_par, py_par,
                colore="#8e24aa", spessore=2.2)
    svg.testo(px_par - 8, py_par + 14,
              "mg·senθ", colore="#8e24aa", ancoraggio="end", dimensione=10)
    if attrito:
        px_att = centro[0] + parallela * 0.7 * cos_a
        py_att = centro[1] - parallela * 0.7 * sin_a
        svg.freccia(centro[0], centro[1], px_att, py_att,
                    colore="#ef6c00", spessore=2)
        svg.testo(px_att + 8, py_att - 6,
                  "Fₐ", colore="#ef6c00", ancoraggio="start", dimensione=10)
    # Arco indicatore dell'angolo θ al vertice di base del piano inclinato.
    r_arco = 46.0
    ax1, ay1 = inizio[0] + r_arco, inizio[1]
    ax2, ay2 = inizio[0] + r_arco * cos_a, inizio[1] - r_arco * sin_a
    svg.aggiungi(
        f"<path d='M {ax1:.3f},{ay1:.3f} A {r_arco:.3f},{r_arco:.3f} 0 0,0 "
        f"{ax2:.3f},{ay2:.3f}' fill='none' stroke='#333333' stroke-width='1.3'/>"
    )
    meta_a = radianti / 2.0
    svg.testo(inizio[0] + (r_arco + 14) * math.cos(meta_a),
              inizio[1] - (r_arco + 14) * math.sin(meta_a) + 4,
              "θ", dimensione=11, colore="#333333")
    svg.testo(inizio[0] + 8, inizio[1] + 18, f"θ = {angolo:g}°", dimensione=12)
    return svg


def asse_moto(
    posizioni: list[float], *, velocita: float | None = None,
    larghezza: int = 620, altezza: int = 200,
) -> SVG:
    """Asse graduato per il moto con posizioni e, se presente, vettore velocità."""
    svg = SVG(larghezza, altezza, "Asse del moto")
    y = 110
    minimo, massimo = min(posizioni + [0]), max(posizioni + [1])
    if minimo == massimo:
        massimo += 1
    margine = 50
    sx = (larghezza - 2 * margine) / (massimo - minimo)
    px = lambda v: margine + (float(v) - minimo) * sx
    svg.asse(margine - 12, y, larghezza - margine + 10, y, nome="x")
    for valore in posizioni:
        x = px(valore)
        svg.cerchio(x, y, 5, riempimento="#1f5aa6", colore="#1f5aa6")
        svg.testo(x, y + 22, valore, dimensione=11)
    if velocita is not None:
        x = px(posizioni[-1])
        svg.freccia(x, y - 26, x + velocita * sx * 0.5, y - 26,
                    colore="#b3261e", spessore=2)
        svg.testo(x, y - 36, "v", colore="#b3261e", dimensione=11)
    return svg
