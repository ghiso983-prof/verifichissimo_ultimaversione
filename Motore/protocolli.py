"""Protocolli didattici prodotti dai risolutori del motore.

Questo modulo non introduce un secondo risolutore: si limita a collegare gli
algoritmi già presenti (``equazioni``, ``trasformazioni``, ``FormaNormale``,
``Frazioni``, ``metodi.polix``) e a serializzare i loro risultati in passaggi
strutturati. Nessun passaggio è scritto a mano nei generatori: ogni riga
proviene da un calcolo effettivo del motore.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import re
from typing import Any

from . import mathml as mml
from .equazioni import equazioni
from .espressioni import espressioni
from .nodi import (
    Numero, Operazione, Variabile, iter_nodi, somma_termini, sostituisci_variabile,
    testo, valore_esatto,
)
from .trasformazioni import CATEGORIE, Granularita


@dataclass(frozen=True)
class PassaggioDidattico:
    """Un passaggio effettivamente prodotto da una trasformazione del motore."""

    categoria: str
    descrizione: str
    mathml: str
    testo: str
    origine: str
    dati: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # La notazione utente non ammette mai l'asterisco come prodotto.
        if "*" in self.descrizione:
            object.__setattr__(self, "descrizione", self.descrizione.replace("*", "⋅"))
        if "*" in self.testo:
            object.__setattr__(self, "testo", self.testo.replace("*", "⋅"))


@dataclass(frozen=True)
class Protocollo:
    """Sequenza completa, soluzioni e provenienza dei calcoli."""

    tipo: str
    famiglia: str
    equazione: str
    passaggi: tuple[PassaggioDidattico, ...]
    soluzioni: tuple[str, ...]
    risolutore: str
    condizioni: tuple[str, ...] = ()
    verifiche: dict[str, bool] = field(default_factory=dict)
    # Valori numerati prodotti dai risolutori: servono al verificatore
    # indipendente per ricontrollare ogni passaggio senza importare il motore.
    calcoli: dict[str, Any] = field(default_factory=dict)

    def html(self) -> str:
        """Renderizza i passaggi senza rivelare i riferimenti interni.

        ``PassaggioDidattico.origine`` resta disponibile nei dati macchina
        (``V8CASO``) per il verificatore indipendente, ma non viene mai
        inserito nel contenuto visibile HTML/PDF: i nomi dei moduli interni
        non sono informazione didattica.
        """
        elementi = []
        for passaggio in self.passaggi:
            descrizione = (f"<p>{passaggio.descrizione}</p>"
                           if passaggio.descrizione else "")
            elementi.append(f"<li>{descrizione}{passaggio.mathml}</li>")
        return "<ol class='passaggi-v8'>" + "".join(elementi) + "</ol>"


def _user_testo(testo_qualunque: str) -> str:
    return testo_qualunque.replace("*", "⋅")


def _math(*parti: str) -> str:
    return "<math>" + "".join(parti) + "</math>"


def _nodo(nodo: Any) -> str:
    return mml.mathml(nodo)[len("<math>"):-len("</math>")]


def _numero(valore: Fraction | int) -> str:
    return _nodo(Numero(Fraction(valore)))


def _valore_mathml(valore: Any) -> str:
    """MathML di una radice razionale o radicale restituita dal risolutore."""
    try:
        return _numero(Fraction(_testo_radice(valore)))
    except (ValueError, ZeroDivisionError):
        return f"<mtext>{_user_testo(_testo_radice(valore))}</mtext>"


def _variabile(nome: str = "x") -> str:
    return _nodo(Variabile(nome))


def _mo(valore: str) -> str:
    return f"<mo>{valore}</mo>"


def _mi(valore: str) -> str:
    return f"<mi>{valore}</mi>"


def _potenza(base: str, esponente: str) -> str:
    # La base è sempre un gruppo: così una base negativa o frazionaria resta
    # un unico operando della potenza (non −198² ma (−198)²).
    return f"<msup><mrow>{base}</mrow>{esponente}</msup>"


def _parentesi(contenuto: str) -> str:
    """Racchiude un'espressione fra parentesi visibili (anche in caso negativo)."""
    return _mo("(") + contenuto + _mo(")")


def _radice(radicando: str) -> str:
    return f"<msqrt><mrow>{radicando}</mrow></msqrt>"


