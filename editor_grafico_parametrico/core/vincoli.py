"""Registro estensibile dei vincoli geometrici.

Aggiungere un vincolo non richiede di riscrivere il motore: basta registrare
una funzione con :func:`registra_vincolo`.  I vincoli qui implementati sono
quelli fondamentali richiesti dalla prima versione; i casi non risolubili
vengono segnalati senza modifiche silenziose.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .geometria import (
    Punto, angolo_da, distanza_punto_retta, normalizza_angolo,
    punti_tangenza_cerchio_retta, versore,
)
from .modello import Oggetto, Riferimento, Vincolo

TIPO_VINCOLO = Callable[["Any", Oggetto, Vincolo], "RisultatoVincolo"]
_REGISTRO: dict[str, TIPO_VINCOLO] = {}


@dataclass
class RisultatoVincolo:
    modifiche: list[str] = field(default_factory=list)
    avvisi: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.avvisi


def registra_vincolo(tipo: str) -> Callable[[TIPO_VINCOLO], TIPO_VINCOLO]:
    def decoratore(funzione: TIPO_VINCOLO) -> TIPO_VINCOLO:
        _REGISTRO[tipo] = funzione
        return funzione
    return decoratore


def tipi_vincolo_supportati() -> tuple[str, ...]:
    return tuple(sorted(_REGISTRO))


def applica_vincolo(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if not vincolo.attivo:
        return RisultatoVincolo()
    funzione = _REGISTRO.get(vincolo.tipo)
    if funzione is None:
        return RisultatoVincolo(avvisi=[
            f"Vincolo '{vincolo.tipo}' non ancora implementato: nessuna modifica applicata"
        ])
    return funzione(motore, oggetto, vincolo)


def _punto(motore: Any, riferimento: Riferimento) -> Punto:
    punto = motore.punto_ancoraggio(riferimento.oggetto, riferimento.ancoraggio)
    if punto is None:
        raise ValueError(f"Ancoraggio non disponibile: {riferimento.oggetto}.{riferimento.ancoraggio}")
    return punto


def _angolo(motore: Any, riferimento: Riferimento) -> float:
    valore = motore.angolo_oggetto(riferimento.oggetto)
    if valore is None:
        raise ValueError(f"Angolo non disponibile per {riferimento.oggetto}")
    return float(valore)


@registra_vincolo("coincidenza")
def _coincidenza(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Coincidenza senza secondo riferimento"])
    try:
        punto = _punto(motore, vincolo.destinazione)
        modifiche = motore.sposta_ancoraggio(vincolo.origine, punto)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("parallelismo")
def _parallelismo(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Parallelismo senza secondo riferimento"])
    try:
        angolo = _angolo(motore, vincolo.destinazione)
        modifiche = motore.imposta_angolo(vincolo.origine.oggetto, angolo)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("perpendicolarita")
def _perpendicolarita(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Perpendicolarità senza secondo riferimento"])
    try:
        angolo = _angolo(motore, vincolo.destinazione) + 90.0
        modifiche = motore.imposta_angolo(vincolo.origine.oggetto, angolo)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("allineamento")
def _allineamento(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Allineamento senza secondo riferimento"])
    try:
        a = _punto(motore, vincolo.destinazione)
        b = _punto(motore, vincolo.origine)
        angolo = angolo_da(a, b)
        modifiche = motore.imposta_angolo(vincolo.origine.oggetto, angolo)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("tangenza")
def _tangenza(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    """Tangenza cerchio/ellisse–retta, con raggio minore dell'ellisse."""
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Tangenza senza secondo riferimento"])
    geometria = motore.geometrie.get(vincolo.origine.oggetto)
    destinazione = motore.geometrie.get(vincolo.destinazione.oggetto)
    if geometria is None or destinazione is None:
        return RisultatoVincolo(avvisi=["Tangenza: oggetto non calcolato"])
    props = geometria.proprieta
    centro = props.get("centro")
    raggio = props.get("semiasse_x", props.get("semiasse_y"))
    if not isinstance(centro, Punto) or raggio is None:
        return RisultatoVincolo(avvisi=[
            "Tangenza applicabile solo a ellisse/cerchio con retta di riferimento"
        ])
    linea = None
    for forma in destinazione.forme:
        if forma.get("tipo") == "linea" and "a" in forma and "b" in forma:
            linea = (forma["a"], forma["b"])
            break
    if linea is None:
        return RisultatoVincolo(avvisi=["Tangenza: la destinazione non espone una retta"])
    candidati = punti_tangenza_cerchio_retta(centro, float(raggio), *linea)
    if not candidati:
        return RisultatoVincolo(avvisi=["Tangenza impossibile con la retta corrente"])
    attuale = _punto(motore, vincolo.origine)
    scelto = min(candidati, key=lambda p: p.distanza(attuale))
    try:
        modifiche = motore.sposta_ancoraggio(vincolo.origine, scelto)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche,
                            avvisi=["Tangenza approssimata con il semiasse minore dell'ellisse"] if geometria.tipo == "ellisse" else [])


@registra_vincolo("uguale_lunghezza")
def _uguale_lunghezza(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Uguaglianza di lunghezze senza secondo riferimento"])
    lunghezza = motore.lunghezza_oggetto(vincolo.destinazione.oggetto)
    if lunghezza is None:
        return RisultatoVincolo(avvisi=["Lunghezza non disponibile"])
    try:
        modifiche = motore.imposta_lunghezza(vincolo.origine.oggetto, lunghezza)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("uguale_angolo")
def _uguale_angolo(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None:
        return RisultatoVincolo(avvisi=["Uguaglianza di angoli senza secondo riferimento"])
    try:
        modifiche = motore.imposta_angolo(vincolo.origine.oggetto,
                                          _angolo(motore, vincolo.destinazione))
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("distanza_fissa")
def _distanza_fissa(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.destinazione is None or vincolo.valore is None:
        return RisultatoVincolo(avvisi=["Distanza fissa incompleta"])
    try:
        origine = _punto(motore, vincolo.destinazione)
        attuale = _punto(motore, vincolo.origine)
        direzione = attuale - origine
        if direzione.distanza(Punto(0.0, 0.0)) < 1e-9:
            return RisultatoVincolo(avvisi=["Distanza fissa: direzione non definita"])
        punto = origine + versore(direzione) * float(vincolo.valore)
        modifiche = motore.sposta_ancoraggio(vincolo.origine, punto)
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)


@registra_vincolo("angolo_fisso")
def _angolo_fisso(motore: Any, oggetto: Oggetto, vincolo: Vincolo) -> RisultatoVincolo:
    if vincolo.valore is None:
        return RisultatoVincolo(avvisi=["Angolo fisso senza valore"])
    try:
        modifiche = motore.imposta_angolo(vincolo.origine.oggetto, float(vincolo.valore))
    except ValueError as exc:
        return RisultatoVincolo(avvisi=[str(exc)])
    return RisultatoVincolo(modifiche=modifiche)
