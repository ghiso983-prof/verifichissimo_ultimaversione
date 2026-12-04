"""Collaudo permanente di D2: disequazioni fratte con estremi esatti.

Il test invoca il vero ``Motore.equazioni.equazioni.risolvi()`` e confronta
gli insiemi soluzione con riferimenti matematici scritti a mano. Non usa
``studia_segno`` come riferimento e non introduce un secondo motore.

Eseguibile con::

    python -B tests/verifica_D2_disequazioni_fratte.py
"""

from __future__ import annotations

import ast
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from Motore.equazioni import equazioni  # noqa: E402

RISULTATI = ROOT / "tests" / "risultati"
ERRORI: list[str] = []
CONTROLLI = 0


def controlla(condizione: bool, messaggio: str) -> None:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)


# ---------------------------------------------------------------------------
# Riferimenti matematici indipendenti (scritti a mano dalle istruzioni)
# ---------------------------------------------------------------------------

CASI: list[tuple[str, str, str, str, tuple[str, ...], tuple[Fraction, ...]]] = [
    ("A", "(x^2-2)/(x+1)", ">", "(-√2;-1)U(√2;+oo)", ("x≠-1",),
     (Fraction(-2), Fraction(-3, 2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("A", "(x^2-2)/(x+1)", "<", "(-oo;-√2)U(-1;√2)", ("x≠-1",),
     (Fraction(-2), Fraction(-3, 2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("A", "(x^2-2)/(x+1)", ">=", "[-√2;-1)U[√2;+oo)", ("x≠-1",),
     (Fraction(-2), Fraction(-3, 2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("A", "(x^2-2)/(x+1)", "<=", "(-oo;-√2]U(-1;√2]", ("x≠-1",),
     (Fraction(-2), Fraction(-3, 2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("B", "(x^2-2)/(x-1)", ">", "(-√2;1)U(√2;+oo)", ("x≠1",),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("B", "(x^2-2)/(x-1)", "<", "(-oo;-√2)U(1;√2)", ("x≠1",),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("B", "(x^2-2)/(x-1)", ">=", "[-√2;1)U[√2;+oo)", ("x≠1",),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("B", "(x^2-2)/(x-1)", "<=", "(-oo;-√2]U(1;√2]", ("x≠1",),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(2))),
    ("C", "(x-2)/(x^2-2)", ">", "(-√2;√2)U(2;+oo)", ("x≠-√2", "x≠√2"),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(3))),
    ("C", "(x-2)/(x^2-2)", "<", "(-oo;-√2)U(√2;2)", ("x≠-√2", "x≠√2"),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(3))),
    ("C", "(x-2)/(x^2-2)", ">=", "(-√2;√2)U[2;+oo)", ("x≠-√2", "x≠√2"),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(3))),
    ("C", "(x-2)/(x^2-2)", "<=", "(-oo;-√2)U(√2;2]", ("x≠-√2", "x≠√2"),
     (Fraction(-2), Fraction(0), Fraction(3, 2), Fraction(3))),
    ("E", "(x^2-2)/(x^2-3)", ">", "(-oo;-√3)U(-√2;√2)U(√3;+oo)",
     ("x≠-√3", "x≠√3"),
     (Fraction(-2), Fraction(-5, 3), Fraction(0), Fraction(5, 3), Fraction(2))),
    ("E", "(x^2-2)/(x^2-3)", "<", "(-√3;-√2)U(√2;√3)",
     ("x≠-√3", "x≠√3"),
     (Fraction(-2), Fraction(-5, 3), Fraction(0), Fraction(5, 3), Fraction(2))),
    ("E", "(x^2-2)/(x^2-3)", ">=", "(-oo;-√3)U[-√2;√2]U(√3;+oo)",
     ("x≠-√3", "x≠√3"),
     (Fraction(-2), Fraction(-5, 3), Fraction(0), Fraction(5, 3), Fraction(2))),
    ("E", "(x^2-2)/(x^2-3)", "<=", "(-√3;-√2]U[√2;√3)",
     ("x≠-√3", "x≠√3"),
     (Fraction(-2), Fraction(-5, 3), Fraction(0), Fraction(5, 3), Fraction(2))),
]

INTERVALLO_RE = re.compile(
    r"([([])(-oo|-\d+|-√\d+|\d+|√\d+|\+oo);"
    r"(-oo|-\d+|-√\d+|\d+|√\d+|\+oo)([]\)])"
)


def estremo_testo(valore: object) -> str:
    if valore is None:
        return "+oo"
    if isinstance(valore, tuple):
        return str(Fraction(int(valore[0]), int(valore[1])))
    return str(valore).replace(" ", "")


def formatta_soluzione(intervalli: list[dict] | None) -> str:
    if not intervalli:
        return "impossibile"
    parti = []
    for i in intervalli:
        sinistra = "-oo" if i["inizio"] is None else estremo_testo(i["inizio"])
        destra = "+oo" if i["fine"] is None else estremo_testo(i["fine"])
        parti.append(("(" if i["aperto_inizio"] else "[") + sinistra + ";"
                     + destra + (")" if i["aperto_fine"] else "]"))
    return "U".join(parti)


def parsing_estremo(testo: str) -> Fraction | tuple[Fraction, Fraction, int] | None:
    if testo in ("-oo", "+oo"):
        return None
    m = re.fullmatch(r"(-?)√(\d+)", testo)
    if m:
        return (Fraction(-1 if m.group(1) else 1), Fraction(0), int(m.group(2)))
    return Fraction(testo)


def confronto(x: Fraction, estremo: Fraction | tuple[Fraction, Fraction, int]) -> int:
    """Confronto esatto tra razionale e estremo `(b, a, r)` che rappresenta `a+b√r`."""
    if isinstance(estremo, Fraction):
        return (x > estremo) - (x < estremo)
    b, a, r = estremo
    diff = x - a
    if b > 0:
        if diff <= 0:
            return -1
        return -1 if diff * diff < b * b * r else 1
    if diff >= 0:
        return 1
    return -1 if diff * diff > b * b * r else 1


def appartiene(x: Fraction, atteso: str) -> bool:
    for apertura_sx, sx, dx, apertura_dx in INTERVALLO_RE.findall(atteso):
        ini = parsing_estremo(sx)
        fin = parsing_estremo(dx)
        if ini is not None:
            c = confronto(x, ini)
            if c < 0 or (c == 0 and apertura_sx == "("):
                continue
        if fin is not None:
            c = confronto(x, fin)
            if c > 0 or (c == 0 and apertura_dx == ")"):
                continue
        return True
    return False


def valuta(espressione: str, x: Fraction) -> Fraction:
    """Valutazione indipendente con AST e Fraction (nessun modulo del programma)."""
    testo = espressione.replace(" ", "").replace("^", "**")
    testo = testo.replace("x", f"({x.numerator}/{x.denominator})")
    testo = re.sub(r"(?<=[\d)])\(", "*(", testo)

    def ev(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant):
            return Fraction(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.BinOp):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if isinstance(node.op, ast.Div):
                return a / b
            if isinstance(node.op, ast.Pow):
                return a ** int(b)
        raise ValueError(f"nodo non supportato: {ast.dump(node)}")

    return ev(ast.parse(testo, mode="eval"))


def verifica_caso(nome: str, espressione: str, operatore: str, atteso: str,
                  condizioni: tuple[str, ...], punti: tuple[Fraction, ...],
                  risultati: list[dict]) -> None:
    id = f"{nome}-{operatore}"
    operatore_programma = {">=": "≥", "<=": "≤"}.get(operatore, operatore)
    record: dict[str, object] = {
        "id": id, "espressione": espressione, "operatore": operatore,
        "atteso": atteso, "ottenuto": None, "condizioni_attese": list(condizioni),
        "punti_prova": [],
    }
    try:
        risoluzione = equazioni.da_testo(f"{espressione}{operatore_programma}0").risolvi()
    except Exception as exc:
        record["errore"] = f"{type(exc).__name__}: {exc}"
        ERRORI.append(f"{id}: eccezione {record['errore']}")
        controlla(False, f"{id}: risolvi() ha sollevato un'eccezione")
        risultati.append(record)
        return

    ottenuto = formatta_soluzione(risoluzione.get("soluzioni"))
    record["ottenuto"] = ottenuto
    record["condizioni_ottenute"] = list(risoluzione.get("condizioni") or [])
    record["punti_critici"] = [estremo_testo(p)
                               for p in risoluzione.get("punti_critici") or []]
    record["zeri_numeratore"] = [estremo_testo(p)
                                 for p in risoluzione.get("zeri_numeratore") or []]
    record["zeri_denominatore"] = [estremo_testo(p)
                                   for p in risoluzione.get("zeri_denominatore") or []]

    controlla(ottenuto == atteso,
              f"{id}: soluzione {ottenuto} diversa dall'atteso {atteso}")
    cond_ottenute = [c.replace(" ", "") for c in record["condizioni_ottenute"]]
    for condizione in condizioni:
        controlla(condizione in cond_ottenute,
                  f"{id}: condizione {condizione} mancante in {cond_ottenute}")

    for x in punti:
        try:
            valore = valuta(espressione, x)
        except ZeroDivisionError:
            continue
        segno = (valore > 0) - (valore < 0)
        soddisfa = {
            ">": segno > 0, "<": segno < 0,
            ">=": segno >= 0, "<=": segno <= 0,
        }[operatore]
        within = appartiene(x, atteso)
        record["punti_prova"].append({
            "x": str(x), "valore": str(valore),
            "soddisfa_atteso": soddisfa, "appartenente_atteso": within,
        })
        controlla(soddisfa == within,
                  f"{id}: punto {x} (segno {segno}) non coerente con {atteso}")
    risultati.append(record)


def verifica_ramo_uguale(risultati: list[dict]) -> None:
    for id, espressione, atteso, condizione in [
        ("D-irrazionali", "(x^2-2)/(x+1)=0", "['-√2', '√2']", "x≠-1"),
        ("D-razionali", "(x-1)/(x+2)=0", "[(1, 1)]", "x≠-2"),
    ]:
        record: dict[str, object] = {
            "id": id, "espressione": espressione, "operatore": "=",
            "atteso": atteso, "ottenuto": None,
        }
        try:
            risoluzione = equazioni.da_testo(espressione).risolvi()
            soluzioni = risoluzione.get("soluzioni")
            ottenuto = str(soluzioni)
            record["ottenuto"] = ottenuto
            record["condizioni_ottenute"] = list(risoluzione.get("condizioni") or [])
            record["stato"] = risoluzione.get("stato")
            controlla(ottenuto == atteso,
                      f"{id}: soluzioni {ottenuto} diverse da {atteso}")
            controlla(condizione in [c.replace(" ", "")
                                     for c in record["condizioni_ottenute"]],
                      f"{id}: condizione {condizione} mancante")
        except Exception as exc:
            record["errore"] = f"{type(exc).__name__}: {exc}"
            controlla(False, f"{id}: eccezione {record['errore']}")
        risultati.append(record)


def verifica_confronti_quadratici(risultati: list[dict]) -> None:
    """Confronti esatti fra radicali differenti e fra radicali e razionali."""
    from Frazioni.risolutori import NumeroQuadratico, _confronta_reale

    rad2 = NumeroQuadratico(Fraction(0), Fraction(1), 2)
    rad3 = NumeroQuadratico(Fraction(0), Fraction(1), 3)
    casi = [
        ("F-01", rad2, rad3, -1, "√2<√3"),
        ("F-02", rad3, rad2, 1, "√3>√2"),
        ("F-03", -rad2, -rad3, 1, "-√2>-√3"),
        ("F-04", -rad3, -rad2, -1, "-√3<-√2"),
        ("F-05", rad2, Fraction(3, 2), -1, "√2<3/2"),
        ("F-06", Fraction(3, 2), rad2, 1, "3/2>√2"),
        ("F-07", -rad2, Fraction(-3, 2), 1, "-√2>-3/2"),
        ("F-08", NumeroQuadratico(Fraction(1), Fraction(1), 2), rad3, 1, "1+√2>√3"),
        ("F-09", NumeroQuadratico(Fraction(-1), Fraction(-2), 2),
         NumeroQuadratico(Fraction(2), Fraction(-1), 3), -1, "-1-2√2<2-√3"),
    ]
    # Coppia i cui valori approssimati coincidono ma il confronto esatto e' negativo.
    grande2 = NumeroQuadratico(Fraction(0), Fraction(102558961), 2)
    grande3 = NumeroQuadratico(Fraction(0), Fraction(83739041), 3)
    casi += [
        ("F-10", grande2, grande3, -1, "102558961√2<83739041√3 (esatto)"),
        ("F-11", grande3, grande2, 1, "83739041√3>102558961√2 (esatto)"),
    ]
    for id, a, b, atteso, descrizione in casi:
        try:
            ottenuto = _confronta_reale(a, b)
        except Exception as exc:
            ottenuto = f"{type(exc).__name__}: {exc}"
        record = {"id": id, "descrizione": descrizione,
                  "atteso": atteso, "ottenuto": ottenuto}
        controlla(ottenuto == atteso,
                  f"{id}: confronto {descrizione} -> {ottenuto}, atteso {atteso}")
        risultati.append(record)

    c1 = _confronta_reale(grande2, grande3)
    c2 = _confronta_reale(grande3, grande2)
    record = {"id": "F-12", "descrizione": "antisimmetria",
              "atteso": True, "ottenuto": c1 != 0 and c2 == -c1}
    controlla(record["ottenuto"] is True, "F-12: confronto non antisimmetrico")
    risultati.append(record)


def verifica_ordinamento_intervalli(risultati: list[dict]) -> None:
    """Ordinamento con None, estremi finiti e estremi misti esatti."""
    from Frazioni.risolutori import Intervallo, NumeroQuadratico, StudioSegno

    def iv(inizio, fine):
        return Intervallo(inizio, fine, True, True, 1, 1, 1, True)

    def ordine(intervalli):
        studio = StudioSegno("prov", ">", [], [], [], {}, intervalli, ())
        return [str(i) for i in studio.soluzione]

    rad2 = NumeroQuadratico(Fraction(0), Fraction(1), 2)
    rad3 = NumeroQuadratico(Fraction(0), Fraction(1), 3)
    casi = [
        ("I-01",
         [iv(None, Fraction(0)), iv(Fraction(0), None),
          iv(Fraction(0), Fraction(1)), iv(None, Fraction(-1)), iv(None, None)],
         ["(-∞; -1)", "(-∞; 0)", "(-∞; +∞)", "(0; 1)", "(0; +∞)"]),
        ("I-02", [], []),
        ("I-03",
         [iv(Fraction(1), Fraction(2)), iv(Fraction(-1), Fraction(0)),
          iv(Fraction(0), Fraction(1))],
         ["(-1; 0)", "(0; 1)", "(1; 2)"]),
        ("I-04",
         [iv(None, None), iv(None, Fraction(0)), iv(Fraction(0), None)],
         ["(-∞; 0)", "(-∞; +∞)", "(0; +∞)"]),
        ("I-05", [iv(None, None)], ["(-∞; +∞)"]),
        ("I-06",
         [iv(Fraction(0), rad2), iv(rad2, Fraction(2)),
          iv(Fraction(1), rad3), iv(rad3, None)],
         ["(0; √2)", "(1; √3)", "(√2; 2)", "(√3; +∞)"]),
    ]
    for id, intervalli, atteso in casi:
        ottenuto = ordine(intervalli)
        record = {"id": id, "atteso": atteso, "ottenuto": ottenuto}
        controlla(ottenuto == atteso,
                  f"{id}: ordinamento {ottenuto} diverso da {atteso}")
        risultati.append(record)


def main() -> int:
    risultati: list[dict] = []
    for caso in CASI:
        verifica_caso(*caso, risultati)
    verifica_ramo_uguale(risultati)
    verifica_confronti_quadratici(risultati)
    verifica_ordinamento_intervalli(risultati)

    RISULTATI.mkdir(parents=True, exist_ok=True)
    riepilogo = {
        "esito": "OK" if not ERRORI else "FALLITO",
        "controlli": CONTROLLI,
        "errori": ERRORI,
        "casi": risultati,
    }
    (RISULTATI / "verifica_D2_disequazioni_fratte.json").write_text(
        json.dumps(riepilogo, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"VERIFICA_D2_DISEQUAZIONI_FRATTE: {riepilogo['esito']} "
          f"({len(risultati)} casi, {CONTROLLI} controlli, {len(ERRORI)} errori)")
    for errore in ERRORI[:20]:
        print("  ERR:", errore)
    return 0 if not ERRORI else 1


if __name__ == "__main__":
    raise SystemExit(main())
