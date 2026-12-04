"""Strutture dati del documento parametrico.

L'SVG non è mai il modello: è solo una proiezione generata da queste
strutture.  Ogni oggetto conserva tipo, geometria, parametri, ancoraggi
calcolati, vincoli, collegamenti, provenienza e, se del caso, componenti.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Iterable

from .geometria import Punto

SCHEMA_VERSIONE = 1


def nuovo_id(prefisse: str = "og") -> str:
    return f"{prefisse}_{uuid.uuid4().hex[:10]}"


@dataclass
class Parametro:
    nome: str
    valore: Any = 0.0
    espressione: str | None = None
    descrizione: str = ""
    provenienza: str = ""

    def come_dato(self) -> dict[str, Any]:
        return {
            "nome": self.nome,
            "valore": valore_a_dato(self.valore),
            "espressione": self.espressione,
            "descrizione": self.descrizione,
            "provenienza": self.provenienza,
        }

    @classmethod
    def da_dato(cls, dato: dict[str, Any]) -> "Parametro":
        return cls(
            nome=str(dato["nome"]),
            valore=dato_a_valore(dato.get("valore", 0.0)),
            espressione=dato.get("espressione"),
            descrizione=str(dato.get("descrizione", "")),
            provenienza=str(dato.get("provenienza", "")),
        )


@dataclass(frozen=True)
class Riferimento:
    """Riferimento a un oggetto e a uno dei suoi punti di ancoraggio."""

    oggetto: str
    ancoraggio: str

    def come_dato(self) -> dict[str, str]:
        return {"oggetto": self.oggetto, "ancoraggio": self.ancoraggio}

    @classmethod
    def da_dato(cls, dato: dict[str, Any] | "Riferimento") -> "Riferimento":
        if isinstance(dato, Riferimento):
            return dato
        return cls(str(dato["oggetto"]), str(dato.get("ancoraggio", "centro")))


@dataclass
class Collegamento:
    """Coincidenza parametrica tra due punti di ancoraggio."""

    origine: Riferimento
    destinazione: Riferimento
    tipo: str = "coincidenza"
    attivo: bool = True
    note: str = ""

    def come_dato(self) -> dict[str, Any]:
        return {
            "origine": self.origine.come_dato(),
            "destinazione": self.destinazione.come_dato(),
            "tipo": self.tipo,
            "attivo": self.attivo,
            "note": self.note,
        }

    @classmethod
    def da_dato(cls, dato: dict[str, Any]) -> "Collegamento":
        return cls(
            Riferimento.da_dato(dato["origine"]),
            Riferimento.da_dato(dato["destinazione"]),
            str(dato.get("tipo", "coincidenza")),
            bool(dato.get("attivo", True)),
            str(dato.get("note", "")),
        )


@dataclass
class Vincolo:
    """Vincolo geometrico estensibile: tipo + riferimenti + valore opzionale."""

    tipo: str
    origine: Riferimento
    destinazione: Riferimento | None = None
    valore: Any = None
    attivo: bool = True
    note: str = ""

    def come_dato(self) -> dict[str, Any]:
        return {
            "tipo": self.tipo,
            "origine": self.origine.come_dato(),
            "destinazione": None if self.destinazione is None else self.destinazione.come_dato(),
            "valore": valore_a_dato(self.valore),
            "attivo": self.attivo,
            "note": self.note,
        }

    @classmethod
    def da_dato(cls, dato: dict[str, Any]) -> "Vincolo":
        destinazione = dato.get("destinazione")
        return cls(
            str(dato["tipo"]),
            Riferimento.da_dato(dato["origine"]),
            None if destinazione is None else Riferimento.da_dato(destinazione),
            dato_a_valore(dato.get("valore")),
            bool(dato.get("attivo", True)),
            str(dato.get("note", "")),
        )


@dataclass
class Oggetto:
    id: str
    tipo: str
    categoria: str = "nativo"
    nome: str = ""
    parametri: dict[str, Any] = field(default_factory=dict)
    punto_rotazione: str = "centro"
    collegamenti: list[Collegamento] = field(default_factory=list)
    vincoli: list[Vincolo] = field(default_factory=list)
    componenti: list["Oggetto"] = field(default_factory=list)
    provenienza: dict[str, Any] | None = None
    svg_statico: str | None = None
    visibile: bool = True
    stile: dict[str, Any] = field(default_factory=dict)

    def come_dato(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "tipo": self.tipo,
            "categoria": self.categoria,
            "nome": self.nome or self.tipo,
            "parametri": {k: valore_a_dato(v) for k, v in self.parametri.items()},
            "punto_rotazione": self.punto_rotazione,
            "collegamenti": [c.come_dato() for c in self.collegamenti],
            "vincoli": [v.come_dato() for v in self.vincoli],
            "componenti": [o.come_dato() for o in self.componenti],
            "provenienza": self.provenienza,
            "svg_statico": self.svg_statico,
            "visibile": self.visibile,
            "stile": self.stile,
        }

    @classmethod
    def da_dato(cls, dato: dict[str, Any]) -> "Oggetto":
        return cls(
            id=str(dato["id"]),
            tipo=str(dato["tipo"]),
            categoria=str(dato.get("categoria", "nativo")),
            nome=str(dato.get("nome", "")),
            parametri={k: dato_a_valore(v) for k, v in (dato.get("parametri") or {}).items()},
            punto_rotazione=str(dato.get("punto_rotazione", "centro")),
            collegamenti=[Collegamento.da_dato(c) for c in (dato.get("collegamenti") or [])],
            vincoli=[Vincolo.da_dato(v) for v in (dato.get("vincoli") or [])],
            componenti=[Oggetto.da_dato(o) for o in (dato.get("componenti") or [])],
            provenienza=dato.get("provenienza"),
            svg_statico=dato.get("svg_statico"),
            visibile=bool(dato.get("visibile", True)),
            stile=dict(dato.get("stile") or {}),
        )

    def clona(self, nuovo: bool = True) -> "Oggetto":
        """Copia profonda; con ``nuovo`` assegna identificativi inediti."""
        dato = self.come_dato()
        copia = Oggetto.da_dato(dato)

        def ridefinisci(oggetto: Oggetto) -> None:
            if nuovo:
                oggetto.id = nuovo_id(oggetto.tipo[:3] or "og")
            for collegamento in oggetto.collegamenti:
                if nuovo:
                    collegamento.origine.oggetto = mappa.get(collegamento.origine.oggetto, collegamento.origine.oggetto)
                    collegamento.destinazione.oggetto = mappa.get(collegamento.destinazione.oggetto, collegamento.destinazione.oggetto)
            for vincolo in oggetto.vincoli:
                if nuovo:
                    vincolo.origine.oggetto = mappa.get(vincolo.origine.oggetto, vincolo.origine.oggetto)
                    if vincolo.destinazione:
                        vincolo.destinazione.oggetto = mappa.get(vincolo.destinazione.oggetto, vincolo.destinazione.oggetto)
            for figlio in oggetto.componenti:
                ridefinisci(figlio)

        mappa: dict[str, str] = {}

        def registra(oggetto: Oggetto) -> None:
            mappa[oggetto.id] = nuovo_id(oggetto.tipo[:3] or "og")
            for figlio in oggetto.componenti:
                registra(figlio)

        if nuovo:
            registra(self)
            copia.id = mappa[self.id]

            def applica(oggetto: Oggetto, originale: Oggetto) -> None:
                oggetto.id = mappa[originale.id]
                for c, orig_c in zip(oggetto.collegamenti, originale.collegamenti):
                    c.origine.oggetto = mappa.get(orig_c.origine.oggetto, orig_c.origine.oggetto)
                    c.destinazione.oggetto = mappa.get(orig_c.destinazione.oggetto, orig_c.destinazione.oggetto)
                for v, orig_v in zip(oggetto.vincoli, originale.vincoli):
                    v.origine.oggetto = mappa.get(orig_v.origine.oggetto, orig_v.origine.oggetto)
                    if v.destinazione and orig_v.destinazione:
                        v.destinazione.oggetto = mappa.get(orig_v.destinazione.oggetto, orig_v.destinazione.oggetto)
                for figlio, orig_figlio in zip(oggetto.componenti, originale.componenti):
                    applica(figlio, orig_figlio)

            applica(copia, self)
        return copia


@dataclass
class Documento:
    nome: str = "Disegno senza titolo"
    parametri: dict[str, Parametro] = field(default_factory=dict)
    oggetti: list[Oggetto] = field(default_factory=list)
    metadati: dict[str, Any] = field(default_factory=dict)

    def come_dato(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_VERSIONE,
            "nome": self.nome,
            "parametri": {k: p.come_dato() for k, p in self.parametri.items()},
            "oggetti": [o.come_dato() for o in self.oggetti],
            "metadati": self.metadati,
        }

    @classmethod
    def da_dato(cls, dato: dict[str, Any]) -> "Documento":
        schema = int(dato.get("schema", SCHEMA_VERSIONE))
        if schema != SCHEMA_VERSIONE:
            raise ValueError(f"Schema JSON non supportato: {schema}")
        return cls(
            nome=str(dato.get("nome", "Disegno senza titolo")),
            parametri={k: Parametro.da_dato(p) for k, p in (dato.get("parametri") or {}).items()},
            oggetti=[Oggetto.da_dato(o) for o in (dato.get("oggetti") or [])],
            metadati=dict(dato.get("metadati") or {}),
        )

    def trova(self, identificativo: str) -> Oggetto | None:
        def cerca(oggetti: Iterable[Oggetto]) -> Oggetto | None:
            for oggetto in oggetti:
                if oggetto.id == identificativo:
                    return oggetto
                trovato = cerca(oggetto.componenti)
                if trovato:
                    return trovato
            return None

        return cerca(self.oggetti)

    def tutti_collegamenti(self) -> list[tuple[Oggetto, Collegamento]]:
        risultato: list[tuple[Oggetto, Collegamento]] = []

        def raccogli(oggetti: Iterable[Oggetto]) -> None:
            for oggetto in oggetti:
                risultato.extend((oggetto, c) for c in oggetto.collegamenti)
                raccogli(oggetto.componenti)

        raccogli(self.oggetti)
        return risultato

    def tutti_vincoli(self) -> list[tuple[Oggetto, Vincolo]]:
        risultato: list[tuple[Oggetto, Vincolo]] = []

        def raccogli(oggetti: Iterable[Oggetto]) -> None:
            for oggetto in oggetti:
                risultato.extend((oggetto, v) for v in oggetto.vincoli)
                raccogli(oggetto.componenti)

        raccogli(self.oggetti)
        return risultato

    def aggiungi_parametro(self, nome: str, valore: Any = 0.0,
                           espressione: str | None = None,
                           descrizione: str = "") -> Parametro:
        if nome in self.parametri:
            raise ValueError(f"Parametro già esistente: {nome}")
        parametro = Parametro(nome, valore, espressione, descrizione)
        self.parametri[nome] = parametro
        return parametro


def valore_a_dato(valore: Any) -> Any:
    """Converte un valore del modello in JSON, marcando i tipi ambigui."""
    if isinstance(valore, Punto):
        return {"__tipo__": "punto", "x": valore.x, "y": valore.y}
    if isinstance(valore, dict):
        return {k: valore_a_dato(v) for k, v in valore.items()}
    if isinstance(valore, (list, tuple)):
        return [valore_a_dato(v) for v in valore]
    return valore


def dato_a_valore(dato: Any) -> Any:
    """Inverso di :func:`valore_a_dato`."""
    if isinstance(dato, dict):
        if dato.get("__tipo__") == "punto":
            return Punto(float(dato["x"]), float(dato["y"]))
        return {k: dato_a_valore(v) for k, v in dato.items()}
    if isinstance(dato, list):
        return [dato_a_valore(v) for v in dato]
    return dato


def riferimento_parametro(nome: str) -> dict[str, str]:
    return {"tipo": "parametro", "nome": nome}


def riferimento_ancoraggio(oggetto: str, ancoraggio: str) -> dict[str, str]:
    return {"tipo": "ancoraggio", "oggetto": oggetto, "ancoraggio": ancoraggio}


def e_riferimento_parametro(valore: Any) -> bool:
    return isinstance(valore, dict) and valore.get("tipo") == "parametro"


def e_riferimento_ancoraggio(valore: Any) -> bool:
    return isinstance(valore, dict) and valore.get("tipo") == "ancoraggio"
