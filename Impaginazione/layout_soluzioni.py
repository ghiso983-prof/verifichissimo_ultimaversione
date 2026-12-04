"""Generazione del file HTML autonomo delle soluzioni con selettore interattivo.

Requisiti:
- Unico file HTML autonomo (soluzioni_nomeverifica.html).
- Selettore a tendina integrato per scegliere la versione della verifica.
- Visualizza solo le soluzioni della versione selezionata.
- 100% offline: non richiede Python, non richiede connessione internet, non dipende da file temporanei.
- Mostra correttamente formule e simboli matematici.
"""

from __future__ import annotations

import html
from pathlib import Path

from Configurazione.modelli import VerificaGenerata
from metodi import normalizza_matematica_html


def genera_file_soluzioni_html(
    verifiche: list[VerificaGenerata],
    nome_verifica: str,
    percorso_destinazione: Path,
) -> Path:
    """Genera il file HTML contenente tutte le soluzioni delle verifiche con selettore a menu."""
    if not verifiche:
        raise ValueError("Nessuna verifica disponibile per la generazione delle soluzioni.")

    percorso_destinazione.parent.mkdir(parents=True, exist_ok=True)

    html_parti: list[str] = [
        "<!DOCTYPE html>",
        "<html lang='it'>",
        "<head>",
        "<meta charset='utf-8'>",
        f"<title>Soluzioni — {html.escape(nome_verifica)}</title>",
        "<style>",
        "  body {",
        "    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;",
        "    color: #1f2937;",
        "    background-color: #f1f5f9;",
        "    margin: 0;",
        "    padding: 20px;",
        "    line-height: 1.5;",
        "  }",
        "  .barra-superiore {",
        "    position: sticky;",
        "    top: 0;",
        "    background: #1e3a8a;",
        "    color: white;",
        "    padding: 12px 24px;",
        "    border-radius: 8px;",
        "    box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);",
        "    display: flex;",
        "    align-items: center;",
        "    justify-content: space-between;",
        "    flex-wrap: wrap;",
        "    gap: 12px;",
        "    margin-bottom: 24px;",
        "    z-index: 100;",
        "  }",
        "  .titolo-barra { font-size: 1.25em; font-weight: bold; }",
        "  .selettore-box { display: flex; align-items: center; gap: 8px; }",
        "  select {",
        "    padding: 6px 14px;",
        "    font-size: 1em;",
        "    border-radius: 6px;",
        "    border: 1px solid #cbd5e1;",
        "    background: white;",
        "    color: #1e293b;",
        "    font-weight: 600;",
        "    cursor: pointer;",
        "  }",
        "  .contenitore-soluzioni {",
        "    max-width: 900px;",
        "    margin: 0 auto;",
        "  }",
        "  .scheda-versione {",
        "    background: white;",
        "    border: 1px solid #cbd5e1;",
        "    border-radius: 8px;",
        "    padding: 24px;",
        "    box-shadow: 0 1px 3px rgba(0,0,0,0.05);",
        "  }",
        "  .header-versione {",
        "    border-bottom: 2px solid #3b82f6;",
        "    padding-bottom: 10px;",
        "    margin-bottom: 20px;",
        "    display: flex;",
        "    justify-content: space-between;",
        "    align-items: baseline;",
        "  }",
        "  .titolo-versione { font-size: 1.3em; font-weight: bold; color: #1e3a8a; }",
        "  .item-soluzione {",
        "    border-bottom: 1px solid #e2e8f0;",
        "    padding: 10px 0;",
        "  }",
        "  .item-soluzione:last-child { border-bottom: none; }",
        "  .quesito-header {",
        "    display: flex;",
        "    justify-content: space-between;",
        "    font-weight: bold;",
        "    color: #1e40af;",
        "    margin-bottom: 6px;",
        "  }",
        "  .quesito-testo {",
        "    color: #334155;",
        "    margin: 6px 0 10px;",
        "    font-size: 1.05em;",
        "  }",
        "  .box-svolgimento {",
        "    background: #f0fdf4;",
        "    border-left: 4px solid #16a34a;",
        "    padding: 12px 16px;",
        "    border-radius: 0 6px 6px 0;",
        "    color: #14532d;",
        "  }",
        "  .titolo-svolgimento {",
        "    font-size: 0.85em;",
        "    font-weight: bold;",
        "    text-transform: uppercase;",
        "    color: #15803d;",
        "    margin-bottom: 4px;",
        "  }",
        "  math {",
        "    font-family: 'Cambria Math', 'STIX Two Math', 'Latin Modern Math', serif;",
        "    font-size: 1.15em;",
        "  }",
        "  mfrac { padding: 0 0.12em; }",
        "  .fr { display:inline-block; vertical-align:middle; text-align:center; font-size:90%; }",
        "  .fr span { display:block; margin:0 6px; }",
        "  .fd { padding-top:.05em; border-top:.125em solid #000; }",
        "  .rad { padding-top:.05em; border-top:.100em solid #000; }",
        "  mtable { border-collapse:collapse; }",
        "  mo[stretchy='true'] { font-size: 180%; margin-right: 0.12em; }",
        "  @media print {",
        "    .barra-superiore { display: none; }",
        "    body { background: white; padding: 0; }",
        "    .scheda-versione { border: none; box-shadow: none; padding: 0; }",
        "  }",
        "</style>",
        "</head>",
        "<body>",
        "",
        "<!-- Barra superiore con selettore a tendina -->",
        "<div class='barra-superiore'>",
        f"  <div class='titolo-barra'>Soluzioni<br>{html.escape(nome_verifica)}</div>",
        "  <div class='selettore-box'>",
        "    <label for='selettore-versione'><b>Seleziona verifica:</b></label>",
        "    <select id='selettore-versione' onchange='mostraVersione(this.value)'>",
    ]

    for v in verifiche:
        etichetta = str(getattr(v, "etichetta_studente", "") or "").strip()
        fila = str(getattr(v, "fila", "") or "").strip()
        if etichetta:
            voce = html.escape(etichetta)
            if fila:
                voce += f" - {html.escape(fila)}"
        else:
            voce = html.escape(
                str(getattr(v, "titolo_fila", "")
                    or f"Verifica numero {v.numero_versione}")
            )
        html_parti.append(f"      <option value='versione-{v.numero_versione}'>{voce}</option>")

    html_parti.extend([
        "    </select>",
        "  </div>",
        "</div>",
        "",
        "<div class='contenitore-soluzioni'>",
    ])

    # Sezioni per ciascuna versione (solo la prima è visibile all'inizio)
    for idx, v in enumerate(verifiche, start=1):
        display_style = "display: block;" if idx == 1 else "display: none;"
        html_parti.append(f"<div id='versione-{v.numero_versione}' class='scheda-versione' style='{display_style}'>")
        etichetta = str(getattr(v, "etichetta_studente", "") or "").strip()
        fila = str(getattr(v, "fila", "") or "").strip()
        if etichetta:
            titolo = html.escape(etichetta)
            if fila:
                titolo += f"<br>{html.escape(fila)}"
        else:
            titolo = html.escape(
                str(getattr(v, "titolo_fila", "")
                    or f"Verifica numero {v.numero_versione}")
            )
        html_parti.append(
            f"  <div class='header-versione'>"
            f"    <div class='titolo-versione'>Soluzioni<br>{titolo}<br>{html.escape(nome_verifica)}</div>"
            f"    <div><b>Punti Totali:</b> {v.punteggio_totale:g} pt</div>"
            f"  </div>"
            f"  <div class='riga-vuota'><br></div>"
        )

        for es in v.esercizi:
            des_str = f" <font color='#64748b' size='-1'>({html.escape(es.libreria)} {html.escape(es.nome_visualizzato)})</font>"
            html_parti.append(
                f"  <div class='item-soluzione'>"
                f"    <div class='quesito-header'>"
                f"      <span>Esercizio {es.numero_esercizio}{des_str}</span>"
                f"      <span>{es.punteggio:g} punti</span>"
                f"    </div>"
            )
            if es.descrizione and es.descrizione != "Descrizione non disponibile":
                html_parti.append(f"    <div style='font-size:0.85em;color:#64748b;margin-bottom:6px;'><i>{html.escape(es.descrizione)}</i></div>")

            html_parti.append(
                f"    <div class='quesito-testo'>{normalizza_matematica_html(es.testo)}</div>"
                f"    <div class='box-svolgimento'>"
                f"      <div class='titolo-svolgimento'>Svolgimento e Risultato:</div>"
                f"      <div>{normalizza_matematica_html(es.soluzione)}</div>"
                f"    </div>"
                f"  </div>"
            )

        html_parti.append("</div>")

    # Script JavaScript puro (offline, nessun server, nessun framework)
    html_parti.extend([
        "</div>",
        "",
        "<script>",
        "  function mostraVersione(idVersione) {",
        "    var schede = document.querySelectorAll('.scheda-versione');",
        "    for (var i = 0; i < schede.length; i++) {",
        "      schede[i].style.display = 'none';",
        "    }",
        "    var attiva = document.getElementById(idVersione);",
        "    if (attiva) {",
        "      attiva.style.display = 'block';",
        "    }",
        "  }",
        "</script>",
        "",
        "</body>",
        "</html>",
    ])

    percorso_destinazione.write_text("\n".join(html_parti), encoding="utf-8")
    return percorso_destinazione
