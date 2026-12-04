"""PDF riepilogativo delle verifiche facilitate.

Riporta esclusivamente gli alunni ai quali è stata assegnata una verifica
facilitata, con numero della verifica, classificazioni e misure registrate
nella loro scheda. L'impaginazione resta quella storica (tabella con colonne
adattive, intestazione ripetuta e righe spezzabili).
"""

from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Any, Iterable

from Configurazione.modelli import AssegnazioneVerifica
from Impaginazione.generatore_pdf import _risolvi_percorso_univoco
from services.generazione import (
    CATEGORIE_FACILITATE,
    chiave_alunno,
    classificazioni_alunno,
    codici_misure_per_tipo,
)
from services.ordinamento import chiave_ordinamento_nominativo


TITOLO_NEUTRO = "Riepilogo assegnazione verifiche"
NOME_FILE_NEUTRO = "riepilogo_assegnazione_verifiche.pdf"
INTESTAZIONI = [
    "Cognome e nome",
    "Verifica assegnata",
    "Classificazione",
    "Misure compensative",
    "Misure dispensative",
]


def _numero(value: Any) -> int | str:
    if isinstance(value, AssegnazioneVerifica):
        return value.numero_verifica
    if isinstance(value, dict):
        for chiave in ("numero_verifica", "verifica", "numero", "ordine"):
            if value.get(chiave) not in (None, ""):
                return value[chiave]
    return "-"


def _nome(value: Any, chiave: str = "") -> str:
    if isinstance(value, AssegnazioneVerifica):
        return value.nome or chiave
    if isinstance(value, dict):
        return (
            str(value.get("nome_completo", "")).strip()
            or f"{str(value.get('cognome', '')).strip()} {str(value.get('nome', '')).strip()}".strip()
            or str(value.get("nome", "")).strip()
            or chiave
        )
    return chiave or str(value)


def _assegnazione_da_mappa(
    assegnazioni: Any,
    chiave: str,
) -> Any:
    if not assegnazioni:
        return None
    if isinstance(assegnazioni, dict):
        return assegnazioni.get(chiave)
    if isinstance(assegnazioni, (list, tuple)):
        for voce in assegnazioni:
            if isinstance(voce, AssegnazioneVerifica) and voce.chiave == chiave:
                return voce
            if isinstance(voce, dict):
                if str(voce.get("chiave", "")).strip() == chiave:
                    return voce
                if chiave_alunno(voce) == chiave:
                    return voce
    return None


def _e_facilitata(voce: Any) -> bool:
    """Il riepilogo accetta solo verifiche facilitate."""
    if isinstance(voce, AssegnazioneVerifica):
        return bool(voce.semplificata)
    if isinstance(voce, dict):
        if "semplificata" in voce:
            return bool(voce["semplificata"])
        categoria = str(voce.get("categoria", "") or "").strip().upper().replace(" ", "/")
        return categoria in CATEGORIE_FACILITATE
    return True


def _classificazioni(voce: Any, assegnazione: Any) -> tuple[str, ...]:
    for sorgente in (voce, assegnazione):
        if isinstance(sorgente, AssegnazioneVerifica) and sorgente.classificazioni:
            return tuple(sorgente.classificazioni)
        if isinstance(sorgente, dict):
            valori = classificazioni_alunno(sorgente)
            if valori:
                return valori
    return ()


def _codici(voce: Any, assegnazione: Any, tipo: str) -> tuple[str, ...]:
    for sorgente in (voce, assegnazione):
        if isinstance(sorgente, AssegnazioneVerifica):
            valori = getattr(sorgente, tipo, ()) or ()
        elif isinstance(sorgente, dict):
            valori = codici_misure_per_tipo(sorgente, tipo)
        else:
            valori = ()
        valori = tuple(str(codice).strip().upper() for codice in valori if str(codice).strip())
        if valori:
            return valori
    return ()


def _descrizioni(codici: Iterable[str], catalogo: dict, tipo: str) -> str:
    parti = []
    for codice in codici:
        chiave = str(codice).strip().upper()
        misura = (catalogo or {}).get(tipo, {}).get(chiave)
        if misura and str(misura.get("nome", "")).strip():
            parti.append(f"{chiave} - {str(misura['nome']).strip()}")
        else:
            parti.append(chiave)
    return "; ".join(parti)


