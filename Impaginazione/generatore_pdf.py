"""Generazione diretta dei file PDF delle verifiche.

Requisiti:
- Genera direttamente i PDF delle verifiche conservando la qualità dell'impaginazione.
- Formule matematiche in MathML, intestazioni studenti, punteggi allineati, spazi per lo svolgimento.
- Nome modificabile dall'interfaccia (default: 'verifica').
- 1 verifica -> 'verifica.pdf'; più verifiche -> 'verifica_01.pdf', 'verifica_02.pdf', ...
- Se un file esiste già, non sovrascrive silenziosamente: calcola un nome univoco alternativo.
- Salvataggio nella cartella Output.
"""

from __future__ import annotations

import html
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from metodi import normalizza_matematica_html

from Configurazione.modelli import ConfigurazioneGenerazione, VerificaGenerata
from core.paths import TEMP_DIR


def _trova_eseguibile_browser() -> str | None:
    """Cerca un browser per la stampa PDF in modo portabile."""
    for nome in ("msedge", "chrome", "msedge.exe", "chrome.exe"):
        trovato = shutil.which(nome)
        if trovato:
            return trovato
    percorsi = [
        Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
        Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe"),
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
    ]
    for p in percorsi:
        if p.is_file():
            return str(p)
    return None


def _costruisci_html_per_pdf(verifica: VerificaGenerata, nome_verifica: str, cfg: ConfigurazioneGenerazione) -> str:
    """Costruisce il codice HTML ottimizzato per la stampa tipografica A4 su PDF."""
    font_pt = max(9, min(14, int(cfg.font_size * 0.55)))

    etichetta = str(getattr(verifica, "etichetta_studente", "") or "").strip()
    testata = html.escape(etichetta) if etichetta else html.escape(
        str(getattr(verifica, "titolo_fila", "")
            or f"Verifica numero {verifica.numero_versione}")
    )

    parti = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        "<meta charset='utf-8'>",
        f"<title>{html.escape(nome_verifica)} - {testata}</title>",
        "<style>",
        "  @page {",
        "    size: A4 portrait;",
        "    margin: 15mm 15mm 15mm 15mm;",
        "  }",
        "  body {",
        "    font-family: 'Segoe UI', Arial, sans-serif;",
        f"    font-size: {font_pt}pt;",
        "    line-height: 1.4;",
        "    color: #000000;",
        "    margin: 0;",
        "    padding: 0;",
        "  }",
        "  .intestazione {",
        "    border-bottom: 1.5px solid #000000;",
        "    padding-bottom: 5px;",
        "    margin-bottom: 10px;",
        "    font-size: 0.9em;",
        "  }",
        "  .riga-titolo {",
        "    display: flex;",
        "    justify-content: space-between;",
        "    font-weight: bold;",
        "    margin-bottom: 8px;",
        "  }",
        "  .riga-studente {",
        "    display: flex;",
        "    justify-content: space-between;",
        "  }",
        "  .es-blocco {",
        "    page-break-inside: avoid;",
        "    margin-bottom: 8px;",
        "  }",
        "  .es-riga-testo {",
        "    display: flex;",
        "    justify-content: space-between;",
        "    align-items: flex-start;",
        "  }",
        "  .es-testo {",
        "    flex: 1;",
        "    margin-right: 12px;",
        "  }",
        "  .es-punti {",
        "    font-weight: bold;",
        "    white-space: nowrap;",
        "    font-size: 0.9em;",
        "  }",
        "  .spazio-svolgimento {",
        "    min-height: 32px;",
        "    margin-top: 6px;",
        "    border-bottom: 0.5px dashed #cccccc;",
        "  }",
        "  math {",
        "    font-family: 'Cambria Math', 'STIX Two Math', 'Latin Modern Math', serif;",
        "    font-size: 1.15em;",
        "  }",
        "  mfrac { padding: 0 0.1em; }",
        "</style>",
        "</head>",
        "<body>",
        "<div class='intestazione'>",
        "  <div class='riga-titolo'>",
        f"    <span>{html.escape(nome_verifica.upper())}<br>{testata}</span>",
        f"    <span>Punteggio totale: {verifica.punteggio_totale:g} pt</span>",
        "  </div>",
        "  <div class='riga-studente'>",
        "    <span>Cognome e Nome: ____________________________________</span>",
        "    <span>Classe: _______</span>",
        "    <span>Data: ____________</span>",
        "  </div>",
        "</div>",
        "<br><br>",
    ]

    for es in verifica.esercizi:
        parti.append(
            f"<div class='es-blocco'>"
            f"  <div class='es-riga-testo'>"
            f"    <div class='es-testo'><b>{es.numero_esercizio})</b> {normalizza_matematica_html(es.testo)}</div>"
            f"    <div class='es-punti'>[{es.punteggio:g} pt]</div>"
            f"  </div>"
            f"  <div class='spazio-svolgimento'></div>"
            f"</div>"
        )

    parti.append("</body></html>")
    return "\n".join(parti)


