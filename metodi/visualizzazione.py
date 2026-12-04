"""Primitive MathML e rendering delle espressioni intere e frazionarie."""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any


def mn(valore: Any) -> str:
    """Restituisce un numero MathML, incluse le frazioni esatte.

    Parametri:
        valore: Any - Intero, ``Fraction`` o valore convertibile in testo.

    Restituisce:
        str - Elemento ``mn`` oppure ``mfrac`` per le frazioni.

    Esempio:
        mn(Fraction(3, 4)) restituisce "<mfrac><mn>3</mn><mn>4</mn></mfrac>"
    """
    if isinstance(valore, Fraction):
        segno = mo("−") if valore < 0 else ""
        numeratore = abs(int(valore.numerator))
        if valore.denominator == 1:
            return segno + "<mn>" + str(numeratore) + "</mn>"
        return segno + frazione(mn(numeratore), mn(valore.denominator))
    return "<mn>" + str(valore) + "</mn>"


def mo(valore: Any) -> str:
    """Restituisce un operatore MathML."""
    return "<mo>" + str(valore) + "</mo>"


def mat(contenuto: Any) -> str:
    """Racchiude il contenuto in un elemento MathML."""
    return "<math>" + str(contenuto) + "</math>"


def riga(contenuto: Any) -> str:
    """Racchiude il contenuto in una riga MathML."""
    return "<mrow>" + str(contenuto) + "</mrow>"


def parentesi(contenuto: Any) -> str:
    """Racchiude il contenuto tra parentesi tonde MathML."""
    return mo("(") + str(contenuto) + mo(")")


def frazione(numeratore: Any, denominatore: Any) -> str:
    """Costruisce una frazione MathML con ``mfrac``.

    Parametri:
        numeratore: Any - Frammento MathML del numeratore.
        denominatore: Any - Frammento MathML del denominatore.

    Restituisce:
        str - Elemento ``mfrac`` completo.

    Esempio:
        frazione(mn(3), mn(4)) restituisce "<mfrac><mn>3</mn><mn>4</mn></mfrac>"
    """
    return "<mfrac>" + str(numeratore) + str(denominatore) + "</mfrac>"


def barrato(contenuto: Any) -> str:
    """Barra un intero frammento MathML con uno stile compatibile con Qt.

    La barra usa ``menclose`` con ``updiagonalstrike`` e uno sfondo CSS inline:
    Qt WebEngine riconosce l'elemento ma non sempre ne disegna la diagonale, così
    il gradiente di sfondo garantisce la cancellazione visiva senza inserire
    elementi HTML dentro ``math``.

    Parametri:
        contenuto: Any - Frammento MathML da barrare.

    Restituisce:
        str - Frammento racchiuso in ``menclose``.

    Esempio:
        barrato(frazione(mn(1), mn(2)))
    """
    return (
        "<menclose class='barra-semplificazione' notation='updiagonalstrike' "
        "style='background:linear-gradient(160deg,transparent 48%,currentColor 49%,"
        "currentColor 51%,transparent 52%)'>"
        + str(contenuto)
        + "</menclose>"
    )


def normalizza_matematica_html(contenuto: Any) -> str:
    """Normalizza simboli MathML quando il contenuto entra nell'HTML."""
    testo = "" if contenuto is None else str(contenuto)
    testo = testo.replace("−", "&minus;")
    testo = testo.replace("·", "&middot;")
    testo = testo.replace("⋅", "&middot;")
    return re.sub(r"\s+", " ", testo)


def _corpo_frazione(x: dict) -> str:
    """Restituisce il solo corpo ``mfrac`` di un nodo frazione."""
    numeratore = abs(int(x.get("n", 0)))
    denominatore = abs(int(x.get("d", 1)))
    if denominatore == 0:
        raise ZeroDivisionError("Il denominatore di una frazione non può essere zero.")
    if denominatore == 1:
        return mn(numeratore)
    return frazione(mn(numeratore), mn(denominatore))


