"""Classe generale ``espressioni`` del motore simbolico V7.

Rappresenta espressioni matematiche arbitrarie con un AST ricorsivo e
fornisce le quattro categorie di trasformazioni con granularità configurabile.
L'istanza originale non viene mai modificata dalle trasformazioni.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math
import random
from typing import Any, Iterable

from . import mathml as mml
from .nodi import (
    DefinizioneFunzione, Funzione, Gruppo, Numero, Operazione, Variabile, chiave,
    coefficiente_e_lettera, contiene_variabile, iter_nodi, nodo_in, profondita,
    sostituisci, sostituisci_variabile, termini_somma, testo, valore_esatto,
)
from .forma_normale import FormaNormale, monomio_x
from .parser import parse
from .trasformazioni import (
    CATEGORIE, Granularita, Passaggio, esegui_un_passaggio, trova_semplificazioni,
)


# ---------------------------------------------------------------------------
# Generatore ricorsivo di espressioni a livelli (istruzioni.txt, PARTE A)
#
# Le funzioni qui sotto sono ausiliarie private della classe ``espressioni``:
# costruiscono nodi dell'AST già usato dal motore, senza introdurre un
# generatore parallelo né riscrivere il calcolo esatto.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LivelloGenerato:
    """Una singola fase della generazione, conservata in forma immutabile."""

    indice: int
    espressione: "espressioni"
    descrizione: str
    valore: Fraction


@dataclass(frozen=True)
class GenerazioneRicorsiva:
    """Risultato completo e riproducibile di ``genera_livelli``."""

    valore_iniziale: Fraction
    parametri: dict[str, Any]
    seed: int | None
    livelli: tuple[LivelloGenerato, ...]

    @property
    def finale(self) -> "espressioni":
        return self.livelli[-1].espressione

    def sequenza(self, *, simbolo_prodotto: str = "⋅") -> list[str]:
        """Testo compatto di ogni livello, dall'obiettivo all'espressione finale."""
        return [livello.espressione.testo_compatto(simbolo_prodotto=simbolo_prodotto)
                for livello in self.livelli]


def _ast_somma(termini: list[int]) -> Any:
    """Somma algebrica di interi, con sottrazioni per i termini negativi."""
    corrente = Numero(Fraction(termini[0]))
    for valore in termini[1:]:
        f = Fraction(valore)
        if f < 0:
            corrente = Operazione("-", (corrente, Numero(-f)))
        elif f > 0:
            corrente = Operazione("+", (corrente, Numero(f)))
    return corrente


def _ast_prodotto(fattori: list[int]) -> Any:
    """Prodotto di interi, con segno già incorporato nei nodi numero."""
    corrente = Numero(Fraction(fattori[0]))
    for valore in fattori[1:]:
        corrente = Operazione("*", (corrente, Numero(Fraction(valore))))
    return corrente


def _intervallo_termini(valore: int, limite: int,
                        minimo: int, massimo: int) -> tuple[int, int] | None:
    """Numero minimo di termini necessari per rappresentare ``valore``."""
    if limite < 1 or minimo < 1 or massimo < minimo:
        return None
    necessari = max(1, math.ceil(abs(int(valore)) / limite))
    inferiore = max(minimo, necessari)
    return (inferiore, massimo) if inferiore <= massimo else None


def _somma_casuale(valore: int, numero_termini: int, limite: int,
                   rng: random.Random, evita_zeri: bool = True) -> list[int] | None:
    """Costruisce ``numero_termini`` interi in [-M, M] con somma esatta.

    A ogni passaggio il residuo viene ristretto usando il numero di termini
    ancora disponibili, così l'estrazione è sempre matematicamente fattibile.
    """
    if numero_termini < 2 or limite < 1:
        return None
    for evita in ((True, False) if evita_zeri else (False,)):
        for _ in range(60):
            residuo = valore
            termini: list[int] = []
            for indice in range(numero_termini - 1):
                rimanenti = numero_termini - indice - 1
                inferiore = max(-limite, residuo - rimanenti * limite)
                superiore = min(limite, residuo + rimanenti * limite)
                if inferiore > superiore:
                    break
                ammessi = [v for v in range(inferiore, superiore + 1)
                           if not (evita and v == 0)]
                if not ammessi:
                    ammessi = list(range(inferiore, superiore + 1))
                scelto = rng.choice(ammessi)
                termini.append(scelto)
                residuo -= scelto
            else:
                if -limite <= residuo <= limite and not (evita and residuo == 0):
                    termini.append(residuo)
                    rng.shuffle(termini)
                    return termini
    return None


def _scomponi(restante: int, slot: int, limite: int,
              rng: random.Random) -> list[int] | None:
    """Scompone ``restante`` in ``slot`` fattori interi in [1, limite]."""
    if slot < 1 or restante < 1 or restante > limite ** slot:
        return None
    if slot == 1:
        return [restante] if restante <= limite else None
    divisori = [d for d in range(1, min(limite, restante) + 1)
                if restante % d == 0]
    divisori.sort(key=lambda d: (d == 1, rng.random()))
    for divisore in divisori:
        resto = restante // divisore
        sotto = _scomponi(resto, slot - 1, limite, rng)
        if sotto is not None:
            return [divisore] + sotto
    return None


def _e_composto(valore: int) -> bool:
    """Vero se ``valore`` è maggiore di 1 e non è primo."""
    assoluto = abs(int(valore))
    if assoluto < 4:
        return False
    for divisore in range(2, math.isqrt(assoluto) + 1):
        if assoluto % divisore == 0:
            return True
    return False


@lru_cache(maxsize=None)
def _coppie_fattori(assoluto: int, limite: int) -> tuple[tuple[int, int], ...]:
    """Coppie positive non banali con prodotto ``assoluto``, entro ``limite``.

    Vengono scartate le coppie con fattore 1: le istruzioni chiedono di
    evitarlo quando possibile e di usare esattamente due fattori per nodo.
    """
    if assoluto < 4 or limite < 2:
        return ()
    coppie: list[tuple[int, int]] = []
    for primo in range(2, min(limite, math.isqrt(assoluto)) + 1):
        if assoluto % primo:
            continue
        secondo = assoluto // primo
        if secondo <= limite and secondo >= 2:
            coppie.append((primo, secondo))
    if not coppie:
        return ()

    def punteggio(coppia: tuple[int, int]) -> tuple[int, int]:
        return (
            int(_e_composto(coppia[0])) + int(_e_composto(coppia[1])),
            -abs(coppia[0] - coppia[1]),
        )

    migliore = max(punteggio(coppia) for coppia in coppie)
    return tuple(coppia for coppia in coppie if punteggio(coppia) == migliore)


def _fattori_casuali(valore: int, numero_fattori: int, limite: int,
                      rng: random.Random) -> list[int] | None:
    """Esattamente due fattori in [-M, M] con prodotto ``valore``.

    I casi 0, 1 e -1 sono gestiti separatamente. Per gli altri valori si
    scelgono solo coppie non banali, preferendo fattori composti e bilanciati.
    ``None`` significa impossibilità controllata (per esempio un primo maggiore
    del limite): il chiamante può allora scegliere una somma.
    """
    if limite < 1 or numero_fattori < 1:
        return None
    valore = int(valore)
    assoluto = abs(valore)
    if assoluto == 0:
        ammessi = list(range(2, min(limite, 9) + 1)) or [1]
        altro = rng.choice(ammessi)
        return [0, altro if rng.random() < 0.5 else -altro]
    if assoluto == 1:
        if valore > 0:
            return list(rng.choice(((1, 1), (-1, -1))))
        return list(rng.choice(((1, -1), (-1, 1))))
    coppie = _coppie_fattori(assoluto, limite)
    if not coppie:
        return None
    primo, secondo = rng.choice(coppie)
    if rng.random() < 0.5:
        primo, secondo = secondo, primo
    if valore < 0:
        if rng.random() < 0.5:
            primo = -primo
        else:
            secondo = -secondo
    return [primo, secondo]


def _profondita_testo(testo: str) -> int:
    """Massimo annidamento di parentesi effettivamente visibili nel testo."""
    corrente = 0
    massimo = 0
    for carattere in testo:
        if carattere == "(":
            corrente += 1
            massimo = max(massimo, corrente)
        elif carattere == ")":
            corrente -= 1
    return massimo


def _opzioni_espansione(valore: int, limite: int) -> list[tuple[str, int, int, int]]:
    """Trasformazioni ``valore = operazione(fattore, figlio)`` ammissibili.

    ``figlio`` è sempre un operando elementare scritto nell'espressione, quindi
    resta entro ``limite`` in ogni livello intermedio. Il punteggio premia le
    coppie composte e i prodotti, come richiesto dalle istruzioni.
    """
    opzioni: list[tuple[str, int, int, int]] = []
    for fattore in range(-limite, limite + 1):
        if fattore == 0:
            continue
        figlio_somma = valore - fattore
        figlio_differenza = fattore - valore
        if abs(figlio_somma) <= limite and figlio_somma != valore:
            punteggio = int(_e_composto(figlio_somma)) + int(_e_composto(fattore))
            opzioni.append(("+", fattore, figlio_somma, punteggio))
        if abs(figlio_differenza) <= limite and figlio_differenza != valore:
            punteggio = int(_e_composto(figlio_differenza)) + int(_e_composto(fattore))
            opzioni.append(("-", fattore, figlio_differenza, punteggio))
    for primo, secondo in _coppie_fattori(abs(valore), limite):
        segni = ((primo, secondo), (-primo, -secondo)) if valore > 0 else (
            (-primo, secondo), (primo, -secondo))
        for fattore, figlio in segni:
            if abs(figlio) <= limite and abs(figlio) >= 2:
                punteggio = 4 + int(_e_composto(fattore)) + int(_e_composto(figlio))
                opzioni.append(("*", fattore, figlio, punteggio))
    return opzioni


def _scegli_espansione(valore: int, limite: int, rng: random.Random,
                       probabilita_somma: float,
                       operazione_padre: str | None = None,
                       ultimo: bool = False
                       ) -> tuple[str, int, int]:
    """Sceglie una trasformazione, privilegiando le coppie più ricche.

    Dopo un prodotto non viene scelto un altro prodotto: la regola delle
    precedenze farebbe sparire le parentesi tra due `*` consecutivi.
    """
    opzioni = _opzioni_espansione(valore, limite)
    if operazione_padre == "*":
        opzioni = [opzione for opzione in opzioni if opzione[0] != "*"]
    if not ultimo:
        # Solo '-' (con figlio a destra) e '*' (con figlio di precedenza
        # inferiore) generano parentesi visibili nel testo compatto.
        opzioni = [opzione for opzione in opzioni if opzione[0] in ("-", "*")]
    if not opzioni:
        raise ValueError(f"Nessuna espansione ammessa per {valore} con limite {limite}")
    somme = [opzione for opzione in opzioni if opzione[0] != "*"]
    prodotti = [opzione for opzione in opzioni if opzione[0] == "*"]
    famiglia = somme if (not prodotti or rng.random() < probabilita_somma) else prodotti
    migliore = max(opzione[3] for opzione in famiglia)
    candidati = [opzione for opzione in famiglia if opzione[3] == migliore]
    op, fattore, figlio, _ = rng.choice(candidati)
    return op, fattore, figlio


def _radice_con_spine(obiettivo: int, limite: int, minimo_termini: int,
                      massimo_termini: int, rng: random.Random,
                      probabilita_somma: float
                      ) -> tuple[Any, tuple[int, ...], int]:
    """Costruisce il livello 1 e individua la foglia da espandere.

    Restituisce ``(radice, percorso, valore_foglia)``. Il percorso punta a un
    vero nodo ``Numero`` dell'AST, quindi la sostituzione conserva il valore
    esatto senza ricostruire la radice con segni ambigui.
    """
    coppie = _coppie_fattori(abs(obiettivo), limite) if obiettivo else ()
    usa_prodotto = bool(coppie) and rng.random() >= probabilita_somma
    if usa_prodotto:
        primo, secondo = rng.choice(coppie)
        if rng.random() < 0.5:
            primo, secondo = secondo, primo
        segni = ((primo, secondo), (-primo, -secondo)) if obiettivo > 0 else (
            (-primo, secondo), (primo, -secondo))
        fattori = list(rng.choice(segni))
        radice = _ast_prodotto(fattori)
        percorso = (0,) if _e_composto(fattori[0]) >= _e_composto(fattori[1]) else (1,)
        valore = int(nodo_in(radice, percorso).valore)
        return radice, percorso, valore

    # Il limite riguarda gli operandi scritti: si aumenta il numero di termini
    # quando serve, anche oltre il massimo preferito, invece di accettare un
    # valore intermedio fuori limite.
    termini_necessari = max(2, math.ceil(abs(obiettivo) / max(1, limite)))
    numero = max(int(minimo_termini), termini_necessari)
    massimo_assoluto = max(int(massimo_termini), numero, 64)
    numero = min(numero, massimo_assoluto)
    termini = _somma_casuale(obiettivo, numero, limite, rng, evita_zeri=False)
    if termini is None:
        raise ValueError("Nessuna somma ammissibile con il limite richiesto")
    radice = _ast_somma(termini)
    foglie = [(percorso, nodo) for percorso, nodo in iter_nodi(radice)
              if isinstance(nodo, Numero)]
    if not foglie:
        raise ValueError("La radice generata non contiene foglie numeriche")
    percorso, nodo = max(
        foglie, key=lambda elemento: (
            int(_e_composto(elemento[1].valore)),
            abs(elemento[1].valore),
            len(elemento[0]),
        ))
    return radice, percorso, int(nodo.valore)


def _costruisci_livello(radice: Any, percorso: tuple[int, ...],
                        passi: list[tuple[str, int, int]], livello: int) -> Any:
    """Restituisce il livello ``livello`` sostituendo la foglia di spine."""

    def nodo_passo(posizione: int) -> Any:
        operatore, fattore, figlio = passi[posizione]
        if posizione + 2 < livello:
            figlio_nodo: Any = nodo_passo(posizione + 1)
        else:
            figlio_nodo = Numero(Fraction(figlio))
        # Il figlio ricorsivo sta sempre a destra: per '-' è necessario per
        # conservare il valore calcolato e fa comparire le parentesi; per '*'
        # con figlio di precedenza inferiore le parentesi sono altresì rese.
        return Operazione(operatore, (Numero(Fraction(fattore)), figlio_nodo))

    if livello <= 1:
        return radice
    return sostituisci(radice, percorso, Gruppo(nodo_passo(0)))


def _conta_nodi(nodo: Any) -> int:
    return sum(1 for _ in iter_nodi(nodo))


def _conta_operatori(nodo: Any) -> int:
    return sum(1 for _, n in iter_nodi(nodo) if isinstance(n, Operazione))


def _conta_prodotti(nodo: Any) -> int:
    return sum(1 for _, n in iter_nodi(nodo)
               if isinstance(n, Operazione) and n.operatore == "*")


# Precedenze usate solo per il rendering compatto delle generazioni.
_PRECEDENZE = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}


def _testo_compatto(nodo: Any, precedenza_padre: int = 0,
                    figlio_destro: bool = False,
                    ambiguo: bool = False,
                    forza_parentesi: bool = False,
                    simbolo_prodotto: str = "⋅") -> str:
    """Renderizza l'AST con le sole parentesi rese necessarie dalle precedenze."""
    if isinstance(nodo, Numero):
        valore = nodo.valore
        testo_valore = (str(valore.numerator) if valore.denominator == 1
                        else f"{valore.numerator}/{valore.denominator}")
        if valore < 0 and (figlio_destro or ambiguo):
            return f"({testo_valore})"
        return testo_valore
    if isinstance(nodo, Variabile):
        return nodo.nome
    if isinstance(nodo, Funzione):
        argomenti = ",".join(_testo_compatto(a, simbolo_prodotto=simbolo_prodotto)
                             for a in nodo.argomenti)
        return f"{nodo.nome}({argomenti})"
    if isinstance(nodo, Gruppo):
        return f"({_testo_compatto(nodo.nodo, simbolo_prodotto=simbolo_prodotto)})"
    if isinstance(nodo, Operazione):
        if nodo.unario:
            interno = _testo_compatto(nodo.figli[0], 3,
                                      simbolo_prodotto=simbolo_prodotto)
            segno = "-" if nodo.operatore == "-" else "+"
            risultato = segno + interno
            return f"({risultato})" if precedenza_padre > 3 else risultato
        op = nodo.operatore
        prec = _PRECEDENZE.get(op, 2)
        parti = [
            _testo_compatto(figlio, prec, indice > 0,
                            (figlio_destro or ambiguo) and indice == 0,
                            op in ("-", "/") and indice > 0,
                            simbolo_prodotto=simbolo_prodotto)
            for indice, figlio in enumerate(nodo.figli)
        ]
        if op == "^":
            risultato = "^".join(parti)
        elif op == "/" and len(parti) == 2:
            risultato = f"{parti[0]}/{parti[1]}"
        else:
            separatore = f" {op} " if op in ("+", "-") else f" {simbolo_prodotto} "
            risultato = separatore.join(parti)
        # A destra di '-' e '/' una sottoespressione della stessa precedenza
        # deve restare fra parentesi per non cambiare il valore.
        if (forza_parentesi or prec < precedenza_padre or
                (figlio_destro and prec == precedenza_padre and op in ("-", "/"))):
            return f"({risultato})"
        return risultato
    return testo(nodo)


