"""Primitive SVG vettoriali del motore grafico comune V7.

Le figure sono costruite come alberi di elementi SVG e serializzate in
markup inline: non usano JavaScript, quindi funzionano sia nell'anteprima
HTML sia nella stampa PDF senza dipendere da CDN o da risorse esterne.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable
from xml.sax.saxutils import escape, quoteattr


@dataclass
class SVG:
    """Costruttore di figure SVG con coordinate espresse in pixel."""

    larghezza: int = 640
    altezza: int = 360
    etichetta: str = "Figura matematica"
    elementi: list[str] = field(default_factory=list)
    definizioni: list[str] = field(default_factory=list)
    # La dimensione del testo è impostata da ogni singolo elemento <text>:
    # una regola CSS globale con font-size sovrascriverebbe l'attributo e
    # renderebbe tutti i simboli (+, −) della stessa dimensione delle etichette.
    stile: str = "font-family:'Segoe UI',Arial,sans-serif"

    @staticmethod
    def _numero(valore: Any) -> float:
        if isinstance(valore, Fraction):
            return float(valore)
        if hasattr(valore, "valore_approssimato"):
            return float(valore.valore_approssimato())
        return float(valore)

    def aggiungi(self, markup: str) -> "SVG":
        self.elementi.append(markup)
        return self

    def aggiungi_clip_rettangolo(self, clip_id: str, x: Any, y: Any,
                                 larghezza: Any, altezza: Any) -> "SVG":
        self.definizioni.append(
            f"<clipPath id={quoteattr(clip_id)}>"
            f"<rect x={quoteattr(f'{self._numero(x):.3f}')} y={quoteattr(f'{self._numero(y):.3f}')} "
            f"width={quoteattr(f'{self._numero(larghezza):.3f}')} "
            f"height={quoteattr(f'{self._numero(altezza):.3f}')}/></clipPath>"
        )
        return self

    def gruppo(self, elementi: Iterable[str], **attributi: Any) -> "SVG":
        attrs = " ".join(f"{k.replace('_', '-')}={quoteattr(str(v))}" for k, v in attributi.items())
        return self.aggiungi(f"<g {attrs}>{''.join(elementi)}</g>")

    def linea(self, x1: Any, y1: Any, x2: Any, y2: Any, *, colore: str = "#222",
              spessore: float = 1.2, tratteggio: str | None = None,
              classe: str | None = None, clip_path: str | None = None) -> "SVG":
        extra = ""
        if tratteggio:
            extra += f' stroke-dasharray={quoteattr(tratteggio)}'
        if classe:
            extra += f' class={quoteattr(classe)}'
        if clip_path:
            extra += f' clip-path={quoteattr(f"url(#{clip_path})")}'
        return self.aggiungi(
            f"<line x1={quoteattr(f'{self._numero(x1):.3f}')} y1={quoteattr(f'{self._numero(y1):.3f}')} "
            f"x2={quoteattr(f'{self._numero(x2):.3f}')} y2={quoteattr(f'{self._numero(y2):.3f}')} "
            f"stroke={quoteattr(colore)} stroke-width={quoteattr(f'{spessore:.3f}')}{extra}/>"
        )

    def rettangolo(self, x: Any, y: Any, larghezza: Any, altezza: Any, *,
                   riempimento: str = "none", colore: str = "#222", spessore: float = 1,
                   classe: str | None = None, rx: float = 0) -> "SVG":
        extra = f' class={quoteattr(classe)}' if classe else ""
        return self.aggiungi(
            f"<rect x={quoteattr(f'{self._numero(x):.3f}')} y={quoteattr(f'{self._numero(y):.3f}')} "
            f"width={quoteattr(f'{self._numero(larghezza):.3f}')} "
            f"height={quoteattr(f'{self._numero(altezza):.3f}')} "
            f"fill={quoteattr(riempimento)} stroke={quoteattr(colore)} "
            f"stroke-width={quoteattr(f'{spessore:.3f}')} rx={quoteattr(f'{rx:.3f}')}{extra}/>"
        )

    def cerchio(self, cx: Any, cy: Any, r: float, *, riempimento: str = "#222",
                colore: str = "#222", spessore: float = 1.1,
                classe: str | None = None, clip_path: str | None = None) -> "SVG":
        extra = f' class={quoteattr(classe)}' if classe else ""
        if clip_path:
            extra += f' clip-path={quoteattr(f"url(#{clip_path})")}'
        return self.aggiungi(
            f"<circle cx={quoteattr(f'{self._numero(cx):.3f}')} "
            f"cy={quoteattr(f'{self._numero(cy):.3f}')} r={quoteattr(f'{r:.3f}')} "
            f"fill={quoteattr(riempimento)} stroke={quoteattr(colore)} "
            f"stroke-width={quoteattr(f'{spessore:.3f}')}{extra}/>"
        )

    def polilinea(self, punti: Iterable[tuple[Any, Any]], *, colore: str = "#222",
                  spessore: float = 1.4, tratteggio: str | None = None,
                  classe: str | None = None, clip_path: str | None = None) -> "SVG":
        coordinate = " ".join(
            f"{self._numero(x):.3f},{self._numero(y):.3f}" for x, y in punti
        )
        extra = ""
        if tratteggio:
            extra += f' stroke-dasharray={quoteattr(tratteggio)}'
        if classe:
            extra += f' class={quoteattr(classe)}'
        if clip_path:
            extra += f' clip-path={quoteattr(f"url(#{clip_path})")}'
        return self.aggiungi(
            f"<polyline points={quoteattr(coordinate)} fill='none' "
            f"stroke={quoteattr(colore)} stroke-width={quoteattr(f'{spessore:.3f}')}{extra}/>"
        )

    def poligono(self, punti: Iterable[tuple[Any, Any]], *, riempimento: str = "none",
                 colore: str = "#222", spessore: float = 1.2,
                 classe: str | None = None, clip_path: str | None = None) -> "SVG":
        coordinate = " ".join(
            f"{self._numero(x):.3f},{self._numero(y):.3f}" for x, y in punti
        )
        extra = f' class={quoteattr(classe)}' if classe else ""
        if clip_path:
            extra += f' clip-path={quoteattr(f"url(#{clip_path})")}'
        return self.aggiungi(
            f"<polygon points={quoteattr(coordinate)} fill={quoteattr(riempimento)} "
            f"stroke={quoteattr(colore)} stroke-width={quoteattr(f'{spessore:.3f}')}{extra}/>"
        )

    def testo(self, x: Any, y: Any, contenuto: Any, *, colore: str = "#111",
              dimensione: float = 12, ancoraggio: str = "middle",
              classe: str | None = None, grassetto: bool = False) -> "SVG":
        extra = f' class={quoteattr(classe)}' if classe else ""
        peso = " font-weight='700'" if grassetto else ""
        return self.aggiungi(
            f"<text x={quoteattr(f'{self._numero(x):.3f}')} y={quoteattr(f'{self._numero(y):.3f}')} "
            f"fill={quoteattr(colore)} font-size={quoteattr(f'{dimensione:.2f}')} "
            f"text-anchor={quoteattr(ancoraggio)}{peso}{extra}>{escape(str(contenuto))}</text>"
        )

    def freccia(self, x1: Any, y1: Any, x2: Any, y2: Any, *, colore: str = "#1f5aa6",
                spessore: float = 1.8, punta: float = 9) -> "SVG":
        angolo = math.atan2(self._numero(y2) - self._numero(y1),
                            self._numero(x2) - self._numero(x1))
        x1n, y1n, x2n, y2n = (self._numero(v) for v in (x1, y1, x2, y2))
        a1 = (x2n - punta * math.cos(angolo - math.pi / 7),
              y2n - punta * math.sin(angolo - math.pi / 7))
        a2 = (x2n - punta * math.cos(angolo + math.pi / 7),
              y2n - punta * math.sin(angolo + math.pi / 7))
        self.linea(x1n, y1n, x2n, y2n, colore=colore, spessore=spessore)
        self.poligono([(x2n, y2n), a1, a2], riempimento=colore, colore=colore, spessore=0)
        return self

    def asse(self, x1: Any, y1: Any, x2: Any, y2: Any, *, nome: str = "") -> "SVG":
        self.freccia(x1, y1, x2, y2, colore="#111111", spessore=1.3, punta=8)
        if nome:
            self.testo(self._numero(x2) + 8, self._numero(y2) + 4, nome, dimensione=11)
        return self

    def a_svg(self) -> str:
        defs = f"<defs>{''.join(self.definizioni)}</defs>" if self.definizioni else ""
        intestazione = (
            f"<svg xmlns='http://www.w3.org/2000/svg' class='figura-v7' "
            f"viewBox='0 0 {self.larghezza} {self.altezza}' "
            f"width='{self.larghezza}' height='{self.altezza}' "
            f"role='img' aria-label={quoteattr(self.etichetta)} "
            f"style='max-width:100%;height:auto;display:inline-block;vertical-align:middle'>"
            f"<style>.figura-v7 text {{{self.stile}}}</style>{defs}"
        )
        return intestazione + "".join(self.elementi) + "</svg>"


def scala(valore: Any, minimo: float, massimo: float, inizio: float, fine: float) -> float:
    """Mappa un valore matematico sull'intervallo grafico [inizio, fine]."""
    v = SVG._numero(valore)
    if massimo == minimo:
        return (inizio + fine) / 2
    return inizio + (v - minimo) * (fine - inizio) / (massimo - minimo)


def estremi(valori: Iterable[Any], margine: float = 0.12) -> tuple[float, float]:
    numeri = [SVG._numero(v) for v in valori]
    if not numeri:
        return -1.0, 1.0
    minimo, massimo = min(numeri), max(numeri)
    if minimo == massimo:
        raggio = max(1.0, abs(minimo) * 0.25)
        return minimo - raggio, massimo + raggio
    delta = (massimo - minimo) * margine
    return minimo - delta, massimo + delta
