"""Catalogo delle funzioni grafiche riutilizzabili di Verifichissimo V7.

Le librerie degli esercizi scelgono la figura e i parametri; il catalogo
si occupa soltanto della costruzione, senza contenere logica didattica.
"""

from __future__ import annotations

from typing import Any, Callable

from . import cartesio, fisica
from .retta import IntervalloGrafico, PuntoRetta, retta_numerica
from .svg import SVG
from .studio_segno import diagramma_segno, tabella_segno


def _retta(parametri: dict[str, Any]) -> SVG:
    punti = tuple(PuntoRetta(**p) for p in parametri.get("punti", ()))
    intervalli = tuple(IntervalloGrafico(**p) for p in parametri.get("intervalli", ()))
    return retta_numerica(punti, intervalli, titolo=str(parametri.get("titolo", "")))


def _studio_segno(parametri: dict[str, Any]) -> SVG:
    from Frazioni import studia_segno
    studio = studia_segno(
        str(parametri["espressione"]), str(parametri.get("operatore", ">")),
    )
    vista = parametri.get("vista")
    if vista == "retta":
        from .retta import da_studio_segno
        return da_studio_segno(studio, titolo=str(parametri.get("titolo", "")))
    if vista == "diagramma":
        return diagramma_segno(studio)
    return tabella_segno(studio)


def _sistema(parametri: dict[str, Any]) -> SVG:
    return cartesio.sistema_lineare(parametri["equazioni"], titolo=str(
        parametri.get("titolo", "Sistema lineare")))


def _parabola(parametri: dict[str, Any]) -> SVG:
    tela = cartesio.piano_cartesiano(
        float(parametri.get("xmin", -6)), float(parametri.get("xmax", 6)),
        float(parametri.get("ymin", -4)), float(parametri.get("ymax", 8)),
        titolo=str(parametri.get("titolo", "Parabola")),
    )
    return cartesio.parabola(tela, parametri.get("a", 1), parametri.get("b", 0),
                             parametri.get("c", 0), etichetta=str(parametri.get("etichetta", ""))).svg


def _funzione(parametri: dict[str, Any]) -> SVG:
    tela = cartesio.piano_cartesiano(
        float(parametri.get("xmin", -6)), float(parametri.get("xmax", 6)),
        float(parametri.get("ymin", -5)), float(parametri.get("ymax", 5)),
        titolo=str(parametri.get("titolo", "Funzione")),
    )
    return cartesio.curva(tela, str(parametri["espressione"])).svg


def _funzione_a_tratti(parametri: dict[str, Any]) -> SVG:
    tela = cartesio.piano_cartesiano(
        float(parametri.get("xmin", -6)), float(parametri.get("xmax", 6)),
        float(parametri.get("ymin", -5)), float(parametri.get("ymax", 5)),
        titolo=str(parametri.get("titolo", "Funzione a tratti")),
    )
    return cartesio.funzione_a_tratti(tela, parametri["pezzi"]).svg


def _vettore(parametri: dict[str, Any]) -> SVG:
    return fisica.vettore_componenti(
        float(parametri.get("x", 4)), float(parametri.get("y", 3)),
        scala=float(parametri.get("scala", 32)),
        etichetta=str(parametri.get("etichetta", "v")),
    )


def _piano_inclinato(parametri: dict[str, Any]) -> SVG:
    return fisica.piano_inclinato(
        float(parametri.get("angolo", 30)), float(parametri.get("massa", 1)),
        forze=bool(parametri.get("forze", True)),
        attrito=bool(parametri.get("attrito", False)),
    )


FUNZIONI: dict[str, Callable[[dict[str, Any]], SVG]] = {
    "retta_numerica": _retta,
    "studio_segno": _studio_segno,
    "sistema_lineare": _sistema,
    "parabola": _parabola,
    "funzione": _funzione,
    "funzione_a_tratti": _funzione_a_tratti,
    "vettore_componenti": _vettore,
    "piano_inclinato": _piano_inclinato,
    "asse_moto": lambda p: fisica.asse_moto([float(v) for v in p["posizioni"]],
                                            velocita=p.get("velocita")),
}

CATEGORIE: dict[str, tuple[str, ...]] = {
    "matematica": (
        "retta_numerica", "studio_segno", "sistema_lineare", "parabola",
        "funzione", "funzione_a_tratti",
    ),
    "fisica": ("vettore_componenti", "asse_moto", "piano_inclinato"),
}


def disponibili(categoria: str | None = None) -> tuple[str, ...]:
    if categoria is None:
        return tuple(FUNZIONI)
    return CATEGORIE.get(categoria, ())


def disegna(nome: str, parametri: dict[str, Any] | None = None) -> SVG:
    """Disegna una figura strutturata; solleva errore per tipi sconosciuti."""
    if nome not in FUNZIONI:
        raise ValueError(f"Figura grafica non disponibile: {nome}")
    return FUNZIONI[nome](dict(parametri or {}))
