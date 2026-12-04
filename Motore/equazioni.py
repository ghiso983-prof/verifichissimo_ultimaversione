"""Classe generale ``equazioni`` del motore simbolico V7.

Due espressioni separate da un operatore relazionale. La classe riutilizza
``espressioni`` per ogni membro, registra i passaggi, conserva le condizioni
di esistenza e gestisce l'inversione del verso nelle disequazioni.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable

from . import mathml as mml
from .espressioni import espressioni
from .forma_normale import FormaNormale
from .nodi import (
    Funzione, Gruppo, Numero, Operazione, Variabile, coefficiente_e_lettera,
    contiene_variabile, iter_nodi, somma_termini, termini_somma, testo,
    valore_esatto,
)
from .trasformazioni import CATEGORIE, Granularita, esegui_un_passaggio

OPERATORI = ("=", ">", "<", "≥", "≤")
INVERSIONE = {">": "<", "<": ">", "≥": "≤", "≤": "≥", "=": "="}
_SPLIT_RE = re.compile(r"(=|≥|≤|>|<)")


@dataclass
class PassaggioEquazione:
    indice: int
    prima_sx: Any
    prima_dx: Any
    dopo_sx: Any
    dopo_dx: Any
    operatore: str
    descrizione: str
    categoria: str
    elementi: tuple[str, ...] = ()
    annotazioni_sx: dict[tuple[int, ...], str] = field(default_factory=dict)
    annotazioni_dx: dict[tuple[int, ...], str] = field(default_factory=dict)
    condizioni: tuple[str, ...] = ()
    verso_invertito: bool = False
    mathml_prima: str = ""
    mathml_dopo: str = ""
    testo_prima: str = ""
    testo_dopo: str = ""

    @property
    def operatore_dopo(self) -> str:
        return INVERSIONE[self.operatore] if self.verso_invertito else self.operatore


def _nega(nodo: Any) -> Any:
    """Cambia segno assorbendolo nei numeri, senza introdurre doppi segni.

    Un termine spostato da un membro all'altro deve comparire con il segno
    già applicato (per esempio ``-6``, non ``-(6)`` e non ``--6``).  La
    trasformazione è puramente di notazione: il valore del nodo resta
    esattamente lo stesso.
    """
    if isinstance(nodo, Numero):
        return Numero(-nodo.valore)
    if isinstance(nodo, Operazione) and nodo.unario and nodo.operatore == "-":
        return nodo.figli[0]
    if (isinstance(nodo, Operazione) and not nodo.unario
            and nodo.operatore == "*"):
        figli = list(nodo.figli)
        for indice, figlio in enumerate(figli):
            if isinstance(figlio, Numero):
                figli[indice] = Numero(-figlio.valore)
                return Operazione("*", tuple(figli))
    return Operazione("-", (nodo,), unario=True)


def _moltiplica(nodo: Any, coefficiente: Fraction) -> Any:
    if coefficiente == 1:
        return nodo
    if coefficiente == -1:
        return _nega(nodo)
    return Operazione("*", (Numero(coefficiente), nodo))


def _variabili(nodo: Any) -> set[str]:
    return {n.nome for _, n in iter_nodi(nodo) if isinstance(n, Variabile)}


def _dividi_per_coefficiente(nodo: Any, coefficiente: Fraction) -> Any:
    if coefficiente == 1:
        return nodo
    if isinstance(nodo, Numero):
        return Numero(nodo.valore / coefficiente)
    if isinstance(nodo, Gruppo):
        return Gruppo(_dividi_per_coefficiente(nodo.nodo, coefficiente), nodo.esplicito)
    if isinstance(nodo, Operazione) and nodo.unario and nodo.operatore == "-":
        return _dividi_per_coefficiente(nodo.figli[0], -coefficiente)
    if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "+":
        return somma_termini([_dividi_per_coefficiente(t, coefficiente) for t in nodo.figli])
    if isinstance(nodo, Operazione) and not nodo.unario and nodo.operatore == "*":
        from .nodi import coefficiente_e_lettera, rimuovi_coefficiente, termina_con_coefficiente
        coeff, _ = coefficiente_e_lettera(nodo)
        base = rimuovi_coefficiente(nodo)
        return termina_con_coefficiente(coeff / coefficiente, base)
    return Operazione("/", (nodo, Numero(coefficiente)))


class equazioni:
    """Equazione o disequazione tra due espressioni strutturate."""

    def __init__(self, sinistra: Any, destra: Any, operatore: str = "=",
                 *, condizioni: Iterable[str] = (),
                 definizioni: dict[str, Any] | None = None):
        if operatore not in OPERATORI:
            raise ValueError(f"Operatore relazionale non supportato: {operatore}")
        if isinstance(sinistra, espressioni):
            sx = espressioni(sinistra)
        else:
            sx = espressioni(sinistra)
        if isinstance(destra, espressioni):
            dx = espressioni(destra)
        else:
            dx = espressioni(destra)
        sx.definizioni.update(definizioni or {})
        dx.definizioni.update(definizioni or {})
        self.sinistra = sx
        self.destra = dx
        self.operatore = operatore
        self.condizioni = tuple(condizioni)

    @classmethod
    def da_testo(cls, testo_equazione: str, *, condizioni: Iterable[str] = ()) -> "equazioni":
        parti = [p for p in _SPLIT_RE.split(testo_equazione) if p != ""]
        if len(parti) != 3:
            raise ValueError(f"Equazione non valida: {testo_equazione!r}")
        sinistra, operatore, destra = parti
        return cls(sinistra.strip(), destra.strip(), operatore, condizioni=condizioni)

    def clone(self) -> "equazioni":
        return equazioni(self.sinistra.clone(), self.destra.clone(), self.operatore,
                         condizioni=self.condizioni)

    def __str__(self) -> str:
        return f"{testo(self.sinistra.radice)} {self.operatore} {testo(self.destra.radice)}"

    def __repr__(self) -> str:
        return f"equazioni({str(self)!r})"

    def a_mathml(self, annotazioni_sx: dict | None = None,
                 annotazioni_dx: dict | None = None) -> str:
        return mml.mathml_equazione(self.sinistra.radice, self.operatore,
                                    self.destra.radice, annotazioni_sx, annotazioni_dx)

    def elementi(self) -> dict[str, list[str]]:
        return {
            "sinistra": [testo(t) for t in termini_somma(self.sinistra.radice)],
            "destra": [testo(t) for t in termini_somma(self.destra.radice)],
        }

    # ------------------------------------------------------------------
    # Trasformazioni
    # ------------------------------------------------------------------

    def _passaggio_da_stato(self, prima_sx: Any, prima_dx: Any, dopo_sx: Any, dopo_dx: Any,
                            operatore: str, descrizione: str, categoria: str,
                            annotazioni_sx: dict | None = None,
                            annotazioni_dx: dict | None = None,
                            verso_invertito: bool = False,
                            elementi: tuple[str, ...] = ()) -> PassaggioEquazione:
        return PassaggioEquazione(
            indice=0,
            prima_sx=prima_sx, prima_dx=prima_dx, dopo_sx=dopo_sx, dopo_dx=dopo_dx,
            operatore=operatore, descrizione=descrizione, categoria=categoria,
            elementi=elementi,
            annotazioni_sx=annotazioni_sx or {}, annotazioni_dx=annotazioni_dx or {},
            condizioni=self.condizioni, verso_invertito=verso_invertito,
            mathml_prima=mml.mathml_equazione(prima_sx, operatore, prima_dx,
                                              annotazioni_sx, annotazioni_dx),
            mathml_dopo=mml.mathml_equazione(
                dopo_sx, INVERSIONE[operatore] if verso_invertito else operatore, dopo_dx),
            testo_prima=f"{testo(prima_sx)} {operatore} {testo(prima_dx)}",
            testo_dopo=(f"{testo(dopo_sx)} "
                        f"{INVERSIONE[operatore] if verso_invertito else operatore} "
                        f"{testo(dopo_dx)}"),
        )

    def cancella_comuni(self, granularita: Granularita | None = None
                        ) -> tuple["equazioni", list[PassaggioEquazione]]:
        """Cancella termini uguali presenti in entrambi i membri."""
        granularita = granularita or Granularita.raggruppati(("cancellazione",))
        corrente = self.clone()
        passaggi: list[PassaggioEquazione] = []
        sx = list(termini_somma(corrente.sinistra.radice))
        dx = list(termini_somma(corrente.destra.radice))
        coppie: list[tuple[int, int]] = []
        for i, termine_sx in enumerate(sx):
            for j, termine_dx in enumerate(dx):
                try:
                    c_sx, k_sx = coefficiente_e_lettera(termine_sx)
                    c_dx, k_dx = coefficiente_e_lettera(termine_dx)
                except (ValueError, ZeroDivisionError):
                    continue
                if k_sx == k_dx and c_sx == c_dx and c_sx != 0:
                    coppie.append((i, j))
        if not coppie:
            return corrente, passaggi
        indici_sx = {i for i, _ in coppie}
        indici_dx = {j for _, j in coppie}
        nuovo_sx = somma_termini([t for i, t in enumerate(sx) if i not in indici_sx])
        nuovo_dx = somma_termini([t for j, t in enumerate(dx) if j not in indici_dx])
        annotazioni_sx = {(i,): mml.ANN_BARRATO for i in indici_sx}
        annotazioni_dx = {(j,): mml.ANN_BARRATO for j in indici_dx}
        descrizione = "Cancellazione dei termini uguali nei due membri: " + ", ".join(
            testo(sx[i]) for i, _ in coppie
        )
        passaggi.append(self._passaggio_da_stato(
            corrente.sinistra.radice, corrente.destra.radice, nuovo_sx, nuovo_dx,
            corrente.operatore, descrizione, "cancellazione", annotazioni_sx, annotazioni_dx,
            elementi=tuple(testo(sx[i]) for i, _ in coppie),
        ))
        corrente.sinistra = espressioni(nuovo_sx, condizioni=self.condizioni)
        corrente.destra = espressioni(nuovo_dx, condizioni=self.condizioni)
        return corrente, passaggi

    def sposta_termine(self, termine: Any, verso: str = "sinistra") -> tuple["equazioni", PassaggioEquazione]:
        """Sposta un termine da un membro all'altro cambiandone il segno."""
        if verso not in ("sinistra", "destra"):
            raise ValueError("verso deve essere 'sinistra' o 'destra'")
        corrente = self.clone()
        bersaglio = termine if not isinstance(termine, str) else None
        if bersaglio is None:
            lista = (termini_somma(corrente.sinistra.radice) if verso == "destra"
                     else termini_somma(corrente.destra.radice))
            trovato = next((t for t in lista if testo(t) == termine), None)
            if trovato is None:
                raise ValueError(f"Termine non trovato: {termine}")
            bersaglio = trovato
        if verso == "sinistra":
            sx = termini_somma(corrente.sinistra.radice)
            dx = [t for t in termini_somma(corrente.destra.radice) if testo(t) != testo(bersaglio)]
            nuovo_sx = somma_termini(sx + [_nega(bersaglio)])
            nuovo_dx = somma_termini(dx)
        else:
            sx = [t for t in termini_somma(corrente.sinistra.radice) if testo(t) != testo(bersaglio)]
            dx = termini_somma(corrente.destra.radice)
            nuovo_sx = somma_termini(sx)
            nuovo_dx = somma_termini(dx + [_nega(bersaglio)])
        passaggio = self._passaggio_da_stato(
            corrente.sinistra.radice, corrente.destra.radice, nuovo_sx, nuovo_dx,
            corrente.operatore, f"Trasferimento di {testo(bersaglio)} a {verso} con cambio di segno",
            "algebrica", elementi=(testo(bersaglio),),
        )
        corrente.sinistra = espressioni(nuovo_sx, condizioni=self.condizioni)
        corrente.destra = espressioni(nuovo_dx, condizioni=self.condizioni)
        return corrente, passaggio

    def applica_a_entrambi(self, operatore: str, valore: Any) -> tuple["equazioni", PassaggioEquazione]:
        """Applica la stessa operazione a entrambi i membri."""
        corrente = self.clone()
        numero = Numero(Fraction(valore)) if not isinstance(valore, Numero) else valore
        se = Operazione(operatore, (corrente.sinistra.radice, numero))
        sd = Operazione(operatore, (corrente.destra.radice, numero))
        invertito = False
        if operatore in ("*", "/") and numero.valore < 0 and self.operatore in ("<", ">", "≤", "≥"):
            invertito = True
        passaggio = self._passaggio_da_stato(
            corrente.sinistra.radice, corrente.destra.radice, se, sd, corrente.operatore,
            f"Applicazione della stessa operazione ({operatore} {numero.valore}) a entrambi i membri"
            + (" con inversione del verso" if invertito else ""),
            "algebrica", verso_invertito=invertito,
            elementi=(f"{operatore} {numero.valore}",),
        )
        corrente.sinistra = espressioni(se, condizioni=self.condizioni)
        corrente.destra = espressioni(sd, condizioni=self.condizioni)
        if invertito:
            corrente.operatore = INVERSIONE[corrente.operatore]
        return corrente, passaggio

    def elimina_denominatori(self, variabile: str = "x"
                             ) -> tuple["equazioni", PassaggioEquazione]:
        """Elimina i denominatori su richiesta esplicita della libreria.

        Non viene mai richiamata automaticamente da ``passaggi()`` né da
        ``risolvi()``. Le condizioni di esistenza originarie sono conservate
        e il passaggio entra nella storia delle trasformazioni.
        """
        from Frazioni.risolutori import da_espressione
        from Frazioni.polynomial import da_nodo, mcm_strutturato

        sinistra = da_espressione(self.sinistra.radice, variabile)
        destra = da_espressione(self.destra.radice, variabile)
        if sinistra is None or destra is None:
            raise ValueError("Eliminazione denominatori non supportata per questa famiglia")
        # Il MCM va calcolato sui denominatori effettivamente scritti: usare i
        # denominatori delle frazioni già sommate moltiplicherebbe i fattori
        # comuni invece di prenderne la massima molteplicità.
        denominatori: list[Any] = []
        visti: set[tuple] = set()
        for membro in (self.sinistra.radice, self.destra.radice):
            for _, nodo in iter_nodi(membro):
                if not (isinstance(nodo, Operazione) and nodo.operatore == "/"
                        and not nodo.unario and len(nodo.figli) == 2):
                    continue
                polinomio = da_nodo(nodo.figli[1], variabile)
                if polinomio is None or polinomio.grado <= 0:
                    continue
                if polinomio.chiave not in visti:
                    visti.add(polinomio.chiave)
                    denominatori.append(polinomio)
        if not denominatori:
            denominatori = [sinistra.denominatore, destra.denominatore]
        struttura = mcm_strutturato(denominatori)
        fattore = struttura.a_polinomio().a_nodo()
        nuovo_sx = Operazione("*", (self.sinistra.radice, fattore))
        nuovo_dx = Operazione("*", (self.destra.radice, fattore))
        condizioni = tuple(dict.fromkeys(
            self.condizioni + sinistra.condizioni + destra.condizioni
        ))
        passaggio = self._passaggio_da_stato(
            self.sinistra.radice, self.destra.radice, nuovo_sx, nuovo_dx,
            self.operatore,
            struttura.testo(),
            "eliminazione_denominatori",
            elementi=(struttura.testo(),),
        )
        passaggio.condizioni = condizioni
        corrente = equazioni(
            espressioni(nuovo_sx, condizioni=condizioni),
            espressioni(nuovo_dx, condizioni=condizioni),
            self.operatore, condizioni=condizioni,
        )
        return corrente, passaggio

    def passaggi(self, granularita: Granularita | None = None,
                 massimo_passaggi: int = 40) -> list[PassaggioEquazione]:
        """Sequenza completa dei passaggi, con granularità configurabile."""
        granularita = granularita or Granularita.uno(CATEGORIE)
        sx = self.sinistra.radice
        dx = self.destra.radice
        operatore = self.operatore
        passaggi: list[PassaggioEquazione] = []
        visti: set[tuple[str, str, str]] = set()
        for _ in range(massimo_passaggi):
            stato = (testo(sx), operatore, testo(dx))
            if stato in visti:
                break
            visti.add(stato)
            # 1) Semplificazioni interne ai singoli membri.
            passo_lato = None
            for nome, nodo in (("sinistra", sx), ("destra", dx)):
                passo_lato = esegui_un_passaggio(
                    nodo, granularita, granularita.categorie, self.condizioni,
                )
                if passo_lato is None:
                    continue
                annotazioni_sx = passo_lato.annotazioni if nome == "sinistra" else {}
                annotazioni_dx = passo_lato.annotazioni if nome == "destra" else {}
                nuovo_sx = passo_lato.dopo if nome == "sinistra" else sx
                nuovo_dx = passo_lato.dopo if nome == "destra" else dx
                passaggi.append(self._passaggio_da_stato(
                    sx, dx, nuovo_sx, nuovo_dx, operatore, passo_lato.descrizione,
                    passo_lato.categoria, annotazioni_sx, annotazioni_dx,
                    elementi=passo_lato.elementi,
                ))
                sx, dx = nuovo_sx, nuovo_dx
                break
            if passo_lato is not None:
                continue
            # 2) Cancellazione tra membri.
                # (gestita sotto, dopo aver aggiornato i riferimenti locali)
            terminisx = termini_somma(sx)
            terminidx = termini_somma(dx)
            coppia = None
            for i, tsx in enumerate(terminisx):
                for j, tdx in enumerate(terminidx):
                    try:
                        csx, ksx = coefficiente_e_lettera(tsx)
                        cdx, kdx = coefficiente_e_lettera(tdx)
                    except (ValueError, ZeroDivisionError):
                        continue
                    if ksx == kdx and csx == cdx and csx != 0:
                        coppia = (i, j, tsx)
                        break
                if coppia:
                    break
            if coppia:
                i, j, tsx = coppia
                nuovo_sx = somma_termini([t for k, t in enumerate(terminisx) if k != i])
                nuovo_dx = somma_termini([t for k, t in enumerate(terminidx) if k != j])
                passaggi.append(self._passaggio_da_stato(
                    sx, dx, nuovo_sx, nuovo_dx, operatore,
                    f"Cancellazione di {testo(tsx)} nei due membri", "cancellazione",
                    {(i,): mml.ANN_BARRATO}, {(j,): mml.ANN_BARRATO},
                    elementi=(testo(tsx),),
                ))
                sx, dx = nuovo_sx, nuovo_dx
                continue
            # 3) Trasferimento dei termini con la variabile a sinistra.
            variabili_sx = _variabili(sx)
            variabili_dx = _variabili(dx)
            comuni = variabili_sx | variabili_dx
            if comuni and variabili_dx:
                variabile = sorted(comuni)[0]
                nuovi_sx = [t for t in terminisx if contiene_variabile(t, variabile)]
                nuovi_sx += [_nega(t) for t in terminidx if contiene_variabile(t, variabile)]
                nuovi_dx = [t for t in terminidx if not contiene_variabile(t, variabile)]
                nuovi_dx += [_nega(t) for t in terminisx if not contiene_variabile(t, variabile)]
                nuovo_sx = somma_termini(nuovi_sx)
                nuovo_dx = somma_termini(nuovi_dx)
                if testo(nuovo_sx) != testo(sx) or testo(nuovo_dx) != testo(dx):
                    passaggi.append(self._passaggio_da_stato(
                        sx, dx, nuovo_sx, nuovo_dx, operatore,
                        f"Trasferimento dei termini in {variabile} a sinistra con cambio di segno",
                        "algebrica",
                        elementi=tuple(testo(t) for t in terminisx + terminidx
                                       if contiene_variabile(t, variabile)),
                    ))
                    sx, dx = nuovo_sx, nuovo_dx
                    continue
            # 4) Divisione per il coefficiente della variabile.
            coefficiente = None
            variabile_unica = sorted(comuni)[0] if len(comuni) == 1 else None
            if variabile_unica:
                for termine in termini_somma(sx):
                    if contiene_variabile(termine, variabile_unica):
                        coeff, lettera = coefficiente_e_lettera(termine)
                        if lettera == ("prodotto", (("var", variabile_unica),)) \
                                or lettera == ("var", variabile_unica):
                            coefficiente = coeff
                        break
            if coefficiente is not None and coefficiente not in (0, 1):
                nuovo_sx = _dividi_per_coefficiente(sx, coefficiente)
                nuovo_dx = _dividi_per_coefficiente(dx, coefficiente)
                invertito = coefficiente < 0 and operatore in ("<", ">", "≤", "≥")
                passaggi.append(self._passaggio_da_stato(
                    sx, dx, nuovo_sx, nuovo_dx, operatore,
                    f"Divisione di entrambi i membri per {coefficiente}"
                    + (" con inversione del verso" if invertito else ""),
                    "algebrica", verso_invertito=invertito,
                    elementi=(f"coefficiente {coefficiente}",),
                ))
                if invertito:
                    operatore = INVERSIONE[operatore]
                sx, dx = nuovo_sx, nuovo_dx
                continue
            break
        for i, passaggio in enumerate(passaggi, 1):
            passaggio.indice = i
        return passaggi

    # ------------------------------------------------------------------
    # Riconoscimento e risolutori
    # ------------------------------------------------------------------

    def forma_normale(self) -> FormaNormale:
        """Restituisce ``sinistra - destra`` già ridotta e con i simili sommati."""
        return self.sinistra.forma_normale().sottrai(self.destra.forma_normale())

    def _funzioni_con_variabile(self, variabile: str = "x") -> list[Funzione]:
        trovate: list[Funzione] = []
        for radice in (self.sinistra.radice, self.destra.radice):
            for _, nodo in iter_nodi(radice):
                if isinstance(nodo, Funzione) and contiene_variabile(nodo, variabile):
                    trovate.append(nodo)
        return trovate

    def famiglia(self) -> str:
        forma = self.forma_normale()

        variabili = sorted(_variabili(self.sinistra.radice) | _variabili(self.destra.radice))
        if len(variabili) > 1:
            return "generica"
        variabile = variabili[0] if variabili else "x"

        differenza = Operazione("-", (self.sinistra.radice, self.destra.radice))
        for _, nodo in iter_nodi(differenza):
            if (isinstance(nodo, Operazione) and nodo.operatore == "/"
                    and not nodo.unario and len(nodo.figli) == 2
                    and contiene_variabile(nodo.figli[1], variabile)):
                return "fratta"

        if forma.is_zero:
            return "numerica"

        funzioni = self._funzioni_con_variabile(variabile)
        if funzioni or forma.contiene_funzioni_variabili(variabile):
            nomi = {funzione.nome.lower() for funzione in funzioni}
            if nomi & {"sen", "cos", "tan"}:
                return "goniometrica"
            return "generica"

        classe = forma.classifica(variabile)
        if classe == "secondo_grado":
            return "secondo_grado"
        if classe == "primo_grado":
            return "primo_grado"
        if classe in ("costante", "identita"):
            return "numerica"
        return "generica"

    def risolvi(self) -> dict[str, Any]:
        """Indirizza verso un risolutore noto; non pretende di risolvere tutto."""
        famiglia = self.famiglia()
        risultato: dict[str, Any] = {
            "famiglia": famiglia,
            "operatore": self.operatore,
            "condizioni": list(self.condizioni),
            "risolutore": None,
            "soluzioni": None,
            "passaggi": [p.testo_dopo for p in self.passaggi()],
        }
        if famiglia == "fratta":
            from Frazioni.risolutori import (
                NumeroQuadratico, risolvi_equazione_fratta, studia_segno,
            )
            testo_originario = (f"{testo(self.sinistra.radice)} {self.operatore} "
                                f"{testo(self.destra.radice)}")
            if self.operatore == "=":
                esito = risolvi_equazione_fratta(testo_originario)
                soluzioni = [
                    (s.numerator, s.denominator) if isinstance(s, Fraction) else str(s)
                    for s in esito.soluzioni
                ]
                risultato.update(
                    risolutore="Frazioni.risolvi_equazione_fratta",
                    stato=esito.stato, soluzioni=soluzioni,
                    escluse=[(s.numerator, s.denominator) for s in esito.escluse],
                    condizioni=list(dict.fromkeys(self.condizioni + esito.condizioni)),
                    verifiche=esito.verifiche,
                    mcm_denominatori=esito.mcm_denominatori,
                    note=list(esito.note),
                )
            else:
                differenza = f"({testo(self.sinistra.radice)})-({testo(self.destra.radice)})"
                studio = studia_segno(differenza, self.operatore)

                # Convenzione gia' usata dal ramo '=': razionali come coppie
                # (numeratore, denominatore), irrazionali esatti come testo.
                def estremo(v: Any) -> Any:
                    if v is None:
                        return None
                    if isinstance(v, Fraction):
                        return (v.numerator, v.denominator)
                    if isinstance(v, NumeroQuadratico):
                        return str(v)
                    return v

                intervalli = [{
                    "inizio": estremo(i.inizio),
                    "fine": estremo(i.fine),
                    "aperto_inizio": i.aperto_inizio, "aperto_fine": i.aperto_fine,
                    "segno": i.segno_frazione,
                } for i in studio.soluzione]
                risultato.update(
                    risolutore="Frazioni.studia_segno", stato="intervalli",
                    soluzioni=intervalli,
                    condizioni=list(dict.fromkeys(self.condizioni + studio.condizioni)),
                    punti_critici=[estremo(p) for p in studio.punti],
                    zeri_numeratore=[estremo(z) for z in studio.zeri_numeratore],
                    zeri_denominatore=[estremo(z) for z in studio.zeri_denominatore],
                    note=list(studio.note),
                )
            return risultato
        if famiglia == "numerica":
            # La forma normale risolve anche 0*x=0 e 0*x=1, dove la
            # semplificazione dell'AST lascia comunque un prodotto per zero.
            forma = self.forma_normale()
            termini = forma.termini
            if not termini or all(chiave == ("costante",) for chiave in termini):
                differenza = sum(termini.values(), Fraction(0))
                verifiche = {
                    "=": differenza == 0, ">": differenza > 0,
                    "<": differenza < 0, "≥": differenza >= 0,
                    "≤": differenza <= 0,
                }
                risultato.update(
                    risolutore="valutazione_esatta", soluzioni=verifiche[self.operatore],
                )
                return risultato
            try:
                sinistra_val = self.sinistra.semplifica_completa().valore_esatto()
                destra_val = self.destra.semplifica_completa().valore_esatto()
                verifiche = {"=": sinistra_val == destra_val, ">": sinistra_val > destra_val,
                             "<": sinistra_val < destra_val, "≥": sinistra_val >= destra_val,
                             "≤": sinistra_val <= destra_val}
                risultato.update(risolutore="valutazione_esatta", soluzioni=verifiche[self.operatore])
            except (ValueError, ZeroDivisionError):
                pass
            return risultato
        if famiglia in ("primo_grado", "secondo_grado"):
            # Si privilegia il risolutore già presente nella libreria.
            try:
                from metodi import polix
                espressione_polinomiale = f"({testo(self.sinistra.radice)})-({testo(self.destra.radice)})"
                polinomio = polix.parse(espressione_polinomiale)
                radici = polinomio.radici_reali()
                soluzioni: list[Any] = []
                for radice in radici:
                    if isinstance(radice, Fraction):
                        soluzioni.append((radice.numerator, radice.denominator))
                    elif isinstance(radice, str):
                        soluzioni.append(radice)
                    elif hasattr(radice, "n") and hasattr(radice, "d"):
                        segno = getattr(radice, "segno", 1)
                        soluzioni.append((segno * radice.n, radice.d))
                if soluzioni:
                    risultato.update(
                        risolutore="metodi.polix.radici_reali",
                        soluzioni=soluzioni,
                    )
                    return risultato
            except Exception:
                pass
            # Fallback esatto del motore, senza numeri approssimati.
            try:
                coefficienti = self.forma_normale().coefficienti()
                a = coefficienti[2] if len(coefficienti) > 2 else Fraction(0)
                b = coefficienti[1] if len(coefficienti) > 1 else Fraction(0)
                c = coefficienti[0] if coefficienti else Fraction(0)
                if famiglia == "primo_grado" and b != 0:
                    soluzione = -c / b
                    risultato.update(
                        risolutore="motore.lineare_esatto",
                        soluzioni=[(soluzione.numerator, soluzione.denominator)],
                    )
                elif famiglia == "secondo_grado" and a != 0:
                    import math
                    discriminante = b * b - 4 * a * c
                    if discriminante < 0:
                        soluzioni = []
                    else:
                        radice_intera = math.isqrt(discriminante.numerator)
                        esatto = radice_intera * radice_intera == discriminante.numerator \
                            and discriminante.denominator == 1
                        if esatto:
                            rad = Fraction(radice_intera)
                            coppie = [(-b + rad) / (2 * a), (-b - rad) / (2 * a)]
                            soluzioni = [(s.numerator, s.denominator) for s in coppie]
                        else:
                            soluzioni = [f"(-{b} + √({discriminante}))/({2 * a})",
                                         f"(-{b} - √({discriminante}))/({2 * a})"]
                    risultato.update(
                        risolutore="motore.quadratico_esatto",
                        discriminante=discriminante, soluzioni=soluzioni,
                    )
            except Exception:
                pass
        if famiglia in ("goniometrica", "generica"):
            risultato["nota"] = "Rappresentata e trasformata: nessun risolutore specifico richiesto."
        return risultato
