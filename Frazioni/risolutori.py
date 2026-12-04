"""Risolutori modulari per equazioni, disequazioni e sistemi.

Ogni risolutore riconosce una famiglia supportata e restituisce un esito
strutturato. Le equazioni fratte non eliminano i denominatori in automatico:
l'eliminazione è una strategia esplicita. Il comportamento predefinito cerca
candidati dai polinomi e li verifica sempre nell'equazione originaria.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from functools import cmp_to_key
import math
import re
from typing import Any, Iterable

from Motore import equazioni
from Motore.nodi import Gruppo, Numero, Operazione, Radice, Variabile, valore_esatto

from .polynomial import Polinomio, da_nodo, mcm, mcd, mcm_strutturato


class _DenominatoreNulloError(ValueError):
    """Segnala un denominatore identicamente nullo in una frazione algebrica."""


def _semplifica_radice_intera(n: int) -> tuple[int, int]:
    """Restituisce (k, r) con n = k^2 * r e r libero da quadrati (n >= 0)."""
    if n == 0:
        return 0, 1
    k = 1
    r = n
    d = 2
    while d * d <= r:
        while r % (d * d) == 0:
            k *= d
            r //= d * d
        d += 1
    return k, r


def _semplifica_radice_frazionaria(valore: Fraction) -> tuple[Fraction, int]:
    """Restituisce (k, r) con valore = k^2 * r, k >= 0 razionale e r intero libero da quadrati."""
    if valore == 0:
        return Fraction(0), 1
    kn, rn = _semplifica_radice_intera(valore.numerator)
    kd, rd = _semplifica_radice_intera(valore.denominator)
    # sqrt(kn^2 * rn / (kd^2 * rd)) = (kn / (kd * rd)) * sqrt(rn * rd)
    k_raw = Fraction(kn, kd * rd)
    k2, r_clean = _semplifica_radice_intera(rn * rd)
    return k_raw * k2, r_clean


@dataclass(frozen=True)
class NumeroQuadratico:
    """Numero reale esatto della forma a + b * sqrt(r), con r > 1 libero da quadrati."""

    a: Fraction
    b: Fraction
    r: int = 1

    def __post_init__(self) -> None:
        a = Fraction(self.a)
        b = Fraction(self.b)
        r = int(self.r)
        if b == 0 or r == 1:
            object.__setattr__(self, "a", a + b)
            object.__setattr__(self, "b", Fraction(0))
            object.__setattr__(self, "r", 1)
        else:
            k, rc = _semplifica_radice_intera(r)
            object.__setattr__(self, "a", a)
            object.__setattr__(self, "b", b * k)
            object.__setattr__(self, "r", rc)

    def come_frazione(self) -> Fraction | None:
        return self.a if self.b == 0 else None

    def valore_approssimato(self) -> float:
        return float(self.a) + float(self.b) * math.sqrt(self.r)

    def _compatibile(self, altro: Any) -> "NumeroQuadratico":
        if isinstance(altro, (int, Fraction)):
            return NumeroQuadratico(Fraction(altro), Fraction(0), self.r)
        if isinstance(altro, NumeroQuadratico):
            if altro.b == 0:
                return NumeroQuadratico(altro.a, Fraction(0), self.r)
            if self.b == 0:
                return altro
            if self.r != altro.r:
                raise ValueError("Radicandi incompatibili nell'aritmetica quadratica")
            return altro
        raise TypeError(f"Tipo non supportato: {type(altro)}")

    def __add__(self, altro: Any) -> "NumeroQuadratico":
        o = self._compatibile(altro)
        r = o.r if self.b == 0 else self.r
        return NumeroQuadratico(self.a + o.a, self.b + o.b, r)

    def __radd__(self, altro: Any) -> "NumeroQuadratico":
        return self.__add__(altro)

    def __neg__(self) -> "NumeroQuadratico":
        return NumeroQuadratico(-self.a, -self.b, self.r)

    def __sub__(self, altro: Any) -> "NumeroQuadratico":
        return self.__add__(-self._compatibile(altro))

    def __rsub__(self, altro: Any) -> "NumeroQuadratico":
        return self._compatibile(altro).__sub__(self)

    def __mul__(self, altro: Any) -> "NumeroQuadratico":
        o = self._compatibile(altro)
        r = o.r if self.b == 0 else self.r
        return NumeroQuadratico(self.a * o.a + self.b * o.b * r,
                                self.a * o.b + self.b * o.a, r)

    def __rmul__(self, altro: Any) -> "NumeroQuadratico":
        return self.__mul__(altro)

    def __truediv__(self, altro: Any) -> "NumeroQuadratico":
        o = self._compatibile(altro)
        if o.a == 0 and o.b == 0:
            raise ZeroDivisionError("Divisione per zero")
        r = o.r if self.b == 0 else self.r
        norma = o.a * o.a - o.b * o.b * r
        if norma == 0:
            raise ZeroDivisionError("Divisione per zero")
        coniugato = NumeroQuadratico(o.a, -o.b, r)
        num = self * coniugato
        return NumeroQuadratico(num.a / norma, num.b / norma, num.r)

    def __pow__(self, esp: int) -> "NumeroQuadratico":
        if esp == 0:
            return NumeroQuadratico(Fraction(1), Fraction(0), 1)
        if esp < 0:
            return NumeroQuadratico(Fraction(1), Fraction(0), 1) / (self ** (-esp))
        ris = NumeroQuadratico(Fraction(1), Fraction(0), 1)
        base = self
        e = esp
        while e > 0:
            if e & 1:
                ris = ris * base
            base = base * base
            e >>= 1
        return ris

    def __eq__(self, altro: object) -> bool:
        if isinstance(altro, (int, Fraction)):
            return self.b == 0 and self.a == Fraction(altro)
        if isinstance(altro, NumeroQuadratico):
            return self.a == altro.a and self.b == altro.b and (self.b == 0 or self.r == altro.r)
        return False

    def __lt__(self, altro: Any) -> bool:
        if isinstance(altro, (int, Fraction)):
            return self.valore_approssimato() < float(altro)
        if isinstance(altro, NumeroQuadratico):
            return self.valore_approssimato() < altro.valore_approssimato()
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.a, self.b, self.r))

    def a_nodo(self) -> Any:
        if self.b == 0:
            return Numero(self.a)
        rad = Radice(Numero(2), Numero(self.r))
        abs_b = abs(self.b)
        if abs_b == 1:
            termine_rad = rad
        elif abs_b.denominator == 1:
            termine_rad = Operazione("*", (Numero(abs_b), rad))
        else:
            num_r = rad if abs_b.numerator == 1 else Operazione("*", (Numero(abs_b.numerator), rad))
            termine_rad = Operazione("/", (num_r, Numero(abs_b.denominator)))
        if self.b < 0:
            termine_rad = Operazione("-", (termine_rad,), unario=True)
        if self.a == 0:
            return termine_rad
        return Operazione("+", (Numero(self.a), termine_rad))

    def __str__(self) -> str:
        if self.b == 0:
            return str(self.a)
        segno_b = "-" if self.b < 0 else ""
        abs_b = abs(self.b)
        rad_txt = f"√{self.r}"
        if abs_b == 1:
            parte_b = f"{segno_b}{rad_txt}"
        elif abs_b.denominator == 1:
            parte_b = f"{segno_b}{abs_b.numerator}{rad_txt}"
        else:
            pref = "" if abs_b.numerator == 1 else str(abs_b.numerator)
            parte_b = f"{segno_b}{pref}{rad_txt}/{abs_b.denominator}"
        if self.a == 0:
            return parte_b
        if self.b > 0:
            return f"{self.a}+{parte_b}"
        return f"{self.a}{parte_b}"


def _radici_esatte_polinomio(polinomio: Polinomio) -> tuple[list[Fraction | NumeroQuadratico], bool]:
    """Restituisce tutte le radici reali esatte (razionali e quadratiche) e se la risoluzione è completa."""
    if polinomio.grado <= 0:
        return [], True
    radici: list[Fraction | NumeroQuadratico] = []
    completa = True
    for fattore, _ in polinomio.fattori():
        if fattore.grado == 1:
            a, b = fattore.coefficienti[1], fattore.coefficienti[0]
            radici.append(-b / a)
        elif fattore.grado == 2:
            c, b, a = fattore.coefficienti[0], fattore.coefficienti[1], fattore.coefficienti[2]
            delta = b * b - 4 * a * c
            if delta < 0:
                continue
            if delta == 0:
                radici.append(-b / (2 * a))
                continue
            k, r = _semplifica_radice_frazionaria(delta)
            if r == 1:
                radici.append((-b - k) / (2 * a))
                radici.append((-b + k) / (2 * a))
            else:
                base = -b / (2 * a)
                coeff = k / (2 * a)
                radici.append(NumeroQuadratico(base, -abs(coeff), r))
                radici.append(NumeroQuadratico(base, abs(coeff), r))
        else:
            raz = fattore.radici_razionali()
            radici.extend(raz)
            if len(raz) < fattore.grado:
                completa = False
    unici: list[Fraction | NumeroQuadratico] = []
    for r in radici:
        if not any(r == u for u in unici):
            unici.append(r)
    unici.sort(key=lambda v: float(v) if isinstance(v, Fraction) else v.valore_approssimato())
    return unici, completa


def _confronta_reale(x: Fraction | NumeroQuadratico, y: Fraction | NumeroQuadratico) -> int:
    """Confronto esatto (-1, 0, +1) tra Fraction e/o NumeroQuadratico."""
    qx = x if isinstance(x, NumeroQuadratico) else NumeroQuadratico(x, Fraction(0), 1)
    qy = y if isinstance(y, NumeroQuadratico) else NumeroQuadratico(y, Fraction(0), 1)
    if qx == qy:
        return 0
    if qx.b == 0 and qy.b == 0:
        return -1 if qx.a < qy.a else 1
    if qx.b != 0 and qy.b == 0:
        # a + b*sqrt(r) vs q
        diff = qy.a - qx.a
        if qx.b > 0:
            if diff <= 0:
                return 1
            return -1 if qx.b * qx.b * qx.r < diff * diff else 1
        else:
            if diff >= 0:
                return -1
            return -1 if qx.b * qx.b * qx.r > diff * diff else 1
    if qx.b == 0 and qy.b != 0:
        return -_confronta_reale(qy, qx)
    # Entrambi quadratici con lo stesso radicando: il confronto resta esatto.
    if qx.r == qy.r:
        return _confronta_reale(qx - qy, Fraction(0))
    # Radicandi diversi: il vecchio fallback approssimato poteva invertire
    # l'ordine quando i valori float coincidevano. Si confronta il segno di
    # E = (qx.a-qy.a) + qx.b*sqrt(qx.r) - qy.b*sqrt(qy.r) senza float.
    a = qx.a - qy.a
    b = qx.b
    c = -qy.b
    r = qx.r
    s = qy.r
    segno_p = _confronta_reale(NumeroQuadratico(a, b, r), Fraction(0))
    segno_q = 1 if c > 0 else -1
    if segno_p == segno_q:
        return segno_p
    # Segni opposti: confronta i moduli. P^2 = a^2 + b^2*r + 2*a*b*sqrt(r)
    # ha lo stesso radicando r, quindi usa il ramo esatto gia' presente.
    differenza_quadrati = NumeroQuadratico(
        a * a + b * b * r - c * c * s, 2 * a * b, r
    )
    confronto_moduli = _confronta_reale(differenza_quadrati, Fraction(0))
    if confronto_moduli > 0:
        return segno_p
    if confronto_moduli < 0:
        return segno_q
    # Non accade con radicandi quadrati-liberi distinti e coefficienti non nulli.
    return 0


def _campione_razionale_tra(
    inizio: Fraction | NumeroQuadratico | None,
    fine: Fraction | NumeroQuadratico | None,
) -> Fraction:
    """Restituisce un campione razionale strettamente compreso tra inizio e fine."""
    if inizio is None and fine is None:
        return Fraction(0)
    if inizio is None:
        assert fine is not None
        f_val = int(math.floor(float(fine) if isinstance(fine, Fraction) else fine.valore_approssimato())) - 1
        q = Fraction(f_val)
        while _confronta_reale(q, fine) >= 0:
            q -= 1
        return q
    if fine is None:
        i_val = int(math.ceil(float(inizio) if isinstance(inizio, Fraction) else inizio.valore_approssimato())) + 1
        q = Fraction(i_val)
        while _confronta_reale(inizio, q) >= 0:
            q += 1
        return q
    approx_i = float(inizio) if isinstance(inizio, Fraction) else inizio.valore_approssimato()
    approx_f = float(fine) if isinstance(fine, Fraction) else fine.valore_approssimato()
    den = 64
    while True:
        q = Fraction(round((approx_i + approx_f) * 0.5 * den), den)
        if _confronta_reale(inizio, q) < 0 and _confronta_reale(q, fine) < 0:
            return q
        den *= 4
        if den > 2**30:
            return Fraction((approx_i + approx_f) * 0.5).limit_denominator(10**9)


def _valuta_nodo_esatto(nodo: Any, variabile: str, valore: Fraction | NumeroQuadratico) -> NumeroQuadratico:
    if isinstance(nodo, Numero):
        return NumeroQuadratico(nodo.valore, Fraction(0), 1)
    if isinstance(nodo, Variabile):
        if nodo.nome != variabile:
            raise ValueError(f"Variabile non supportata: {nodo.nome}")
        return valore if isinstance(valore, NumeroQuadratico) else NumeroQuadratico(valore, Fraction(0), 1)
    if isinstance(nodo, Gruppo):
        return _valuta_nodo_esatto(nodo.nodo, variabile, valore)
    if isinstance(nodo, Operazione):
        vals = [_valuta_nodo_esatto(f, variabile, valore) for f in nodo.figli]
        if nodo.unario:
            return -vals[0] if nodo.operatore == "-" else vals[0]
        if nodo.operatore == "+":
            acc = NumeroQuadratico(Fraction(0), Fraction(0), 1)
            for v in vals:
                acc = acc + v
            return acc
        if nodo.operatore == "-":
            return vals[0] - vals[1]
        if nodo.operatore == "*":
            acc = NumeroQuadratico(Fraction(1), Fraction(0), 1)
            for v in vals:
                acc = acc * v
            return acc
        if nodo.operatore == "/":
            return vals[0] / vals[1]
        if nodo.operatore == "^" and len(vals) == 2:
            esp = vals[1].come_frazione()
            if esp is None or esp.denominator != 1:
                raise ValueError("Esponente non intero")
            return vals[0] ** int(esp)
    raise ValueError("Nodo non valutabile esattamente")


@dataclass
class RisultatoRisoluzione:
    stato: str
    soluzioni: list[Fraction] = field(default_factory=list)
    escluse: list[Fraction] = field(default_factory=list)
    condizioni: tuple[str, ...] = ()
    verifiche: dict[str, bool] = field(default_factory=dict)
    mcm_denominatori: str | None = None
    note: tuple[str, ...] = ()

    @property
    def descrizione(self) -> str:
        return {
            "determinata": "una soluzione",
            "multiple": "più soluzioni",
            "impossibile": "nessuna soluzione",
            "identita": "identità",
            "ammissibili": "tutti i valori ammissibili",
            "non_supportata": "famiglia non supportata",
        }.get(self.stato, self.stato)


@dataclass(frozen=True)
class EspressioneRazionale:
    numeratore: Polinomio
    denominatore: Polinomio
    condizioni: tuple[str, ...]
    limiti: tuple[str, ...] = ()

    @property
    def ridotta(self) -> "EspressioneRazionale":
        divisore = mcd(self.numeratore, self.denominatore)
        n = self.numeratore.dividi(divisore)
        d = self.denominatore.dividi(divisore)
        if n is None or d is None:
            return self
        return EspressioneRazionale(n, d, self.condizioni, self.limiti)


def _unico(nodo: Any, variabile: str) -> bool:
    try:
        return all(not isinstance(v, Variabile) or v.nome == variabile
                   for _, v in _iter_variabili(nodo))
    except TypeError:
        return False


def _iter_variabili(nodo: Any):
    if isinstance(nodo, Variabile):
        yield nodo
        return
    if isinstance(nodo, Operazione):
        figli = nodo.figli
    elif isinstance(nodo, Gruppo):
        figli = (nodo.nodo,)
    elif isinstance(nodo, Radice):
        figli = (nodo.indice, nodo.radicando)
    else:
        figli = ()
    for figlio in figli:
        yield from _iter_variabili(figlio)


def da_espressione(nodo: Any, variabile: str = "x") -> EspressioneRazionale | None:
    """Converte un AST in frazione di polinomi, quando supportato."""

    def ricorrente(attuale: Any) -> EspressioneRazionale | None:
        if isinstance(attuale, Gruppo):
            return ricorrente(attuale.nodo)
        polinomio = da_nodo(attuale, variabile)
        if polinomio is not None:
            return EspressioneRazionale(polinomio, Polinomio((Fraction(1),)), (), ())
        if not isinstance(attuale, Operazione):
            return None
        op = attuale.operatore
        figli = attuale.figli
        if op == "-" and attuale.unario and len(figli) == 1:
            interno = ricorrente(figli[0])
            if interno is None:
                return None
            return EspressioneRazionale(interno.numeratore.neg(), interno.denominatore,
                                        interno.condizioni, interno.limiti)
        if op == "-" and not attuale.unario and len(figli) == 2:
            a, b = ricorrente(figli[0]), ricorrente(figli[1])
            return _combina(a, b, "sottrazione")
        if op == "+" and not attuale.unario:
            accumulatore: EspressioneRazionale | None = EspressioneRazionale(
                Polinomio((Fraction(0),)), Polinomio((Fraction(1),)), (), ())
            for figlio in figli:
                accumulatore = _combina(accumulatore, ricorrente(figlio), "somma")
                if accumulatore is None:
                    return None
            return accumulatore
        if op == "*" and not attuale.unario:
            accumulatore = EspressioneRazionale(
                Polinomio((Fraction(1),)), Polinomio((Fraction(1),)), (), ())
            for figlio in figli:
                accumulatore = _combina(accumulatore, ricorrente(figlio), "prodotto")
                if accumulatore is None:
                    return None
            return accumulatore
        if op == "/" and not attuale.unario and len(figli) == 2:
            a, b = ricorrente(figli[0]), ricorrente(figli[1])
            return _combina(a, b, "divisione", attuale.figli[1])
        if op == "^" and not attuale.unario and len(figli) == 2:
            base = ricorrente(figli[0])
            esponente = figli[1]
            if base is None or not isinstance(esponente, Numero):
                return None
            n = esponente.valore
            if n.denominator != 1 or n < 0 or n > 12:
                return None
            risultato = EspressioneRazionale(
                Polinomio((Fraction(1),)), Polinomio((Fraction(1),)), (), ())
            for _ in range(int(n)):
                risultato = _combina(risultato, base, "prodotto")
                if risultato is None:
                    return None
            return risultato
        return None

    def _combina(a: EspressioneRazionale | None, b: EspressioneRazionale | None,
                 operazione: str, nodo_divisore: Any = None) -> EspressioneRazionale | None:
        if a is None or b is None:
            return None
        condizioni = tuple(dict.fromkeys(a.condizioni + b.condizioni))
        limiti = tuple(dict.fromkeys(a.limiti + b.limiti))
        if operazione == "somma":
            n = a.numeratore.prodotto(b.denominatore).somma(b.numeratore.prodotto(a.denominatore))
            d = a.denominatore.prodotto(b.denominatore)
        elif operazione == "sottrazione":
            n = a.numeratore.prodotto(b.denominatore).somma(b.numeratore.neg().prodotto(a.denominatore))
            d = a.denominatore.prodotto(b.denominatore)
        elif operazione == "prodotto":
            n, d = a.numeratore.prodotto(b.numeratore), a.denominatore.prodotto(b.denominatore)
        else:
            if b.numeratore.grado == 0 and b.numeratore.coefficienti[0] == 0:
                raise _DenominatoreNulloError("Denominatore identicamente nullo")
            if b.numeratore.grado > 0:
                radici, completa_den = _radici_esatte_polinomio(b.numeratore)
                condizioni += tuple(f"{variabile}≠{r}" for r in radici)
                if not completa_den:
                    limiti += ("numeratore_del_divisore_non_risolto",)
            n = a.numeratore.prodotto(b.denominatore)
            d = a.denominatore.prodotto(b.numeratore)
        if d.grado == 0 and d.coefficienti[0] == 0:
            raise _DenominatoreNulloError("Denominatore identicamente nullo")
        return EspressioneRazionale(n, d, condizioni, limiti)

    return ricorrente(nodo)


def sostituisci_variabili(nodo: Any, valori: dict[str, Fraction]) -> Any:
    if isinstance(nodo, Variabile) and nodo.nome in valori:
        return Numero(valori[nodo.nome])
    if isinstance(nodo, Operazione):
        return Operazione(nodo.operatore,
                          tuple(sostituisci_variabili(f, valori) for f in nodo.figli),
                          nodo.unario)
    if isinstance(nodo, Gruppo):
        return Gruppo(sostituisci_variabili(nodo.nodo, valori), nodo.esplicito)
    if isinstance(nodo, Radice):
        return Radice(sostituisci_variabili(nodo.indice, valori),
                      sostituisci_variabili(nodo.radicando, valori))
    return nodo


def _valori_originari(equazione: Any, valore: Fraction | NumeroQuadratico, variabile: str) -> tuple[Any, Any] | None:
    try:
        if isinstance(valore, Fraction):
            sx = valore_esatto(sostituisci_variabili(equazione.sinistra.radice, {variabile: valore}))
            dx = valore_esatto(sostituisci_variabili(equazione.destra.radice, {variabile: valore}))
            return sx, dx
        sx_q = _valuta_nodo_esatto(equazione.sinistra.radice, variabile, valore)
        dx_q = _valuta_nodo_esatto(equazione.destra.radice, variabile, valore)
        return sx_q, dx_q
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def risolvi_equazione_fratta(testo: str, *, variabile: str = "x",
                             eliminare_denominatori: bool = False) -> RisultatoRisoluzione:
    """Risolve un'equazione fratta supportata, verificando sempre l'originale."""
    eq = equazioni.da_testo(testo)
    try:
        sx = da_espressione(eq.sinistra.radice, variabile)
        dx = da_espressione(eq.destra.radice, variabile)
    except _DenominatoreNulloError:
        return RisultatoRisoluzione("non_valida", note=("denominatore identicamente nullo",))
    if sx is None or dx is None:
        return RisultatoRisoluzione("non_supportata", note=("espressione non polinomiale",))
    differenza = _combina_pubblica(sx, dx, "sottrazione")
    if differenza is None:
        return RisultatoRisoluzione("non_supportata", note=("sottrazione non supportata",))
    condizioni = tuple(dict.fromkeys(sx.condizioni + dx.condizioni))
    limiti = tuple(dict.fromkeys(sx.limiti + dx.limiti + differenza.limiti))
    numeratore, denominatore = differenza.numeratore, differenza.denominatore
    mcm_testo = None
    if eliminare_denominatori:
        commune = mcm_strutturato([sx.denominatore, dx.denominatore])
        mcm_testo = commune.testo()
    if numeratore.grado == 0 and numeratore.coefficienti[0] == 0:
        stato = "identita" if denominatore.grado == 0 else "ammissibili"
        return RisultatoRisoluzione(stato, condizioni=condizioni, mcm_denominatori=mcm_testo,
                                    note=limiti)
    candidati, risoluzione_completa = _radici_esatte_polinomio(numeratore)
    if not risoluzione_completa and "radici_non_risolvibili_esattamente" not in limiti:
        limiti = limiti + ("radici_non_risolvibili_esattamente",)
    ammessi: list[Any] = []
    escluse: list[Any] = []
    verifiche: dict[str, bool] = {}
    for candidato in candidati:
        copy = _valori_originari(eq, candidato, variabile)
        den_val = _valuta_nodo_esatto(denominatore.a_nodo(), variabile, candidato)
        valido = copy is not None and copy[0] == copy[1] and den_val != 0
        verifiche[str(candidato)] = valido
        (ammessi if valido else escluse).append(candidato)
    if ammessi:
        stato = "determinata" if len(ammessi) == 1 else "multiple"
    elif not risoluzione_completa:
        stato = "non_risolvibile"
    else:
        stato = "impossibile"
    return RisultatoRisoluzione(stato, ammessi, escluse, condizioni, verifiche,
                                mcm_testo, limiti)


def _combina_pubblica(a: EspressioneRazionale, b: EspressioneRazionale,
                      operazione: str) -> EspressioneRazionale | None:
    """Sottrazione razionale usata dal risolutore dell'equazione."""
    if operazione != "sottrazione":
        return None
    n = a.numeratore.prodotto(b.denominatore).somma(b.numeratore.neg().prodotto(a.denominatore))
    d = a.denominatore.prodotto(b.denominatore)
    if d.grado == 0 and d.coefficienti[0] == 0:
        return None
    return EspressioneRazionale(n, d, tuple(dict.fromkeys(a.condizioni + b.condizioni)),
                                tuple(dict.fromkeys(a.limiti + b.limiti)))