def _frazione(alto: str, basso: str) -> str:
    # <mfrac> deve avere esattamente due figli: numeratore e denominatore
    # vengono raggruppati, anche quando sono sequenze di simboli.
    return f"<mfrac><mrow>{alto}</mrow><mrow>{basso}</mrow></mfrac>"


def _monomio(coefficientee: Fraction, grado: int, variabile: str = "x") -> Any:
    """AST del monomio ``coefficiente * x^grado``."""
    if coefficientee == 0:
        return Numero(0)
    if grado == 0:
        return Numero(coefficientee)
    base: Any = Variabile(variabile)
    if grado > 1:
        base = Operazione("^", (Variabile(variabile), Numero(grado)))
    if coefficientee == 1:
        return base
    if coefficientee == -1:
        return Operazione("-", (base,), unario=True)
    return Operazione("*", (Numero(coefficientee), base))


def _polinomio(coefficienti: list[Fraction], variabile: str = "x") -> Any:
    """AST di un polinomio dato dai coefficienti dal grado 0 al grado massimo."""
    termini = [_monomio(coefficienti[i], i, variabile)
               for i in range(len(coefficienti)) if coefficienti[i] != 0]
    return somma_termini(termini)


def _testo_coefficiente(valore: Fraction) -> str:
    return str(valore) if valore.denominator != 1 else str(valore.numerator)


def _polinomio_dati(polinomio: Any) -> dict[str, Any]:
    """Coefficienti esatti di un polinomio, serializzati per il verificatore."""
    return {"coefficienti": [_testo_coefficiente(c) for c in polinomio.coefficienti]}


def _valori_condizione(condizioni: tuple[str, ...]) -> list[Fraction]:
    """Estrae i valori vietati dalle condizioni calcolate dal risolutore."""
    valori: list[Fraction] = []
    for condizione in condizioni:
        for parte in re.findall(r"-?\d+\s*/\s*\d+|-?\d+", condizione):
            try:
                valore = Fraction(parte.replace(" ", ""))
            except (ValueError, ZeroDivisionError):
                continue
            if valore not in valori:
                valori.append(valore)
    return valori


def _math_condizioni(condizioni: tuple[str, ...]) -> str:
    valori = _valori_condizione(condizioni)
    if not valori:
        return _math(_mi("x"), _mo("≠"), _mi("∅"))
    parti: list[str] = []
    for indice, valore in enumerate(valori):
        if indice:
            parti.append(_mo(","))
        parti.extend((_mi("x"), _mo("≠"), _numero(valore)))
    return _math(*parti)


def _testo_radice(radice: Any) -> str:
    """Rappresentazione stabile di una radice restituita da ``polix``."""
    if isinstance(radice, tuple) and len(radice) == 2:
        return str(Fraction(int(radice[0]), int(radice[1])))
    if isinstance(radice, Fraction):
        return str(radice)
    if hasattr(radice, "n") and hasattr(radice, "d"):
        segno = getattr(radice, "segno", 1)
        return str(Fraction(int(segno * radice.n), int(radice.d)))
    return str(radice)


def _testo_soluzione_esatta(radice: Any) -> str:
    """Soluzione in notazione ASCII, con radici scritte come ``sqrt(n)``.

    Le parentesi che chiudono il numeratore della frazione non vengono
    consumate: solo il radicando acquista le sue parentesi.
    """
    testo_radice = _testo_radice(radice)
    testo_radice = re.sub(r"(?<![\d/])1(?=√)", "", testo_radice)
    testo_radice = re.sub(r"(\d+)\s*√\s*\(\s*(\d+)\s*\)", r"\1*sqrt(\2)", testo_radice)
    testo_radice = re.sub(r"√\s*\(\s*(\d+)\s*\)", r"sqrt(\1)", testo_radice)
    testo_radice = re.sub(r"(\d+)\s*√\s*(\d+)", r"\1*sqrt(\2)", testo_radice)
    return re.sub(r"√\s*(\d+)", r"sqrt(\1)", testo_radice)


def _verifica_soluzione(eq: equazioni, soluzione: Any) -> bool | None:
    """Verifica esatta della soluzione nell'equazione originaria, se possibile."""
    try:
        valore = Fraction(_testo_radice(soluzione))
    except (ValueError, ZeroDivisionError):
        return None
    parti = []
    for membro in (eq.sinistra.radice, eq.destra.radice):
        sostituito = sostituisci_variabile(membro, "x", Numero(valore))
        parti.append(valore_esatto(sostituito))
    return parti[0] == parti[1]


