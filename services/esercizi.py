"""Generazione autonoma di una raccolta PDF di esercizi.

Questo modulo non tocca la generazione delle verifiche: usa il compositore
esistente solo per eseguire i generatori delle singole tipologie, poi produce
un unico PDF con la stessa impaginazione HTML storica delle raccolte.
"""

from __future__ import annotations

import html
import math
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.modelli import DatoEsercizioGenerato, InfoEsercizio
from Impaginazione.generatore_pdf import (
    _risolvi_percorso_univoco,
    _trova_eseguibile_browser,
)
from core.paths import TEMP_DIR
from motore_esercizi import genera_raccolta_da_dati


# (CSS @page, larghezza px, altezza px) a 96 dpi.
FORMATI_PAGINA: dict[str, tuple[str, int, int]] = {
    "A4": ("A4 portrait", 794, 1123),
    "LETTER": ("Letter portrait", 816, 1056),
    "LEGAL": ("Legal portrait", 816, 1344),
}

MARGINE_PX = 57  # 15 mm a 96 dpi, come nel PDF delle verifiche.
NOME_FILE_PDF = "esercizi.pdf"


@dataclass
class SelezioneEsercizio:
    """Una posizione della raccolta: un esercizio e il numero di copie."""

    esercizio: InfoEsercizio
    quantita: int = 10


@dataclass
class AnalisiImpaginazioneEsercizi:
    """Esito della verifica preliminare dei margini della pagina."""

    messaggi: list[str]

    @property
    def ha_problemi(self) -> bool:
        return bool(self.messaggi)


def _testo_semplice(valore: object) -> str:
    """Testo leggibile da un frammento HTML/MathML, per le stime di spazio."""
    senza_tag = re.sub(r"<[^>]+>", " ", str(valore or ""))
    return " ".join(html.unescape(senza_tag).split())


def _righe_stimate(frammento: object, caratteri_per_riga: int) -> int:
    testo = _testo_semplice(frammento)
    righe = math.ceil(len(testo) / caratteri_per_riga) if testo else 0
    sorgente = str(frammento or "").lower()
    # Le strutture matematiche occupano più righe di quante ne lasci il testo
    # semplificato: se ne tiene conto per non sottostimare l'altezza.
    righe += 2 * sorgente.count("<mfrac")
    righe += sorgente.count("<mtable")
    righe += sorgente.count("<msub")
    righe += sorgente.count("<msup")
    return max(0, righe)


def analizza_impaginazione(
    esercizi: list[DatoEsercizioGenerato],
    font_size: int = 20,
    formato_pagina: str = "A4",
) -> AnalisiImpaginazioneEsercizi:
    """Segnala blocchi che, secondo la stima, non stanno entro i margini.

    La verifica usa gli stessi valori di pagina del PDF delle verifiche e
    controlla sia l'altezza di ogni esercizio/svolgimento sia la presenza di
    token più larghi dell'area utile. I blocchi lunghi possono andare a capo;
    un singolo token troppo largo no, quindi viene segnalato esplicitamente.
    """
    formato = str(formato_pagina or "A4").strip().upper()
    _, larghezza_px, altezza_px = FORMATI_PAGINA.get(
        formato, FORMATI_PAGINA["A4"]
    )
    larghezza_utile = max(200, larghezza_px - 2 * MARGINE_PX)
    altezza_utile = max(200, altezza_px - 2 * MARGINE_PX)

    font = max(8, int(font_size))
    caratteri_per_riga = max(20, int(larghezza_utile / (font * 0.52)))
    altezza_riga = font * 1.45

    messaggi: list[str] = []
    for indice, esercizio in enumerate(esercizi, start=1):
        etichetta = (
            f"Esercizio {indice} ({esercizio.libreria} - "
            f"{esercizio.nome_visualizzato})"
        )
        righe_testo = _righe_stimate(esercizio.testo, caratteri_per_riga)
        righe_soluzione = _righe_stimate(esercizio.soluzione, caratteri_per_riga)
        altezza_testo = righe_testo * altezza_riga + font * 4
        altezza_soluzione = righe_soluzione * altezza_riga + font * 2.5

        if righe_testo and altezza_testo > altezza_utile:
            messaggi.append(
                f"{etichetta}: il testo supera l'altezza utile della pagina "
                f"{formato} (circa {altezza_testo:.0f}px contro "
                f"{altezza_utile}px)."
            )
        if righe_soluzione and altezza_soluzione > altezza_utile:
            messaggi.append(
                f"{etichetta}: lo svolgimento supera l'altezza utile della "
                f"pagina {formato} (circa {altezza_soluzione:.0f}px contro "
                f"{altezza_utile}px)."
            )

        for tipo, valore in (
            ("testo", esercizio.testo),
            ("svolgimento", esercizio.soluzione),
        ):
            token_max = max(
                (len(token) for token in _testo_semplice(valore).split()),
                default=0,
            )
            if token_max > caratteri_per_riga:
                messaggi.append(
                    f"{etichetta}: una parola o formula nel {tipo} è più "
                    f"larga dell'area utile ({token_max} caratteri contro "
                    f"{caratteri_per_riga} caratteri per riga)."
                )

    if len(messaggi) > 12:
        messaggi = messaggi[:12] + [
            f"... e altri {len(messaggi) - 12} problemi di impaginazione."
        ]
    return AnalisiImpaginazioneEsercizi(messaggi)