@dataclass
class Intervallo:
    inizio: Fraction | None
    fine: Fraction | None
    aperto_inizio: bool = True
    aperto_fine: bool = True
    segno_numeratore: int = 0
    segno_denominatore: int = 0
    segno_frazione: int = 0
    soluzione: bool = False

    def __str__(self) -> str:
        sinistra = "-∞" if self.inizio is None else str(self.inizio)
        destra = "+∞" if self.fine is None else str(self.fine)
        a = "(" if self.aperto_inizio else "["
        b = ")" if self.aperto_fine else "]"
        return f"{a}{sinistra}; {destra}{b}"


@dataclass
class StudioSegno:
    frazione: str
    operatore: str
    punti: list[Fraction]
    zeri_numeratore: list[Fraction]
    zeri_denominatore: list[Fraction]
    fattori: dict[str, tuple[tuple[Fraction, ...], tuple[Fraction, ...]]]
    intervalli: list[Intervallo]
    condizioni: tuple[str, ...]
    note: tuple[str, ...] = ()
    confronto_numerico: bool = False
    punti_soluzione: tuple[Fraction, ...] = ()

    @property
    def soluzione(self) -> list[Intervallo]:
        """Insieme soluzione canonico, compresi gli eventuali punti isolati.

        Tabella, diagramma e formattazione testuale leggono tutti questa
        proprietà: non esistono due algoritmi indipendenti per gli estremi.
        """
        risultato = [i for i in self.intervalli if i.soluzione]
        for punto in self.punti_soluzione:
            if any(i.inizio == punto and i.fine == punto
                   and not i.aperto_inizio and not i.aperto_fine
                   for i in risultato):
                continue
            risultato.append(Intervallo(
                punto, punto, False, False,
                segno_numeratore=0, segno_denominatore=0,
                segno_frazione=0, soluzione=True,
            ))
        # None ha significati diversi nei due estremi: come inizio e' -∞ e
        # precede qualunque valore; come fine e' +∞ e segue qualunque valore.
        # Il confronto fra estremi deve restare esatto: mescolare Fraction e
        # NumeroQuadratico con il confronto naturale solleva TypeError.
        def confronto(a: Intervallo, b: Intervallo) -> int:
            if (a.inizio is None) != (b.inizio is None):
                return -1 if a.inizio is None else 1
            if a.inizio is not None and b.inizio is not None:
                esito = _confronta_reale(a.inizio, b.inizio)
                if esito:
                    return esito
            if (a.fine is None) != (b.fine is None):
                return -1 if b.fine is None else 1
            if a.fine is not None and b.fine is not None:
                esito = _confronta_reale(a.fine, b.fine)
                if esito:
                    return esito
            return 0

        risultato.sort(key=cmp_to_key(confronto))
        return risultato


