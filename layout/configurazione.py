"""Configurazione grafica versionata, validata e condivisa.

Il file è indipendente dalle preferenze dell'utente e può essere letto dal
programma principale senza importare l'editor.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from PySide6.QtCore import Qt

from core.paths import CONFIG
from layout.identificatori import ID_PAGINE, titolo_dock

SCHEMA_VERSION = 1
CONFIG_PATH = CONFIG / "editor_grafico.json"
MODALITA_VALIDATE = frozenset({"navigazione", "dock"})
ANTEPRIMA_CONFIGURAZIONE = "verifichissimo_layout"

AREE = {
    "LeftDockWidgetArea": Qt.LeftDockWidgetArea,
    "RightDockWidgetArea": Qt.RightDockWidgetArea,
    "TopDockWidgetArea": Qt.TopDockWidgetArea,
    "BottomDockWidgetArea": Qt.BottomDockWidgetArea,
    "NoDockWidgetArea": Qt.NoDockWidgetArea,
}
NOMI_AREA = {valore: chiave for chiave, valore in AREE.items()}
AREA_PREDEFINITA = "LeftDockWidgetArea"


def nuovo_profilo(
    identificativo: str = "predefinito",
    modalita: str = "navigazione",
) -> dict:
    """Profilo minimo: la navigazione classica resta la configurazione iniziale."""
    docks = []
    if modalita == "dock":
        meta = len(ID_PAGINE) // 2
        for indice, pagina in enumerate(ID_PAGINE):
            area = "LeftDockWidgetArea" if indice < meta else "RightDockWidgetArea"
            docks.append({
                "id": pagina,
                "area": area,
                "visibile": True,
                "flottante": False,
                "geometria": "",
                "min_size": [260, 180],
                "max_size": [0, 0],
                "tab_group": (
                    "pannelli_sinistra" if indice < meta else "pannelli_destra"
                ),
            })
    return {
        "id": str(identificativo),
        "nome": titolo_dock(ID_PAGINE[0]) if modalita == "dock" else "Disposizione predefinita",
        "modalita": modalita,
        "min_width": 0,
        "min_height": 0,
        "max_width": 0,
        "max_height": 0,
        "min_dpi": 0,
        "max_dpi": 0,
        "geometria": "",
        "stato": "",
        "docks": docks,
        "proporzioni": [],
    }


def nuova_configurazione() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "marker": ANTEPRIMA_CONFIGURAZIONE,
        "nome": "Disposizione predefinita",
        "ultimo_profilo": "predefinito",
        "profiles": [nuovo_profilo()],
    }


# Alias esplicito usato dalle fasi successive.
configurazione_predefinita = nuova_configurazione


def area_qt(nome: str):
    return AREE.get(str(nome), AREE[AREA_PREDEFINITA])


def nome_area(area) -> str:
    return NOMI_AREA.get(area, AREA_PREDEFINITA)


def _intero(valore, predefinito: int = 0) -> int:
    try:
        return int(valore)
    except (TypeError, ValueError):
        return predefinito


def _booleano(valore, predefinito: bool = True) -> bool:
    if isinstance(valore, bool):
        return valore
    if isinstance(valore, str):
        return valore.strip().lower() in {"1", "true", "si", "yes"}
    return predefinito


def _coppia(valore, predefinito=(0, 0)) -> list[int]:
    if not isinstance(valore, (list, tuple)) or len(valore) != 2:
        return list(predefinito)
    return [max(0, _intero(valore[0], predefinito[0])),
            max(0, _intero(valore[1], predefinito[1]))]


def valida_configurazione(dati: object) -> tuple[dict, list[str]]:
    """Normalizza la configurazione senza scartare chiavi future sconosciute."""

    avvisi: list[str] = []
    originale = dati if isinstance(dati, dict) else {}
    risultato = {
        **{k: v for k, v in originale.items() if k not in {"profiles"}},
        "schema_version": _intero(originale.get("schema_version"), SCHEMA_VERSION),
        "marker": str(originale.get("marker", ANTEPRIMA_CONFIGURAZIONE)),
        "nome": str(originale.get("nome", "Disposizione predefinita")),
        "ultimo_profilo": str(originale.get("ultimo_profilo", "predefinito")),
        "profiles": [],
    }
    if risultato["schema_version"] > SCHEMA_VERSION:
        avvisi.append(
            f"Configurazione con versione {risultato['schema_version']} futura: "
            f"letta in modalità compatibile ({SCHEMA_VERSION})."
        )

    profili = originale.get("profiles")
    if not isinstance(profili, list) or not profili:
        avvisi.append("Nessun profilo valido: applicata configurazione predefinita.")
        risultato["profiles"] = [nuovo_profilo()]
        return risultato, avvisi

    visti: set[str] = set()
    for indice, profilo in enumerate(profili):
        if not isinstance(profilo, dict):
            avvisi.append(f"Profilo {indice} non valido: ignorato.")
            continue
        identificativo = str(profilo.get("id") or f"profilo_{indice}")
        if identificativo in visti:
            avvisi.append(f"Profilo duplicato '{identificativo}': ignorato.")
            continue
        visti.add(identificativo)

        modalita = str(profilo.get("modalita", "navigazione"))
        if modalita not in MODALITA_VALIDATE:
            avvisi.append(
                f"Modalità sconosciuta '{modalita}' nel profilo {identificativo}: "
                "usata navigazione."
            )
            modalita = "navigazione"

        normalizzato = {
            **{k: v for k, v in profilo.items()
               if k not in {"id", "modalita", "docks", "proporzioni"}},
            "id": identificativo,
            "nome": str(profilo.get("nome", identificativo)),
            "modalita": modalita,
            "min_width": max(0, _intero(profilo.get("min_width"), 0)),
            "min_height": max(0, _intero(profilo.get("min_height"), 0)),
            "max_width": max(0, _intero(profilo.get("max_width"), 0)),
            "max_height": max(0, _intero(profilo.get("max_height"), 0)),
            "min_dpi": max(0, _intero(profilo.get("min_dpi"), 0)),
            "max_dpi": max(0, _intero(profilo.get("max_dpi"), 0)),
            "geometria": str(profilo.get("geometria", "")),
            "stato": str(profilo.get("stato", "")),
            "docks": [],
            "proporzioni": [],
        }

        docks = profilo.get("docks")
        if not isinstance(docks, list):
            docks = []
        dock_visti: set[str] = set()
        for voce in docks:
            if not isinstance(voce, dict) or "id" not in voce:
                avvisi.append(f"Dock non valido nel profilo {identificativo}: ignorato.")
                continue
            dock_id = str(voce["id"])
            if dock_id in dock_visti:
                avvisi.append(f"Dock duplicato '{dock_id}': ignorato.")
                continue
            dock_visti.add(dock_id)
            area = str(voce.get("area", AREA_PREDEFINITA))
            if area not in AREE:
                avvisi.append(
                    f"Area sconosciuta '{area}' per '{dock_id}': usata {AREA_PREDEFINITA}."
                )
                area = AREA_PREDEFINITA
            gruppo = voce.get("tab_group")
            normalizzato["docks"].append({
                **{k: v for k, v in voce.items()
                   if k not in {"id", "area", "visibile", "flottante", "geometria",
                                "min_size", "max_size", "tab_group"}},
                "id": dock_id,
                "area": area,
                "visibile": _booleano(voce.get("visibile"), True),
                "flottante": _booleano(voce.get("flottante"), False),
                "geometria": str(voce.get("geometria", "")),
                "min_size": _coppia(voce.get("min_size"), (0, 0)),
                "max_size": _coppia(voce.get("max_size"), (0, 0)),
                "tab_group": str(gruppo) if gruppo else None,
            })

        proporzioni = profilo.get("proporzioni")
        if isinstance(proporzioni, list):
            for voce in proporzioni:
                if not isinstance(voce, dict):
                    continue
                pesi = voce.get("pesi")
                if not isinstance(pesi, (list, tuple)):
                    continue
                pesi_validi = [max(1, _intero(p, 1)) for p in pesi]
                ids = [str(i) for i in (voce.get("ids") or [])]
                area = str(voce.get("area", AREA_PREDEFINITA))
                if area not in AREE:
                    area = AREA_PREDEFINITA
                normalizzato["proporzioni"].append({
                    **{k: v for k, v in voce.items()
                       if k not in {"area", "ids", "pesi"}},
                    "area": area,
                    "ids": ids,
                    "pesi": pesi_validi,
                })

        risultato["profiles"].append(normalizzato)

    if not risultato["profiles"]:
        avvisi.append("Nessun profilo utilizzabile: applicata configurazione predefinita.")
        risultato["profiles"] = [nuovo_profilo()]

    if risultato["ultimo_profilo"] not in {p["id"] for p in risultato["profiles"]}:
        risultato["ultimo_profilo"] = risultato["profiles"][0]["id"]
    return risultato, avvisi


def carica_configurazione(
    percorso: str | Path = CONFIG_PATH,
) -> tuple[dict, list[str], bool]:
    """Ritorna (configurazione, avvisi, file_valido)."""

    percorso = Path(percorso)
    if not percorso.is_file():
        return nuova_configurazione(), ["File di configurazione grafica non trovato: predefinita."], False
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return nuova_configurazione(), [f"Configurazione grafica non valida: {exc}"], False
    configurazione, avvisi = valida_configurazione(dati)
    return configurazione, avvisi, True


def salva_configurazione(
    configurazione: dict,
    percorso: str | Path = CONFIG_PATH,
) -> Path:
    """Scrittura atomica, con validazione prima del salvataggio."""

    percorso = Path(percorso)
    pulita, avvisi = valida_configurazione(configurazione)
    if avvisi:
        # La validazione è tollerante: salva sempre una struttura utilizzabile.
        pass
    percorso.parent.mkdir(parents=True, exist_ok=True)
    temporaneo = percorso.with_name(
        percorso.name + f".tmp-{uuid.uuid4().hex[:8]}"
    )
    try:
        temporaneo.write_text(
            json.dumps(pulita, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporaneo, percorso)
    finally:
        if temporaneo.exists():
            temporaneo.unlink()
    return percorso


def profilo_per_finestra(
    configurazione: dict,
    larghezza: int,
    altezza: int,
    dpi: float,
) -> dict:
    """Seleziona il primo profilo compatibile con risoluzione e DPI."""

    for profilo in configurazione.get("profiles", []):
        if profilo["min_width"] and larghezza < profilo["min_width"]:
            continue
        if profilo["max_width"] and larghezza > profilo["max_width"]:
            continue
        if profilo["min_height"] and altezza < profilo["min_height"]:
            continue
        if profilo["max_height"] and altezza > profilo["max_height"]:
            continue
        if profilo["min_dpi"] and dpi < profilo["min_dpi"]:
            continue
        if profilo["max_dpi"] and dpi > profilo["max_dpi"]:
            continue
        return profilo
    return configurazione["profiles"][0]


def profilo_per_schermo(configurazione: dict, finestra) -> dict:
    from PySide6.QtGui import QGuiApplication

    schermo = QGuiApplication.primaryScreen()
    if schermo is not None:
        area = schermo.availableGeometry()
        larghezza = max(1, area.width())
        altezza = max(1, area.height())
        dpi = schermo.logicalDotsPerInchX()
    else:
        larghezza = max(1, finestra.width())
        altezza = max(1, finestra.height())
        dpi = 96.0
    return profilo_per_finestra(configurazione, larghezza, altezza, dpi)


def profilo_iniziale(configurazione: dict, finestra) -> dict:
    """Usa l'ultimo profilo salvato; se assente, sceglie quello dello schermo."""

    ultimo = str(configurazione.get("ultimo_profilo", ""))
    for profilo in configurazione.get("profiles", []):
        if profilo["id"] == ultimo:
            return profilo
    return profilo_per_schermo(configurazione, finestra)


