"""Rappresentazione polinomiale esatta dei sotto-alberi supportati.

Il polinomio non sostituisce l'AST del motore: è una vista ausiliaria usata
solo per trovare fattori comuni, zeri razionali, MCM e segni. Le operazioni
restano in ``Fraction``, senza approssimazioni floating point.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product as _prodotto_cartesiano
from math import gcd as _gcd_int, isqrt as _isqrt
from typing import Any, Iterable

from Motore.nodi import Gruppo, Numero, Operazione, Variabile


def _lcm(a: int, b: int) -> int:
    return abs(a * b) // _gcd_int(a, b) if a and b else 0


# Stato privato dell'ultima fattorizzazione: permette a ``scomponi`` e
# ``mcm_strutturato`` di segnalare un residuo non dimostrato irriducibile
# senza aggiungere argomenti alle interfacce pubbliche già in uso.
_FATTORIZZAZIONE_INCOMPLETA = False


@dataclass(frozen=True)
class Polinomio:
    """Coefficienti in ordine crescente di grado: c0 + c1*x + c2*x²..."""

    coefficienti: tuple[Fraction, ...]
    variabile: str = "x"

    def __post_init__(self) -> None:
        coeff = tuple(Fraction(c) for c in self.coefficienti)
        while coeff and coeff[-1] == 0:
            coeff = coeff[:-1]
        object.__setattr__(self, "coefficienti", coeff or (Fraction(0),))

    @property
    def grado(self) -> int:
        return len(self.coefficienti) - 1

    @property
    def principale(self) -> "Polinomio":
        """Forma normalizzata con coefficiente direttivo positivo."""
        if self.coefficienti[-1] < 0:
            return Polinomio(tuple(-c for c in self.coefficienti), self.variabile)
        return self

    @property
    def chiave(self) -> tuple[Fraction, ...]:
        return self.principale.coefficienti

    def valuta(self, valore: Fraction | int) -> Fraction:
        x = Fraction(valore)
        risultato = Fraction(0)
        for coeff in reversed(self.coefficienti):
            risultato = risultato * x + coeff
        return risultato

    def somma(self, altro: "Polinomio") -> "Polinomio":
        n = max(len(self.coefficienti), len(altro.coefficienti))
        a = self.coefficienti + (Fraction(0),) * (n - len(self.coefficienti))
        b = altro.coefficienti + (Fraction(0),) * (n - len(altro.coefficienti))
        return Polinomio(tuple(x + y for x, y in zip(a, b)), self.variabile)

    def neg(self) -> "Polinomio":
        return Polinomio(tuple(-c for c in self.coefficienti), self.variabile)

    def prodotto(self, altro: "Polinomio") -> "Polinomio":
        risultato = [Fraction(0)] * (len(self.coefficienti) + len(altro.coefficienti) - 1)
        for i, a in enumerate(self.coefficienti):
            for j, b in enumerate(altro.coefficienti):
                risultato[i + j] += a * b
        return Polinomio(tuple(risultato), self.variabile)

    def contenuto(self) -> Fraction:
        """Massimo fattore razionale comune ai coefficienti, sempre positivo."""
        numeratori = [abs(c.numerator) for c in self.coefficienti if c != 0]
        denominatori = [c.denominator for c in self.coefficienti if c != 0]
        numeratore = 0
        for valore in numeratori:
            numeratore = _gcd_int(numeratore, valore)
        denominatore = 1
        for valore in denominatori:
            denominatore = _lcm(denominatore, valore)
        return Fraction(numeratore, denominatore)

    def parte_primitiva(self) -> "Polinomio":
        """Parte primitiva; il polinomio nullo resta nullo senza divisioni."""
        contenuto = self.contenuto()
        if contenuto == 0:
            return self
        return Polinomio(tuple(c / contenuto for c in self.coefficienti), self.variabile)

    def dividi(self, divisore: "Polinomio") -> "Polinomio | None":
        """Divisione polinomiale esatta; None se il resto non è zero."""
        if divisore.grado == 0:
            costante = divisore.coefficienti[0]
            if costante == 0:
                return None
            return Polinomio(tuple(c / costante for c in self.coefficienti), self.variabile)
        resto = list(self.coefficienti)
        quoziente = [Fraction(0)] * (max(0, len(resto) - len(divisore.coefficienti)) + 1)
        while any(resto) and len(resto) >= len(divisore.coefficienti):
            while resto and resto[-1] == 0:
                resto.pop()
            if len(resto) < len(divisore.coefficienti):
                break
            indice = len(resto) - len(divisore.coefficienti)
            fattore = resto[-1] / divisore.coefficienti[-1]
            quoziente[indice] = fattore
            for i, coeff in enumerate(divisore.coefficienti):
                resto[indice + i] -= fattore * coeff
        if any(resto):
            return None
        return Polinomio(tuple(quoziente), self.variabile)

    def dividi_per_lineare(self, radice: Fraction) -> tuple["Polinomio", Fraction]:
        """Divisione sintetica per (x - radice); restituisce quoziente e resto."""
        alto_in_basso = [self.coefficienti[-1]]
        for coeff in reversed(self.coefficienti[1:-1]):
            alto_in_basso.append(coeff + radice * alto_in_basso[-1])
        quoziente = tuple(reversed(alto_in_basso))
        resto = self.coefficienti[0] + radice * quoziente[0]
        return Polinomio(quoziente, self.variabile), resto

    def radici_razionali(self) -> list[Fraction]:
        """Zeri razionali esatti con teorema del fattore razionale."""
        if self.grado == 0:
            return []
        denominatori = [_denominatore(c) for c in self.coefficienti]
        moltiplicatore = 1
        for d in denominatori:
            moltiplicatore = _lcm(moltiplicatore, d)
        interi = [int(c * moltiplicatore) for c in self.coefficienti]
        c0, cn = interi[0], interi[-1]
        if c0 == 0:
            radici = [Fraction(0)]
            ridotto = Polinomio(self.coefficienti[1:], self.variabile)
            return radici + [r for r in ridotto.radici_razionali() if r != 0]
        candidati: set[Fraction] = set()
        for p in _divisori(abs(c0)):
            for q in _divisori(abs(cn)):
                candidati.add(Fraction(p, q))
                candidati.add(Fraction(-p, q))
        return sorted(r for r in candidati if self.valuta(r) == 0)

    def fattori(self) -> tuple[tuple["Polinomio", int], ...]:
        """Scomposizione esatta in fattori monici e molteplicità.

        Oltre alle radici razionali vengono separati anche i fattori ripetuti:
        per esempio ``(x²+1)²`` produce ``(x²+1, 2)`` e non un unico fattore
        di grado quattro con molteplicità uno. ``scomponi().completa`` segnala
        se ogni residuo è stato effettivamente dimostrato irriducibile.
        """
        global _FATTORIZZAZIONE_INCOMPLETA
        _FATTORIZZAZIONE_INCOMPLETA = False
        if self.grado <= 0:
            return ()
        return _fattori_monici(self.parte_primitiva())

    def fattori_comuni(self, altro: "Polinomio") -> tuple["Polinomio", ...]:
        mappa: dict[tuple[Fraction, ...], tuple[Polinomio, int]] = {}
        for fattore, molteplicita in self.fattori():
            mappa[fattore.chiave] = (fattore.principale, molteplicita)
        comuni: list[Polinomio] = []
        for fattore, molteplicita in altro.fattori():
            presente = mappa.get(fattore.chiave)
            if presente is None:
                continue
            _, mine = presente
            for _ in range(min(mine, molteplicita)):
                comuni.append(fattore.principale)
        return tuple(comuni)

    def termini(self) -> tuple[tuple[int, Fraction], ...]:
        """Termini non nulli dal grado più alto al termine noto."""
        return tuple(
            (grado, self.coefficienti[grado])
            for grado in range(self.grado, -1, -1)
            if self.coefficienti[grado] != 0
        )

    def __str__(self) -> str:
        parti: list[str] = []
        for grado, coeff in self.termini():
            segno = "-" if coeff < 0 else "+"
            assoluto = abs(coeff)
            if grado == 0:
                parte = str(assoluto)
            elif grado == 1:
                parte = self.variabile if assoluto == 1 else f"{assoluto}{self.variabile}"
            else:
                base = self.variabile if assoluto == 1 else f"{assoluto}{self.variabile}"
                parte = f"{base}^{grado}"
            parti.append((segno + parte) if parti else parte.lstrip("+"))
        return " ".join(parti) or "0"

    def a_nodo(self) -> Any:
        """AST equivalente, con i termini in ordine decrescente e somma piatta."""
        termini: list[Any] = []
        for grado, coeff in self.termini():
            if grado == 0:
                termine: Any = Numero(coeff)
            else:
                base: Any = Variabile(self.variabile)
                if grado > 1:
                    base = Operazione("^", (base, Numero(grado)))
                if coeff == 1:
                    termine = base
                elif coeff == -1:
                    termine = Operazione("-", (base,), unario=True)
                else:
                    termine = Operazione("*", (Numero(coeff), base))
            termini.append(termine)
        if not termini:
            return Numero(0)
        if len(termini) == 1:
            return termini[0]
        return Operazione("+", tuple(termini))


def _denominatore(valore: Fraction) -> int:
    return valore.denominator


def _e_nullo(polinomio: Polinomio) -> bool:
    return polinomio.grado == 0 and polinomio.coefficienti[0] == 0


def _coefficiente_direttivo(polinomio: Polinomio) -> Fraction:
    """Coefficiente esterno di ``scomponi`` senza chiamare la fattorizzazione.

    È il coefficiente direttivo del polinomio, uguale a
    ``contenuto · parte_primitiva.coefficienti[-1]``. Viene usato da MCD e MCM
    per conservare la normalizzazione storica senza dipendere da ``fattori()``.
    """
    if _e_nullo(polinomio):
        return Fraction(0)
    return polinomio.coefficienti[-1]


def _monico(polinomio: Polinomio) -> Polinomio:
    """Polinomio monico equivalente; il nullo resta tale."""
    if _e_nullo(polinomio):
        return polinomio
    direttivo = polinomio.coefficienti[-1]
    return Polinomio(tuple(c / direttivo for c in polinomio.coefficienti),
                     polinomio.variabile)


def _derivata(polinomio: Polinomio) -> Polinomio:
    coefficienti = tuple(
        Fraction(grado) * polinomio.coefficienti[grado]
        for grado in range(1, len(polinomio.coefficienti))
    )
    return Polinomio(coefficienti or (Fraction(0),), polinomio.variabile)


def _resto(a: Polinomio, b: Polinomio) -> Polinomio:
    """Resto della divisione polinomiale esatta; ``b`` deve essere non nullo."""
    if _e_nullo(b):
        raise ZeroDivisionError("divisione polinomiale per zero")
    resto = list(a.coefficienti)
    while any(resto) and len(resto) >= len(b.coefficienti):
        while resto and resto[-1] == 0:
            resto.pop()
        if len(resto) < len(b.coefficienti):
            break
        indice = len(resto) - len(b.coefficienti)
        fattore = resto[-1] / b.coefficienti[-1]
        for i, coeff in enumerate(b.coefficienti):
            resto[indice + i] -= fattore * coeff
    return Polinomio(tuple(resto), a.variabile)


def _mcd_polinomico(a: Polinomio, b: Polinomio) -> Polinomio:
    """MCD monico fra polinomi, usato per la decomposizione senza quadrati."""
    a, b = _monico(a), _monico(b)
    while not _e_nullo(b):
        resto = _resto(a, b)
        a, b = b, Polinomio((Fraction(0),), b.variabile) if _e_nullo(resto) else _monico(resto)
    return _monico(a)


def _decomposizione_senza_quadrati(polinomio: Polinomio) -> tuple[tuple[Polinomio, int], ...]:
    """Restituisce ``(fattore senza quadrati, molteplicità)`` esatti."""
    corrente = _monico(polinomio)
    risultato: list[tuple[Polinomio, int]] = []
    indice = 1
    while corrente.grado > 0:
        derivata = _derivata(corrente)
        comune = (Polinomio((Fraction(0),), corrente.variabile)
                  if _e_nullo(derivata) else _mcd_polinomico(corrente, derivata))
        if comune.grado == 0:
            risultato.append((corrente, indice))
            break
        quoziente = corrente.dividi(comune)
        if quoziente is None:
            risultato.append((corrente, indice))
            break
        w = quoziente
        g = comune
        j = 1
        while w.grado > 0:
            y = _mcd_polinomico(w, g)
            z = w.dividi(y)
            if z is not None and z.grado > 0:
                risultato.append((_monico(z), indice * j))
            w = y
            nuovo_g = g.dividi(y)
            if nuovo_g is None:
                break
            g = nuovo_g
            j += 1
            if g.grado == 0:
                if w.grado > 0:
                    risultato.append((_monico(w), indice * j))
                break
        corrente = g
        indice += 1
    return tuple(risultato)


def _intero_primitivo(polinomio: Polinomio) -> Polinomio:
    """Versione intera primitiva di un polinomio monico a coefficienti esatti."""
    moltiplicatore = 1
    for coeff in polinomio.coefficienti:
        moltiplicatore = _lcm(moltiplicatore, coeff.denominator)
    valori = [int(coeff * moltiplicatore) for coeff in polinomio.coefficienti]
    divisore = 0
    for valore in valori:
        divisore = _gcd_int(divisore, abs(valore))
    if divisore > 1:
        valori = [valore // divisore for valore in valori]
    if valori[-1] < 0:
        valori = [-valore for valore in valori]
    return Polinomio(tuple(Fraction(v) for v in valori), polinomio.variabile)


def _interpola(punti: list[tuple[int, int]], variabile: str) -> Polinomio:
    """Interpolazione esatta di Lagrange sui punti interi forniti."""
    risultato = Polinomio((Fraction(0),), variabile)
    for i, (xi, yi) in enumerate(punti):
        base = Polinomio((Fraction(1),), variabile)
        denominatore = Fraction(1)
        for j, (xj, _) in enumerate(punti):
            if i == j:
                continue
            base = base.prodotto(Polinomio((Fraction(-xj), Fraction(1)), variabile))
            denominatore *= Fraction(xi - xj)
        termine = base.prodotto(Polinomio((Fraction(yi) / denominatore,), variabile))
        risultato = risultato.somma(termine)
    return risultato


def _fattori_irriducibili_senza_radici(polinomio: Polinomio) -> tuple[Polinomio, ...]:
    """Fattori monici di un polinomio quadrato-libero senza radici razionali.

    Usa il metodo di Kronecker con valori interi e interpolazione esatta:
    nessun passaggio floating point e nessuna specializzazione su ``x²+1``.
    Se la ricerca supera il limite di combinazioni, il residuo rimane come
    fattore unico ma viene segnalato come non dimostrato irriducibile nello
    stato privato letto da ``scomponi`` e ``mcm_strutturato``.
    """
    global _FATTORIZZAZIONE_INCOMPLETA
    rimasto = _intero_primitivo(_monico(polinomio))
    if rimasto.grado <= 2:
        return (_monico(rimasto),) if rimasto.grado > 0 else ()
    fattori: list[Polinomio] = []
    while rimasto.grado > 1:
        trovato: tuple[Polinomio, Polinomio] | None = None
        for grado in range(1, rimasto.grado // 2 + 1):
            ascisse = list(range(grado + 1))
            valori = [int(rimasto.valuta(x)) for x in ascisse]
            insiemi = []
            for valore in valori:
                divisori = _divisori(abs(valore))
                insiemi.append(tuple(d * segno for d in divisori for segno in (1, -1)))
            combinazioni = 1
            for insieme in insiemi:
                combinazioni *= len(insieme)
            if combinazioni > 200000:
                _FATTORIZZAZIONE_INCOMPLETA = True
                continue
            for scelta in _prodotto_cartesiano(*insiemi):
                candidato = _interpola(list(zip(ascisse, scelta)), rimasto.variabile)
                if candidato.grado != grado:
                    continue
                candidato = candidato.parte_primitiva().principale
                if candidato.grado != grado or _e_nullo(candidato):
                    continue
                quoziente = rimasto.dividi(candidato)
                if quoziente is not None and quoziente.grado > 0:
                    trovato = (_monico(candidato), quoziente)
                    break
            if trovato is not None:
                break
        if trovato is None:
            # Nessun fattore trovato entro il limite: il residuo è conservato
            # come prodotto esatto, ma la sua irriducibilità non è dimostrata.
            _FATTORIZZAZIONE_INCOMPLETA = True
            break
        fattori.append(trovato[0])
        rimasto = trovato[1]
    if rimasto.grado > 0:
        fattori.append(_monico(rimasto))
    return tuple(sorted(fattori, key=lambda f: (f.grado, f.chiave)))


def _fattori_monici(polinomio: Polinomio) -> tuple[tuple[Polinomio, int], ...]:
    """Fattori monici irriducibili con molteplicità, senza perdere il coefficiente."""
    corrente = _monico(polinomio)
    risultato: list[tuple[Polinomio, int]] = []
    while corrente.grado > 0:
        radici = corrente.radici_razionali()
        if not radici:
            break
        radice = radici[0]
        fattore = Polinomio((-radice, Fraction(1)), corrente.variabile)
        molteplicita = 0
        while corrente.grado > 0:
            quoziente, resto = corrente.dividi_per_lineare(radice)
            if resto != 0:
                break
            corrente = _monico(quoziente)
            molteplicita += 1
        if molteplicita:
            risultato.append((fattore, molteplicita))
    for fattore, molteplicita in _decomposizione_senza_quadrati(corrente):
        for irriducibile in _fattori_irriducibili_senza_radici(fattore):
            risultato.append((irriducibile, molteplicita))
    return tuple(sorted(risultato, key=lambda coppia: (coppia[0].grado, coppia[0].chiave)))


def _divisori(n: int) -> list[int]:
    """Divisori positivi di ``n`` con radice intera esatta (nessun float)."""
    if n == 0:
        return [1]
    risultato = set()
    for i in range(1, _isqrt(n) + 1):
        if n % i == 0:
            risultato.update((i, n // i))
    return sorted(risultato)


def da_nodo(nodo: Any, variabile: str = "x") -> Polinomio | None:
    """Converte un sotto-albero in polinomio, oppure restituisce None."""
    if isinstance(nodo, Numero):
        return Polinomio((nodo.valore,), variabile)
    if isinstance(nodo, Variabile):
        if nodo.nome != variabile:
            return None
        return Polinomio((Fraction(0), Fraction(1)), variabile)
    if isinstance(nodo, Gruppo):
        return da_nodo(nodo.nodo, variabile)
    if not isinstance(nodo, Operazione):
        return None
    op = nodo.operatore
    figli = nodo.figli
    if op == "-" and nodo.unario and len(figli) == 1:
        interno = da_nodo(figli[0], variabile)
        return interno.neg() if interno is not None else None
    if op == "-" and not nodo.unario and len(figli) == 2:
        a, b = (da_nodo(f, variabile) for f in figli)
        return a.somma(b.neg()) if a is not None and b is not None else None
    if op == "+" and not nodo.unario:
        accumulatore = Polinomio((Fraction(0),), variabile)
        for figlio in figli:
            parte = da_nodo(figlio, variabile)
            if parte is None:
                return None
            accumulatore = accumulatore.somma(parte)
        return accumulatore
    if op == "*" and not nodo.unario:
        accumulatore = Polinomio((Fraction(1),), variabile)
        for figlio in figli:
            parte = da_nodo(figlio, variabile)
            if parte is None:
                return None
            accumulatore = accumulatore.prodotto(parte)
        return accumulatore
    if op == "/" and not nodo.unario and len(figli) == 2:
        numeratore = da_nodo(figli[0], variabile)
        denominatore = da_nodo(figli[1], variabile)
        if numeratore is None or denominatore is None or denominatore.grado != 0:
            return None
        divisore = denominatore.coefficienti[0]
        if divisore == 0:
            return None
        return Polinomio(tuple(c / divisore for c in numeratore.coefficienti), variabile)
    if op == "^" and not nodo.unario and len(figli) == 2:
        base = da_nodo(figli[0], variabile)
        esponente = figli[1]
        if base is None or not isinstance(esponente, Numero):
            return None
        n = esponente.valore
        if n.denominator != 1 or n < 0 or n > 32:
            return None
        accumulatore = Polinomio((Fraction(1),), variabile)
        for _ in range(int(n)):
            accumulatore = accumulatore.prodotto(base)
        return accumulatore
    return None


def _mcd_frazione(a: Fraction, b: Fraction) -> Fraction:
    return Fraction(_gcd_int(a.numerator, b.numerator), _lcm(a.denominator, b.denominator))


def _mcm_frazione(a: Fraction, b: Fraction) -> Fraction:
    return Fraction(_lcm(a.numerator, b.numerator), _gcd_int(a.denominator, b.denominator))


def _fattori_primitivi(polinomio: Polinomio) -> dict[tuple[Fraction, ...], tuple[Polinomio, int]]:
    risultato: dict[tuple[Fraction, ...], tuple[Polinomio, int]] = {}
    for fattore, molteplicita in polinomio.parte_primitiva().fattori():
        risultato[fattore.chiave] = (fattore.principale, molteplicita)
    return risultato


def nodo_fattore(polinomio: Polinomio, gruppo: bool = True) -> Any:
    """Rappresenta un fattore: con ``gruppo=False`` non aggiunge parentesi.

    Le parentesi servono quando il fattore è un operando di un prodotto o la
    base di un'esponenziazione. Un fattore unico dopo ``=`` è invece una
    somma semplice e va mostrato senza parentesi.
    """
    nodo = polinomio.a_nodo()
    if not gruppo or len(polinomio.termini()) == 1:
        return nodo
    return Gruppo(nodo)


@dataclass(frozen=True)
class Scomposizione:
    """Coefficiente e fattori distinti di un polinomio, con molteplicità."""

    coefficiente: Fraction
    fattori: tuple[tuple[Polinomio, int], ...]
    polinomio: Polinomio
    completa: bool = True

    def a_nodo(self) -> Any:
        # Un unico fattore senza coefficiente e senza esponente non è un
        # prodotto: la somma va mostrata così com'è, senza parentesi esterne.
        if (self.coefficiente == 1 and len(self.fattori) == 1
                and self.fattori[0][1] == 1):
            return self.fattori[0][0].a_nodo()
        parti: list[Any] = []
        if self.coefficiente != 1 or not self.fattori:
            parti.append(Numero(self.coefficiente))
        for fattore, molteplicita in self.fattori:
            base: Any = nodo_fattore(fattore)
            if molteplicita > 1:
                base = Operazione("^", (base, Numero(molteplicita)))
            parti.append(base)
        if len(parti) == 1:
            return parti[0]
        return Operazione("*", tuple(parti))

    def fattori_ripetuti(self) -> tuple[Polinomio, ...]:
        return tuple(fattore for fattore, n in self.fattori for _ in range(n))

    def testo(self) -> str:
        return _testo_scomposizione(self.coefficiente, self.fattori)


def _testo_scomposizione(coefficiente: Fraction,
                         fattori: tuple[tuple[Polinomio, int], ...]) -> str:
    parti: list[str] = []
    if coefficiente != 1 or not fattori:
        parti.append(str(coefficiente))
    for fattore, molteplicita in fattori:
        corpo = str(fattore)
        if len(fattore.termini()) > 1 or corpo.startswith("-"):
            corpo = f"({corpo})"
        parti.append(f"{corpo}^{molteplicita}" if molteplicita > 1 else corpo)
    return "*".join(parti) or "1"


def scomponi(polinomio: Polinomio) -> Scomposizione:
    """Separazione esatta di coefficiente numerico e fattori monici.

    Il coefficiente esterno è ``contenuto · coefficiente direttivo della parte
    primitiva``: in questo modo la ricostruzione è sempre il polinomio
    originario, anche quando i fattori lineari non sono monici.
    """
    contenuto = polinomio.contenuto()
    if contenuto == 0:
        return Scomposizione(Fraction(0), (), polinomio)
    coefficiente = _coefficiente_direttivo(polinomio)
    primitiva = polinomio.parte_primitiva()
    fattori = primitiva.fattori()
    return Scomposizione(coefficiente, fattori, polinomio,
                         not _FATTORIZZAZIONE_INCOMPLETA)


@dataclass(frozen=True)
class McmStrutturato:
    """MCM costruito con coefficiente, fattori distinti ed esponenti massimi."""

    coefficiente: Fraction
    fattori: tuple[tuple[Polinomio, int], ...]
    variabile: str = "x"
    completa: bool = True

    def fattori_ripetuti(self) -> tuple[Polinomio, ...]:
        return tuple(fattore for fattore, n in self.fattori for _ in range(n))

    def a_polinomio(self) -> Polinomio:
        risultato = Polinomio((self.coefficiente,), self.variabile)
        for fattore in self.fattori_ripetuti():
            risultato = risultato.prodotto(fattore)
        return risultato

    def a_nodo(self) -> Any:
        """Notazione compatta, con esponente per i fattori ripetuti."""
        return Scomposizione(self.coefficiente, self.fattori,
                             self.a_polinomio(), self.completa).a_nodo()

    def testo(self) -> str:
        return _testo_scomposizione(self.coefficiente, self.fattori)

    def a_nodo_ripetuto(self) -> tuple[Any, dict[tuple[int, ...], Polinomio]]:
        """Notazione con una copia per fattore, per poter barrare ogni copia.

        Le chiavi della mappa sono i percorsi MathML reali: ``()`` per il
        fattore unico, ``(i,)`` per i fattori dentro un prodotto.
        """
        copie = self.fattori_ripetuti()
        parti: list[Any] = []
        indici: dict[tuple[int, ...], Polinomio] = {}
        if self.coefficiente != 1 or not copie:
            parti.append(Numero(self.coefficiente))
        for fattore in copie:
            posizione = len(parti)
            percorso: tuple[int, ...] = (
                () if self.coefficiente == 1 and len(copie) == 1 else (posizione,)
            )
            indici[percorso] = fattore
            parti.append(nodo_fattore(fattore))
        if len(parti) == 1:
            if self.coefficiente == 1 and len(copie) == 1:
                parti[0] = copie[0].a_nodo()
            return parti[0], indici
        return Operazione("*", tuple(parti)), indici

    def moltiplicatore_per(self, denominatore: Polinomio) -> tuple[Fraction, tuple[Polinomio, ...]]:
        """Fattori del MCM non già presenti in un denominatore."""
        scomp = scomponi(denominatore)
        richieste = Counter(fattore.chiave for fattore in scomp.fattori_ripetuti())
        rimasti: list[Polinomio] = []
        for fattore in self.fattori_ripetuti():
            chiave = fattore.chiave
            if richieste.get(chiave, 0):
                richieste[chiave] -= 1
            else:
                rimasti.append(fattore)
        return self.coefficiente / scomp.coefficiente, tuple(rimasti)


def fattori_da_barrare(
    denominatore: Polinomio,
    indici: dict[tuple[int, ...], Polinomio],
) -> tuple[tuple[int, ...], ...]:
    """Percorsi MathML delle copie del MCM già contenute in un denominatore."""
    richieste = Counter(
        fattore.chiave for fattore in scomponi(denominatore).fattori_ripetuti()
    )
    barrati: list[tuple[int, ...]] = []
    for percorso, fattore in indici.items():
        chiave = fattore.chiave
        if richieste.get(chiave, 0):
            barrati.append(percorso)
            richieste[chiave] -= 1
    return tuple(barrati)


def mcm_strutturato(polini: Iterable[Polinomio]) -> McmStrutturato:
    """Struttura di presentazione del MCM; il valore calcolato è in ``mcm``.

    La fattorizzazione resta necessaria per mostrare fattori e barrature,
    ma non determina più il polinomio restituito da ``mcm``. Il campo
    ``completa`` segnala se tutti i residui sono stati dimostrati irriducibili.
    """
    elenco = tuple(polini)
    if not elenco:
        return McmStrutturato(Fraction(1), (), "x")
    if any(_e_nullo(polinomio) for polinomio in elenco):
        return McmStrutturato(Fraction(0), (), elenco[0].variabile)
    contenuto = Fraction(1)
    for polinomio in elenco:
        contenuto = _mcm_frazione(contenuto, _coefficiente_direttivo(polinomio))
    completa = True
    fattori: dict[tuple[Fraction, ...], tuple[Polinomio, int]] = {}
    for polinomio in elenco:
        locali = _fattori_primitivi(polinomio)
        completa = completa and not _FATTORIZZAZIONE_INCOMPLETA
        for chiave, valore in locali.items():
            attuale = fattori.get(chiave)
            if attuale is None or valore[1] > attuale[1]:
                fattori[chiave] = valore
    ordinati = tuple(sorted(fattori.values(), key=lambda v: (v[0].grado, v[0].chiave)))
    struttura = McmStrutturato(contenuto, ordinati, elenco[0].variabile, completa)

    # Se la fattorizzazione incompleta ha prodotto un MCM diverso da quello
    # euclideo, la struttura di presentazione non può essere usata come valore:
    # conserva il polinomio corretto come unico residuo e segnala l'incompletezza.
    corretto = mcm(elenco)
    if struttura.a_polinomio() != corretto:
        coefficiente = corretto.coefficienti[-1]
        residuo = _monico(corretto)
        fattori_residui = ((residuo, 1),) if residuo.grado > 0 else ()
        return McmStrutturato(
            coefficiente, fattori_residui, elenco[0].variabile, False
        )
    return struttura


def _mcm_due(a: Polinomio, b: Polinomio) -> Polinomio:
    """MCM di due polinomi non nulli con MCD euclideo e divisioni esatte."""
    divisore = mcd(a, b)
    quoziente_a = a.dividi(divisore)
    quoziente_b = b.dividi(divisore)
    if quoziente_a is None or quoziente_b is None:
        raise ArithmeticError("MCD non divide esattamente i polinomi di partenza")
    return divisore.prodotto(quoziente_a).prodotto(quoziente_b).principale


def mcm(polini: list[Polinomio]) -> Polinomio:
    """Minimo comune multiplo indipendente dalla fattorizzazione completa.

    Il MCD è calcolato con l'algoritmo di Euclide su coefficienti razionali
    esatti; il MCM si ottiene da ``MCD(P,Q)·(P/MCD)·(Q/MCD)`` con divisioni
    polinomiali esatte e coefficiente direttivo positivo.
    """
    elenco = tuple(polini)
    if not elenco:
        return Polinomio((Fraction(1),))
    variabile = elenco[0].variabile
    if any(_e_nullo(polinomio) for polinomio in elenco):
        return Polinomio((Fraction(0),), variabile)
    risultato = Polinomio((Fraction(1),), variabile)
    for polinomio in elenco:
        risultato = _mcm_due(risultato, polinomio)
    return risultato.principale


def mcd(a: Polinomio, b: Polinomio) -> Polinomio:
    """Massimo comune divisore con la convenzione del programma.

    La normalizzazione adottata da Verifichissimo è: contenuto razionale
    positivo, fattori monici e coefficiente direttivo positivo. Ne consegue
    che le unità non comuni non vengono introdotte: per esempio
    ``mcd(2x+3, 3x+2)`` è ``1`` benché i fattori siano monici ``x+3/2`` e
    ``x+2/3``; i coefficienti esterni 2 e 3 restano fuori dal MCD.
    Il MCD è calcolato con l'algoritmo di Euclide: non chiama ``fattori`` né
    ``scomponi``, quindi resta corretto anche se la fattorizzazione completa
    non è disponibile. I polinomi nulli sono gestiti esplicitamente.
    """
    variabile = a.variabile
    a_nullo, b_nullo = _e_nullo(a), _e_nullo(b)
    if a_nullo and b_nullo:
        return Polinomio((Fraction(0),), variabile)
    if a_nullo:
        return b.principale
    if b_nullo:
        return a.principale
    contenuto = _mcd_frazione(
        _coefficiente_direttivo(a), _coefficiente_direttivo(b)
    )
    comune_monico = _mcd_polinomico(a, b)
    risultato = Polinomio(
        tuple(contenuto * coeff for coeff in comune_monico.coefficienti),
        variabile,
    )
    return risultato.principale
