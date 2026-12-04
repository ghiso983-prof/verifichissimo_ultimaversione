"""Motore comune per l'impaginazione delle verifiche in HTML."""

from pathlib import Path
import html
import math
import random
from metodi import normalizza_matematica_html


def _divis(testo):
    """Racchiude il testo in un elemento div."""
    return "<div>" + str(testo) + "</div>"


def _span(testo):
    """Formatta lo spazio/risposta nell'elaborato."""
    return "<span class='dimi2'>" + str(testo) + "</span>"


def _format_punteggio(punteggio):
    """Restituisce il punteggio in forma leggibile (es. '1 punto', '2 punti')."""
    if punteggio is None:
        return ""
    try:
        valore = float(punteggio)
    except (TypeError, ValueError) as errore:
        raise ValueError(f"Punteggio non numerico: {punteggio!r}") from errore

    if valore < 0 or not math.isfinite(valore):
        raise ValueError(f"Punteggio non valido: {punteggio!r}")

    numero = format(valore, "g").replace(".", ",")
    nome = "punto" if valore == 1 else "punti"
    return f"{numero} {nome}"


def _riga_esercizio(numero, testo, punteggio=None):
    """Costruisce il testo dell'esercizio e, se presente, il punteggio a destra."""
    etichetta = _format_punteggio(punteggio)
    if not etichetta:
        return f"{numero}) {testo} " + _span("")
    return (
        "<div class='es-riga'>"
        f"<span class='es-testo'>{numero}) {testo}</span>"
        f"<span class='es-punteggio'>{etichetta}</span>"
        "</div>"
    )


def _inizio_html(font_size, altezza_pagina):
    """Restituisce intestazione HTML e CSS comuni."""
    return (
        "<html><head><meta charset='utf-8'><style>"
        ".fr { display: inline-block; vertical-align: middle; font-size: 90%; text-align: center;}"
        ".pagi{margin: 20px 50px 20px 20px;}"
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
        f".pagi{{height: {altezza_pagina}px; width: 800px;}}"
        ".bianco{margin: 0px 20px 0px 20px;}"
        ".es-riga{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;}"
        ".es-testo{flex:1;min-width:0;}"
        ".es-punteggio{white-space:nowrap;margin-left:10px;font-size:85%;font-weight:bold;}"
        "mtable{border-collapse:collapse;} "
        "mo[stretchy='true']{font-size:180%;}"
        "</style>"
        "</head><body>"
    )


def _intestazione_verifica(verifica):
    """Restituisce l'intestazione di una verifica, seguita da una riga vuota.

    In modalità "Per fila" la fila sostituisce il numero progressivo; se è
    attiva la stampa dei nomi, il nome dell'alunno resta in prima riga e la
    fila passa in seconda riga. Senza fila viene mantenuto il testo storico
    "Verifica numero N". Dopo l'ultima riga dell'intestazione viene sempre
    lasciata una riga vuota prima del primo esercizio.
    """
    etichetta = str(getattr(verifica, "etichetta_studente", "") or "").strip()
    fila = str(getattr(verifica, "fila", "") or "").strip()
    righe = []
    if etichetta:
        righe.append(html.escape(etichetta))
        if fila:
            righe.append(html.escape(fila))
    else:
        titolo = str(
            getattr(verifica, "titolo_fila", "")
            or f"Verifica numero {getattr(verifica, 'numero_versione', 1)}"
        )
        righe.append(html.escape(titolo))
    return "<br>".join(righe) + "<br><br>\n"


def _intestazione_alunno():
    """Restituisce l'intestazione dell'elaborato."""
    testo = (
        "<div id='nom'>Cognome e nome__________________________ "
        "Classe______ Finale_________________</div>"
    )
    testo += (
        "<table id='tabe'><tr><td>COMPETENZA</td><td>punteggio</td>"
        "<td>COMPETENZA</td><td>punteggio</td></tr>"
        "<tr><td>APPLICARE,</br>TRASFORMARE,</br>"
        "e CONVERTIRE</td><td></td><td>CONGETTURARE</br>"
        "ARGOMENTARE e</br>RISOLVERE PROBLEMI</td><td></td></tr></table>"
    )
    testo = ""  # Tolgo la griglia di valutazione.
    return testo