@dataclass
class AnalisiImpaginazione:
    """Risultato della stima automatica dello spazio disponibile."""

    formato: str
    altezza_pagina_px: int
    spazio_utilizzabile_px: int
    verifiche_per_pagina: int
    altezze: list[float]
    verifiche_troppo_grandi: list[tuple[int, str, float, int]]
    messaggi: list[str]

    @property
    def ha_problemi(self) -> bool:
        return bool(self.verifiche_troppo_grandi)


def analizza_spazio(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
) -> AnalisiImpaginazione:
    """Stima lo spazio e stabilisce automaticamente le verifiche per pagina.

    Riutilizza la stima storica (Testo semplificato, righe, MathML) ma non usa
    più un parametro manuale: il numero di verifiche per pagina viene calcolato
    dalla verifica più alta, così nessuna verifica completa viene tagliata.
    """
    formati_px = {
        "A4": (794, 1123),
        "LETTER": (816, 1056),
        "LEGAL": (816, 1344),
    }
    formato = str(getattr(configurazione, "formato_pagina", "A4")).upper()
    larghezza_px, altezza_px = formati_px.get(formato, formati_px["A4"])
    margine_px = 57  # 15 mm a 96 dpi
    utilizzabile = max(200, altezza_px - 2 * margine_px)
    font_size = max(9, int(getattr(configurazione, "font_size", 20)))
    altezza_riga = font_size * 1.35
    caratteri_per_riga = max(28, int((larghezza_px - 2 * margine_px) / (font_size * 0.52)))

    altezze: list[float] = []
    for verifica in verifiche:
        altezza = 95.0  # intestazione verifica + nome
        for es in verifica.esercizi:
            testo = re.sub(r"<[^>]+>", " ", str(getattr(es, "testo", "")))
            testo = html.unescape(" ".join(testo.split()))
            righe = max(1, math.ceil(len(testo) / caratteri_per_riga))
            righe += str(getattr(es, "testo", "")).lower().count("<mfrac")
            altezza += righe * altezza_riga + 40.0  # riga + spazio svolgimento ridotto
        altezze.append(altezza)

    massima = max(altezze, default=utilizzabile)
    per_pagina = max(1, int(utilizzabile // massima)) if massima > 0 else 1

    troppo_grandi: list[tuple[int, str, float, int]] = []
    messaggi = [
        f"Formato pagina: {formato}. Spazio utilizzabile stimato: {utilizzabile}px.",
        f"Verifiche complete per pagina calcolate automaticamente: {per_pagina}.",
    ]
    for indice, (verifica, altezza) in enumerate(zip(verifiche, altezze), start=1):
        if altezza <= utilizzabile:
            continue
        pagine = max(2, math.ceil(altezza / utilizzabile))
        etichetta = str(
            getattr(verifica, "etichetta_studente", "")
            or getattr(verifica, "fila", "")
            or f"verifica {indice}"
        )
        troppo_grandi.append((indice, etichetta, altezza, pagine))
        messaggi.append(
            f"{etichetta} (verifica {indice}) supera la pagina {formato}: "
            f"circa {altezza:.0f}px contro {utilizzabile}px disponibili; "
            f"si stima che occupi {pagine} pagine."
        )

    return AnalisiImpaginazione(
        formato=formato,
        altezza_pagina_px=altezza_px,
        spazio_utilizzabile_px=utilizzabile,
        verifiche_per_pagina=per_pagina,
        altezze=altezze,
        verifiche_troppo_grandi=troppo_grandi,
        messaggi=messaggi,
    )


def stima_verifiche_fuori_pagina(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
) -> tuple[bool, list[str]]:
    """Compatibilità con la vecchia API: usa la nuova stima automatica."""
    analisi = analizza_spazio(verifiche, configurazione)
    return analisi.ha_problemi, [
        messaggio for messaggio in analisi.messaggi if "supera la pagina" in messaggio
    ]


def _per_pagina(verifiche: list[VerificaGenerata], cfg: ConfigurazioneGenerazione) -> int:
    """Restituisce il numero automatico di verifiche complete per pagina."""
    manuale = int(getattr(cfg, "versioni_per_pagina", 0) or 0)
    if manuale > 0:
        return manuale
    return analizza_spazio(verifiche, cfg).verifiche_per_pagina


def _risolvi_percorso_univoco(percorso: Path) -> Path:
    """Se il file esiste già, restituisce un percorso alternativo con suffisso progressivo."""
    if not percorso.exists():
        return percorso

    cartella = percorso.parent
    radice = percorso.stem
    estensione = percorso.suffix
    indice = 1
    while True:
        candidato = cartella / f"{radice}_{indice:02d}{estensione}"
        if not candidato.exists():
            return candidato
        indice += 1


def genera_pdf_verifiche(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
    cartella_output: Path | None = None,
    sovrascrivi: bool = False,
) -> list[Path]:
    """Genera un unico PDF con tutte le verifiche create."""
    if not verifiche:
        raise ValueError("Nessuna verifica disponibile per generare i PDF.")

    cartella = cartella_output or configurazione.cartella_output
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent.parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)

    configurazione.versioni_per_pagina = _per_pagina(verifiche, configurazione)
    browser_exe = _trova_eseguibile_browser()
    base_nome = (configurazione.nome_verifica or "verifica").strip()
    nome_file = f"{base_nome}.pdf"
    destinazione = cartella / nome_file
    if not sovrascrivi:
        destinazione = _risolvi_percorso_univoco(destinazione)

    html_codice = _costruisci_html_unico_pdf(verifiche, base_nome, configurazione)
    if browser_exe:
        # I file temporanei della conversione restano dentro l'installazione.
        with tempfile.TemporaryDirectory(dir=str(TEMP_DIR)) as td:
            html_temp = Path(td) / "stampa.html"
            pdf_temp = Path(td) / "stampa.pdf"
            user_data = Path(td) / "profile"
            html_temp.write_text(html_codice, encoding="utf-8")
            cmd = [
                browser_exe,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={user_data}",
                f"--print-to-pdf={pdf_temp}",
                str(html_temp),
            ]
            proc = subprocess.run(cmd, capture_output=True, timeout=30)
            if proc.returncode != 0 or not pdf_temp.is_file():
                raise RuntimeError(
                    f"Errore durante la creazione del PDF unico: "
                    f"{proc.stderr.decode('utf-8', errors='ignore')}"
                )
            destinazione.write_bytes(pdf_temp.read_bytes())
    else:
        _genera_pdf_reportlab_unico(verifiche, base_nome, destinazione, configurazione)
    return [destinazione]


def _costruisci_html_unico_pdf(
    verifiche: list[VerificaGenerata],
    nome_verifica: str,
    cfg: ConfigurazioneGenerazione,
) -> str:
    """Costruisce l'HTML unico per il PDF usando il vecchio sistema di impaginazione.

    Recupera da motore_verifica.py le funzioni di impaginazione (_inizio_html,
    _riga_esercizio, _divis, _intestazione_alunno) e da metodi.py la funzione
    normalizza_matematica_html() per il rendering MathML. Aggiunge le regole @page
    per la stampa PDF.
    """
    from motore_verifica import (
        _inizio_html, _riga_esercizio, _divis, _intestazione_alunno,
        _intestazione_verifica,
    )
    from metodi import normalizza_matematica_html

    font_size = int(cfg.font_size)
    altezza_pagina = int(getattr(cfg, "altezza_pagina", 1180))
    per_pagina = _per_pagina(verifiche, cfg)
    formato = str(getattr(cfg, "formato_pagina", "A4")).upper()
    formati_css = {"A4": "A4 portrait", "LETTER": "Letter portrait", "LEGAL": "Legal portrait"}
    formato_css = formati_css.get(formato, "A4 portrait")

    # Intestazione HTML con stili del vecchio sistema + regole @page per PDF
    inizio_html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
        f"@page {{ size: {formato_css}; margin: 15mm; }}"
        ".fr { display: inline-block; vertical-align: middle; font-size: 90%; text-align: center;}"
        ".pagi{margin: 12px 30px 12px 16px;}"
        ".fr span { display: block; margin: 0px 6px 0px 6px; }"
        f"body{{ font-size: {font_size}px;}}"
        ".par{ font-size: 48px;}"
        ".fd { padding-top: .05em; border-top: .125em black solid; }"
        "#tit{padding-left: 20px;}"
        "#tabe{text-align:center; border: 1px solid black;}"
        "td{border: 1px solid black;}"
        "#nom{font-size: 16px;}"
        ".radicenum{padding-top: .05em; border-top: .125em black solid;}"
        ".radfra{font-size: 200%; margin-top: 120px;}"
        ".dimi2{ font-size: 24px; }"
        ".rad{padding-top: .05em; border-top: .100em black solid; }"
        ".traes{color: white; font-size: 12px;}"
        ".bianco{margin: 0px 20px 0px 20px;}"
        ".es-riga{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;}"
        ".es-testo{flex:1;min-width:0;}"
        ".es-punteggio{white-space:nowrap;margin-left:10px;font-size:85%;font-weight:bold;}"
        ".note-facilitate{font-size:70%;font-style:italic;}"
        "mtable{border-collapse:collapse;} "
        "mo[stretchy='true']{font-size:180%;}"
        "math{font-family:'Cambria Math','STIX Two Math','Latin Modern Math',serif;font-size:1.15em;}"
        ".versione{break-inside:avoid-page;page-break-inside:avoid;margin-bottom:8mm;}"
        ".es-riga-testo{page-break-inside:avoid;margin-bottom:6px;}"
        ".pagi{break-after:page;page-break-after:always;}"
        ".pagi:last-child{break-after:auto;page-break-after:auto;}"
        "</style></head><body>"
    )

    intestazione = _intestazione_alunno()

    parti = [inizio_html, "<div class='pagi'>"]

    for idx, v in enumerate(verifiche, start=1):
        parti.append(_intestazione_verifica(v))
        parti.append(intestazione + "\n")
        for es in v.esercizi:
            testo_html = normalizza_matematica_html(es.testo)
            riga = _riga_esercizio(es.numero_esercizio, testo_html, es.punteggio)
            parti.append(f"<div class='es-riga-testo'>{riga} </br></div>\n")

        # Interruzione di pagina ogni `per_pagina` verifiche (come nel vecchio sistema)
        if idx % per_pagina == 0 and idx < len(verifiche):
            parti.append("</div><div class='pagi'>\n")
        elif idx < len(verifiche):
            parti.append("</br></br></br>\n")

    parti.append("</div></body></html>")
    return "\n".join(parti)



