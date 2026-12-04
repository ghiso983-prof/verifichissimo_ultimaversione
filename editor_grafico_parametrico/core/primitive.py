"""Primitive geometriche native del CAD parametrico.

Ogni funzione restituisce una :class:`Geometria`: forme vettoriali destinate
alla generazione SVG e punti di ancoraggio ricalcolati dal modello.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .geometria import (
    Punto, angolo_da, modulo, punto_medio, punto_polare, ruota, versore,
)
from .modello import Oggetto, nuovo_id

EPS = 1e-9


@dataclass
class Geometria:
    id: str
    tipo: str
    forme: list[dict[str, Any]] = field(default_factory=list)
    ancoraggi: dict[str, Punto] = field(default_factory=dict)
    proprieta: dict[str, Any] = field(default_factory=dict)
    avvisi: list[str] = field(default_factory=list)


def tipo_geometrico(oggetto: Oggetto) -> str:
    if oggetto.componenti:
        return "composto"
    return str(oggetto.parametri.get("__tipo_geometrico__", oggetto.tipo))


def _numero(parametri: dict[str, Any], chiave: str, predefinito: float = 0.0) -> float:
    valore = parametri.get(chiave, predefinito)
    try:
        return float(valore)
    except (TypeError, ValueError):
        return predefinito


def _punto(parametri: dict[str, Any], chiave: str, predefinito: Punto | None = None) -> Punto:
    valore = parametri.get(chiave, predefinito)
    if isinstance(valore, Punto):
        return valore
    return Punto.da_dato(valore if valore is not None else {"x": 0.0, "y": 0.0})


def _punta_freccia(fine: Punto, angolo: float, dimensione: float) -> list[Punto]:
    """Tre vertici della punta: base sinistra, vertice, base destra."""
    verso = versore(Punto(math.cos(math.radians(angolo)), math.sin(math.radians(angolo))))
    base = fine - verso * dimensione
    apertura = 27.0
    return [ruota(base, fine, -apertura), fine, ruota(base, fine, apertura)]


def _punto_parametrico(parametri: dict[str, Any], nome: str,
                       estremo_a: Punto, estremo_b: Punto) -> Punto:
    t = min(1.0, max(0.0, _numero(parametri, "t", 0.5)))
    return estremo_a + (estremo_b - estremo_a) * t


def calcola_vettore(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    origine = _punto(parametri, "origine")
    lunghezza = _numero(parametri, "lunghezza", 50.0)
    angolo = _numero(parametri, "angolo", 0.0)
    dimensione_punta = _numero(parametri, "dimensione_punta", 10.0)
    fine = punto_polare(origine, lunghezza, angolo)
    geometria = Geometria(oggetto.id, "vettore")
    geometria.forme.append({
        "tipo": "freccia", "a": origine, "b": fine,
        "dimensione_punta": dimensione_punta, "classe": "vettore",
    })
    geometria.ancoraggi = {
        "origine": origine,
        "fine": fine,
        "punta": fine,
        "centro": punto_medio(origine, fine),
        "punto_medio": punto_medio(origine, fine),
        "personalizzato": _punto_parametrico(parametri, "personalizzato", origine, fine),
    }
    geometria.proprieta = {
        "origine": origine, "fine": fine, "lunghezza": lunghezza,
        "angolo": angolo, "punta": _punta_freccia(fine, angolo, dimensione_punta),
    }
    return geometria


def calcola_segmento(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    modalita = str(parametri.get("modalita", "polare"))
    origine = _punto(parametri, "origine")
    if modalita == "estremita":
        fine = _punto(parametri, "estremita_2", Punto(50.0, 0.0))
    else:
        fine = punto_polare(origine, _numero(parametri, "lunghezza", 50.0),
                            _numero(parametri, "angolo", 0.0))
    lunghezza = origine.distanza(fine)
    angolo = angolo_da(origine, fine)
    geometria = Geometria(oggetto.id, "segmento")
    geometria.forme.append({"tipo": "linea", "a": origine, "b": fine, "classe": "segmento"})
    geometria.ancoraggi = {
        "estremita_1": origine,
        "estremita_2": fine,
        "origine": origine,
        "fine": fine,
        "centro": punto_medio(origine, fine),
        "punto_medio": punto_medio(origine, fine),
        "personalizzato": _punto_parametrico(parametri, "personalizzato", origine, fine),
    }
    geometria.proprieta = {
        "estremita_1": origine, "estremita_2": fine,
        "lunghezza": lunghezza, "angolo": angolo, "freccia": False,
    }
    return geometria


def _pivot(parametri: dict[str, Any], ancoraggi_base: dict[str, Punto]) -> Punto:
    scelta = parametri.get("punto_rotazione", "centro")
    if isinstance(scelta, Punto):
        return scelta
    if isinstance(scelta, str) and scelta in ancoraggi_base:
        return ancoraggi_base[scelta]
    return ancoraggi_base.get("centro", Punto(0.0, 0.0))


def calcola_rettangolo(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    centro = _punto(parametri, "centro")
    larghezza = max(0.0, _numero(parametri, "larghezza", 100.0))
    altezza = max(0.0, _numero(parametri, "altezza", 60.0))
    rotazione = _numero(parametri, "rotazione", 0.0)
    hx, hy = larghezza / 2.0, altezza / 2.0
    base = {
        "v1": Punto(centro.x - hx, centro.y - hy),
        "v2": Punto(centro.x + hx, centro.y - hy),
        "v3": Punto(centro.x + hx, centro.y + hy),
        "v4": Punto(centro.x - hx, centro.y + hy),
        "l1": Punto(centro.x, centro.y - hy),
        "l2": Punto(centro.x + hx, centro.y),
        "l3": Punto(centro.x, centro.y + hy),
        "l4": Punto(centro.x - hx, centro.y),
        "centro": centro,
    }
    perno = _pivot(parametri, base)
    vertici = [ruota(base[f"v{i}"], perno, rotazione) for i in range(1, 5)]
    lati = [ruota(base[f"l{i}"], perno, rotazione) for i in range(1, 5)]
    centro_ruotato = ruota(centro, perno, rotazione)
    geometria = Geometria(oggetto.id, "rettangolo")
    geometria.forme.append({"tipo": "poligono", "punti": vertici, "chiuso": True,
                            "classe": "rettangolo"})
    geometria.ancoraggi = {
        **{f"v{i}": vertici[i - 1] for i in range(1, 5)},
        **{f"l{i}": lati[i - 1] for i in range(1, 5)},
        "centro": centro_ruotato,
        "punto_medio": centro_ruotato,
        "personalizzato": ruota(_punto_parametrico(
            {"t": parametri.get("t", 0.5)}, "personalizzato",
            base["v1"], base["v3"]), perno, rotazione),
    }
    geometria.proprieta = {
        "vertici": vertici, "larghezza": larghezza, "altezza": altezza,
        "rotazione": rotazione, "perno": perno,
    }
    return geometria


def calcola_ellisse(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    centro = _punto(parametri, "centro")
    a = max(0.0, _numero(parametri, "semiasse_x", 60.0))
    b = max(0.0, _numero(parametri, "semiasse_y", 40.0))
    rotazione = _numero(parametri, "rotazione", 0.0)
    base = {
        "asse_x_pos": Punto(centro.x + a, centro.y),
        "asse_x_neg": Punto(centro.x - a, centro.y),
        "asse_y_pos": Punto(centro.x, centro.y + b),
        "asse_y_neg": Punto(centro.x, centro.y - b),
        "centro": centro,
    }
    perno = _pivot(parametri, base)
    c = max(a, b)
    f = math.sqrt(max(0.0, c * c - min(a, b) * min(a, b)))
    if a >= b:
        base["fuoco1"] = Punto(centro.x + f, centro.y)
        base["fuoco2"] = Punto(centro.x - f, centro.y)
    else:
        base["fuoco1"] = Punto(centro.x, centro.y + f)
        base["fuoco2"] = Punto(centro.x, centro.y - f)

    def ruota_punto(p: Punto) -> Punto:
        return ruota(p, perno, rotazione)

    geometria = Geometria(oggetto.id, "ellisse")
    geometria.forme.append({
        "tipo": "ellisse", "centro": ruota_punto(centro), "rx": a, "ry": b,
        "rotazione": rotazione, "classe": "ellisse",
    })
    geometria.forme.append({
        "tipo": "linea", "a": ruota_punto(base["asse_x_neg"]),
        "b": ruota_punto(base["asse_x_pos"]), "classe": "asse-ellisse",
    })
    geometria.forme.append({
        "tipo": "linea", "a": ruota_punto(base["asse_y_neg"]),
        "b": ruota_punto(base["asse_y_pos"]), "classe": "asse-ellisse",
    })
    geometria.ancoraggi = {nome: ruota_punto(p) for nome, p in base.items()}
    geometria.ancoraggi["personalizzato"] = ruota_punto(base["asse_x_pos"])
    geometria.proprieta = {
        "centro": ruota_punto(centro), "semiasse_x": a, "semiasse_y": b,
        "rotazione": rotazione, "fuochi": [ruota_punto(base["fuoco1"]),
                                         ruota_punto(base["fuoco2"])],
        "perno": perno,
    }
    return geometria


def calcola_sistema_riferimento(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    origine = _punto(parametri, "origine")
    lunghezza_x = max(0.0, _numero(parametri, "lunghezza_asse_x", 100.0))
    lunghezza_y = max(0.0, _numero(parametri, "lunghezza_asse_y", 80.0))
    angolo = _numero(parametri, "angolo", 0.0)
    dimensione_punta = _numero(parametri, "dimensione_punta", 10.0)
    fine_x = punto_polare(origine, lunghezza_x, angolo)
    # Il vincolo di perpendicolarità non è una sovrapposizione grafica: il
    # secondo asse è derivato dal primo con una rotazione fissa di 90°.
    fine_y = punto_polare(origine, lunghezza_y, angolo + 90.0)
    geometria = Geometria(oggetto.id, "sistema_riferimento")
    geometria.forme.extend([
        {"tipo": "freccia", "a": origine, "b": fine_x,
         "dimensione_punta": dimensione_punta, "classe": "asse-x"},
        {"tipo": "freccia", "a": origine, "b": fine_y,
         "dimensione_punta": dimensione_punta, "classe": "asse-y"},
        {"tipo": "testo", "punto": fine_x + versore(fine_x - origine) * 12.0,
         "testo": str(parametri.get("etichetta_x", "x")), "classe": "etichetta-asse"},
        {"tipo": "testo", "punto": fine_y + versore(fine_y - origine) * 12.0,
         "testo": str(parametri.get("etichetta_y", "y")), "classe": "etichetta-asse"},
    ])
    geometria.ancoraggi = {
        "origine": origine,
        "centro": origine,
        "asse_x_fine": fine_x,
        "asse_y_fine": fine_y,
        "asse_x_meta": punto_medio(origine, fine_x),
        "asse_y_meta": punto_medio(origine, fine_y),
        "personalizzato": origine,
    }
    geometria.proprieta = {
        "origine": origine, "fine_x": fine_x, "fine_y": fine_y,
        "lunghezza_asse_x": lunghezza_x, "lunghezza_asse_y": lunghezza_y,
        "angolo": angolo, "angolo_asse_y": angolo + 90.0,
        "perpendicolare": True,
    }
    return geometria


def calcola_statico(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    geometria = Geometria(oggetto.id, "statico")
    if oggetto.svg_statico:
        geometria.forme.append({"tipo": "svg_grezzo", "markup": oggetto.svg_statico,
                                "classe": "oggetto-statico"})
    ancoraggi = parametri.get("ancoraggi", {})
    if isinstance(ancoraggi, dict):
        for nome, punto in ancoraggi.items():
            geometria.ancoraggi[str(nome)] = Punto.da_dato(punto)
    geometria.ancoraggi.setdefault("centro", Punto(0.0, 0.0))
    geometria.ancoraggi.setdefault("personalizzato", geometria.ancoraggi["centro"])
    geometria.proprieta = {"statico": True}
    geometria.avvisi.append("Oggetto statico: la geometria interna non è parametrica")
    return geometria


_CALCOLATORI = {
    "vettore": calcola_vettore,
    "segmento": calcola_segmento,
    "rettangolo": calcola_rettangolo,
    "ellisse": calcola_ellisse,
    "sistema_riferimento": calcola_sistema_riferimento,
    "statico": calcola_statico,
}


def calcola_primitive(oggetto: Oggetto, parametri: dict[str, Any]) -> Geometria:
    tipo = tipo_geometrico(oggetto)
    calcolatore = _CALCOLATORI.get(tipo)
    if calcolatore is None:
        if oggetto.svg_statico:
            return calcola_statico(oggetto, parametri)
        raise ValueError(f"Tipo geometrico non supportato: {tipo}")
    return calcolatore(oggetto, parametri)


def nuovo_vettore(origine: Punto, lunghezza: float = 50.0, angolo: float = 0.0,
                  nome: str = "Vettore") -> Oggetto:
    return Oggetto(
        id=nuovo_id("vet"),
        tipo="vettore", categoria="nativo", nome=nome,
        parametri={
            "origine": origine, "lunghezza": float(lunghezza),
            "angolo": float(angolo), "dimensione_punta": 10.0, "t": 0.5,
        },
        punto_rotazione="origine",
    )


def nuovo_segmento(origine: Punto, lunghezza: float = 60.0, angolo: float = 0.0,
                   nome: str = "Segmento") -> Oggetto:
    return Oggetto(
        id=nuovo_id("seg"),
        tipo="segmento", categoria="nativo", nome=nome,
        parametri={
            "modalita": "polare", "origine": origine,
            "lunghezza": float(lunghezza), "angolo": float(angolo), "t": 0.5,
        },
        punto_rotazione="estremita_1",
    )


def nuovo_rettangolo(centro: Punto, larghezza: float = 100.0,
                     altezza: float = 60.0, rotazione: float = 0.0,
                     nome: str = "Rettangolo") -> Oggetto:
    return Oggetto(
        id=nuovo_id("ret"),
        tipo="rettangolo", categoria="nativo", nome=nome,
        parametri={
            "centro": centro, "larghezza": float(larghezza),
            "altezza": float(altezza), "rotazione": float(rotazione),
            "t": 0.5,
        },
        punto_rotazione="centro",
    )


def nuovo_ellisse(centro: Punto, semiasse_x: float = 60.0,
                  semiasse_y: float = 40.0, rotazione: float = 0.0,
                  nome: str = "Ellisse") -> Oggetto:
    return Oggetto(
        id=nuovo_id("ell"),
        tipo="ellisse", categoria="nativo", nome=nome,
        parametri={
            "centro": centro, "semiasse_x": float(semiasse_x),
            "semiasse_y": float(semiasse_y), "rotazione": float(rotazione),
            "t": 0.5,
        },
        punto_rotazione="centro",
    )


def nuovo_sistema_riferimento(origine: Punto, lunghezza_asse_x: float = 100.0,
                              lunghezza_asse_y: float = 80.0,
                              angolo: float = 0.0,
                              nome: str = "Sistema di riferimento") -> Oggetto:
    from .modello import Riferimento, Vincolo

    identificativo = nuovo_id("sri")
    return Oggetto(
        id=identificativo, tipo="sistema_riferimento", categoria="nativo", nome=nome,
        parametri={
            "origine": origine,
            "lunghezza_asse_x": float(lunghezza_asse_x),
            "lunghezza_asse_y": float(lunghezza_asse_y),
            "angolo": float(angolo), "dimensione_punta": 10.0,
            "etichetta_x": "x", "etichetta_y": "y", "t": 0.5,
        },
        punto_rotazione="origine",
        vincoli=[Vincolo(
            "perpendicolarita",
            Riferimento(identificativo, "asse_x_fine"),
            Riferimento(identificativo, "asse_y_fine"),
            note="Vincolo permanente: gli assi restano a 90° durante qualsiasi rotazione",
        )],
    )


FABBRICHE_NATIVE = {
    "vettore": nuovo_vettore,
    "segmento": nuovo_segmento,
    "rettangolo": nuovo_rettangolo,
    "ellisse": nuovo_ellisse,
    "sistema_riferimento": nuovo_sistema_riferimento,
}
