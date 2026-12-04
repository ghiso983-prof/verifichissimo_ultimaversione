"""Generazione dell'unica rappresentazione grafica: SVG dal modello.

L'SVG prodotto qui è incorporato tale e quale nell'HTML e nella anteprima
QtWebEngine: non esiste un secondo renderer per la stessa geometria.
"""

from __future__ import annotations

import html
import math
import re
from typing import Any, Iterable

from .geometria import Punto
from .modello import Documento
from .primitive import Geometria

_STILE = """
:root { color-scheme: light; }
.v8-cad { background:#ffffff; font-family:"Segoe UI",sans-serif; }
.v8-grid { stroke:#e8edf3; stroke-width:1; }
.oggetto .segmento { stroke:#263238; stroke-width:2; fill:none; }
.oggetto .vettore { stroke:#1565c0; stroke-width:2.4; fill:none; }
.oggetto .asse-x { stroke:#c62828; stroke-width:2.2; fill:none; }
.oggetto .asse-y { stroke:#2e7d32; stroke-width:2.2; fill:none; }
.oggetto .rettangolo { stroke:#263238; stroke-width:2; fill:rgba(33,150,243,0.08); }
.oggetto .ellisse { stroke:#6a1b9a; stroke-width:2; fill:rgba(106,27,154,0.07); }
.oggetto .asse-ellisse { stroke:#9e9e9e; stroke-width:1; stroke-dasharray:5 4; fill:none; }
.oggetto.selezionato .segmento,
.oggetto.selezionato .vettore,
.oggetto.selezionato .rettangolo,
.oggetto.selezionato .ellisse { stroke:#ff6f00; stroke-width:3; }
.etichetta-asse { fill:#37474f; font-size:14px; font-weight:600; }
.testo { fill:#37474f; font-size:13px; }
.collegamento { stroke:#7b1fa2; stroke-width:1.6; stroke-dasharray:6 4; fill:none; }
.ancora { fill:#ffffff; stroke:#0d47a1; stroke-width:1.6; cursor:pointer; }
.ancora:hover, .ancora:focus { fill:#ffca28; stroke:#e65100; outline:none; }
.ancora-title { font-size:11px; }
""".strip()


def _numero(valore: float) -> str:
    return f"{float(valore):.3f}".rstrip("0").rstrip(".") or "0"


def _punti_forma(forma: dict[str, Any]) -> Iterable[Punto]:
    tipo = forma.get("tipo")
    if tipo in ("linea", "freccia"):
        for chiave in ("a", "b"):
            punto = forma.get(chiave)
            if isinstance(punto, Punto):
                yield punto
    elif tipo == "poligono":
        for punto in forma.get("punti") or []:
            if isinstance(punto, Punto):
                yield punto
    elif tipo == "ellisse":
        centro = forma.get("centro")
        if isinstance(centro, Punto):
            rx, ry = float(forma.get("rx", 0.0)), float(forma.get("ry", 0.0))
            angolo = math.radians(float(forma.get("rotazione", 0.0)))
            for dx, dy in ((rx, 0), (-rx, 0), (0, ry), (0, -ry)):
                yield Punto(centro.x + dx * math.cos(angolo) - dy * math.sin(angolo),
                            centro.y + dx * math.sin(angolo) + dy * math.cos(angolo))
    elif tipo == "cerchio" or tipo == "punto":
        punto = forma.get("centro", forma.get("punto"))
        if isinstance(punto, Punto):
            yield punto
    elif tipo == "testo":
        punto = forma.get("punto")
        if isinstance(punto, Punto):
            yield punto


def _limiti(geometrie: dict[str, Geometria]) -> tuple[float, float, float, float]:
    punti: list[Punto] = []
    for geometria in geometrie.values():
        if not geometria.ancoraggi:
            continue
        punti.extend(geometria.ancoraggi.values())
        for forma in geometria.forme:
            punti.extend(_punti_forma(forma))
    if not punti:
        return -100.0, -80.0, 900.0, 560.0
    xs = [p.x for p in punti]
    ys = [p.y for p in punti]
    margine_x = max(30.0, (max(xs) - min(xs)) * 0.08)
    margine_y = max(30.0, (max(ys) - min(ys)) * 0.08)
    return (min(xs) - margine_x, min(ys) - margine_y,
            max(xs) + margine_x, max(ys) + margine_y)