def _segno(valore: Fraction) -> int:
    return (valore > 0) - (valore < 0)


def studia_segno(testo: str, operatore: str = ">", *, variabile: str = "x") -> StudioSegno:
    """Studio del segno di una frazione algebrica su intervalli esatti."""
    operatore = {"<=": "≤", ">=": "≥"}.get(operatore, operatore)
    if operatore not in (">", "<", "≥", "≤"):
        raise ValueError(f"Operatore non supportato: {operatore}")
    espressione = da_espressione(__import__("Motore").parser.parse(testo), variabile)
    if espressione is None:
        return StudioSegno(testo, operatore, [], [], [], {}, [], (), ("espressione non supportata",))

    # Espressione numericamente-zero: evita la riduzione (il contenuto del
    # polinomio nullo è zero) e valuta direttamente il confronto con 0.
    if (all(c == 0 for c in espressione.numeratore.coefficienti)
            and espressione.denominatore.grado == 0
            and espressione.denominatore.coefficienti[0] != 0):
        vero = {
            ">": False, "<": False, "≥": True, "≤": True,
        }[operatore]
        intervallo_numerico = Intervallo(None, None, True, True, 0, 1, 0, vero)
        return StudioSegno(
            testo, operatore, [], [], [], {},
            [intervallo_numerico] if vero else [],
            espressione.condizioni, (), confronto_numerico=True,
        )

    ridotta = espressione.ridotta

    # Dopo le semplificazioni può restare un confronto tra soli numeri.
    # In quel caso la verità non dipende da x: S=R oppure S=∅.  Il confronto
    # è tra frazioni esatte, mai tra numeri approssimati.
    if ridotta.numeratore.grado == 0 and espressione.denominatore.grado == 0:
        denominatore = espressione.denominatore.coefficienti[0]
        if denominatore != 0:
            valore = Fraction(ridotta.numeratore.coefficienti[0]) / Fraction(denominatore)
            vero = {
                ">": valore > 0, "<": valore < 0,
                "≥": valore >= 0, "≤": valore <= 0,
            }[operatore]
            intervallo_numerico = Intervallo(
                None, None, True, True, _segno(valore), 1, _segno(valore), vero,
            )
            return StudioSegno(
                testo, operatore, [], [], [], {},
                [intervallo_numerico] if vero else [],
                espressione.condizioni, (), confronto_numerico=True,
            )

    zeri_n, completa_n = _radici_esatte_polinomio(ridotta.numeratore)
    zeri_d, completa_d = _radici_esatte_polinomio(espressione.denominatore)
    punti: list[Any] = []
    for z in zeri_n + zeri_d:
        if not any(_confronta_reale(z, p) == 0 for p in punti):
            punti.append(z)
    punti.sort(key=lambda v: float(v) if isinstance(v, Fraction) else v.valore_approssimato())
    fattori: dict[str, tuple[tuple[Any, ...], tuple[Fraction, ...]]] = {}
    for nome, polinomio in (("numeratore", ridotta.numeratore), ("denominatore", ridotta.denominatore)):
        zeri_fattore: list[Any] = []
        segni: list[Fraction] = []
        fattori_estratti = polinomio.fattori()
        campione_ref = _campione_razionale_tra(punti[-1] if punti else None, None)
        for fattore, molteplicita in fattori_estratti:
            radici, _ = _radici_esatte_polinomio(fattore)
            zeri_fattore.extend(radici * molteplicita)
            segni.append(fattore.valuta(campione_ref))
        unici_f: list[Any] = []
        for z in zeri_fattore:
            if not any(_confronta_reale(z, u) == 0 for u in unici_f):
                unici_f.append(z)
        unici_f.sort(key=lambda v: float(v) if isinstance(v, Fraction) else v.valore_approssimato())
        fattori[nome] = (tuple(unici_f), tuple(segni))
    limiti: list[str] = list(espressione.limiti)
    if ridotta.numeratore.grado > 0 and not completa_n:
        limiti.append("zeri_numeratore_parziali")
    if espressione.denominatore.grado > 0 and not completa_d:
        limiti.append("zeri_denominatore_parziali")
    estremi: list[Any] = [None, *punti, None]
    intervalli: list[Intervallo] = []
    for i in range(len(estremi) - 1):
        inizio, fine = estremi[i], estremi[i + 1]
        campione = _campione_razionale_tra(inizio, fine)
        sn = _segno(ridotta.numeratore.valuta(campione))
        sd = _segno(ridotta.denominatore.valuta(campione))
        sf = sn * sd
        resolutiva = sf > 0 if operatore in (">", "≥") else sf < 0
        intervalli.append(Intervallo(inizio, fine, True, True, sn, sd, sf, resolutiva))
    for intervallo in intervalli:
        includi_fine = (any(_confronta_reale(intervallo.fine, z) == 0 for z in zeri_n)
                        if intervallo.fine is not None else False) and operatore in ("≥", "≤") and intervallo.soluzione
        includi_inizio = (any(_confronta_reale(intervallo.inizio, z) == 0 for z in zeri_n)
                          if intervallo.inizio is not None else False) and operatore in ("≥", "≤") and intervallo.soluzione
        intervallo.aperto_fine = not includi_fine
        intervallo.aperto_inizio = not includi_inizio
    # Con disequazioni non strette uno zero a molteplicità pari può essere
    # l'unico punto ammesso: va conservato come soluzione canonica anche se
    # nessun intervallo adiacente è soluzione (per esempio (x+1)²≤0).
    punti_soluzione: tuple[Fraction, ...] = ()
    if operatore in ("≥", "≤"):
        esclusi = set(_esclusi_da_condizioni(espressione.condizioni))
        gia_inclusi = {
            i.inizio for i in intervalli
            if i.soluzione and i.inizio is not None and not i.aperto_inizio
        } | {
            i.fine for i in intervalli
            if i.soluzione and i.fine is not None and not i.aperto_fine
        }
        punti_soluzione = tuple(sorted(
            z for z in zeri_n if z not in zeri_d and z not in esclusi
            and z not in gia_inclusi
        ))
    return StudioSegno(testo, operatore, punti, zeri_n, zeri_d, fattori,
                       intervalli, espressione.condizioni, tuple(limiti),
                       punti_soluzione=punti_soluzione)