def aggiungi_profilo_per_finestra(
    configurazione: dict,
    finestra,
    identificativo: str | None = None,
) -> str:
    """Crea un profilo per la risoluzione/DPI correnti, basato su quello attivo."""

    from PySide6.QtGui import QGuiApplication

    attivo = profilo_per_schermo(configurazione, finestra)
    schermo = QGuiApplication.primaryScreen()
    larghezza = max(1, finestra.width())
    altezza = max(1, finestra.height())
    dpi = round(schermo.logicalDotsPerInchX()) if schermo else 96
    nome = identificativo or f"schermo_{larghezza}x{altezza}_dpi{dpi}"
    nuovo = {k: v for k, v in attivo.items() if k != "id"}
    nuovo["id"] = nome
    nuovo["nome"] = f"{larghezza}×{altezza} — {dpi} DPI"
    nuovo["min_width"] = larghezza
    nuovo["max_width"] = larghezza
    nuovo["min_height"] = altezza
    nuovo["max_height"] = altezza
    nuovo["min_dpi"] = dpi
    nuovo["max_dpi"] = dpi
    for indice, profilo in enumerate(configurazione["profiles"]):
        if profilo["id"] == "predefinito":
            configurazione["profiles"].insert(indice, nuovo)
            break
    else:
        configurazione["profiles"].insert(0, nuovo)
    configurazione["ultimo_profilo"] = nome
    return nome
