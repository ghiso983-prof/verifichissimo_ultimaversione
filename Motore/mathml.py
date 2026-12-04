"""Rappresentazione MathML nativa dei nodi del motore V6.

Il formato è lo stesso usato dalle librerie esistenti di Verifichissimo:
MathML inline dentro HTML, senza immagini statiche e senza librerie esterne.
Le cancellazioni usano ``menclose`` più una barra CSS sovrapposta, perché
Qt WebEngine riconosce ``menclose`` ma non ne disegna sempre la cancellazione.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from .nodi import Funzione, Gruppo, Numero, Operazione, Radice, Variabile

ANN_BARRATO = "barrato"

# Identificatori che nel linguaggio matematico sono simboli, non parole.
_SIMBOLI = {
    "Delta": "&#x394;", "delta": "&#x3b4;",
    "Gamma": "&#x393;", "gamma": "&#x3b3;",
    "Lambda": "&#x39b;", "lambda": "&#x3bb;",
    "Omega": "&#x3a9;", "omega": "&#x3c9;",
    "Sigma": "&#x3a3;", "sigma": "&#x3c3;",
    "Phi": "&#x3a6;", "phi": "&#x3c6;",
    "Pi": "&#x3a0;", "pi": "&#x3c0;",
    "Theta": "&#x398;", "theta": "&#x3b8;",
    "mu": "&#x3bc;", "nu": "&#x3bd;", "eta": "&#x3b7;",
    "infty": "&#x221e;",
}


def _barrato(frammento: str) -> str:
    """Barratura senza elementi HTML dentro ``<math>``.

    Un ``<span>`` HTML figlio di ``<math>`` interrompe il parsing MathML: il
    contenuto barrato verrebbe reso come testo piano (``x2`` invece di
    ``x²``, frazioni e segni persi). La barra di rinforzo per Qt WebEngine è
    quindi disegnata con uno sfondo CSS direttamente su ``menclose``, che
    resta un elemento MathML.
    """
    return (
        "<menclose class='barra-semplificazione' notation='updiagonalstrike' "
        "style='background:linear-gradient(160deg,transparent 48%,currentColor 49%,"
        "currentColor 51%,transparent 52%)'>"
        + frammento + "</menclose>"
    )


def _numero(n: Numero) -> str:
    valore = n.valore
    if valore < 0:
        return "<mo>&minus;</mo>" + _numero(Numero(-valore))
    if valore.denominator == 1:
        return f"<mn>{valore.numerator}</mn>"
    return f"<mfrac><mn>{valore.numerator}</mn><mn>{valore.denominator}</mn></mfrac>"


def _coefficiente(nodo: Any) -> Fraction | None:
    """Riconosce un coefficiente numerico, anche frazionario o tra parentesi."""
    if isinstance(nodo, Gruppo):
        return _coefficiente(nodo.nodo)
    if isinstance(nodo, Numero):
        return nodo.valore
    if (isinstance(nodo, Operazione) and nodo.unario
            and nodo.operatore == "-" and len(nodo.figli) == 1):
        interno = _coefficiente(nodo.figli[0])
        return -interno if interno is not None else None
    if (isinstance(nodo, Operazione) and nodo.operatore == "/"
            and not nodo.unario and len(nodo.figli) == 2):
        numeratore, denominatore = nodo.figli
        alto, basso = _coefficiente(numeratore), _coefficiente(denominatore)
        if alto is not None and basso:
            return alto / basso
    return None


def _parte_variabile(nodo: Any) -> bool:
    """Vero per ``x`` e per ``x^n`` con esponente intero non nullo."""
    if isinstance(nodo, Variabile):
        return True
    if (isinstance(nodo, Operazione) and nodo.operatore == "^"
            and not nodo.unario and len(nodo.figli) == 2):
        base, esponente = nodo.figli
        return (isinstance(base, Variabile) and isinstance(esponente, Numero)
                and esponente.valore != 0 and esponente.valore.denominator == 1)
    return False


def _nome_funzione(nome: str) -> str:
    if "_" not in nome:
        return f"<mi>{nome}</mi>"
    base, indice = nome.split("_", 1)
    return f"<msub><mi>{base}</mi><mn>{indice}</mn></msub>"


def _estrai_negativo(nodo: Any, percorso: tuple[int, ...]) -> tuple[bool, Any, tuple[int, ...]]:
    """Determina se un termine è negativo a livello AST e restituisce (negativo, nodo_positivo, percorso_positivo)."""
    if isinstance(nodo, Numero) and nodo.valore < 0:
        return True, Numero(-nodo.valore, testo=nodo.testo.lstrip("-") if nodo.testo else ""), percorso
    if isinstance(nodo, Operazione) and nodo.unario and nodo.operatore == "-":
        figlio = nodo.figli[0]
        percorso_figlio = percorso + (0,)
        # Doppia negazione: -(-a) -> positivo a
        neg_interno, pos_interno, perc_interno = _estrai_negativo(figlio, percorso_figlio)
        if neg_interno:
            return False, pos_interno, perc_interno
        return True, figlio, percorso_figlio
    if isinstance(nodo, Gruppo):
        neg_interno, pos_interno, perc_interno = _estrai_negativo(nodo.nodo, percorso + (0,))
        if neg_interno:
            # Se dentro le parentesi c'è un termine semplice o un prodotto/quoziente/potenza,
            # le parentesi servivano solo a proteggere il segno unario: es. 4 + (-6) -> 4 - 6.
            if not (isinstance(pos_interno, Operazione) and not pos_interno.unario and pos_interno.operatore in ("+", "-")):
                return True, pos_interno, perc_interno
            return True, Gruppo(pos_interno, nodo.esplicito), percorso + (0,)
    if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "*" and nodo.figli:
        neg0, pos0, _ = _estrai_negativo(nodo.figli[0], percorso + (0,))
        if neg0:
            nuovi_figli = (pos0,) + nodo.figli[1:]
            return True, Operazione("*", nuovi_figli), percorso
    return False, nodo, percorso


def render(nodo: Any, annotazioni: dict[tuple[int, ...], str] | None = None, percorso: tuple[int, ...] = ()) -> str:
    annotazioni = annotazioni or {}

    def figlio(i: int, figlio_nodo: Any) -> str:
        return render(figlio_nodo, annotazioni, percorso + (i,))

    def senza_gruppi(i: int, figlio_nodo: Any) -> str:
        """Renderizza rimuovendo le parentesi che un contenitore già raggruppa."""
        percorso_interno = percorso + (i,)
        while isinstance(figlio_nodo, Gruppo):
            figlio_nodo = figlio_nodo.nodo
            percorso_interno += (0,)
        return render(figlio_nodo, annotazioni, percorso_interno)

    if isinstance(nodo, Numero):
        out = _numero(nodo)
    elif isinstance(nodo, Variabile):
        simbolo = _SIMBOLI.get(nodo.nome)
        out = f"<mi>{simbolo}</mi>" if simbolo else f"<mi>{nodo.nome}</mi>"
    elif isinstance(nodo, Funzione):
        nome = str(nodo.nome).lower()
        argomenti = nodo.argomenti
        if nome in ("sqrt", "radice", "radiceq") and len(argomenti) == 1:
            # sqrt(x) è una radice quadrata: va disegnata con il radicale,
            # non con il nome della funzione seguito da parentesi.
            out = "<msqrt>" + senza_gruppi(0, argomenti[0]) + "</msqrt>"
        elif nome in ("root", "radice") and len(argomenti) == 2:
            # root(indice, radicando): mroot vuole prima il radicando.
            out = ("<mroot>" + senza_gruppi(1, argomenti[1])
                   + senza_gruppi(0, argomenti[0]) + "</mroot>")
        else:
            argomenti_html = "".join(figlio(i, a) for i, a in enumerate(argomenti))
            out = (
                "<mrow>" + _nome_funzione(nodo.nome)
                + "<mo>&#x2061;</mo><mrow><mo>(</mo>" + argomenti_html + "<mo>)</mo></mrow></mrow>"
            )
    elif isinstance(nodo, Radice):
        indice = figlio(0, nodo.indice)
        radicando = senza_gruppi(1, nodo.radicando)
        if isinstance(nodo.indice, Numero) and nodo.indice.valore == 2:
            out = "<msqrt>" + radicando + "</msqrt>"
        else:
            out = "<mroot>" + radicando + indice + "</mroot>"
    elif isinstance(nodo, Gruppo):
        # Parentesi annidate senza funzione: la barra della frazione o il
        # radicale già raggruppano, quindi una sola parentesi è sufficiente.
        interno = nodo.nodo
        if isinstance(interno, Gruppo):
            out = figlio(0, interno)
        else:
            out = "<mrow><mo>(</mo>" + figlio(0, interno) + "<mo>)</mo></mrow>"
    elif isinstance(nodo, Operazione):
        if nodo.unario:
            if nodo.operatore == "-":
                neg, pos_nodo, pos_perc = _estrai_negativo(nodo, percorso)
                if neg:
                    out = "<mrow><mo>&minus;</mo>" + render(pos_nodo, annotazioni, pos_perc) + "</mrow>"
                else:
                    out = render(pos_nodo, annotazioni, pos_perc)
            else:
                out = "<mrow><mo>+</mo>" + figlio(0, nodo.figli[0]) + "</mrow>"
        elif nodo.operatore == "+":
            parti: list[str] = []
            for i, elemento in enumerate(nodo.figli):
                neg, pos_nodo, pos_perc = _estrai_negativo(elemento, percorso + (i,))
                if i == 0:
                    if neg:
                        parti.append("<mo>&minus;</mo>")
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
                    else:
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
                else:
                    if neg:
                        parti.append("<mo>&minus;</mo>")
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
                    else:
                        parti.append("<mo>+</mo>")
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
            out = "<mrow>" + "".join(parti) + "</mrow>"
        elif nodo.operatore == "-":
            parti = []
            for i, elemento in enumerate(nodo.figli):
                neg, pos_nodo, pos_perc = _estrai_negativo(elemento, percorso + (i,))
                if i == 0:
                    if neg:
                        parti.append("<mo>&minus;</mo>")
                    parti.append(render(pos_nodo, annotazioni, pos_perc))
                else:
                    if neg:
                        parti.append("<mo>+</mo>")
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
                    else:
                        parti.append("<mo>&minus;</mo>")
                        parti.append(render(pos_nodo, annotazioni, pos_perc))
            out = "<mrow>" + "".join(parti) + "</mrow>"
        elif nodo.operatore == "*":
            if (nodo.figli and _coefficiente(nodo.figli[0]) is not None
                    and len(nodo.figli) > 1 and _parte_variabile(nodo.figli[1])):
                # Il segno di moltiplicazione tra coefficiente e parte
                # letterale è sottinteso: vale per interi, frazioni e x^n.
                parti = [senza_gruppi(0, nodo.figli[0]), figlio(1, nodo.figli[1])]
                resto = "".join(
                    "<mo>&#x22c5;</mo>" + figlio(i, f)
                    for i, f in enumerate(nodo.figli[2:], 2)
                )
                out = "<mrow>" + parti[0] + parti[1] + resto + "</mrow>"
            else:
                out = "<mrow>" + "<mo>&#x22c5;</mo>".join(
                    figlio(i, f) for i, f in enumerate(nodo.figli)
                ) + "</mrow>"
        elif nodo.operatore == "/":
            if len(nodo.figli) == 2:
                # La barra di frazione raggruppa numeratore e denominatore:
                # le parentesi esterne dei due figli sono ridondanti.
                out = "<mfrac>" + senza_gruppi(0, nodo.figli[0]) + senza_gruppi(1, nodo.figli[1]) + "</mfrac>"
            else:
                parti = [figlio(i, f) for i, f in enumerate(nodo.figli)]
                out = "<mfrac>" + parti[0] + "</mfrac><mo>/</mo><mfrac>" + "<mo>/</mo>".join(parti[1:]) + "</mfrac>"
        elif nodo.operatore == "^":
            out = "<msup>" + figlio(0, nodo.figli[0]) + figlio(1, nodo.figli[1]) + "</msup>"
        else:
            out = "<mrow>" + f"<mo>{nodo.operatore}</mo>".join(
                figlio(i, f) for i, f in enumerate(nodo.figli)
            ) + "</mrow>"
    else:
        out = f"<mi>{nodo}</mi>"

    if annotazioni.get(percorso) == ANN_BARRATO:
        return _barrato(out)
    return out


def mathml(nodo: Any, annotazioni: dict[tuple[int, ...], str] | None = None) -> str:
    return "<math>" + render(nodo, annotazioni) + "</math>"


def mathml_equazione(sinistra: Any, operatore: str, destra: Any,
                     annotazioni_sx: dict[tuple[int, ...], str] | None = None,
                     annotazioni_dx: dict[tuple[int, ...], str] | None = None) -> str:
    simboli = {"=": "=", ">": "&gt;", "<": "&lt;", "≥": "&ge;", "≤": "&le;"}
    return (
        "<math>" + render(sinistra, annotazioni_sx)
        + f"<mo>{simboli.get(operatore, operatore)}</mo>"
        + render(destra, annotazioni_dx) + "</math>"
    )


def sistema(righe: Any) -> str:
    """Rappresenta un sistema di equazioni/disequazioni con una graffa.

    Questa funzione è esclusivamente una rappresentazione: non risolve le
    righe e accetta testi già calcolati oppure nodi dell'AST.
    """
    if isinstance(righe, str):
        righe = [righe]
    righe = list(righe)
    if not righe:
        raise ValueError("Il sistema deve contenere almeno una riga.")
    celle = []
    for riga in righe:
        if isinstance(riga, str):
            frammento = "<mtext>" + riga.replace("&", "&amp;").replace("<", "&lt;") + "</mtext>"
        else:
            frammento = render(riga)
        celle.append("<mtr><mtd>" + frammento + "</mtd></mtr>")
    return "<math><mrow><mo>{</mo><mtable>" + "".join(celle) + "</mtable></mrow></math>"


def elenco_passaggi(passaggi: list[Any]) -> str:
    """HTML leggibile con una formula MathML per ogni passaggio."""
    righe = []
    for passaggio in passaggi:
        descrizione = getattr(passaggio, "descrizione", "") or ""
        formula = getattr(passaggio, "mathml_dopo", "")
        righe.append(
            "<div class='passaggio-motore'>"
            + (f"<p>{descrizione}</p>" if descrizione else "")
            + formula + "</div>"
        )
    return "".join(righe)