def _esclusi_da_condizioni(condizioni: Iterable[str]) -> list[Fraction]:
    """Traduce etichette ``x≠a`` (o ``x!=a``) in valori esatti."""
    esclusi: set[Fraction] = set()
    for condizione in condizioni:
        corrispondenza = re.fullmatch(r"\s*[A-Za-z_]\w*\s*(?:≠|!=)\s*(.+?)\s*", str(condizione))
        if not corrispondenza:
            continue
        try:
            esclusi.add(Fraction(corrispondenza.group(1).replace(" ", "")))
        except (ValueError, ZeroDivisionError):
            continue
    return sorted(esclusi)


def _intervallo_tagliato(intervallo: Intervallo, esclusi: list[Fraction]) -> list[Intervallo]:
    """Taglia un intervallo attorno ai punti esclusi, conservando i segni."""
    parti: list[Intervallo] = []
    corrente = intervallo
    for punto in esclusi:
        if corrente.inizio is not None and punto <= corrente.inizio:
            if punto == corrente.inizio and not corrente.aperto_inizio:
                corrente = Intervallo(
                    corrente.inizio, corrente.fine, True, corrente.aperto_fine,
                    corrente.segno_numeratore, corrente.segno_denominatore,
                    corrente.segno_frazione, corrente.soluzione,
                )
            continue
        if corrente.fine is not None and punto >= corrente.fine:
            if punto == corrente.fine and not corrente.aperto_fine:
                corrente = Intervallo(
                    corrente.inizio, corrente.fine, corrente.aperto_inizio, True,
                    corrente.segno_numeratore, corrente.segno_denominatore,
                    corrente.segno_frazione, corrente.soluzione,
                )
            continue
        parti.append(Intervallo(
            corrente.inizio, punto, corrente.aperto_inizio, True,
            corrente.segno_numeratore, corrente.segno_denominatore,
            corrente.segno_frazione, corrente.soluzione,
        ))
        corrente = Intervallo(
            punto, corrente.fine, True, corrente.aperto_fine,
            corrente.segno_numeratore, corrente.segno_denominatore,
            corrente.segno_frazione, corrente.soluzione,
        )
    parti.append(corrente)
    return parti