def _da_passaggi_eq(passaggi: list[Any], origine: str) -> tuple[PassaggioDidattico, ...]:
    return tuple(PassaggioDidattico(
        categoria=getattr(p, "categoria", "algebrica"),
        descrizione=getattr(p, "descrizione", ""),
        mathml=getattr(p, "mathml_dopo", ""),
        testo=getattr(p, "testo_dopo", ""),
        origine=origine,
    ) for p in passaggi)


def protocollo_primo_grado(eq: equazioni) -> Protocollo:
    """Sequenza: sviluppo, riduzione, trasporto, isolamento, risultato.

    Sono supportate anche le equazioni degeneri a coefficiente nullo: in quel
    caso il risultato è un'identità oppure un'impossibilità, sempre calcolata
    dal motore e mai scritta a mano.
    """
    famiglia = eq.famiglia()
    if famiglia not in ("primo_grado", "numerica"):
        raise ValueError(f"protocollo_primo_grado: famiglia {famiglia} non supportata")
    risoluzione = eq.risolvi()
    forma = eq.forma_normale()
    coefficienti = forma.coefficienti("x")
    b = coefficienti[1] if len(coefficienti) > 1 else Fraction(0)
    c = coefficienti[0]
    passaggi = list(_da_passaggi_eq(
        eq.passaggi(Granularita.uno(CATEGORIE)),
        "Motore.equazioni.passaggi"))
    calcoli: dict[str, Any] = {
        "coefficiente_x": _testo_coefficiente(b),
        "termine_noto": _testo_coefficiente(c),
    }

    if b:
        atteso = -c / b
        soluzioni = risoluzione.get("soluzioni") or []
        if len(soluzioni) != 1 or Fraction(_testo_radice(soluzioni[0])) != atteso:
            raise AssertionError(
                f"Soluzione del motore {soluzioni} diversa dal calcolo esatto {atteso}")
        passaggi.append(PassaggioDidattico(
            "algebrica", f"Isolamento dell'incognita: x = {_testo_coefficiente(atteso)}",
            _math(_variabile(), _mo("="), _numero(atteso)),
            f"x = {_testo_coefficiente(atteso)}",
            "Motore.equazioni.forma_normale",
            {"coefficiente_x": str(b), "termine_noto": str(c)},
        ))
        calcoli["soluzione"] = _testo_coefficiente(atteso)
        soluzioni_out = (f"x={_testo_coefficiente(atteso)}",)
    else:
        identita = c == 0
        if risoluzione.get("soluzioni") is not identita:
            raise AssertionError(
                "Risolutore del motore discordante sull'equazione degenere")
        descrizione = ("Identità: l'uguaglianza vale per ogni x" if identita
                       else "Impossibilità: non esiste alcun x che soddisfi l'uguaglianza")
        passaggi.append(PassaggioDidattico(
            "algebrica", descrizione,
            _math(_mi("x"), _mo("∈"), _mi("ℝ") if identita else _mi("∅")),
            descrizione,
            "Motore.equazioni.forma_normale",
            {"coefficiente_x": str(b), "termine_noto": str(c)},
        ))
        calcoli["identita"] = identita
        soluzioni_out = ("identita" if identita else "impossibile",)

    return Protocollo(
        tipo="mat_C", famiglia=famiglia,
        equazione=f"{testo(eq.sinistra.radice)} {eq.operatore} {testo(eq.destra.radice)}",
        passaggi=tuple(passaggi), soluzioni=soluzioni_out,
        risolutore=str(risoluzione.get("risolutore")),
        condizioni=tuple(eq.condizioni), calcoli=calcoli,
    )


