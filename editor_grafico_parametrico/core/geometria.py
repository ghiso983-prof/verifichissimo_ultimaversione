"""Funzioni geometriche elementari del motore parametrico.

Tutte le coordinate sono in unità del disegno.  Gli angoli sono espressi in
gradi nell'interfaccia e convertiti in radianti solo nelle funzioni qui.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

EPS = 1e-9


@dataclass(frozen=True)
class Punto:
    x: float
    y: float

    def __add__(self, altro: "Punto") -> "Punto":
        return Punto(self.x + altro.x, self.y + altro.y)

    def __sub__(self, altro: "Punto") -> "Punto":
        return Punto(self.x - altro.x, self.y - altro.y)

    def __mul__(self, fattore: float) -> "Punto":
        return Punto(self.x * fattore, self.y * fattore)

    __rmul__ = __mul__

    def distanza(self, altro: "Punto") -> float:
        return math.hypot(self.x - altro.x, self.y - altro.y)

    def come_dato(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y}

    @classmethod
    def da_dato(cls, dato) -> "Punto":
        if isinstance(dato, Punto):
            return dato
        if isinstance(dato, dict) and "x" in dato and "y" in dato:
            return cls(float(dato["x"]), float(dato["y"]))
        if isinstance(dato, (tuple, list)) and len(dato) >= 2:
            return cls(float(dato[0]), float(dato[1]))
        raise ValueError(f"Punto non valido: {dato!r}")


ORIGINE = Punto(0.0, 0.0)


def gradi_a_radianti(angolo: float) -> float:
    return math.radians(float(angolo))


def radianti_a_gradi(angolo: float) -> float:
    return math.degrees(float(angolo))


def punto_polare(origine: Punto, lunghezza: float, angolo_gradi: float) -> Punto:
    angolo = gradi_a_radianti(angolo_gradi)
    return Punto(origine.x + lunghezza * math.cos(angolo),
                 origine.y + lunghezza * math.sin(angolo))


def vettore_da(a: Punto, b: Punto) -> Punto:
    return b - a


def angolo_da(a: Punto, b: Punto) -> float:
    """Angolo, in gradi, della retta orientata da a verso b."""
    return radianti_a_gradi(math.atan2(b.y - a.y, b.x - a.x))


def normalizza_angolo(angolo: float) -> float:
    valore = float(angolo) % 360.0
    if valore >= 180.0:
        valore -= 360.0
    return valore


def ruota(punto: Punto, centro: Punto, angolo_gradi: float) -> Punto:
    angolo = gradi_a_radianti(angolo_gradi)
    c, s = math.cos(angolo), math.sin(angolo)
    dx, dy = punto.x - centro.x, punto.y - centro.y
    return Punto(centro.x + c * dx - s * dy,
                 centro.y + s * dx + c * dy)


def trasla(punto: Punto, delta: Punto) -> Punto:
    return punto + delta


def prodotto_scalare(a: Punto, b: Punto) -> float:
    return a.x * b.x + a.y * b.y


def prodotto_vettoriale(a: Punto, b: Punto) -> float:
    return a.x * b.y - a.y * b.x


def modulo(punto: Punto) -> float:
    return math.hypot(punto.x, punto.y)


def versore(punto: Punto) -> Punto:
    lunghezza = modulo(punto)
    if lunghezza < EPS:
        raise ValueError("Impossibile calcolare il versore di un vettore nullo")
    return Punto(punto.x / lunghezza, punto.y / lunghezza)


def punto_medio(a: Punto, b: Punto) -> Punto:
    return Punto((a.x + b.x) / 2.0, (a.y + b.y) / 2.0)


def baricentro(punti: Sequence[Punto], masse: Sequence[float] | None = None) -> Punto:
    """Baricentro geometrico, o baricentro pesato se sono fornite le masse."""
    punti = list(punti)
    if not punti:
        raise ValueError("Baricentro non definito senza punti")
    if masse is None:
        pesi = [1.0] * len(punti)
    else:
        pesi = [float(m) for m in masse]
        if len(pesi) != len(punti):
            raise ValueError("Numero di masse diverso dal numero di punti")
        totale = sum(pesi)
        if abs(totale) < EPS:
            raise ValueError("La somma delle masse è zero")
    return Punto(sum(p.x * m for p, m in zip(punti, pesi)) / sum(pesi),
                 sum(p.y * m for p, m in zip(punti, pesi)) / sum(pesi))


def intersezione_rette(a1: Punto, a2: Punto, b1: Punto, b2: Punto) -> Punto | None:
    """Intersezione di due rette parallele alle due coppie di puntiDate."""
    d1, d2 = a2 - a1, b2 - b1
    denominatore = prodotto_vettoriale(d1, d2)
    if abs(denominatore) < EPS:
        return None
    t = prodotto_vettoriale(b1 - a1, d2) / denominatore
    return a1 + d1 * t


def intersezione_retta_ellisse(
    centro: Punto, semiasse_x: float, semiasse_y: float, rotazione: float,
    a: Punto, b: Punto,
) -> list[Punto]:
    """Intersezioni tra la retta AB e un'ellisse ruotata.

    La trasformazione in coordinate normalizzate dell'ellisse riduce il
    problema a un'equazione di secondo grado nel parametro della retta.
    """
    if semiasse_x <= EPS or semiasse_y <= EPS:
        return []
    angolo = gradi_a_radianti(rotazione)

    def normalizza(p: Punto) -> tuple[float, float]:
        dx, dy = p.x - centro.x, p.y - centro.y
        c, s = math.cos(-angolo), math.sin(-angolo)
        u, v = c * dx - s * dy, s * dx + c * dy
        return u / semiasse_x, v / semiasse_y

    a0, b0 = normalizza(a), normalizza(b)
    ux, uy = b0[0] - a0[0], b0[1] - a0[1]
    A = ux * ux + uy * uy
    if A < EPS:
        return []
    B = 2.0 * (a0[0] * ux + a0[1] * uy)
    C = a0[0] * a0[0] + a0[1] * a0[1] - 1.0
    discriminante = B * B - 4.0 * A * C
    if discriminante < -EPS:
        return []
    discriminante = max(0.0, discriminante)
    radice = math.sqrt(discriminante)
    risultati: list[Punto] = []
    for t in ((-B - radice) / (2.0 * A), (-B + radice) / (2.0 * A)):
        punto = a + (b - a) * t
        if not risultati or any(punto.distanza(q) > 1e-6 for q in risultati):
            risultati.append(punto)
    return risultati


def punti_tangenza_cerchio_retta(
    centro: Punto, raggio: float, a: Punto, b: Punto,
) -> list[Punto]:
    """Punti di tangenza tra una circonferenza e la retta AB."""
    if raggio <= EPS:
        return []
    direzione = b - a
    if modulo(direzione) < EPS:
        return []
    u = versore(direzione)
    relazione = centro - a
    proiezione = prodotto_scalare(relazione, u)
    piede = a + u * proiezione
    distanza = centro.distanza(piede)
    if distanza - raggio > 1e-6:
        return []
    scarto = math.sqrt(max(0.0, raggio * raggio - distanza * distanza))
    risultati = [piede + u * scarto]
    if scarto > 1e-6:
        risultati.append(piede - u * scarto)
    return risultati


def punti_tangenza_cerchio_cerchio(
    centro_a: Punto, raggio_a: float, centro_b: Punto, raggio_b: float,
) -> list[Punto]:
    """Punti di tangenza tra due circonferenze, quando esistono."""
    distanza = centro_a.distanza(centro_b)
    if distanza < EPS:
        return []
    if abs(distanza - (raggio_a + raggio_b)) < 1e-6 or abs(distanza - abs(raggio_a - raggio_b)) < 1e-6:
        direzione = versore(centro_b - centro_a)
        return [centro_a + direzione * raggio_a]
    return []


def distanza_punto_retta(punto: Punto, a: Punto, b: Punto) -> float:
    direzione = b - a
    if modulo(direzione) < EPS:
        return punto.distanza(a)
    return abs(prodotto_vettoriale(direzione, punto - a)) / modulo(direzione)


def retta_perpendicolare(punto: Punto, direzione: Punto, lunghezza: float) -> tuple[Punto, Punto]:
    """Estremi di un segmento perpendicolare centrato in punto."""
    normale = versore(Punto(-direzione.y, direzione.x))
    meta = normale * (lunghezza / 2.0)
    return punto - meta, punto + meta


def retta_parallela(punto: Punto, direzione: Punto, lunghezza: float) -> tuple[Punto, Punto]:
    u = versore(direzione)
    meta = u * (lunghezza / 2.0)
    return punto - meta, punto + meta


def angolo_bisettore(a: Punto, vertice: Punto, b: Punto) -> float:
    """Direzione della bisettrice interna definita da due semirette."""
    u, v = versore(a - vertice), versore(b - vertice)
    somma = Punto(u.x + v.x, u.y + v.y)
    if modulo(somma) < EPS:
        return normalizza_angolo(angolo_da(vertice, a) + 90.0)
    return angolo_da(vertice, vertice + somma)


def punti_equidistanti(a: Punto, b: Punto, distanza: float) -> list[Punto]:
    """Intersezioni delle circonferenze di raggio ``distanza`` centrate in a e b."""
    d = a.distanza(b)
    if d < EPS or d > 2.0 * distanza + EPS:
        return []
    meta = d / 2.0
    altezza = math.sqrt(max(0.0, distanza * distanza - meta * meta))
    u = versore(b - a)
    n = Punto(-u.y, u.x)
    centro = a + u * meta
    return [centro + n * altezza, centro - n * altezza]


def estremi_associati(punti: Iterable[Punto]) -> tuple[float, float, float, float]:
    elenco = list(punti)
    if not elenco:
        return 0.0, 0.0, 0.0, 0.0
    xs = [p.x for p in elenco]
    ys = [p.y for p in elenco]
    return min(xs), min(ys), max(xs), max(ys)
