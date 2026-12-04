"""Importazione in sola lettura di oggetti grafici da Verifichissimo.

I file sorgente vengono solo letti: nessun modulo Python viene importato o
eseguito.  Le funzioni Python vengono analizzate con ``ast``; gli SVG e gli
HTML vengono analizzati con parser testuali/XML.  Ogni oggetto conserva il
percorso assoluto e la funzione/file di provenienza.
"""

from __future__ import annotations

import ast
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .geometria import Punto
from .modello import (
    Collegamento, Oggetto, Riferimento, Vincolo, nuovo_id,
    riferimento_parametro,
)
from .primitive import (
    nuovo_ellisse, nuovo_rettangolo, nuovo_segmento, nuovo_sistema_riferimento,
    nuovo_vettore,
)

CARTELLE_ESCLUSE = {
    "output", "temp", "__pycache__", ".git", ".venv", "node_modules",
    "risultati", "confronto_html_pdf", "outputcollaudo6",
    "verifica_post_cancellazione", "backup", "checkpoint_00_iniziale",
    "editor_grafico_lavoro", "_internal",
}

PREFFISSI_ESCLUSI = (
    "collaudo_", "verifica_", "test_", "_dbg", "_patch", "report_",
)


@dataclass
class Candidato:
    percorso: Path
    tipo: str
    versione: str
    idoneo: bool = True
    motivo: str = ""


@dataclass
class FunzioneRilevata:
    percorso: Path
    nome: str
    linea: int
    argomenti: list[str]
    defaults: dict[str, Any]
    sorgente: str
    classe: str | None = None


@dataclass
class EsitoImportazione:
    oggetti: list[Oggetto] = field(default_factory=list)
    candidati: list[Candidato] = field(default_factory=list)
    funzioni: list[FunzioneRilevata] = field(default_factory=list)
    parametri: dict[str, tuple[Any, str | None]] = field(default_factory=dict)
    avvisi: list[str] = field(default_factory=list)


def _escluso(percorso: Path, radice: Path) -> bool:
    parti = {p.lower() for p in percorso.relative_to(radice).parts}
    if parti & CARTELLE_ESCLUSE:
        return True
    if any(p.startswith("checkpoint_") or "backup" in p for p in parti):
        return True
    nome = percorso.name.lower()
    if percorso.suffix.lower() in (".pdf", ".log", ".cache", ".pyc", ".bak"):
        return True
    if nome.startswith(PREFFISSI_ESCLUSI):
        return True
    return False


def _versione(percorso: Path, radice: Path) -> str:
    relativa = percorso.relative_to(radice)
    for parte in relativa.parts:
        if parte.startswith("verifichissimo") or parte.startswith("Verifichissimo"):
            return parte
    return "radice"


def inventaria(radice: str | Path) -> EsitoImportazione:
    """Cerca file SVG, HTML e Python idonei senza modificarli."""
    base = Path(radice)
    esito = EsitoImportazione()
    if not base.is_dir():
        esito.avvisi.append(f"Cartella non trovata: {base}")
        return esito
    for percorso in sorted(base.rglob("*")):
        if not percorso.is_file():
            continue
        suffisso = percorso.suffix.lower()
        if suffisso not in (".svg", ".html", ".htm", ".py"):
            continue
        idoneo = not _escluso(percorso, base)
        esito.candidati.append(Candidato(
            percorso, suffisso.lstrip("."), _versione(percorso, base), idoneo,
            "" if idoneo else "escluso dalle regole di sicurezza",
        ))
    return esito


def _provenienza(percorso: Path, dettaglio: str) -> dict[str, str]:
    return {
        "sorgente": "Verifichissimo",
        "percorso": str(percorso.resolve()),
        "elemento": dettaglio,
        "modalita": "lettura sola; modulo non eseguito",
    }


def _attributo_float(elemento: ET.Element, nome: str, predefinito: float = 0.0) -> float:
    try:
        return float(elemento.attrib.get(nome, predefinito))
    except (TypeError, ValueError):
        return predefinito


