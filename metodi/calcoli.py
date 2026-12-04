"""Costruttori di nodi e valutazione esatta di espressioni intere e frazionarie."""

from __future__ import annotations

from fractions import Fraction


def numero(valore: int | Fraction) -> dict:
    """Crea un nodo numerico intero oppure un nodo frazionario esatto.

    Quando il valore e' una ``Fraction`` con denominatore diverso da uno, il
    nodo conserva numeratore, denominatore e segno in forma non ridotta, cosi'
    la frazione puo' essere mostrata prima della semplificazione e ridotta in
    un passaggio dedicato.

    Parametri:
        valore: int | Fraction - Numero intero oppure frazione esatta.

    Restituisce:
        dict - Nodo ``numero`` per gli interi, nodo ``frac`` per le frazioni.

    Esempio:
        numero(Fraction(6, 4)) restituisce {"tipo": "frac", "n": 6, "d": 4, "segno": 1}
    """
    if isinstance(valore, Fraction):
        if valore.denominator == 1:
            return {"tipo": "numero", "valore": int(valore.numerator)}
        segno = -1 if valore.numerator < 0 else 1
        return frazione_nodo(abs(int(valore.numerator)), int(valore.denominator), segno)
    if isinstance(valore, bool) or not isinstance(valore, int):
        raise TypeError("Il valore di un nodo numerico deve essere int o Fraction.")
    return {"tipo": "numero", "valore": int(valore)}


def _numero_esatto(valore: int | Fraction) -> dict:
    """Crea un nodo ``numero`` che conserva anche un valore frazionario.

    Serve alla compatibilità con le librerie VLB storiche che considerano
    concluso uno svolgimento solo quando il vettore contiene un nodo
    ``numero``. Il rendering continua a usare ``mfrac`` grazie al valore
    ``Fraction`` conservato nel nodo.
    """
    if isinstance(valore, Fraction):
        if valore.denominator == 1:
            return numero(int(valore))
        return {"tipo": "numero", "valore": valore}
    return numero(valore)


def frazione_nodo(numeratore: int, denominatore: int, segno: int = 1,
                  barrato: bool = False) -> dict:
    """Crea un nodo frazione senza ridurre numeratore e denominatore.

    Il nodo conserva i termini originali: la riduzione avviene soltanto nello
    svolgimento didattico. Il denominatore resta sempre positivo e il segno
    della frazione e' memorizzato separatamente.

    Parametri:
        numeratore: int - Numeratore non negativo della frazione.
        denominatore: int - Denominatore positivo della frazione.
        segno: int - Segno della frazione, positivo o negativo.
        barrato: bool - Se vero il nodo e' gia' destinato alla barratura.

    Restituisce:
        dict - Nodo del tipo ``frac`` con chiavi ``n``, ``d`` e ``segno``.

    Esempio:
        frazione_nodo(6, 8) restituisce {"tipo": "frac", "n": 6, "d": 8, "segno": 1}
    """
    if isinstance(numeratore, bool) or not isinstance(numeratore, int):
        raise TypeError("Il numeratore deve essere un intero.")
    if isinstance(denominatore, bool) or not isinstance(denominatore, int):
        raise TypeError("Il denominatore deve essere un intero.")
    if denominatore == 0:
        raise ZeroDivisionError("Il denominatore di una frazione non puo' essere zero.")
    if numeratore < 0:
        numeratore = -numeratore
        segno = -segno
    if denominatore < 0:
        denominatore = -denominatore
        segno = -segno
    nodo = {
        "tipo": "frac",
        "n": int(numeratore),
        "d": int(denominatore),
        "segno": 1 if segno >= 0 else -1,
    }
    if numeratore == 0:
        nodo["segno"] = 1
    if barrato:
        nodo["barrato"] = True
    return nodo


def prodotto(*fattori: dict) -> dict:
    """Crea un nodo prodotto a partire dai fattori.

    Parametri:
        *fattori: dict - Nodi numerici o composti da moltiplicare.

    Restituisce:
        dict - Dizionario del tipo ``prodotto``.

    Esempio:
        prodotto(numero(2), numero(-3))
    """
    return {"tipo": "prodotto", "fattori": [_copia_elemento(x) for x in fattori]}


def gruppo(elementi: list[dict], segno: int = 1) -> dict:
    """Crea un gruppo di elementi con un segno esterno.

    Parametri:
        elementi: list[dict] - Nodi contenuti nel gruppo.
        segno: int - Segno positivo o negativo del gruppo.

    Restituisce:
        dict - Dizionario del tipo ``gruppo``.

    Esempio:
        gruppo([numero(2), numero(3)], segno=-1)
    """
    return {
        "tipo": "gruppo",
        "segno": 1 if segno >= 0 else -1,
        "elementi": [_copia_elemento(x) for x in elementi],
    }