def genera_pdf_riepilogo(
    facilitati: Iterable[Any],
    cartella: Path,
    assegnazioni: Any = None,
    services: Any = None,
    nome_file: str = NOME_FILE_NEUTRO,
) -> Path:
    """Genera il riepilogo dei soli alunni con verifica facilitata."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("ReportLab non installato") from exc

    voci = [voce for voce in (facilitati or []) if _e_facilitata(voce)]
    if not voci:
        raise ValueError("Nessuna verifica da riportare nel riepilogo.")

    catalogo = services.carica_misure() if services is not None else {}
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    percorso = _risolvi_percorso_univoco(cartella / nome_file)

    margine = 15 * mm
    larghezza_utile = A4[0] - 2 * margine
    doc = SimpleDocTemplate(
        str(percorso), pagesize=A4,
        leftMargin=margine, rightMargin=margine,
        topMargin=margine, bottomMargin=margine,
        title=TITOLO_NEUTRO,
        author="",
        subject=TITOLO_NEUTRO,
    )
    base = getSampleStyleSheet()["BodyText"]
    stile_titolo = ParagraphStyle(
        "RiepilogoTitolo", parent=getSampleStyleSheet()["Title"],
        fontSize=14, leading=17, spaceAfter=10,
    )
    stile_cella = ParagraphStyle(
        "RiepilogoCella", parent=base,
        fontName="Helvetica", fontSize=9, leading=11.5,
        alignment=TA_LEFT, wordWrap="CJK", spaceAfter=0, spaceBefore=0,
    )
    stile_intestazione = ParagraphStyle(
        "RiepilogoIntestazione", parent=stile_cella,
        fontName="Helvetica-Bold", textColor=colors.white,
    )

    dati = []
    for indice, voce in enumerate(voci, start=1):
        if isinstance(voce, AssegnazioneVerifica):
            chiave = voce.chiave
            numero = voce.numero_verifica
            nome = voce.nome or chiave or f"Alunno {indice}"
            assegnazione = voce
        else:
            chiave = chiave_alunno(voce) if isinstance(voce, dict) else ""
            assegnazione = _assegnazione_da_mappa(assegnazioni, chiave)
            numero = _numero(assegnazione) if assegnazione is not None else _numero(voce)
            nome = _nome(assegnazione if assegnazione is not None else voce, chiave)
        dati.append({
            "nome": nome or f"Alunno {indice}",
            "numero": numero,
            "classificazioni": ", ".join(_classificazioni(voce, assegnazione)),
            "compensative": _descrizioni(
                _codici(voce, assegnazione, "compensative"), catalogo, "compensative"
            ),
            "dispensative": _descrizioni(
                _codici(voce, assegnazione, "dispensative"), catalogo, "dispensative"
            ),
        })
    dati.sort(key=lambda dato: chiave_ordinamento_nominativo(dato["nome"]))

    testi = [list(INTESTAZIONI)]
    for dato in dati:
        testi.append([
            dato["nome"],
            f"Verifica n. {dato['numero']}",
            dato["classificazioni"],
            dato["compensative"],
            dato["dispensative"],
        ])

    pesi = []
    for colonna in range(len(INTESTAZIONI)):
        lunghezze = [
            len(riga)
            for voce in testi
            for riga in str(voce[colonna]).split("\n")
        ]
        pesi.append(max(1, math.sqrt(max(lunghezze, default=1))))
    totale_pesi = sum(pesi) or 1
    minime = [36 * mm, 32 * mm, 38 * mm, 37 * mm, 37 * mm]
    massime = [70 * mm, 50 * mm, 50 * mm, 60 * mm, 60 * mm]
    larghezze = [
        max(minime[i], min(massime[i], larghezza_utile * peso / totale_pesi))
        for i, peso in enumerate(pesi)
    ]
    differenza = larghezza_utile - sum(larghezze)
    if differenza > 0:
        larghezze[0] += differenza
    else:
        for indice in range(len(larghezze)):
            spazio = min(-differenza, larghezze[indice] - minime[indice])
            larghezze[indice] -= spazio
            differenza += spazio
            if differenza >= 0:
                break

    def cella(valore: Any, stile: ParagraphStyle) -> Paragraph:
        testo = html.escape(str(valore)).replace("\n", "<br/>")
        return Paragraph(testo, stile)

    righe = [
        [cella(voce, stile_intestazione) for voce in testi[0]],
    ]
    for voce in testi[1:]:
        righe.append([cella(valore, stile_cella) for valore in voce])

    storia = [
        Paragraph(TITOLO_NEUTRO, stile_titolo),
        Spacer(1, 8),
    ]
    tabella = Table(
        righe, colWidths=larghezze, repeatRows=1, splitByRow=1, hAlign="LEFT"
    )
    tabella.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f3f4f6")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    storia.append(tabella)
    doc.build(storia)
    return percorso