def importa_svg(percorso: str | Path) -> list[Oggetto]:
    """Converte le primitive SVG semplici; il resto resta statico ma riutilizzabile."""
    sorgente = Path(percorso)
    testo = sorgente.read_text(encoding="utf-8", errors="replace")
    try:
        radice = ET.fromstring(testo)
    except ET.ParseError:
        radice = None
    oggetti: list[Oggetto] = []
    if radice is not None:
        for indice, elemento in enumerate(radice.iter()):
            tag = elemento.tag.split("}")[-1].lower()
            if tag == "line":
                oggetto = nuovo_segmento(
                    Punto(_attributo_float(elemento, "x1"), _attributo_float(elemento, "y1")),
                    0.0, 0.0)
                a = Punto(_attributo_float(elemento, "x1"), _attributo_float(elemento, "y1"))
                b = Punto(_attributo_float(elemento, "x2"), _attributo_float(elemento, "y2"))
                oggetto.parametri.update({
                    "modalita": "estremita", "origine": a, "estremita_2": b,
                })
                oggetto.nome = f"Segmento importato {indice + 1}"
            elif tag == "rect":
                x, y = _attributo_float(elemento, "x"), _attributo_float(elemento, "y")
                larghezza, altezza = (_attributo_float(elemento, "width", 40.0),
                                      _attributo_float(elemento, "height", 30.0))
                oggetto = nuovo_rettangolo(
                    Punto(x + larghezza / 2, y + altezza / 2), larghezza, altezza)
                oggetto.nome = f"Rettangolo importato {indice + 1}"
                rotazione = elemento.attrib.get("transform", "")
                trovato = re.search(r"rotate\(\s*(-?[\d.]+)", rotazione)
                if trovato:
                    oggetto.parametri["rotazione"] = float(trovato.group(1))
            elif tag in ("circle", "ellipse"):
                if tag == "circle":
                    cx, cy = _attributo_float(elemento, "cx"), _attributo_float(elemento, "cy")
                    raggio = _attributo_float(elemento, "r", 20.0)
                    rx = ry = raggio
                else:
                    cx, cy = _attributo_float(elemento, "cx"), _attributo_float(elemento, "cy")
                    rx = _attributo_float(elemento, "rx", 30.0)
                    ry = _attributo_float(elemento, "ry", 20.0)
                oggetto = nuovo_ellisse(Punto(cx, cy), max(rx, 0.0), max(ry, 0.0))
                oggetto.nome = f"Ellisse importata {indice + 1}"
            else:
                continue
            oggetto.categoria = "generato"
            oggetto.provenienza = _provenienza(sorgente, f"<{tag}> #{indice + 1}")
            oggetti.append(oggetto)
    if not oggetti:
        oggetto = Oggetto(
            id=nuovo_id("imp"), tipo="statico", categoria="generato",
            nome=sorgente.stem, svg_statico=testo,
            provenienza=_provenienza(sorgente, "SVG completo non convertibile"),
        )
        oggetti.append(oggetto)
    return oggetti


def importa_html(percorso: str | Path) -> list[Oggetto]:
    """Recupera gli SVG incorporati in HTML come oggetti generati."""
    sorgente = Path(percorso)
    testo = sorgente.read_text(encoding="utf-8", errors="replace")
    blocchi = re.findall(r"<svg\b.*?</svg>", testo, flags=re.IGNORECASE | re.DOTALL)
    oggetti: list[Oggetto] = []
    for indice, blocco in enumerate(blocchi, 1):
        temporanea = sorgente.with_suffix(f".v8_tmp_{indice}.svg")
        # Nessuna scrittura su disco: si riutilizza il parser con un oggetto
        # sorgente sintetico soltanto per conservare la provenienza.
        try:
            radice = ET.fromstring(blocco)
        except ET.ParseError:
            oggetti.append(Oggetto(
                id=nuovo_id("imp"), tipo="statico", categoria="generato",
                nome=f"{sorgente.stem} SVG {indice}", svg_statico=blocco,
                provenienza=_provenienza(sorgente, f"SVG inline #{indice} non valido"),
            ))
            continue
        parziale = _oggetti_da_radice(radice, sorgente, indice, blocco)
        oggetti.extend(parziale)
        del temporanea
    return oggetti