def _copia_elemento(x: dict) -> dict:
    tipo = x["tipo"]
    if tipo == "numero":
        copia = _numero_esatto(x["valore"])
    elif tipo == "frac":
        copia = frazione_nodo(
            int(x.get("n", 0)),
            int(x.get("d", 1)),
            int(x.get("segno", 1)),
            bool(x.get("barrato", False)),
        )
    elif tipo == "prodotto":
        copia = prodotto(*x["fattori"])
    elif tipo == "gruppo":
        copia = gruppo(x["elementi"], x.get("segno", 1))
    else:
        raise ValueError("Tipo di elemento non riconosciuto: " + str(tipo))
    if x.get("barrato"):
        copia["barrato"] = True
    return copia


def _semplifica_gruppo(gruppo_nodo: dict) -> dict:
    elementi = [_copia_elemento(x) for x in gruppo_nodo["elementi"]]
    if len(elementi) == 1:
        valore = valore_elemento(elementi[0])
        if gruppo_nodo.get("segno", 1) < 0:
            valore = -valore
        return numero(valore)
    return gruppo(elementi, gruppo_nodo.get("segno", 1))


def _semplifica_prodotto(prodotto_nodo: dict) -> dict:
    fattori = [_copia_elemento(x) for x in prodotto_nodo["fattori"]]
    if all(
        isinstance(fattore, dict) and fattore.get("tipo") in ("numero", "frac")
        for fattore in fattori
    ):
        return numero(valore_elemento(prodotto_nodo))
    return prodotto(*fattori)


def _valore_intero_elemento(x: object) -> int | Fraction:
    if isinstance(x, Fraction):
        valore = x
    elif isinstance(x, dict):
        tipo = x.get("tipo")
        if tipo == "numero":
            contenuto = x.get("valore", 0)
            valore = (
                contenuto
                if isinstance(contenuto, Fraction)
                else Fraction(int(contenuto), 1)
            )
        elif tipo == "frac":
            valore = Fraction(
                int(x.get("segno", 1)) * int(x.get("n", 0)),
                int(x.get("d", 1)),
            )
        elif tipo == "prodotto":
            valore = Fraction(1)
            for fattore in x["fattori"]:
                valore = valore * _valore_intero_elemento(fattore)
        elif tipo == "gruppo":
            valore = calcolo_totale(x["elementi"])
            if x.get("segno", 1) < 0:
                valore = -valore
        else:
            raise TypeError("Elemento non appartenente al generatore corrente.")
    elif isinstance(x, int) and not isinstance(x, bool):
        valore = Fraction(int(x), 1)
    elif isinstance(x, Fraction):
        valore = x
    else:
        raise TypeError("Elemento non appartenente al generatore corrente.")
    if not isinstance(valore, Fraction):
        valore = Fraction(valore)
    return int(valore) if valore.denominator == 1 else valore


def valore_elemento(elemento: int | Fraction | dict) -> int | Fraction:
    """Valuta un nodo numerico intero o frazionario in modo esatto.

    Tutte le operazioni interne usano ``fractions.Fraction``. Il risultato
    torna a essere un intero soltanto quando il denominatore finale vale uno.

    Parametri:
        elemento: int | Fraction | dict - Valore o nodo ``numero``, ``frac``,
            ``prodotto`` oppure ``gruppo``.

    Restituisce:
        int | Fraction - Valore esatto dell'elemento.

    Esempio:
        valore_elemento(frazione_nodo(3, 4)) restituisce Fraction(3, 4)
    """
    if isinstance(elemento, (dict, Fraction)):
        return _valore_intero_elemento(elemento)
    if isinstance(elemento, int) and not isinstance(elemento, bool):
        return int(elemento)
    raise TypeError("Elemento non appartenente al generatore corrente.")


def calcolo_totale(vettore: list[int | Fraction | dict]) -> int | Fraction:
    """Somma i valori esatti di una sequenza di nodi.

    Parametri:
        vettore: list[int | Fraction | dict] - Sequenza di nodi da sommare.

    Restituisce:
        int | Fraction - Somma esatta; intero se il denominatore finale e' uno.

    Esempio:
        calcolo_totale([numero(2), frazione_nodo(1, 2)]) restituisce Fraction(5, 2)
    """
    totale = Fraction(0)
    for elemento in vettore:
        totale += Fraction(valore_elemento(elemento))
    return int(totale) if totale.denominator == 1 else totale