def confronto_numerico(sinistra: str, destra: str, operatore: str,
                       condizioni: Iterable[str] = ()) -> StudioSegno:
    """Risolve un confronto tra due numeri esatti come S=R oppure S=∅."""
    operatore = {"<=": "≤", ">=": "≥"}.get(operatore, operatore)
    if operatore not in (">", "<", "≥", "≤"):
        raise ValueError(f"Operatore non supportato: {operatore}")
    parser = __import__("Motore").parser
    valore_sx = valore_esatto(parser.parse(str(sinistra)))
    valore_dx = valore_esatto(parser.parse(str(destra)))
    vero = {
        ">": valore_sx > valore_dx, "<": valore_sx < valore_dx,
        "≥": valore_sx >= valore_dx, "≤": valore_sx <= valore_dx,
    }[operatore]
    segno = _segno(valore_sx - valore_dx)
    studio = StudioSegno(
        f"{sinistra}{operatore}{destra}", operatore, [], [], [], {},
        [Intervallo(None, None, True, True, segno, 1, segno, vero)] if vero else [],
        tuple(condizioni), (), confronto_numerico=True,
    )
    return interseconda_condizioni(studio)


def interseconda_condizioni(studio: StudioSegno) -> StudioSegno:
    """Interseca l'insieme soluzione con le condizioni di esistenza.

    È necessario soprattutto quando il confronto è diventato puramente
    numerico: in quel caso ``S=R`` o ``S=∅`` vanno comunque intersecati con
    eventuali condizioni come ``x≠2``.
    """
    esclusi = _esclusi_da_condizioni(studio.condizioni)
    if not esclusi:
        return studio
    intervalli: list[Intervallo] = []
    for intervallo in studio.intervalli:
        intervalli.extend(_intervallo_tagliato(intervallo, esclusi))
    punti = sorted(set(studio.punti) | set(esclusi))
    punti_soluzione = tuple(p for p in studio.punti_soluzione if p not in esclusi)
    return StudioSegno(
        studio.frazione, studio.operatore, punti, studio.zeri_numeratore,
        studio.zeri_denominatore, studio.fattori, intervalli, studio.condizioni,
        studio.note, studio.confronto_numerico, punti_soluzione,
    )