def _oggetti_da_radice(radice: ET.Element, sorgente: Path, indice: int,
                       markup: str) -> list[Oggetto]:
    oggetti: list[Oggetto] = []
    for conteggio, elemento in enumerate(radice.iter(), 1):
        tag = elemento.tag.split("}")[-1].lower()
        if tag == "line":
            a = Punto(_attributo_float(elemento, "x1"), _attributo_float(elemento, "y1"))
            b = Punto(_attributo_float(elemento, "x2"), _attributo_float(elemento, "y2"))
            oggetto = nuovo_segmento(a, a.distanza(b))
            oggetto.parametri.update({"modalita": "estremita", "estremita_2": b})
        elif tag in ("circle", "ellipse"):
            cx, cy = _attributo_float(elemento, "cx"), _attributo_float(elemento, "cy")
            rx = _attributo_float(elemento, "r", _attributo_float(elemento, "rx", 30.0))
            ry = _attributo_float(elemento, "ry", rx)
            oggetto = nuovo_ellisse(Punto(cx, cy), rx, ry)
        elif tag == "rect":
            x, y = _attributo_float(elemento, "x"), _attributo_float(elemento, "y")
            larghezza = _attributo_float(elemento, "width", 40.0)
            altezza = _attributo_float(elemento, "height", 30.0)
            oggetto = nuovo_rettangolo(
                Punto(x + larghezza / 2, y + altezza / 2), larghezza, altezza)
        else:
            continue
        oggetto.categoria = "generato"
        oggetto.nome = f"{sorgente.stem}: {tag} {indice}.{conteggio}"
        oggetto.provenienza = _provenienza(sorgente, f"SVG inline #{indice}, <{tag}>")
        oggetti.append(oggetto)
    if not oggetti:
        oggetti.append(Oggetto(
            id=nuovo_id("imp"), tipo="statico", categoria="generato",
            nome=f"{sorgente.stem} SVG {indice}", svg_statico=markup,
            provenienza=_provenienza(sorgente, f"SVG inline #{indice} non convertibile"),
        ))
    return oggetti


def _valore_default(nodo: ast.AST) -> Any:
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float, str)):
        return nodo.value
    if isinstance(nodo, ast.Tuple) and len(nodo.elts) == 2:
        return (_valore_default(nodo.elts[0]), _valore_default(nodo.elts[1]))
    return None


def analizza_python(percorso: str | Path) -> list[FunzioneRilevata]:
    """Estrae firme e sorgente di funzioni/classi senza eseguirle."""
    sorgente = Path(percorso)
    testo = sorgente.read_text(encoding="utf-8", errors="replace")
    try:
        albero = ast.parse(testo)
    except SyntaxError:
        return []
    righe = testo.splitlines()
    risultati: list[FunzioneRilevata] = []

    def esamina(nodi: list[ast.AST], classe: str | None = None) -> None:
        for nodo in nodi:
            if isinstance(nodo, ast.ClassDef):
                esamina(nodo.body, nodo.name)
            elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                argomenti = [a.arg for a in nodo.args.args]
                defaults: dict[str, Any] = {}
                posizionali = list(nodo.args.defaults)
                if posizionali:
                    for nome, valore in zip(argomenti[-len(posizionali):], posizionali):
                        letto = _valore_default(valore)
                        if letto is not None:
                            defaults[nome] = letto
                for parola, valore in zip(nodo.args.kwonlyargs, nodo.args.kw_defaults):
                    if valore is not None:
                        letto = _valore_default(valore)
                        if letto is not None:
                            defaults[parola.arg] = letto
                fine = min(len(righe), getattr(nodo, "end_lineno", nodo.lineno + 20))
                risultati.append(FunzioneRilevata(
                    sorgente, nodo.name, nodo.lineno, argomenti, defaults,
                    "\n".join(righe[nodo.lineno - 1:fine])[:6000], classe,
                ))

    esamina(albero.body)
    return risultati


