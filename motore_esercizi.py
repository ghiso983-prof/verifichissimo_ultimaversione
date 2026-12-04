"""Motore per generare un unico HTML con esercizi raggruppati per tipologia
 e relativi svolgimenti passo passo in fondo al documento.
"""

import html
from pathlib import Path
import random
from metodi import normalizza_matematica_html


def _inizio_html(font_size):
    return (
        "<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Raccolta di esercizi</title><style>"
        f"body{{font-family:Arial,sans-serif;font-size:{font_size}px;"
        "line-height:1.45;margin:35px auto;padding:0 28px;max-width:1000px;}"
        "h1{text-align:center;margin-bottom:1.5em;}"
        "h2{margin-top:2em;padding-bottom:.25em;border-bottom:1px solid #888;}"
        ".esercizio{margin:1.5em 0 2.5em;break-inside:avoid;page-break-inside:avoid;}"
        ".testo-esercizio{margin-bottom:.5em;}"
        ".spazio-risposta{min-height:2.5em;}"
        ".soluzione{margin:1.8em 0 2.5em;break-inside:avoid;page-break-inside:avoid;}"
        ".testo-soluzione{margin-bottom:.6em;}"
        ".svolgimento{margin-left:1.2em;}"
        # I risultati marcati possono essere polinomi molto lunghi: devono
        # andare a capo invece di allargare la pagina e tagliare il testo.
        "span[data-v8='risultato']{overflow-wrap:anywhere;}"
        ".sezione-soluzioni{page-break-before:always;break-before:page;}"
        "math{font-family:'Cambria Math','STIX Two Math','Latin Modern Math',serif;font-size:1.15em;}"
        ".fr{display:inline-block;vertical-align:middle;text-align:center;font-size:90%;}"
        ".fr span{display:block;margin:0 6px;} .fd{padding-top:.05em;border-top:.125em solid #000;}"
        ".rad{padding-top:.05em;border-top:.100em solid #000;} mtable{border-collapse:collapse;}"
        "mo[stretchy='true']{font-size:180%;margin-right:.12em;}"
        "@media print{body{max-width:none;margin:15mm;padding:0;}"
        "h2{break-after:avoid;page-break-after:avoid;}}"
        "</style>"
        "</head><body>"
    )


def _valida_esercizio(esercizio, nome_tipo, indice):
    if not isinstance(esercizio, (list, tuple)) or len(esercizio) < 2:
        raise ValueError(
            f"Il generatore {nome_tipo}, esercizio {indice}, deve restituire "
            "una coppia [testo_esercizio, soluzione]."
        )
    testo = normalizza_matematica_html(esercizio[0])
    soluzione = normalizza_matematica_html(esercizio[1])
    if not testo.strip():
        raise ValueError(
            f"Il generatore {nome_tipo}, esercizio {indice}, ha restituito "
            "un testo vuoto."
        )
    return testo, soluzione