def intersezione_condizioni(*studi: StudioSegno) -> list[Intervallo]:
    """Interseca gli insiemi soluzione di più disequazioni.

    Gli estremi possono essere Fraction o NumeroQuadratico. Le inclusioni
    vengono trattate separatamente dai valori, così intersezioni aperte/chiuse
    restano esatte senza approssimazioni.
    """
    if not studi:
        return []
    intervalli = [list(studio.soluzione) for studio in studi]
    comuni = list(intervalli[0])
    for successivi in intervalli[1:]:
        nuovo: list[Intervallo] = []
        for primo in comuni:
            for secondo in successivi:
                inizio = primo.inizio
                aperto_inizio = primo.aperto_inizio
                if secondo.inizio is not None:
                    if inizio is None:
                        inizio = secondo.inizio
                        aperto_inizio = secondo.aperto_inizio
                    else:
                        confronto = _confronta_reale(inizio, secondo.inizio)
                        if confronto < 0:
                            inizio = secondo.inizio
                            aperto_inizio = secondo.aperto_inizio
                        elif confronto == 0:
                            aperto_inizio = primo.aperto_inizio or secondo.aperto_inizio

                fine = primo.fine
                aperto_fine = primo.aperto_fine
                if secondo.fine is not None:
                    if fine is None:
                        fine = secondo.fine
                        aperto_fine = secondo.aperto_fine
                    else:
                        confronto = _confronta_reale(fine, secondo.fine)
                        if confronto > 0:
                            fine = secondo.fine
                            aperto_fine = secondo.aperto_fine
                        elif confronto == 0:
                            aperto_fine = primo.aperto_fine or secondo.aperto_fine

                if inizio is not None and fine is not None:
                    confronto = _confronta_reale(inizio, fine)
                    if confronto > 0:
                        continue
                    if confronto == 0 and (aperto_inizio or aperto_fine):
                        continue
                nuovo.append(Intervallo(inizio, fine, aperto_inizio, aperto_fine,
                                        soluzione=True))
        comuni = nuovo
    return comuni