def _punto_da(valore: Any, predefinito: Punto) -> Punto:
    if isinstance(valore, Punto):
        return valore
    if isinstance(valore, (tuple, list)) and len(valore) == 2:
        return Punto(float(valore[0]), float(valore[1]))
    if isinstance(valore, dict) and "x" in valore and "y" in valore:
        return Punto(float(valore["x"]), float(valore["y"]))
    return predefinito


def adatta_funzione(funzione: FunzioneRilevata) -> Oggetto:
    """Crea un oggetto parametrico quando la firma è riconoscibile."""
    nome = funzione.nome.lower()
    argomenti = funzione.argomenti
    defaults = funzione.defaults
    origine = _punto_da(defaults.get("origine") or defaults.get("origin") or defaults.get("p"),
                        Punto(0.0, 0.0))
    lunghezza = float(defaults.get("lunghezza") or defaults.get("length")
                      or defaults.get("raggio") or defaults.get("r") or 60.0)
    angolo = float(defaults.get("angolo") or defaults.get("angle") or 0.0)
    if "vettore" in nome or "freccia" in nome or "vector" in nome:
        oggetto = nuovo_vettore(origine, lunghezza, angolo,
                                f"{funzione.nome} (importato)")
        oggetto.parametri["firma_sorgente"] = ",".join(argomenti)
    elif ("sistema" in nome and "riferimento" in nome) or "assi" in nome:
        oggetto = nuovo_sistema_riferimento(origine, lunghezza, lunghezza * 0.8, angolo,
                                            f"{funzione.nome} (importato)")
        oggetto.parametri["firma_sorgente"] = ",".join(argomenti)
    elif "segmento" in nome or "linea" in nome or "segment" in nome:
        oggetto = nuovo_segmento(origine, lunghezza, angolo,
                                 f"{funzione.nome} (importato)")
        oggetto.parametri["firma_sorgente"] = ",".join(argomenti)
    elif "rettangolo" in nome or "blocco" in nome or "rectangle" in nome:
        oggetto = nuovo_rettangolo(origine, lunghezza, max(20.0, lunghezza * 0.6),
                                   angolo, f"{funzione.nome} (importato)")
        oggetto.parametri["firma_sorgente"] = ",".join(argomenti)
    elif "ellisse" in nome or "cerchio" in nome or "circle" in nome:
        oggetto = nuovo_ellisse(origine, lunghezza, max(10.0, lunghezza * 0.7),
                                angolo, f"{funzione.nome} (importato)")
        oggetto.parametri["firma_sorgente"] = ",".join(argomenti)
    else:
        oggetto = Oggetto(
            id=nuovo_id("py"), tipo="statico", categoria="generato",
            nome=f"{funzione.nome} (importato)", parametri={
                "firma_sorgente": ",".join(argomenti),
                "valori_default": defaults,
            },
            provenienza=_provenienza(funzione.percorso, funzione.nome),
            stile={"codice_sorgente": funzione.sorgente},
        )
        oggetto.svg_statico = None
        return oggetto
    oggetto.categoria = "generato"
    oggetto.provenienza = {
        **_provenienza(funzione.percorso, funzione.nome),
        "righe": str(funzione.linea),
        "classe": funzione.classe or "",
        "adattamento": "parametrico dalla firma Python",
    }
    return oggetto