def protocollo_secondo_grado(eq: equazioni) -> Protocollo:
    """Sequenza completa con forma normale, a/b/c, Delta e formula."""
    famiglia = eq.famiglia()
    if famiglia != "secondo_grado":
        raise ValueError(f"protocollo_secondo_grado: famiglia {famiglia} non supportata")
    forma = eq.forma_normale()
    coefficienti = forma.coefficienti("x")
    c, b, a = coefficienti[0], coefficienti[1], coefficienti[2]
    if not a:
        raise ValueError("L'equazione non è di secondo grado")
    risoluzione = eq.risolvi()
    delta = b * b - 4 * a * c
    dichiarato = risoluzione.get("discriminante")
    if dichiarato is not None and Fraction(dichiarato) != delta:
        raise AssertionError(
            f"Discriminante del risolutore {dichiarato} diverso da {delta}")
    if delta > 0:
        segno = "Δ &gt; 0: due soluzioni reali distinte"
        segno_testo = "Δ > 0: due soluzioni reali distinte"
    elif delta == 0:
        segno = "Δ = 0: una soluzione reale doppia"
        segno_testo = "Δ = 0: una soluzione reale doppia"
    else:
        segno = "Δ &lt; 0: nessuna soluzione reale"
        segno_testo = "Δ < 0: nessuna soluzione reale"

    passaggi: list[PassaggioDidattico] = []
    normale = somma_termini([_monomio(a, 2), _monomio(b, 1), _monomio(c, 0)])
    passaggi.append(PassaggioDidattico(
        "algebrica", "Riduzione alla forma ax² + bx + c = 0",
        mml.mathml_equazione(normale, "=", Numero(0)),
        f"{_user_testo(espressioni(normale).testo_compatto())} = 0",
        "Motore.forma_normale.FormaNormale.coefficienti",
    ))
    passaggi.append(PassaggioDidattico(
        "calcolo",
        f"Coefficienti: a = {_testo_coefficiente(a)}, b = {_testo_coefficiente(b)}, "
        f"c = {_testo_coefficiente(c)}",
        _math(_mi("a"), _mo("="), _numero(a), _mo(","),
              _mi("b"), _mo("="), _numero(b), _mo(","),
              _mi("c"), _mo("="), _numero(c)),
        f"a = {_testo_coefficiente(a)}, b = {_testo_coefficiente(b)}, "
        f"c = {_testo_coefficiente(c)}",
        "Motore.forma_normale.FormaNormale.coefficienti",
    ))
    passaggi.append(PassaggioDidattico(
        "calcolo", "Discriminante: Δ = b² − 4ac",
        _math(_mi("Δ"), _mo("="),
              _potenza(_parentesi(_numero(b)), _numero(2)), _mo("−"),
              _numero(4), _mo("⋅"), _parentesi(_numero(a)), _mo("⋅"),
              _parentesi(_numero(c))),
        f"Δ = ({_testo_coefficiente(b)})² − 4⋅({_testo_coefficiente(a)})"
        f"⋅({_testo_coefficiente(c)})",
        "Motore.forma_normale.FormaNormale.coefficienti",
    ))
    passaggi.append(PassaggioDidattico(
        "calcolo", f"Calcolo del discriminante: Δ = {_testo_coefficiente(delta)}",
        _math(_mi("Δ"), _mo("="), _potenza(_parentesi(_numero(b)), _numero(2)),
              _mo("−"), _parentesi(_numero(4 * a * c)), _mo("="), _numero(delta)),
        f"Δ = {_testo_coefficiente(b*b)} − {_testo_coefficiente(4*a*c)} = "
        f"{_testo_coefficiente(delta)}",
        "Motore.protocolli.protocollo_secondo_grado",
    ))
    passaggi.append(PassaggioDidattico(
        "calcolo", segno_testo,
        _math(_mi("Δ"), _mo("="), _numero(delta), _mo("⇒"),
              _mi(segno.replace("&gt;", ">").replace("&lt;", "<"))),
        segno_testo,
        "Motore.protocolli.protocollo_secondo_grado",
    ))
    passaggi.append(PassaggioDidattico(
        "algebrica", "Formula risolutiva: x₁,₂ = (−b ± √Δ) / (2a)",
        _math(_msub(_mi("x"), _numero(1)), _mo(","),
              _msub(_mi("x"), _numero(2)), _mo("="),
              _frazione(_mo("−") + _mi("b") + _mo("±") + _radice(_mi("Δ")),
                        _numero(2) + _mi("a"))),
        "x₁,₂ = (−b ± √Δ)/(2a)",
        "Motore.protocolli.protocollo_secondo_grado",
    ))
    passaggi.append(PassaggioDidattico(
        "calcolo",
        f"Sostituzione: x₁,₂ = (−({_testo_coefficiente(b)}) ± "
        f"√{_testo_coefficiente(delta)}) / ({_testo_coefficiente(2*a)})"
        if delta >= 0 else
        f"Sostituzione: Δ = {_testo_coefficiente(delta)} < 0, radice quadrata reale non esistente",
        _math(_mi("x"), _mo("="),
              _frazione(_mo("−") + _parentesi(_numero(b)) + _mo("±")
                        + _radice(_numero(delta)),
                        _numero(2 * a))) if delta >= 0 else
        _math(_mi("Δ"), _mo("="), _numero(delta), _mo("<"), _numero(0)),
        (f"x₁,₂ = (−({_testo_coefficiente(b)}) ± √{_testo_coefficiente(delta)})"
         f"/({_testo_coefficiente(2*a)})" if delta >= 0
         else f"Δ = {_testo_coefficiente(delta)} < 0"),
        "Motore.protocolli.protocollo_secondo_grado",
    ))

    radici = risoluzione.get("soluzioni") or []
    if radici:
        testi_radici = [_testo_radice(r) for r in radici]
        soluzioni = tuple(f"x={_testo_soluzione_esatta(r)}" for r in radici)
        nodi_soluzioni = []
        for indice, radice in enumerate(radici, 1):
            nodi_soluzioni.append(_msub(_mi("x"), _numero(indice)))
            nodi_soluzioni.append(_mo("="))
            nodi_soluzioni.append(_valore_mathml(radice))
            if indice < len(radici):
                nodi_soluzioni.append(_mo(","))
        passaggi.append(PassaggioDidattico(
            "calcolo",
            "Calcolo delle soluzioni: " + ", ".join(
                f"x{i}={v}" for i, v in enumerate(testi_radici, 1)),
            _math(*nodi_soluzioni),
            ", ".join(f"x{i}={v}" for i, v in enumerate(testi_radici, 1)),
            str(risoluzione.get("risolutore")),
        ))
    else:
        soluzioni = ()
        passaggi.append(PassaggioDidattico(
            "calcolo", "Nessuna soluzione reale",
            _math(_mi("x"), _mo("∈"), _mi("∅")),
            "Nessuna soluzione reale",
            str(risoluzione.get("risolutore")),
        ))

    verifiche = {}
    for indice, radice in enumerate(radici, 1):
        esito = _verifica_soluzione(eq, radice)
        if esito is not None:
            verifiche[_testo_radice(radice)] = esito
            if not esito:
                raise AssertionError(f"Radice non verificata: {radice}")
    return Protocollo(
        tipo="mat_E", famiglia=famiglia,
        equazione=f"{testo(eq.sinistra.radice)} {eq.operatore} {testo(eq.destra.radice)}",
        passaggi=tuple(passaggi), soluzioni=soluzioni,
        risolutore=str(risoluzione.get("risolutore")),
        condizioni=tuple(eq.condizioni), verifiche=verifiche,
        calcoli={
            "a": _testo_coefficiente(a), "b": _testo_coefficiente(b),
            "c": _testo_coefficiente(c), "delta": _testo_coefficiente(delta),
            "segno": "positivo" if delta > 0 else "nullo" if delta == 0 else "negativo",
        },
    )