def risolvi_sistema_disequazioni(
    disequazioni_testo: Iterable[str],
    *,
    variabile: str = "x",
) -> list[Intervallo]:
    """Risolve singolarmente le disequazioni e ne interseca le soluzioni."""
    studi: list[StudioSegno] = []
    for testo in disequazioni_testo:
        testo = str(testo).strip()
        operatore = None
        testo_norm = testo.replace("<=", "≤").replace(">=", "≥")
        for candidato in ("≤", "≥", "<", ">"):
            if candidato in testo_norm:
                operatore = candidato
                sinistra, destra = testo_norm.split(candidato, 1)
                break
        if operatore is None or operatore == "=":
            raise ValueError(f"Disequazione non valida: {testo!r}")
        operatore = {"<=": "≤", ">=": "≥"}.get(operatore, operatore)
        sinistra = sinistra.strip()
        destra = destra.strip()
        espressione = f"({sinistra})-({destra})"
        studi.append(studia_segno(espressione, operatore, variabile=variabile))
    return intersezione_condizioni(*studi)


@dataclass
class RisultatoSistema:
    stato: str
    punto: tuple[Fraction, Fraction] | None = None
    equazioni: tuple[str, ...] = ()
    metodo: str = ""
    soluzioni: dict[str, Fraction] | None = None

    @property
    def descrizione(self) -> str:
        return {"determinato": "sistema determinato",
                "impossibile": "sistema impossibile",
                "indeterminato": "sistema indeterminato",
                "non_supportata": "sistema non supportato"}.get(self.stato, self.stato)