def genera_verifica(
    crea_esercizi,
    numero_versioni=20,
    versioni_per_pagina=2,
    font_size=22,
    altezza_pagina=1180,
    cartella_output="verifiche_generate",
    nome_file_verifica="verifica.html",
    nome_file_soluzioni="soluzioni.html",
    seed=None,
):
    """Genera la verifica HTML e il relativo fascicolo delle soluzioni.

    ``crea_esercizi`` deve restituire coppie [testo_esercizio, soluzione]
    oppure triplette [testo_esercizio, soluzione, punteggio]. Viene richiamata
    una volta per ogni versione, rigenerando gli esercizi per ogni alunno.
    """
    if not callable(crea_esercizi):
        raise TypeError("crea_esercizi deve essere una funzione.")
    if numero_versioni < 1:
        raise ValueError("numero_versioni deve essere almeno 1.")
    if versioni_per_pagina < 1:
        raise ValueError("versioni_per_pagina deve essere almeno 1.")
    if font_size <= 0 or altezza_pagina <= 0:
        raise ValueError("font_size e altezza_pagina devono essere positivi.")

    if seed is not None:
        random.seed(seed)

    cartella = Path(cartella_output)
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)

    percorso_verifica = cartella / nome_file_verifica
    percorso_soluzioni = cartella / nome_file_soluzioni

    inizio_html = _inizio_html(font_size, altezza_pagina)
    intestazione = _intestazione_alunno()

    with percorso_verifica.open("w", encoding="utf-8") as verifica, \
            percorso_soluzioni.open("w", encoding="utf-8") as soluzioni:
        verifica.write(inizio_html + "<div class='pagi'>")
        soluzioni.write(inizio_html)

        # Ogni passaggio del ciclo crea e scrive una versione distinta.
        for numero_versione in range(1, numero_versioni + 1):
            esercizi = crea_esercizi()
            if not isinstance(esercizi, (list, tuple)) or not esercizi:
                raise ValueError(
                    "crea_esercizi deve restituire una lista non vuota di esercizi."
                )

            esercizi = list(esercizi)
            for indice, esercizio in enumerate(esercizi, start=1):
                if not isinstance(esercizio, (list, tuple)) or len(esercizio) < 2:
                    raise ValueError(
                        f"L'esercizio {indice} deve essere una coppia "
                        "[testo_esercizio, soluzione] o una tripletta "
                        "[testo_esercizio, soluzione, punteggio]."
                    )
                if len(esercizio) >= 3 and esercizio[2] is not None:
                    _format_punteggio(esercizio[2])

            intestazione_versione = (
                f"Verifica numero {numero_versione}<br><br>\n" + intestazione
            )
            verifica.write(intestazione_versione)
            soluzioni.write(intestazione_versione)

            for numero_esercizio, esercizio in enumerate(esercizi, start=1):
                testo_esercizio = normalizza_matematica_html(esercizio[0])
                soluzione = "" if esercizio[1] is None else normalizza_matematica_html(esercizio[1])
                punteggio = esercizio[2] if len(esercizio) >= 3 else None

                verifica.write(
                    _divis(
                        _riga_esercizio(numero_esercizio, testo_esercizio, punteggio)
                        + " </br>"
                    )
                    + "\n"
                )

                # Nel fascicolo soluzioni il punteggio resta accanto al quesito.
                soluzioni.write(
                    _divis(
                        _riga_esercizio(numero_esercizio, testo_esercizio, punteggio)
                        + " </br>"
                    )
                    + "\n"
                )
                soluzioni.write(_divis(soluzione + " </br>") + "\n")
                soluzioni.write("</br> \n")

            # Gestione delle interruzioni di pagina della verifica.
            if numero_versione % versioni_per_pagina == 0:
                if numero_versione < numero_versioni:
                    verifica.write("</div><div class='pagi'>")
            else:
                verifica.write("</br></br>")

        soluzioni.write("</body></html>")
        verifica.write("</div></body></html>")

    return percorso_verifica, percorso_soluzioni