def genera_esercizi_da_selezioni(
    selezioni: list[SelezioneEsercizio],
) -> list[DatoEsercizioGenerato]:
    """Esegue ogni selezione per il numero di copie richiesto."""
    if not selezioni:
        raise ValueError("Nessun esercizio selezionato.")

    risultati: list[DatoEsercizioGenerato] = []
    for indice, selezione in enumerate(selezioni, start=1):
        quantita = int(selezione.quantita)
        if quantita < 1:
            raise ValueError(
                f"Posizione {indice}: la quantità deve essere almeno 1."
            )
        compositore = CompositoreVerifiche()
        # La raccolta non usa punteggi: il valore resta neutro e non viene
        # mostrato nel PDF, che mantiene la sola numerazione degli esercizi.
        compositore.aggiungi_posizione([selezione.esercizio], 0.0)
        try:
            generati = compositore.genera_esercizi_singoli(quantita)
        except Exception as exc:
            raise RuntimeError(
                f"Posizione {indice}: errore nella generazione di "
                f"{selezione.esercizio.nome_visualizzato}: {exc}"
            ) from exc
        for esercizio in generati:
            esercizio.posizione_originale = indice
        risultati.extend(generati)

    for numero, esercizio in enumerate(risultati, start=1):
        esercizio.numero_esercizio = numero
    return risultati


def genera_html_raccolta(
    esercizi: list[DatoEsercizioGenerato],
    font_size: int = 20,
    formato_pagina: str = "A4",
) -> str:
    """Produce l'HTML storico della raccolta, con il formato pagina richiesto."""
    if not esercizi:
        raise ValueError("Nessun esercizio generato disponibile.")

    formato = str(formato_pagina or "A4").strip().upper()
    css_pagina, _, _ = FORMATI_PAGINA.get(formato, FORMATI_PAGINA["A4"])
    with tempfile.TemporaryDirectory(dir=str(TEMP_DIR)) as temporanea:
        percorso = genera_raccolta_da_dati(
            esercizi, font_size, temporanea, "raccolta.html"
        )
        codice = Path(percorso).read_text(encoding="utf-8")

    # La raccolta storica imposta solo il margine del body, che il browser
    # può ignorare in stampa. Si applicano quindi margini @page espliciti:
    # 10 mm in alto/in basso (almeno 1 cm) e 15 mm a sinistra/destra.
    regole_stampa = (
        f"\n@page {{ size: {css_pagina}; margin: 10mm 15mm; }}"
        "\n@media print { html, body { margin: 0 !important; padding: 0 !important; } }"
    )
    codice = codice.replace("</style>", f"{regole_stampa}\n</style>", 1)
    return codice


def converte_html_in_pdf(
    codice_html: str,
    destinazione: Path,
    browser_exe: str | None = None,
) -> Path:
    """Stampa l'HTML in un unico PDF con il browser già usato dalle verifiche."""
    browser = browser_exe or _trova_eseguibile_browser()
    if not browser:
        raise RuntimeError(
            "Nessun browser disponibile per la stampa PDF. "
            "Installa Microsoft Edge o Google Chrome."
        )

    with tempfile.TemporaryDirectory(dir=str(TEMP_DIR)) as temporanea:
        cartella = Path(temporanea)
        sorgente_html = cartella / "raccolta.html"
        sorgente_pdf = cartella / "raccolta.pdf"
        profilo = cartella / "profile"
        sorgente_html.write_text(codice_html, encoding="utf-8")
        comando = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            f"--user-data-dir={profilo}",
            f"--print-to-pdf={sorgente_pdf}",
            str(sorgente_html),
        ]
        processo = subprocess.run(
            comando, capture_output=True, timeout=60, check=False
        )
        if processo.returncode != 0 or not sorgente_pdf.is_file():
            dettaglio = processo.stderr.decode("utf-8", errors="ignore").strip()
            raise RuntimeError(
                "Errore durante la creazione del PDF della raccolta: "
                f"{dettaglio or 'il browser non ha prodotto il file'}."
            )
        destinazione.write_bytes(sorgente_pdf.read_bytes())
    return destinazione


def genera_pdf_raccolta(
    esercizi: list[DatoEsercizioGenerato],
    cartella_output: Path,
    font_size: int = 20,
    formato_pagina: str = "A4",
    nome_file: str = NOME_FILE_PDF,
    browser_exe: str | None = None,
    analisi: AnalisiImpaginazioneEsercizi | None = None,
) -> Path:
    """Genera l'unico PDF della raccolta, senza sovrascrivere file esistenti."""
    analisi = analisi or analizza_impaginazione(
        esercizi, font_size, formato_pagina
    )
    if analisi.ha_problemi:
        raise ValueError(
            "Impaginazione fuori dai margini:\n" + "\n".join(analisi.messaggi)
        )

    cartella = Path(cartella_output)
    cartella.mkdir(parents=True, exist_ok=True)
    destinazione = _risolvi_percorso_univoco(cartella / nome_file)
    codice_html = genera_html_raccolta(esercizi, font_size, formato_pagina)
    return converte_html_in_pdf(codice_html, destinazione, browser_exe)