def risolvi_sistema(
    equazioni_testo: Iterable[str],
    *,
    x: str = "x",
    y: str = "y",
    variabili: Iterable[str] | None = None,
    metodo: str = "cramer",
) -> RisultatoSistema:
    """Risolutore esatto di sistemi lineari didattici.

    Cramer è applicato soltanto a matrici quadrate con determinante non nullo.
    Sostituzione, confronto e riduzione scolastica sono disponibili per sistemi
    determinati fino a due incognite. Sistemi di dimensioni maggiori sono
    classificati con eliminazione a scala esatta senza essere presentati come
    metodo didattico Gauss.
    """
    testi = tuple(equazioni_testo)
    metodo = metodo.casefold()
    if metodo not in ("cramer", "sostituzione", "confronto", "riduzione"):
        return RisultatoSistema("non_supportata", equazioni=testi, metodo=metodo)
    incognite = tuple(variabili) if variabili is not None else ((x, y) if len(testi) == 2 else (x,))
    if not incognite or len(set(incognite)) != len(incognite):
        return RisultatoSistema("non_supportata", equazioni=testi, metodo=metodo)

    coefficienti: list[tuple[Fraction, ...]] = []
    for testo in testi:
        eq = equazioni.da_testo(testo)
        nodo = Operazione("-", (eq.sinistra.radice, eq.destra.radice))
        try:
            zeri = {nome: Fraction(0) for nome in incognite}
            costante = valore_esatto(sostituisci_variabili(nodo, zeri))
            riga = []
            for nome in incognite:
                sostituzione = dict(zeri)
                sostituzione[nome] = Fraction(1)
                riga.append(valore_esatto(sostituisci_variabili(nodo, sostituzione)) - costante)
            riga.append(-costante)
        except (ValueError, ZeroDivisionError):
            return RisultatoSistema("non_supportata", equazioni=testi, metodo=metodo)
        coefficienti.append(tuple(riga))

    n = len(incognite)
    m = len(coefficienti)
    if metodo in ("cramer", "sostituzione", "confronto", "riduzione") and m != n:
        if metodo == "cramer":
            return RisultatoSistema("non_supportata", equazioni=testi, metodo=metodo)

    def determinante(a: list[list[Fraction]]) -> Fraction:
        if len(a) == 0:
            return Fraction(1)
        if len(a) == 1:
            return a[0][0]
        totale = Fraction(0)
        for col in range(len(a)):
            minore = [riga[:col] + riga[col + 1:] for riga in a[1:]]
            totale += (-1 if col % 2 else 1) * a[0][col] * determinante(minore)
        return totale

    if metodo == "cramer":
        if m != n:
            return RisultatoSistema("non_supportata", equazioni=testi, metodo=metodo)
        matrice = [list(riga[:n]) for riga in coefficienti]
        det = determinante(matrice)
        if det == 0:
            pass
        else:
            valori: list[Fraction] = []
            for col in range(n):
                sostituita = [list(riga[:col]) + [riga[n]] + list(riga[col + 1:n])
                              for riga in coefficienti]
                valori.append(determinante(sostituita) / det)
            punto = tuple(valori[:2]) if len(valori) >= 2 else (valori[0], Fraction(0))
            soluzioni = dict(zip(incognite, valori))
            return RisultatoSistema("determinato", punto, testi, metodo, soluzioni)

    if len(incognite) == 2 and m == 2 and metodo in ("sostituzione", "confronto", "riduzione"):
        a, b, c = coefficienti[0]
        d, e, f = coefficienti[1]
        det = a * e - b * d
        if det != 0:
            xv = (c * e - b * f) / det
            yv = (a * f - c * d) / det
            return RisultatoSistema("determinato", (xv, yv), testi, metodo,
                                    {incognite[0]: xv, incognite[1]: yv})

    scala = [list(riga) for riga in coefficienti]
    rango_a = 0
    pivot_colonne: list[int] = []
    for col in range(n):
        pivot = next((r for r in range(rango_a, m) if scala[r][col] != 0), None)
        if pivot is None:
            continue
        scala[rango_a], scala[pivot] = scala[pivot], scala[rango_a]
        p = scala[rango_a][col]
        scala[rango_a] = [v / p for v in scala[rango_a]]
        for r in range(m):
            if r != rango_a:
                fattore = scala[r][col]
                if fattore:
                    scala[r] = [scala[r][j] - fattore * scala[rango_a][j] for j in range(n + 1)]
        pivot_colonne.append(col)
        rango_a += 1
        if rango_a == m:
            break
    rango_orlato = rango_a
    for r in scala:
        if all(r[c] == 0 for c in range(n)) and r[n] != 0:
            return RisultatoSistema("impossibile", equazioni=testi, metodo=metodo)
    for r in range(m):
        if any(scala[r][c] != 0 for c in range(n)):
            rango_orlato = max(rango_orlato, sum(scala[r][c] != 0 for c in range(n)))
    if rango_a == n:
        valori = [Fraction(0) for _ in incognite]
        for r, c in enumerate(pivot_colonne):
            if r < m:
                valori[c] = scala[r][n]
        punto = tuple(valori[:2]) if len(valori) >= 2 else (valori[0], Fraction(0))
        return RisultatoSistema("determinato", punto, testi, metodo,
                                dict(zip(incognite, valori)))
    return RisultatoSistema("indeterminato", equazioni=testi, metodo=metodo)