def _msub(base: str, indice: str) -> str:
    return f"<msub>{base}{indice}</msub>"


def protocollo_semplificazione(espr: espressioni | str, modalita: str = "uno",
                               tipo: str = "mat_B") -> Protocollo:
    """Semplificazione effettiva di un'espressione, con i passaggi del motore."""
    oggetto = espr if isinstance(espr, espressioni) else espressioni(str(espr))
    granularita = (Granularita.raggruppati(CATEGORIE) if modalita == "multi"
                   else Granularita.uno(CATEGORIE))
    sequenza = oggetto.semplifica_passaggi(granularita, massimo_passaggi=80)
    if not sequenza:
        raise ValueError("Nessuna semplificazione disponibile per l'espressione")
    passaggi = list(_da_passaggi_eq(
        sequenza, "Motore.espressioni.semplifica_passaggi"))

    try:
        numerico = Fraction(oggetto.risultato())
        finale = _testo_coefficiente(numerico)
        nodo_finale: Any = Numero(numerico)
        famiglia = "numerica"
    except Exception:
        coefficienti = list(oggetto.forma_normale().coefficienti("x"))
        nodo_finale = _polinomio(coefficienti)
        finale = _user_testo(espressioni(nodo_finale).testo_compatto())
        famiglia = "letterale"
    passaggi.append(PassaggioDidattico(
        "algebrica", f"Espressione finale: {finale}",
        _math(_nodo(nodo_finale)), finale,
        "Motore.forma_normale.FormaNormale.coefficienti",
        {"finale": finale},
    ))
    return Protocollo(
        tipo=tipo, famiglia=famiglia,
        equazione=_user_testo(espressioni(oggetto.radice).testo_compatto()),
        passaggi=tuple(passaggi), soluzioni=(finale,),
        risolutore="Motore.espressioni.semplifica_passaggi",
        calcoli={"finale": finale},
    )