def _freccia_punti(a: Punto, b: Punto, dimensione: float) -> list[Punto]:
    angolo = math.atan2(b.y - a.y, b.x - a.x)
    verso = Punto(math.cos(angolo), math.sin(angolo))
    base = b - verso * dimensione
    risultato: list[Punto] = []
    for segno in (-1, 1):
        rotazione = angolo + segno * math.radians(27)
        appoggio = base - b
        risultato.append(Punto(
            b.x + appoggio.x * math.cos(rotazione) - appoggio.y * math.sin(rotazione),
            b.y + appoggio.x * math.sin(rotazione) + appoggio.y * math.cos(rotazione),
        ))
    return [risultato[0], b, risultato[1]]


def _forma_svg(forma: dict[str, Any]) -> str:
    tipo = forma.get("tipo")
    classe = html.escape(str(forma.get("classe", "")))
    if tipo == "linea":
        a, b = forma.get("a"), forma.get("b")
        if not isinstance(a, Punto) or not isinstance(b, Punto):
            return ""
        return (f'<line x1="{_numero(a.x)}" y1="{_numero(a.y)}" '
                f'x2="{_numero(b.x)}" y2="{_numero(b.y)}" class="{classe}" />')
    if tipo == "freccia":
        a, b = forma.get("a"), forma.get("b")
        if not isinstance(a, Punto) or not isinstance(b, Punto):
            return ""
        punta = _freccia_punti(a, b, float(forma.get("dimensione_punta", 10.0)))
        vertici = " ".join(f"{_numero(p.x)},{_numero(p.y)}" for p in punta)
        return (f'<line x1="{_numero(a.x)}" y1="{_numero(a.y)}" '
                f'x2="{_numero(b.x)}" y2="{_numero(b.y)}" class="{classe}" />'
                f'<polygon points="{vertici}" class="{classe}" />')
    if tipo == "poligono":
        punti = [p for p in (forma.get("punti") or []) if isinstance(p, Punto)]
        vertici = " ".join(f"{_numero(p.x)},{_numero(p.y)}" for p in punti)
        return f'<polygon points="{vertici}" class="{classe}" />'
    if tipo == "ellisse":
        centro = forma.get("centro")
        if not isinstance(centro, Punto):
            return ""
        rotazione = float(forma.get("rotazione", 0.0))
        trasformazione = ("" if rotazione == 0 else
                          f' transform="rotate({_numero(rotazione)} {_numero(centro.x)} {_numero(centro.y)})"')
        return (f'<ellipse cx="{_numero(centro.x)}" cy="{_numero(centro.y)}" '
                f'rx="{_numero(forma.get("rx", 0.0))}" ry="{_numero(forma.get("ry", 0.0))}" '
                f'class="{classe}"{trasformazione} />')
    if tipo == "cerchio" or tipo == "punto":
        centro = forma.get("centro", forma.get("punto"))
        if not isinstance(centro, Punto):
            return ""
        raggio = float(forma.get("raggio", 3.0))
        return (f'<circle cx="{_numero(centro.x)}" cy="{_numero(centro.y)}" '
                f'r="{_numero(raggio)}" class="{classe}" />')
    if tipo == "testo":
        punto = forma.get("punto")
        if not isinstance(punto, Punto):
            return ""
        testo = html.escape(str(forma.get("testo", "")))
        return (f'<text x="{_numero(punto.x)}" y="{_numero(punto.y)}" '
                f'class="testo">{testo}</text>')
    if tipo == "svg_grezzo":
        markup = str(forma.get("markup", ""))
        markup = re.sub(r"</?svg[^>]*>", "", markup, flags=re.IGNORECASE)
        return f'<g class="{classe}">{markup}</g>'
    return ""


