"""Figure riutilizzabili tra esercizio e soluzione, con parametri riproducibili."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from .catalogo import disegna
from .svg import SVG


def risolvi_parametri(parametri: dict[str, Any], seed: int = 0) -> dict[str, Any]:
    """Sostituisce i parametri casuali con valori determinati dal seed."""
    generatore = random.Random(seed)

    def risolvi(valore: Any) -> Any:
        if isinstance(valore, dict):
            if "casuale" in valore:
                estremi = valore["casuale"]
                minimo, massimo = estremi[0], estremi[1]
                risultato = (generatore.uniform(float(minimo), float(massimo))
                             if not valore.get("interi")
                             else generatore.randint(int(minimo), int(massimo)))
                return risultato
            return {chiave: risolvi(valore[chiave]) for chiave in sorted(valore)}
        if isinstance(valore, (list, tuple)):
            return [risolvi(elemento) for elemento in valore]
        return valore

    return risolvi(dict(parametri))


def applica_annotazioni(svg: SVG, annotazioni: tuple[dict[str, Any], ...]) -> SVG:
    """Sovrappone annotazioni alla stessa figura, senza ricrearla."""
    for annotazione in annotazioni:
        tipo = annotazione.get("tipo")
        if tipo == "testo":
            svg.testo(annotazione["x"], annotazione["y"], annotazione["testo"],
                      colore=annotazione.get("colore", "#b3261e"),
                      dimensione=float(annotazione.get("dimensione", 12)))
        elif tipo == "punto":
            svg.cerchio(annotazione["x"], annotazione["y"],
                        float(annotazione.get("raggio", 5)),
                        riempimento=annotazione.get("riempimento", "#16853b"),
                        colore=annotazione.get("colore", "#16853b"), spessore=2)
        elif tipo == "freccia":
            svg.freccia(annotazione["x1"], annotazione["y1"],
                        annotazione["x2"], annotazione["y2"],
                        colore=annotazione.get("colore", "#1f5aa6"),
                        spessore=float(annotazione.get("spessore", 2)))
        elif tipo == "evidenzia":
            svg.rettangolo(annotazione["x"], annotazione["y"],
                           annotazione["larghezza"], annotazione["altezza"],
                           riempimento="none",
                           colore=annotazione.get("colore", "#ff8f00"), spessore=2.5)
        else:
            raise ValueError(f"Annotazione grafica non supportata: {tipo}")
    return svg


@dataclass(frozen=True)
class Figura:
    """Descrizione strutturata di una figura, riutilizzabile in soluzione."""

    tipo: str
    parametri: dict[str, Any]
    seed: int = 0
    annotazioni: tuple[dict[str, Any], ...] = ()
    titolo: str = ""

    @classmethod
    def crea(cls, tipo: str, parametri: dict[str, Any] | None = None, *,
             seed: int = 0, titolo: str = "") -> "Figura":
        return cls(tipo, risolvi_parametri(parametri or {}, seed), seed, (), titolo)

    def con_annotazioni(self, *annotazioni: dict[str, Any]) -> "Figura":
        """Restituisce la stessa figura con elementi aggiuntivi."""
        return Figura(self.tipo, dict(self.parametri), self.seed,
                      self.annotazioni + tuple(annotazioni), self.titolo)

    def svg(self) -> SVG:
        svg = disegna(self.tipo, self.parametri)
        if self.titolo:
            svg.etichetta = self.titolo
        return applica_annotazioni(svg, self.annotazioni)

    def a_html(self) -> str:
        """Markup inline pronto per l'impaginatore HTML esistente."""
        return self.svg().a_svg()

    def descrizione(self) -> dict[str, Any]:
        """Dati serializzabili: tipo, parametri, seed e annotazioni."""
        return {
            "tipo": self.tipo, "parametri": dict(self.parametri),
            "seed": self.seed, "annotazioni": list(self.annotazioni),
            "titolo": self.titolo,
        }