def serializza_studio_segno(studio: Any) -> dict[str, Any]:
    """Dati dello studio dei segni prodotti da ``Frazioni.risolutori``."""

    def valore(v: Any) -> str | None:
        if v is None:
            return None
        try:
            return _testo_coefficiente(Fraction(v))
        except (TypeError, ValueError):
            # Estremi quadratici esatti (NumeroQuadratico): rappresentazione
            # ASCII con sqrt(), senza approssimazioni floating point.
            return _testo_soluzione_esatta(v)

    def intervallo(i: Any) -> dict[str, Any]:
        return {
            "inizio": valore(i.inizio), "fine": valore(i.fine),
            "aperto_inizio": bool(i.aperto_inizio),
            "aperto_fine": bool(i.aperto_fine),
            "segno_numeratore": int(i.segno_numeratore),
            "segno_denominatore": int(i.segno_denominatore),
            "segno_frazione": int(i.segno_frazione),
            "soluzione": bool(i.soluzione),
        }

    return {
        "espressione": _user_testo(str(studio.frazione)),
        "operatore": _user_testo(str(studio.operatore)),
        "condizioni": [str(c) for c in studio.condizioni],
        "punti": [valore(p) for p in studio.punti],
        "zeri_numeratore": [valore(z) for z in studio.zeri_numeratore],
        "zeri_denominatore": [valore(z) for z in studio.zeri_denominatore],
        "intervalli": [intervallo(i) for i in studio.intervalli],
        "soluzione": [intervallo(i) for i in studio.soluzione],
        "punti_soluzione": [valore(p) for p in getattr(studio, "punti_soluzione", ())],
        "confronto_numerico": bool(studio.confronto_numerico),
    }