def _genera_pdf_reportlab_unico(
    verifiche: list[VerificaGenerata],
    nome_verifica: str,
    destinazione: Path,
    cfg: ConfigurazioneGenerazione,
) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, LETTER, LEGAL
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    formato = str(getattr(cfg, "formato_pagina", "A4")).upper()
    pagesize = {"LETTER": LETTER, "LEGAL": LEGAL}.get(formato, A4)
    font_size = max(9, min(16, int(cfg.font_size * 0.55)))
    stili = getSampleStyleSheet()
    stile_titolo = ParagraphStyle("VerificaTitle", parent=stili["Heading1"], fontSize=font_size + 2, leading=font_size + 4)
    stile_corpo = ParagraphStyle("VerificaBody", parent=stili["Normal"], fontSize=font_size, leading=font_size + 4)
    storia: list[Any] = []
    per_pagina = _per_pagina(verifiche, cfg)

    for inizio in range(0, len(verifiche), per_pagina):
        for v in verifiche[inizio:inizio + per_pagina]:
            etichetta = str(getattr(v, "etichetta_studente", "") or "").strip()
            titolo = html.escape(etichetta) if etichetta else html.escape(
                str(getattr(v, "titolo_fila", "") or f"Verifica numero {v.numero_versione}")
            )
            storia.append(Paragraph(f"<b>{html.escape(nome_verifica.upper())}<br/>{titolo}</b>", stile_titolo))
            storia.append(Paragraph("Cognome e Nome: ___________________ Classe: ____ Data: ________", stile_corpo))
            storia.append(Spacer(1, 14))
            for es in v.esercizi:
                testo = re.sub(r"<[^>]+>", " ", es.testo)
                testo = " ".join(testo.split())
                storia.append(Paragraph(f"<b>{es.numero_esercizio})</b> {testo} <b>[{es.punteggio:g} pt]</b>", stile_corpo))
                storia.append(Spacer(1, 6))
            storia.append(Spacer(1, 10))
        if inizio + per_pagina < len(verifiche):
            storia.append(PageBreak())

    doc = SimpleDocTemplate(str(destinazione), pagesize=pagesize, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    doc.build(storia)


def _genera_pdf_reportlab_fallback(verifica: VerificaGenerata, nome_verifica: str, destinazione: Path) -> None:
    """Generatore di riserva tramite ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    stili = getSampleStyleSheet()
    stile_titolo = ParagraphStyle(
        "VerificaTitle",
        parent=stili["Heading1"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#000000"),
    )
    stile_corpo = ParagraphStyle(
        "VerificaBody",
        parent=stili["Normal"],
        fontSize=10,
        leading=14,
    )

    storia: list[Any] = []
    storia.append(Paragraph(
        f"<b>{html.escape(nome_verifica.upper())}<br/>"
        f"{html.escape(str(getattr(verifica, 'titolo_fila', '') or f'Versione {verifica.numero_versione}'))}</b>",
        stile_titolo,
    ))
    storia.append(Paragraph("Cognome e Nome: _______________________ Classe: _______ Data: _________", stile_corpo))
    storia.append(Spacer(1, 15))

    for es in verifica.esercizi:
        t_clean = re.sub(r"<[^>]+>", " ", es.testo)
        t_clean = " ".join(t_clean.split())
        riga = [[
            Paragraph(f"<b>{es.numero_esercizio})</b> {t_clean}", stile_corpo),
            Paragraph(f"<b>[{es.punteggio:g} pt]</b>", stile_corpo),
        ]]
        t = Table(riga, colWidths=[150 * mm, 30 * mm])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        storia.append(t)
        storia.append(Spacer(1, 25))

    doc = SimpleDocTemplate(str(destinazione), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    doc.build(storia)


def salva_html_verifiche(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
    cartella_output: Path | None = None,
    nome_file: str | None = None,
) -> Path:
    """Salva l'HTML stampabile delle verifiche, intestazioni incluse.

    È lo stesso HTML usato per produrre il PDF: salvarlo permette di
    verificare concretamente numerazione, nomi e scelta degli esercizi.
    """
    cartella = cartella_output or configurazione.cartella_output
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent.parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)
    base_nome = (configurazione.nome_verifica or "verifica").strip()
    percorso = cartella / (nome_file or f"{base_nome}_verifiche.html")
    percorso.write_text(
        _costruisci_html_unico_pdf(verifiche, base_nome, configurazione),
        encoding="utf-8",
    )
    return percorso