def genera_svg(documento: Documento, geometrie: dict[str, Geometria],
               selezionato: str | None = None,
               mostra_ancoraggi: bool = True) -> str:
    x0, y0, x1, y1 = _limiti(geometrie)
    larghezza, altezza = max(200.0, x1 - x0), max(160.0, y1 - y0)
    parti: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_numero(x0)} {_numero(y0)} '
        f'{_numero(larghezza)} {_numero(altezza)}" width="100%" height="100%" '
        f'role="img" aria-label="Disegno parametrico {html.escape(documento.nome)}">',
        f"<style>{_STILE}</style>",
        f'<rect x="{_numero(x0)}" y="{_numero(y0)}" width="{_numero(larghezza)}" '
        f'height="{_numero(altezza)}" fill="#ffffff" />',
    ]

    for oggetto, collegamento in documento.tutti_collegamenti():
        if not collegamento.attivo:
            continue
        a = geometrie.get(collegamento.origine.oggetto, Geometria("", "")).ancoraggi.get(
            collegamento.origine.ancoraggio)
        b = geometrie.get(collegamento.destinazione.oggetto, Geometria("", "")).ancoraggi.get(
            collegamento.destinazione.ancoraggio)
        if isinstance(a, Punto) and isinstance(b, Punto):
            parti.append(
                f'<line x1="{_numero(a.x)}" y1="{_numero(a.y)}" '
                f'x2="{_numero(b.x)}" y2="{_numero(b.y)}" class="collegamento" />'
            )

    for oggetto in documento.oggetti:
        geometria = geometrie.get(oggetto.id)
        if geometria is None or not oggetto.visibile:
            continue
        classe_selezione = " selezionato" if oggetto.id == selezionato else ""
        parti.append(
            f'<g class="oggetto{classe_selezione}" data-oggetto="{html.escape(oggetto.id)}" '
            f'aria-label="{html.escape(oggetto.nome or oggetto.tipo)}">'
        )
        parti.append(f"<title>{html.escape(oggetto.nome or oggetto.tipo)}</title>")
        for forma in geometria.forme:
            parti.append(_forma_svg(forma))
        if mostra_ancoraggi:
            for nome, punto in geometria.ancoraggi.items():
                parti.append(
                    f'<circle class="ancora" data-oggetto="{html.escape(oggetto.id)}" '
                    f'data-ancora="{html.escape(nome)}" cx="{_numero(punto.x)}" '
                    f'cy="{_numero(punto.y)}" r="4" role="button" tabindex="0" '
                    f'aria-label="Ancoraggio {html.escape(nome)}">'
                    f'<title>{html.escape(nome)}</title></circle>'
                )
        parti.append("</g>")
    parti.append("</svg>")
    return "\n".join(parti)


_SCRIPT_INTERAZIONE = """
<script>
(function () {
  function invia(tipo, dettagli) {
    if (window.v8cad && typeof window.v8cad[tipo] === 'function') {
      window.v8cad[tipo](JSON.stringify(dettagli));
    }
  }
  document.querySelectorAll('[data-oggetto]').forEach(function (elemento) {
    elemento.addEventListener('click', function (evento) {
      var ancora = evento.target.getAttribute && evento.target.getAttribute('data-ancora');
      var id = evento.target.getAttribute && evento.target.getAttribute('data-oggetto');
      if (!id) { id = elemento.getAttribute('data-oggetto'); }
      if (ancora) {
        evento.stopPropagation();
        invia('selezionaAncoraggio', {oggetto: id, ancora: ancora});
      } else {
        invia('selezionaOggetto', {oggetto: id});
      }
    });
    elemento.addEventListener('keydown', function (evento) {
      if (evento.key !== 'Enter' && evento.key !== ' ') { return; }
      var ancora = elemento.getAttribute('data-ancora');
      var id = elemento.getAttribute('data-oggetto');
      if (ancora) { invia('selezionaAncoraggio', {oggetto: id, ancora: ancora}); }
      else { invia('selezionaOggetto', {oggetto: id}); }
      evento.preventDefault();
    });
  });
})();
</script>
"""


def genera_html(documento: Documento, geometrie: dict[str, Geometria],
                selezionato: str | None = None,
                mostra_ancoraggi: bool = True,
                titolo: str | None = None) -> str:
    svg = genera_svg(documento, geometrie, selezionato, mostra_ancoraggi)
    nome = html.escape(titolo or documento.nome)
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{nome}</title>
<style>
html, body {{ height:100%; margin:0; }}
body {{ background:#f5f7fa; color:#263238; font-family:"Segoe UI",sans-serif; }}
.v8-editor {{ height:100%; display:flex; flex-direction:column; }}
.v8-barra {{ padding:8px 14px; background:#263238; color:#ffffff; font-size:14px; }}
.v8-area {{ flex:1; min-height:0; margin:12px; background:#ffffff; border:1px solid #d7dee7; border-radius:6px; overflow:hidden; }}
.v8-area svg {{ display:block; width:100%; height:100%; }}
</style>
</head>
<body data-v8-cad="1">
<div class="v8-editor">
  <div class="v8-barra">{nome}</div>
  <div class="v8-area">{svg}</div>
</div>
{_SCRIPT_INTERAZIONE}
</body>
</html>
"""