def adatta_piano_inclinato(funzione: FunzioneRilevata) -> tuple[Oggetto, dict[str, tuple[Any, str | None]]]:
    """Porta ``Grafica.fisica.piano_inclinato`` in un composto parametrico.

    La geometria sorgente usa coordinate schermo (y crescente verso il basso):
    l'angolo importato è quindi negativo nel sistema CAD.  Piano, blocco,
    pesi, normale, componente parallela, attrito e assi condividono i parametri
    del documento e restano collegati agli ancoraggi del blocco.
    """
    angolo_sorgente = float(funzione.defaults.get("angolo", 30.0))
    massa = float(funzione.defaults.get("massa", 1.0))
    forze = bool(funzione.defaults.get("forze", True))
    attrito = bool(funzione.defaults.get("attrito", False))
    angolo = -angolo_sorgente  # conversione nel sistema di coordinate SVG
    radianti = math.radians(angolo_sorgente)
    inizio = Punto(70.0, 330.0)
    lunghezza_piano = 455.0
    fine = Punto(inizio.x + lunghezza_piano * math.cos(radianti),
                 inizio.y - lunghezza_piano * math.sin(radianti))
    centro_blocco = Punto(
        inizio.x + 0.55 * (fine.x - inizio.x) - 14.0 * math.sin(radianti),
        inizio.y + 0.55 * (fine.y - inizio.y) - 14.0 * math.cos(radianti),
    )

    parametri: dict[str, tuple[Any, str | None]] = {
        "angolo_inclinazione": (angolo, None),
        "angolo_normale": (0.0, "angolo_inclinazione - 90"),
        "angolo_parallelo": (0.0, "angolo_inclinazione + 180"),
        "angolo_peso": (-90.0, None),
    }

    piano = nuovo_segmento(inizio, lunghezza_piano, 0.0, "Piano inclinato")
    piano.parametri["angolo"] = riferimento_parametro("angolo_inclinazione")

    blocco = nuovo_rettangolo(centro_blocco, 48.0, 32.0, 0.0,
                              f"Blocco m={massa:g} kg")
    blocco.parametri["rotazione"] = riferimento_parametro("angolo_inclinazione")

    componenti = [piano, blocco]
    for nome, lunghezza, angolo_parametro, colore in (
        ("Peso P=mg", 105.0, "angolo_peso", "#b3261e"),
        ("Reazione normale N", 72.0, "angolo_normale", "#16853b"),
        ("Componente parallela mg·senθ", 78.0, "angolo_parallelo", "#8e24aa"),
    ):
        vettore = nuovo_vettore(centro_blocco, lunghezza, 0.0, nome)
        vettore.parametri["angolo"] = riferimento_parametro(angolo_parametro)
        vettore.parametri["origine"] = riferimento_parametro_ancoraggio(blocco.id, "centro")
        vettore.stile["colore"] = colore
        componenti.append(vettore)

    if attrito:
        attr = nuovo_vettore(centro_blocco, 78.0 * 0.7, 0.0, "Forza di attrito")
        attr.parametri["angolo"] = riferimento_parametro("angolo_inclinazione")
        attr.parametri["origine"] = riferimento_parametro_ancoraggio(blocco.id, "centro")
        attr.stile["colore"] = "#ef6c00"
        componenti.append(attr)

    assi = nuovo_sistema_riferimento(centro_blocco, 65.0, 55.0, 0.0,
                                     "Assi del blocco")
    assi.parametri["angolo"] = riferimento_parametro("angolo_inclinazione")
    componenti.append(assi)

    for componente in componenti:
        componente.categoria = "generato"
        componente.provenienza = {
            **_provenienza(funzione.percorso, funzione.nome),
            "adattamento": "componente di piano_inclinato reso parametrico",
        }
    composto = Oggetto(
        id=nuovo_id("piano"), tipo="composto", categoria="generato",
        nome="Piano inclinato con blocco e vettori (importato)",
        parametri={
            "masse": {c.id: 1.0 for c in componenti},
            "angolo_sorgente_gradi": angolo_sorgente,
            "massa_kg": massa,
            "forze": forze,
            "attrito": attrito,
        },
        componenti=componenti,
        provenienza={
            **_provenienza(funzione.percorso, funzione.nome),
            "righe": str(funzione.linea),
            "adattamento": "composto parametrico da piano_inclinato()",
            "firma_sorgente": ",".join(funzione.argomenti),
            "codice_sorgente": funzione.sorgente,
        },
    )
    return composto, parametri


def riferimento_parametro_ancoraggio(oggetto: str, ancoraggio: str) -> dict[str, str]:
    return {"tipo": "ancoraggio", "oggetto": oggetto, "ancoraggio": ancoraggio}