def _profondita(nodo: Any) -> int:
    return max((profondita(percorso) for percorso, _ in iter_nodi(nodo)), default=0)


class espressioni:
    """Espressione matematica strutturata, indipendente dalla presentazione."""

    def __init__(self, espressione: Any, *, condizioni: Iterable[str] = (),
                 definizioni: dict[str, DefinizioneFunzione] | None = None):
        if isinstance(espressione, espressioni):
            self.radice = espressione.radice
            self.testo_originale = espressione.testo_originale
            self.condizioni = tuple(espressione.condizioni)
            self.definizioni = dict(espressione.definizioni)
            return
        if isinstance(espressione, str):
            self.radice = parse(espressione)
            self.testo_originale = espressione
        else:
            self.radice = espressione
            self.testo_originale = testo(espressione)
        self.condizioni = tuple(condizioni)
        self.definizioni = dict(definizioni or {})

    @classmethod
    def da_nodo(cls, nodo: Any, *, condizioni: Iterable[str] = (),
                definizioni: dict[str, DefinizioneFunzione] | None = None) -> "espressioni":
        return cls(nodo, condizioni=condizioni, definizioni=definizioni)

    @classmethod
    def da_frazione(cls, valore: Any) -> "espressioni":
        from .compatibilita import da_frac
        frazione = da_frac(valore)
        from .nodi import Numero
        return cls(Numero(frazione))

    def clone(self) -> "espressioni":
        return espressioni(self)

    @property
    def chiave_strutturale(self) -> tuple:
        return chiave(self.radice)

    def __str__(self) -> str:
        return testo(self.radice)

    def __repr__(self) -> str:
        return f"espressioni({self.testo_originale!r}) -> {testo(self.radice)!r}"

    def __eq__(self, altro: Any) -> bool:
        if isinstance(altro, espressioni):
            return chiave(self.radice) == chiave(altro.radice)
        if isinstance(altro, str):
            return testo(self.radice) == altro
        return NotImplemented

    # ------------------------------------------------------------------
    # API richieste
    # ------------------------------------------------------------------

    def trova_semplificazioni(self, categorie: tuple[str, ...] | None = None) -> list[dict[str, Any]]:
        return trova_semplificazioni(self.radice, categorie or CATEGORIE)

    def esegui_passaggio(self, granularita: Granularita | None = None,
                         categorie: tuple[str, ...] | None = None) -> Passaggio | None:
        """Esegue una o più trasformazioni e restituisce il passaggio.

        ``self`` resta invariato: il nuovo stato è in ``passaggio.dopo``.
        """
        passaggio = esegui_un_passaggio(
            self.radice, granularita or Granularita.uno(), categorie, self.condizioni,
        )
        return passaggio

    def semplifica_passaggi(self, granularita: Granularita | None = None,
                            categorie: tuple[str, ...] | None = None,
                            massimo_passaggi: int = 200) -> list[Passaggio]:
        """Restituisce la sequenza degli stati intermedi secondo la granularità."""
        granularita = granularita or Granularita.uno()
        passaggi: list[Passaggio] = []
        corrente = self.radice
        for _ in range(massimo_passaggi):
            passaggio = esegui_un_passaggio(
                corrente, granularita, categorie, self.condizioni,
            )
            if passaggio is None:
                break
            passaggio.indice = len(passaggi) + 1
            passaggi.append(passaggio)
            corrente = passaggio.dopo
        return passaggi

    def semplifica_completa(self, categorie: tuple[str, ...] | None = None) -> "espressioni":
        """Porta l'espressione al risultato finale in un unico passaggio logico."""
        categorie = tuple(categorie) if categorie else CATEGORIE
        passaggi = self.semplifica_passaggi(Granularita.tutto(categorie), categorie)
        if not passaggi:
            return self.clone()
        return espressioni(passaggi[-1].dopo, condizioni=self.condizioni,
                           definizioni=self.definizioni)

    def risultato(self) -> Fraction | Any:
        """Valore esatto se l'espressione è numerica, altrimenti l'AST finale."""
        finale = self.semplifica_completa()
        try:
            return valore_esatto(finale.radice)
        except (ValueError, ZeroDivisionError, OverflowError):
            return finale.radice

    def valore_esatto(self) -> Fraction:
        return valore_esatto(self.radice)

    # ------------------------------------------------------------------
    # Forma normale e classificazione
    # ------------------------------------------------------------------

    def forma_normale(self) -> FormaNormale:
        """Restituisce i termini simili sommati, con chiavi strutturali.

        Per le espressioni puramente polinomiali si appoggia a ``polix``,
        che sviluppa prodotti e potenze. Quando ``polix`` non è applicabile
        (per esempio perché compaiono funzioni), usa l'AST del motore e la
        separazione coefficiente/parte letterale già presente in ``nodi``.
        """
        termini: dict[tuple, Fraction] = {}
        origine = "ast"
        try:
            from metodi import polix as Polix
            polinomio = Polix.parse(self.testo_originale)
            if not isinstance(polinomio, Polix):
                raise ValueError("l'espressione non è un polinomio in x")
            for grado, coeff in enumerate(polinomio.p):
                valore = Fraction(str(coeff))
                if valore != 0:
                    termini[monomio_x(grado)] = valore
            origine = "polix"
        except Exception:
            termini = {}

        if not termini:
            radice = self.semplifica_completa().radice
            for termine in termini_somma(radice):
                try:
                    coeff, lettera = coefficiente_e_lettera(termine)
                except (ValueError, ZeroDivisionError):
                    continue
                if coeff == 0:
                    continue
                termini[lettera] = termini.get(lettera, Fraction(0)) + coeff

        return FormaNormale(termini, origine=origine)

    def grado(self, variabile: str = "x") -> int | None:
        return self.forma_normale().grado(variabile)

    def classifica(self, variabile: str = "x") -> str:
        """Classifica l'espressione come polinomio di grado 1, 2 o altro."""
        return self.forma_normale().classifica(variabile)

    def a_mathml(self) -> str:
        return mml.mathml(self.radice)

    # ------------------------------------------------------------------
    # Funzioni definite dall'utente
    # ------------------------------------------------------------------

    def definisci_funzione(self, nome: str, parametro: str, espressione: Any) -> None:
        """Registra una definizione; non la applica automaticamente."""
        corpo = espressione if not isinstance(espressione, str) else parse(espressione)
        self.definizioni[nome] = DefinizioneFunzione(nome, parametro, corpo)

    def applica_funzione(self, nome: str, argomento: Any) -> "espressioni":
        """Applica una definizione a un argomento, senza espanderla."""
        definizione = self.definizioni.get(nome)
        if definizione is None:
            raise KeyError(f"Funzione non definita: {nome}")
        argomento_nodo = parse(argomento) if isinstance(argomento, str) else argomento
        corpo = sostituisci_variabile(definizione.espressione, definizione.parametro, argomento_nodo)
        return espressioni(corpo, condizioni=self.condizioni, definizioni=self.definizioni)

    def espandi_funzioni(self, profondita_massima: int = 20) -> "espressioni":
        """Sostituisce le applicazioni con le definizioni, su richiesta."""
        def espandi(nodo: Any, livello: int) -> Any:
            if livello > profondita_massima:
                return nodo
            if isinstance(nodo, Funzione) and nodo.nome in self.definizioni:
                definizione = self.definizioni[nodo.nome]
                argomento = nodo.argomenti[0] if nodo.argomenti else Variabile(definizione.parametro)
                corpo = sostituisci_variabile(definizione.espressione, definizione.parametro, argomento)
                return espandi(corpo, livello + 1)
            from .nodi import figli
            figli_nodo = figli(nodo)
            if not figli_nodo:
                return nodo
            nuovi = tuple(espandi(f, livello) for f in figli_nodo)
            from .nodi import Gruppo, Operazione, Radice
            if isinstance(nodo, Funzione):
                return Funzione(nodo.nome, nuovi)
            if isinstance(nodo, Operazione):
                return Operazione(nodo.operatore, nuovi, nodo.unario)
            if isinstance(nodo, Gruppo):
                return Gruppo(nuovi[0], nodo.esplicito)
            if isinstance(nodo, Radice):
                return Radice(nuovi[0], nuovi[1])
            return nodo

        return espressioni(espandi(self.radice, 0), condizioni=self.condizioni,
                           definizioni=self.definizioni)

    def contiene_variabile(self, nome: str) -> bool:
        return contiene_variabile(self.radice, nome)

    # ------------------------------------------------------------------
    # Generatore ricorsivo di espressioni a livelli (istruzioni.txt)
    # ------------------------------------------------------------------

    def testo_compatto(self, *, simbolo_prodotto: str = "⋅") -> str:
        """Testo dell'espressione con le sole parentesi necessarie.

        La rappresentazione predefinita è quella destinata all'utente: usa
        ``⋅`` e mai ``*``. ``simbolo_prodotto="*"`` è disponibile solo per i
        controlli automatici che devono analizzare l'espressione come AST Python.
        """
        return _testo_compatto(self.radice, simbolo_prodotto=simbolo_prodotto)

    @classmethod
    def da_valore(cls, valore: Any) -> "espressioni":
        """Livello 0: l'obiettivo numerico, come nodo ``Numero`` esatto."""
        frazione = Fraction(valore)
        if frazione.denominator != 1:
            raise ValueError("Il valore iniziale del generatore deve essere intero.")
        return cls(Numero(frazione))

    def genera_somma(self, *, minimo_termini: int = 2, massimo_termini: int = 6,
                     limite: int = 20, seed: int | None = None) -> "espressioni":
        """Restituisce una somma casuale con esattamente il valore di ``self``."""
        obiettivo = self.valore_esatto()
        if obiettivo.denominator != 1:
            raise ValueError("La generazione di somme richiede un valore intero.")
        rng = random.Random(seed)
        intervallo = _intervallo_termini(
            int(obiettivo), int(limite), int(minimo_termini), int(massimo_termini))
        if intervallo is None:
            raise ValueError("Nessuna somma ammissibile con i parametri richiesti.")
        numero = rng.randint(*intervallo)
        termini = _somma_casuale(int(obiettivo), numero, int(limite), rng)
        if termini is None:
            raise ValueError("Nessuna somma ammissibile con i parametri richiesti.")
        generata = espressioni(_ast_somma(termini))
        if generata.valore_esatto() != obiettivo:
            raise AssertionError("La somma generata non conserva il valore iniziale.")
        return generata

    def genera_prodotto(self, *, minimo_fattori: int = 2, massimo_fattori: int = 4,
                         limite: int = 20, seed: int | None = None) -> "espressioni | None":
        """Prodotto con esattamente due fattori non banali, quando possibile.

        I parametri ``minimo_fattori`` e ``massimo_fattori`` sono conservati per
        compatibilità: le nuove regole chiedono sempre due fattori per nodo.
        ``None`` resta l'indicazione controllata di impossibilità.
        """
        obiettivo = self.valore_esatto()
        if obiettivo.denominator != 1:
            raise ValueError("La generazione di prodotti richiede un valore intero.")
        rng = random.Random(seed)
        fattori = _fattori_casuali(int(obiettivo), 2, int(limite), rng)
        if fattori is None:
            return None
        generato = espressioni(_ast_prodotto(fattori))
        if generato.valore_esatto() != obiettivo:
            raise AssertionError("Il prodotto generato non conserva il valore iniziale.")
        for _, nodo in iter_nodi(generato.radice):
            if isinstance(nodo, Operazione) and nodo.operatore == "*" and len(nodo.figli) != 2:
                raise AssertionError("Ogni moltiplicazione deve avere due fattori.")
        return generato

    def genera_livelli(self, *, livelli: int = 4, limite: int = 20,
                       minimo_termini: int = 2, massimo_termini: int = 6,
                       minimo_fattori: int = 2, massimo_fattori: int = 4,
                       massimo_espansioni_per_livello: int = 2,
                       probabilita_somma: float = 0.5,
                       lascia_non_sviluppati: float = 0.2,
                       limita_anche_target: bool = False,
                       minimo_operazioni: int = 1,
                       minimo_moltiplicazioni: int = 1,
                       minimo_parentesi: int = 0,
                       max_profondita: int = 8, max_nodi: int = 120,
                       massimo_tentativi: int = 60,
                       seed: int | None = None) -> GenerazioneRicorsiva:
        """Genera una struttura con profondità effettiva pari a ``livelli``.

        Ogni livello è ottenuto dal precedente sostituendo l'unica foglia di
        spine con un'operazione di ugual valore. Il livello ``i`` contiene
        ``i`` operazioni annidate e ``i`` parentesi effettivamente visibili.
        Una generazione che non raggiunge la profondità richiesta viene scartata
        e rigenerata, entro ``massimo_tentativi``.
        """
        obiettivo = self.valore_esatto()
        if obiettivo.denominator != 1:
            raise ValueError("Il generatore a livelli richiede un valore intero.")
        if limita_anche_target and abs(int(obiettivo)) > int(limite):
            raise ValueError("Il valore iniziale supera il limite richiesto.")
        numero_livelli = max(1, int(livelli))
        limite = int(limite)
        parametri: dict[str, Any] = {
            "valore_iniziale": int(obiettivo), "limite": limite,
            "livelli": numero_livelli,
            "minimo_termini": int(minimo_termini),
            "massimo_termini": int(massimo_termini),
            "minimo_fattori": int(minimo_fattori),
            "massimo_fattori": int(massimo_fattori),
            "massimo_espansioni_per_livello": int(massimo_espansioni_per_livello),
            "probabilita_somma": float(probabilita_somma),
            "lascia_non_sviluppati": float(lascia_non_sviluppati),
            "limita_anche_target": bool(limita_anche_target),
            "minimo_operazioni": int(minimo_operazioni),
            "minimo_moltiplicazioni": int(minimo_moltiplicazioni),
            "minimo_parentesi": int(minimo_parentesi),
            "max_profondita": int(max_profondita), "max_nodi": int(max_nodi),
            "massimo_tentativi": int(massimo_tentativi),
            "criterio": "profondita_effettiva",
        }

        ultimo_errore: Exception | None = None
        tentativi = max(1, int(massimo_tentativi))
        for tentativo in range(tentativi):
            seme = seed if tentativo == 0 or seed is None else seed + tentativo * 7919
            rng = random.Random(seme)
            try:
                radice, percorso_spine, valore_spine = _radice_con_spine(
                    int(obiettivo), limite, int(minimo_termini),
                    int(massimo_termini), rng, float(probabilita_somma))
                passi: list[tuple[str, int, int]] = []
                valore_spine = int(valore_spine)
                operazione_precedente: str | None = None
                for passo_indice in range(numero_livelli - 1):
                    ultimo_passo = passo_indice == numero_livelli - 2
                    operatore, fattore, figlio = _scegli_espansione(
                        valore_spine, limite, rng, float(probabilita_somma),
                        operazione_precedente, ultimo_passo)
                    passi.append((operatore, fattore, figlio))
                    operazione_precedente = operatore
                    valore_spine = figlio
                # Le moltiplicazioni sono privilegiate quando possibili, ma non
                # vengono forzate: per primi e valori unitari la regola è usare
                # somme, non introdurre fattori ±1.

                livelli_generati: list[LivelloGenerato] = [
                    LivelloGenerato(0, self.clone(), "Risultato iniziale", obiettivo)
                ]
                descrizioni = ["Somma/prodotto iniziale"] + [
                    f"Espansione {indice}" for indice in range(1, numero_livelli + 1)
                ]
                for indice in range(1, numero_livelli + 1):
                    nodo_livello = Gruppo(
                        _costruisci_livello(radice, percorso_spine, passi, indice))
                    espressione_livello = espressioni(nodo_livello)
                    testo_livello = espressione_livello.testo_compatto(simbolo_prodotto="*")
                    if espressione_livello.valore_esatto() != obiettivo:
                        raise AssertionError(f"livello {indice} con valore errato")
                    if _profondita(nodo_livello) < indice:
                        raise AssertionError(f"livello {indice}: albero troppo corto")
                    if _profondita_testo(testo_livello) < indice:
                        raise AssertionError(f"livello {indice}: parentesi annidate insufficienti")
                    if _conta_nodi(nodo_livello) > max_nodi:
                        raise AssertionError("troppi nodi")
                    if _profondita(nodo_livello) > max(max_profondita, numero_livelli + 1):
                        raise AssertionError("profondità oltre il limite")
                    for _, nodo in iter_nodi(nodo_livello):
                        if isinstance(nodo, Numero) and abs(nodo.valore) > limite:
                            raise AssertionError("operando elementare fuori limite")
                        if (isinstance(nodo, Operazione) and nodo.operatore == "*"
                                and len(nodo.figli) != 2):
                            raise AssertionError("moltiplicazione con più di due fattori")
                        if (isinstance(nodo, Operazione) and nodo.operatore == "*"
                                and any(abs(mml._coefficiente(figlio)) == 1
                                        for figlio in nodo.figli
                                        if mml._coefficiente(figlio) is not None)):
                            raise AssertionError("fattore unitario evitabile")
                    if _conta_operatori(nodo_livello) < minimo_operazioni:
                        raise AssertionError("operazioni insufficienti")
                    # La quantità di prodotti viene registrata dal collaudo; non
                    # è un vincolo quando la scomposizione non è possibile.
                    if (minimo_parentesi and
                            _profondita_testo(testo_livello) < minimo_parentesi):
                        raise AssertionError("parentesi insufficienti")
                    livelli_generati.append(LivelloGenerato(
                        indice, espressione_livello,
                        descrizioni[indice], valore_esatto(nodo_livello)))

                parametri["tentativi_usati"] = tentativo + 1
                return GenerazioneRicorsiva(
                    valore_iniziale=obiettivo, parametri=parametri, seed=seed,
                    livelli=tuple(livelli_generati))
            except Exception as exc:  # scarta e rigenera, come richiesto
                ultimo_errore = exc
        raise ValueError(
            f"Impossibile raggiungere {numero_livelli} livelli con limite {limite}: {ultimo_errore}")