def protocollo_frazionaria(eq: equazioni) -> Protocollo:
    """CE, scomposizione, MCM, moltiplicazione, sviluppo, soluzione, verifica."""
    from Frazioni.polynomial import Polinomio, da_nodo, mcm_strutturato, scomponi
    from Frazioni.risolutori import da_espressione, risolvi_equazione_fratta

    testo_equazione = (f"{testo(eq.sinistra.radice)} {eq.operatore} "
                       f"{testo(eq.destra.radice)}")
    sinistra = da_espressione(eq.sinistra.radice)
    destra = da_espressione(eq.destra.radice)
    if sinistra is None or destra is None:
        raise ValueError("protocollo_frazionaria: espressione non razionale")
    risoluzione = risolvi_equazione_fratta(testo_equazione, eliminare_denominatori=True)
    condizioni = tuple(dict.fromkeys(sinistra.condizioni + destra.condizioni
                                     + risoluzione.condizioni))
    denominatori: list[Any] = []
    visti: set[tuple] = set()
    for membro in (eq.sinistra.radice, eq.destra.radice):
        for _, nodo in iter_nodi(membro):
            if not (isinstance(nodo, Operazione) and nodo.operatore == "/"
                    and not nodo.unario and len(nodo.figli) == 2):
                continue
            polinomio = da_nodo(nodo.figli[1])
            if polinomio is None or polinomio.grado <= 0 or polinomio.chiave in visti:
                continue
            visti.add(polinomio.chiave)
            denominatori.append(polinomio)
    if not denominatori:
        denominatori = [sinistra.denominatore, destra.denominatore]
    struttura = mcm_strutturato(denominatori)

    passaggi: list[PassaggioDidattico] = []
    if condizioni:
        passaggi.append(PassaggioDidattico(
            "algebrica", "Condizioni di esistenza: " + "; ".join(condizioni),
            _math_condizioni(condizioni), "; ".join(condizioni),
            "Frazioni.risolutori.da_espressione.condizioni",
        ))
    scomposizioni = []
    scomposizioni_oggetti = []
    for denominatore in denominatori:
        scomp = scomponi(denominatore)
        scomposizioni_oggetti.append(scomp)
        nodo = scomp.a_nodo()
        scomposizioni.append(
            f"{_user_testo(espressioni(denominatore.a_nodo()).testo_compatto())}"
            f" = {_user_testo(espressioni(nodo).testo_compatto())}")
    passaggi.append(PassaggioDidattico(
        "algebrica", "Scomposizione dei denominatori: " + "; ".join(scomposizioni),
        _math(*[_nodo(denominatore.a_nodo()) + _mo("=") + _nodo(scomponi(denominatore).a_nodo())
                + (_mo(",") if i < len(denominatori) - 1 else "")
                for i, denominatore in enumerate(denominatori)]),
        "; ".join(scomposizioni),
        "Frazioni.polynomial.scomponi",
    ))
    nodo_mcm = struttura.a_nodo()
    passaggi.append(PassaggioDidattico(
        "algebrica", "Minimo comune multiplo: " + _user_testo(espressioni(nodo_mcm).testo_compatto()),
        _math(_mi("MCM"), _mo("="), _nodo(nodo_mcm)),
        "MCM = " + _user_testo(espressioni(nodo_mcm).testo_compatto()),
        "Frazioni.polynomial.mcm_strutturato",
    ))
    fattori_necessari = []
    nodi_fattori = []
    for denominatore in denominatori:
        coefficiente, fattori = struttura.moltiplicatore_per(denominatore)
        parti: list[Any] = ([Numero(coefficiente)] if coefficiente != 1 else [])
        parti.extend(fattore.a_nodo() for fattore in fattori)
        if not parti:
            parti = [Numero(1)]
        nodo_fattore = parti[0] if len(parti) == 1 else Operazione("*", tuple(parti))
        fattori_necessari.append(_user_testo(espressioni(nodo_fattore).testo_compatto()))
        nodi_fattori.append(_nodo(nodo_fattore))
    passaggi.append(PassaggioDidattico(
        "algebrica", "Fattori moltiplicativi necessari: " + ", ".join(fattori_necessari),
        _math(*[nodo + (_mo(",") if i < len(nodi_fattori) - 1 else "")
                for i, nodo in enumerate(nodi_fattori)]),
        ", ".join(fattori_necessari),
        "Frazioni.polynomial.McmStrutturato.moltiplicatore_per",
    ))

    moltiplicata, passaggio_mcm = eq.elimina_denominatori()
    passaggi.append(PassaggioDidattico(
        "eliminazione_denominatori",
        "Moltiplicazione di entrambi i membri per il MCM: "
        + _user_testo(struttura.testo()),
        passaggio_mcm.mathml_dopo, passaggio_mcm.testo_dopo,
        "Motore.equazioni.elimina_denominatori",
    ))

    # I numeratori dopo la moltiplicazione vengono calcolati dal MCM
    # strutturato: qui non si riscrive l'equazione a mano.
    def dopo_mcm(frazione: Any) -> Any:
        coefficiente, fattori = struttura.moltiplicatore_per(frazione.denominatore)
        polinomio = frazione.numeratore.prodotto(Polinomio((coefficiente,)))
        for fattore in fattori:
            polinomio = polinomio.prodotto(fattore)
        return polinomio

    numeratore_sx = dopo_mcm(sinistra)
    numeratore_dx = dopo_mcm(destra)
    intera = equazioni(
        espressioni(numeratore_sx.a_nodo(), condizioni=condizioni),
        espressioni(numeratore_dx.a_nodo(), condizioni=condizioni),
        eq.operatore, condizioni=condizioni,
    )
    passaggi.append(PassaggioDidattico(
        "eliminazione_denominatori",
        "Eliminazione dei denominatori: "
        + _user_testo(espressioni(numeratore_sx.a_nodo()).testo_compatto())
        + f" {eq.operatore} "
        + _user_testo(espressioni(numeratore_dx.a_nodo()).testo_compatto()),
        intera.a_mathml(), intera.passaggi()[0].testo_prima if intera.passaggi()
        else f"{espressioni(numeratore_sx.a_nodo()).testo_compatto()} {eq.operatore} "
        f"{espressioni(numeratore_dx.a_nodo()).testo_compatto()}",
        "Frazioni.polynomial.McmStrutturato.moltiplicatore_per",
    ))
    passaggi.extend(_da_passaggi_eq(
        intera.passaggi(Granularita.uno(CATEGORIE)),
        "Motore.equazioni.passaggi"))

    def _formatta_sol_testo(s: Any) -> str:
        return _testo_coefficiente(s) if isinstance(s, Fraction) else str(s)

    def _formatta_sol_math(s: Any) -> str:
        return _numero(s) if isinstance(s, Fraction) else _nodo(s.a_nodo())

    soluzioni = tuple(f"x={_formatta_sol_testo(s)}" for s in risoluzione.soluzioni)
    if risoluzione.stato in ("identita", "ammissibili"):
        if condizioni:
            testo_soluzioni = "tutti i valori ammissibili: x ∈ ℝ (" + "; ".join(condizioni) + ")"
            soluzioni = ("ammissibili",)
        else:
            testo_soluzioni = "identità: x ∈ ℝ"
            soluzioni = ("identita",)
        passaggi.append(PassaggioDidattico(
            "algebrica", "Risoluzione: " + testo_soluzioni,
            _math(_mi("x"), _mo("∈"), _mi("ℝ")), testo_soluzioni,
            "Frazioni.risolutori.risolvi_equazione_fratta",
        ))
    elif risoluzione.stato == "non_risolvibile":
        testo_soluzioni = "equazione non risolvibile esattamente con i metodi disponibili"
        passaggi.append(PassaggioDidattico(
            "algebrica", "Risoluzione: " + testo_soluzioni,
            _math(_mi("x"), _mo("∈"), _mi("?")), testo_soluzioni,
            "Frazioni.risolutori.risolvi_equazione_fratta",
        ))
    elif soluzioni:
        testo_soluzioni = ", ".join(soluzioni)
        passaggi.append(PassaggioDidattico(
            "algebrica", "Risoluzione dell'equazione intera: " + testo_soluzioni,
            _math(*[item for i, s in enumerate(risoluzione.soluzioni)
                    for item in ((_mo(",") if i else ""), _mi("x"), _mo("="), _formatta_sol_math(s))]),
            testo_soluzioni,
            "Frazioni.risolutori.risolvi_equazione_fratta",
        ))
    else:
        testo_soluzioni = "nessuna soluzione ammissibile"
        passaggi.append(PassaggioDidattico(
            "algebrica", "Risoluzione: " + testo_soluzioni,
            _math(_mi("x"), _mo("∈"), _mi("∅")), testo_soluzioni,
            "Frazioni.risolutori.risolvi_equazione_fratta",
        ))
    verifiche = dict(risoluzione.verifiche)
    escluse = ", ".join(str(s) for s in risoluzione.escluse)
    descrizione_verifica = (
        "Verifica rispetto alle condizioni di esistenza: "
        + "; ".join(f"x={s}: {'ammessa' if ok else 'esclusa'}"
                    for s, ok in verifiche.items())
        + (f"; escluse: {escluse}" if escluse else ""))
    passaggi.append(PassaggioDidattico(
        "algebrica", descrizione_verifica,
        _math_condizioni(condizioni), descrizione_verifica,
        "Frazioni.risolutori.risolvi_equazione_fratta.verifiche",
    ))
    def fattori_struttura(struttura_da_leggere: Any) -> list[dict[str, Any]]:
        return [
            {**_polinomio_dati(fattore), "molteplicita": molteplicita}
            for fattore, molteplicita in struttura_da_leggere.fattori
        ]

    calcoli: dict[str, Any] = {
        "denominatori": [_polinomio_dati(d) for d in denominatori],
        "scomposizioni": [
            {
                "coefficiente": _testo_coefficiente(scomp.coefficiente),
                "fattori": fattori_struttura(scomp),
            }
            for scomp in scomposizioni_oggetti
        ],
        "mcm": {
            "coefficiente": _testo_coefficiente(struttura.coefficiente),
            "fattori": fattori_struttura(struttura),
        },
        "moltiplicatori": [
            {
                "coefficiente": _testo_coefficiente(coefficiente),
                "fattori": [_polinomio_dati(f) for f in fattori],
            }
            for denominatore in denominatori
            for coefficiente, fattori in [struttura.moltiplicatore_per(denominatore)]
        ],
        "soluzioni": [_formatta_sol_testo(s) for s in risoluzione.soluzioni],
    }
    return Protocollo(
        tipo="mat_R", famiglia="fratta", equazione=testo_equazione,
        passaggi=tuple(passaggi), soluzioni=soluzioni,
        risolutore="Frazioni.risolutori.risolvi_equazione_fratta",
        condizioni=condizioni, verifiche=verifiche, calcoli=calcoli,
    )