def importa_da_verifichissimo(radice: str | Path) -> EsitoImportazione:
    """Importa oggetti reali selezionando la versione più recente disponibile.

    Non vengono importati né eseguiti moduli Python: le firme sono lette con
    ``ast`` e la geometria viene ricostruita esplicitamente nel nuovo motore.
    """
    esito = inventaria(radice)
    versioni = ("verifichissimo_v8", "verifichissimo_v7")
    base = Path(radice)
    sorgenti_python = [
        c for c in esito.candidati
        if c.idoneo and c.tipo == "py" and any(v in c.versione for v in versioni)
    ]
    # Si preferisce sempre la versione più recente per evitare duplicati.
    per_versione: dict[str, list[Candidato]] = {v: [] for v in versioni}
    for candidato in sorgenti_python:
        for versione in versioni:
            if versione in candidato.versione:
                per_versione[versione].append(candidato)
                break
    scelti = next((elenco for elenco in (per_versione[v] for v in versioni) if elenco), [])

    per_nome: dict[str, FunzioneRilevata] = {}
    for candidato in scelti:
        for funzione in analizza_python(candidato.percorso):
            esito.funzioni.append(funzione)
            per_nome.setdefault(funzione.nome, funzione)

    if "piano_inclinato" in per_nome:
        composto, parametri = adatta_piano_inclinato(per_nome["piano_inclinato"])
        esito.oggetti.append(composto)
        esito.parametri.update(parametri)

    for nome in ("vettore_componenti", "freccia_da_centro", "vettore", "freccia"):
        if nome not in per_nome:
            continue
        funzione = per_nome[nome]
        defaults = funzione.defaults
        if nome == "vettore_componenti":
            x = float(defaults.get("x", 4.0))
            y = float(defaults.get("y", 3.0))
            origine = _punto_da(defaults.get("origine"), Punto(90.0, 250.0))
            oggetto = nuovo_vettore(origine, math.hypot(x, y) * float(defaults.get("scala", 32.0)),
                                    -math.degrees(math.atan2(y, x)),
                                    "Vettore con componenti (importato)")
        elif nome == "freccia":
            a = _punto_da(defaults.get("x1"), Punto(0.0, 0.0))
            b = _punto_da(defaults.get("x2"), Punto(100.0, 0.0))
            oggetto = nuovo_vettore(a, a.distanza(b),
                                    math.degrees(math.atan2(b.y - a.y, b.x - a.x)),
                                    "Freccia (importata)")
        elif nome == "freccia_da_centro":
            a = _punto_da(defaults.get("centro"), Punto(0.0, 0.0))
            b = a + Punto(float(defaults.get("dx", 60.0)),
                          float(defaults.get("dy", 0.0)))
            oggetto = nuovo_vettore(a, a.distanza(b),
                                    math.degrees(math.atan2(b.y - a.y, b.x - a.x)),
                                    "Freccia dal centro (importata)")
        else:
            a = Punto(0.0, 0.0)
            b = Punto(float(defaults.get("x2", 4.0)), float(defaults.get("y2", 3.0)))
            oggetto = nuovo_vettore(a, max(1.0, a.distanza(b) * 32.0),
                                    -math.degrees(math.atan2(b.y - a.y, b.x - a.x)),
                                    "Vettore cartesiano (importato)")
        oggetto.categoria = "generato"
        oggetto.provenienza = {
            **_provenienza(funzione.percorso, funzione.nome),
            "righe": str(funzione.linea),
            "adattamento": "parametrico dalla firma Python",
        }
        esito.oggetti.append(oggetto)

    for candidato in esito.candidati:
        if not candidato.idoneo or candidato.tipo != "svg":
            continue
        try:
            esito.oggetti.extend(importa_svg(candidato.percorso))
        except Exception as exc:  # noqa: BLE001 - un file danneggiato non blocca il resto
            esito.avvisi.append(f"SVG non importato {candidato.percorso}: {exc}")

    if not esito.oggetti:
        esito.avvisi.append("Nessun oggetto importabile trovato in " + str(base))
    return esito