def _segno_valore(x: Any) -> int:
    """Determina il segno di un intero, di una ``Fraction`` o di un nodo."""
    if isinstance(x, Fraction):
        return -1 if x < 0 else 1
    if isinstance(x, dict):
        tipo = x.get("tipo")
        if tipo == "numero":
            return -1 if x.get("valore", 0) < 0 else 1
        if tipo == "frac":
            segno = int(x.get("segno", 1))
            if int(x.get("n", 0)) < 0:
                segno = -segno
            return -1 if segno < 0 else 1
        if tipo == "gruppo":
            return -1 if int(x.get("segno", 1)) < 0 else 1
    if isinstance(x, int) and not isinstance(x, bool):
        return -1 if x < 0 else 1
    return 1


def _mostra_numero(x: Any) -> str:
    """Rende in MathML un numero intero, una ``Fraction`` o un nodo numerico."""
    if isinstance(x, Fraction):
        segno = mo("−") if x < 0 else ""
        if x.denominator == 1:
            return segno + mn(abs(int(x.numerator)))
        return segno + frazione(mn(abs(int(x.numerator))), mn(x.denominator))
    if isinstance(x, dict) and x.get("tipo") == "frac":
        segno = mo("−") if _segno_valore(x) < 0 else ""
        corpo = segno + _corpo_frazione(x)
        return barrato(corpo) if x.get("barrato") else corpo
    if isinstance(x, dict) and isinstance(x.get("valore"), Fraction):
        resa = _mostra_numero(x["valore"])
        return barrato(resa) if x.get("barrato") else resa
    valore = x["valore"] if isinstance(x, dict) else x
    if isinstance(valore, Fraction):
        resa = _mostra_numero(valore)
        return barrato(resa) if isinstance(x, dict) and x.get("barrato") else resa
    valore = int(valore)
    corpo = (mo("−") if valore < 0 else "") + mn(abs(valore))
    if isinstance(x, dict) and x.get("barrato"):
        corpo = barrato(corpo)
    return corpo


def _mostra_prodotto(x: dict) -> str:
    """Rende in MathML un nodo prodotto con fattori interi o frazionari."""
    parti = []
    for indice, fattore in enumerate(x["fattori"]):
        tipo = fattore.get("tipo")
        if tipo == "gruppo":
            parti.append(_mostra_gruppo(fattore))
        elif tipo == "prodotto":
            resa = _mostra_prodotto(fattore)
            parti.append(barrato(resa) if fattore.get("barrato") else resa)
        else:
            resa = _mostra_numero(fattore)
            if indice > 0 and _segno_valore(fattore) < 0:
                resa = parentesi(resa)
            parti.append(resa)
    return mo("⋅").join(parti)


def _mostra_gruppo(x: dict) -> str:
    """Rende in MathML un gruppo tra parentesi, con eventuale segno esterno."""
    corpo = mostra_espressione(x["elementi"], contenitore=False)
    corpo = (mo("−") if x.get("segno", 1) < 0 else "") + parentesi(corpo)
    return barrato(corpo) if x.get("barrato") else corpo


def mostra_espressione(vettore: list[dict], contenitore: bool = True) -> str:
    """Rappresenta una sequenza di nodi interi e frazionari in MathML.

    Parametri:
        vettore: list[dict] - Nodi da rappresentare.
        contenitore: bool - Se vero aggiunge il tag ``math`` esterno.

    Restituisce:
        str - Espressione MathML corrispondente.

    Esempio:
        mostra_espressione([numero(2), numero(-3)])
    """
    parti = []
    for i, x in enumerate(vettore):
        tipo = x.get("tipo")
        if tipo == "numero":
            numero_valore = x["valore"]
            segno = _segno_valore(x)
            corpo = mn(abs(numero_valore))
        elif tipo == "frac":
            segno = _segno_valore(x)
            corpo = _corpo_frazione(x)
        elif tipo == "gruppo":
            segno = _segno_valore(x)
            corpo = parentesi(mostra_espressione(x["elementi"], False))
        elif tipo == "prodotto":
            segno = 1
            corpo = _mostra_prodotto(x)
        else:
            segno = 1
            corpo = str(x)
        if x.get("barrato"):
            corpo = barrato(corpo)
        if i:
            parti.append(mo("−" if segno < 0 else "+"))
        elif segno < 0:
            parti.append(mo("−"))
        parti.append(corpo)
    corpo = riga("".join(parti) if parti else mn("0"))
    return mat(corpo) if contenitore else str(corpo)