def genera_esercizi(
    generatori,
    quantita,
    font_size=22,
    cartella_output="esercizi_generati",
    nome_file="esercizi.html",
    seed=None,
):
    """Genera un solo file HTML con esercizi e svolgimenti.

    Args:
        generatori: dizionario ordinato {"es1": funzione, "es2": funzione, ...}.
        quantita: dizionario {"es1": numero, "es2": numero, ...}.
        font_size: dimensione del testo in pixel.
        cartella_output: cartella in cui salvare il file HTML.
        nome_file: nome dell'unico file HTML prodotto.
        seed: seme opzionale per rendere riproducibile la generazione.

    Ogni funzione generatrice deve restituire [testo_esercizio, soluzione].
    Le soluzioni possono contenere <br> per separare i passaggi.
    """
    if not isinstance(generatori, dict) or not generatori:
        raise TypeError("generatori deve essere un dizionario non vuoto.")
    if not isinstance(quantita, dict):
        raise TypeError("quantita deve essere un dizionario.")
    if font_size <= 0:
        raise ValueError("font_size deve essere positivo.")

    if seed is not None:
        random.seed(seed)

    esercizi_per_tipo = {}
    totale = 0

    # Genera prima tutti gli esercizi, mantenendo l'ordine del dizionario.
    for nome_tipo, generatore in generatori.items():
        numero = quantita.get(nome_tipo, 0)
        if not isinstance(numero, int) or isinstance(numero, bool) or numero < 0:
            raise ValueError(
                f"La quantità per {nome_tipo} deve essere un intero >= 0."
            )
        if not callable(generatore):
            raise TypeError(f"Il generatore {nome_tipo} non è una funzione.")
        if numero == 0:
            continue

        esercizi = []
        for indice in range(1, numero + 1):
            esercizio = generatore()
            testo, soluzione = _valida_esercizio(esercizio, nome_tipo, indice)
            esercizi.append((testo, soluzione))
        esercizi_per_tipo[nome_tipo] = esercizi
        totale += numero

    if totale == 0:
        raise ValueError("Devi impostare almeno un esercizio con quantità maggiore di zero.")

    cartella = Path(cartella_output)
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)
    percorso_html = cartella / nome_file

    with percorso_html.open("w", encoding="utf-8") as html:
        html.write(_inizio_html(font_size))
        html.write("<h1>Raccolta di esercizi</h1>\n")

        # Prima parte: tutti gli esercizi, raggruppati per tipologia.
        html.write("<main class='elenco-esercizi'>\n")
        for nome_tipo, esercizi in esercizi_per_tipo.items():
            html.write(f"<h2>Esercizi {nome_tipo}</h2>\n")
            for indice, (testo, _soluzione) in enumerate(esercizi, start=1):
                html.write(
                    "<section class='esercizio'>"
                    f"<div class='testo-esercizio'>{indice}) {testo}</div>"
                    "<div class='spazio-risposta'></div>"
                    "</section>\n"
                )
        html.write("</main>\n")

        # Seconda parte: gli svolgimenti, uno per volta, nello stesso ordine.
        html.write("<section class='sezione-soluzioni'>\n")
        html.write("<h1>Svolgimenti</h1>\n")
        for nome_tipo, esercizi in esercizi_per_tipo.items():
            html.write(f"<h2>Svolgimenti {nome_tipo}</h2>\n")
            for indice, (testo, soluzione) in enumerate(esercizi, start=1):
                if soluzione.strip():
                    contenuto_soluzione = soluzione
                else:
                    contenuto_soluzione = (
                        "<em>Svolgimento non fornito dal generatore di questa tipologia.</em>"
                    )
                html.write(
                    "<section class='soluzione'>"
                    f"<div class='testo-soluzione'><strong>{indice})</strong> {testo}</div>"
                    f"<div class='svolgimento'>{contenuto_soluzione}</div>"
                    "</section>\n"
                )
        html.write("</section></body></html>")

    return percorso_html


def genera_raccolta_da_dati(
    esercizi,
    font_size=22,
    cartella_output="esercizi_generati",
    nome_file="esercizi.html",
):
    """Scrive esercizi già generati usando il formato HTML storico."""
    if not esercizi:
        raise ValueError("Nessun esercizio generato disponibile.")
    cartella = Path(cartella_output)
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)
    percorso = cartella / nome_file

    with percorso.open("w", encoding="utf-8") as file_html:
        file_html.write(_inizio_html(font_size))
        file_html.write("<h1>Raccolta di esercizi</h1>\n")
        file_html.write("<main class='elenco-esercizi'>\n")
        raggruppati = {}
        for es in esercizi:
            chiave = f"{es.libreria} - {es.etichetta_livello} - Es {es.id_esercizio}"
            raggruppati.setdefault(chiave, []).append(es)
        for chiave, lista in raggruppati.items():
            etichetta_gruppo = (
                f"{lista[0].libreria} - {lista[0].etichetta_livello} - "
                f"{lista[0].nome_visualizzato}"
            )
            file_html.write(f"<h2>Esercizi {html.escape(etichetta_gruppo)}</h2>\n")
            for indice, es in enumerate(lista, start=1):
                file_html.write(
                    "<section class='esercizio'>"
                    f"<div class='testo-esercizio'>{indice}) {normalizza_matematica_html(es.testo)}</div>"
                    "<div class='spazio-risposta'></div>"
                    "</section>\n"
                )
        file_html.write("</main>\n<section class='sezione-soluzioni'>\n")
        file_html.write("<h1>Svolgimenti</h1>\n")
        for chiave, lista in raggruppati.items():
            etichetta_gruppo = (
                f"{lista[0].libreria} - {lista[0].etichetta_livello} - "
                f"{lista[0].nome_visualizzato}"
            )
            file_html.write(f"<h2>Svolgimenti {html.escape(etichetta_gruppo)}</h2>\n")
            for indice, es in enumerate(lista, start=1):
                soluzione = normalizza_matematica_html(es.soluzione).strip() or "<em>Svolgimento non fornito dal generatore.</em>"
                file_html.write(
                    "<section class='soluzione'>"
                    f"<div class='testo-soluzione'><strong>{indice})</strong> {normalizza_matematica_html(es.testo)}</div>"
                    f"<div class='svolgimento'>{soluzione}</div>"
                    "</section>\n"
                )
        file_html.write("</section></body></html>")
    return percorso
