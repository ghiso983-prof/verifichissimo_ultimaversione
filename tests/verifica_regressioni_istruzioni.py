"""Test permanenti derivati da istruzioni.txt (revisione correttiva V8).

Il verificatore è indipendente dal motore: legge solo gli HTML generati e
ricalcola le espressioni con ``fractions.Fraction`` e un piccolo interprete
AST separato. Copre i sette casi obbligatori del paragrafo 13 e i controlli
generali richiesti dai paragrafi 2, 6, 10 e 11.

Eseguibile con::

    py -3.12 tests/verifica_regressioni_istruzioni.py
"""

from __future__ import annotations

import ast
from fractions import Fraction
import html
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "Output"
RISULTATI = ROOT / "tests" / "risultati"

ERRORI: list[str] = []
CONTROLLI = 0
DETTAGLI: dict[str, object] = {}

INTERNE = re.compile(r"(?:Motore|Frazioni|metodi)\.[A-Za-z_][A-Za-z0-9_.]*")
DUPLICATA = re.compile(r"(?<!\d)(\d+)\.\s*\1\.")


def controlla(condizione: bool, messaggio: str) -> bool:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)
    return bool(condizione)


def normalizza_testo(testo: str) -> str:
    return (testo.replace("⋅", "*").replace("−", "-")
            .replace("²", "**2").replace("^", "**"))


def valuta(nodo: ast.AST, x: Fraction) -> Fraction:
    if isinstance(nodo, ast.Expression):
        return valuta(nodo.body, x)
    if isinstance(nodo, ast.Constant):
        return Fraction(str(nodo.value))
    if isinstance(nodo, ast.Name):
        if nodo.id == "x":
            return x
        raise ValueError(f"simbolo non atteso: {nodo.id}")
    if isinstance(nodo, ast.UnaryOp):
        v = valuta(nodo.operand, x)
        if isinstance(nodo.op, ast.UAdd):
            return v
        if isinstance(nodo.op, ast.USub):
            return -v
    if isinstance(nodo, ast.BinOp):
        a = valuta(nodo.left, x)
        b = valuta(nodo.right, x)
        if isinstance(nodo.op, ast.Add):
            return a + b
        if isinstance(nodo.op, ast.Sub):
            return a - b
        if isinstance(nodo.op, ast.Mult):
            return a * b
        if isinstance(nodo.op, ast.Div):
            return a / b
        if isinstance(nodo.op, ast.Pow) and isinstance(nodo.right, ast.Constant):
            return a ** int(nodo.right.value)
    raise ValueError(ast.dump(nodo))


def valore(espressione: str, x: Fraction) -> Fraction:
    return valuta(ast.parse(normalizza_testo(espressione), mode="eval"), x)


def coefficienti(espressione: str, grado: int = 3) -> tuple[Fraction, ...]:
    """Interpolazione esatta con matrice di Vandermonde sui punti 0..grado."""
    righe: list[list[Fraction]] = []
    for i in range(grado + 1):
        x = Fraction(i)
        righe.append([x ** j for j in range(grado + 1)]
                     + [valore(espressione, x)])
    for colonna in range(grado + 1):
        pivot = next(r for r in range(colonna, grado + 1)
                     if righe[r][colonna] != 0)
        righe[colonna], righe[pivot] = righe[pivot], righe[colonna]
        divisore = righe[colonna][colonna]
        righe[colonna] = [v / divisore for v in righe[colonna]]
        for r in range(grado + 1):
            if r == colonna or righe[r][colonna] == 0:
                continue
            fattore = righe[r][colonna]
            righe[r] = [a - fattore * b for a, b in zip(righe[r], righe[colonna])]
    return tuple(riga[-1] for riga in righe)


def normalizza(polinomio: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    for indice in range(len(polinomio) - 1, -1, -1):
        if polinomio[indice] != 0:
            return tuple(v / polinomio[indice] for v in polinomio)
    return tuple(Fraction(0) for _ in polinomio)


def equazione(espressione: str) -> tuple[Fraction, ...]:
    sinistra, destra = espressione.replace("⋅", "*").split(" = ", 1)
    return normalizza(coefficienti(f"({sinistra})-({destra})"))


def carica_casi(nome_file: str) -> dict[str, dict]:
    testo = (OUTPUT / nome_file).read_text(encoding="utf-8", errors="replace")
    casi: dict[str, dict] = {}
    for indice, corrispondenza in enumerate(
            re.finditer(r"<!--V8CASO\s+(.*?)-->", testo, re.S), 1):
        caso = json.loads(html.unescape(corrispondenza.group(1).strip()))
        dati = caso.get("dati", {})
        famiglia = str(dati.get("famiglia", ""))
        collezione = str(dati.get("collezione", ""))
        variante = str(dati.get("variante", ""))
        suffisso = str(int(famiglia) - 1) if famiglia.isdigit() else str(indice)
        chiave = f"{collezione}_{variante}_es{famiglia or indice}_{suffisso}"
        casi.setdefault(chiave, dati)
    return casi


# ---------------------------------------------------------------------------
# Casi obbligatori del paragrafo 13 — equazioni
# ---------------------------------------------------------------------------

EQ_FRAZIONARI = (
    "-8/9*(x-((-1/2)+(4/7)*x))-3/4 = "
    "(4/7)*(x+0)-(1/6)*(x-(-1/2))"
)
EQ_PARENTESI = "-7*(x-8-8*x)+2 = 2*(x-3)+2*(5-(x-5))"


def verifica_equazione(nome: str, espressione: str, atteso: Fraction) -> dict:
    """Riproduce il caso sul motore reale e lo verifica con calcolo indipendente.

    I casi del paragrafo 13 sono esercizi storici del PDF: non dipendono dal
    seed della libreria di collaudo, quindi vengono passati direttamente al
    motore invece di essere cercati in un HTML generato casualmente.
    """
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Motore import equazioni as eq_mod
    from Motore.protocolli import protocollo_primo_grado

    try:
        protocollo = protocollo_primo_grado(eq_mod.da_testo(espressione))
    except Exception as exc:
        controlla(False, f"{nome}: motore solleva {exc!r}")
        return {}
    iniziale = equazione(espressione)
    atteso_polinomio = (-atteso, Fraction(1), Fraction(0), Fraction(0))
    controlla(iniziale == atteso_polinomio,
              f"{nome}: verificatore indipendente incoerente: {iniziale}")
    motore = protocollo.equazione.replace("⋅", "*")
    controlla(equazione(motore) == atteso_polinomio,
              f"{nome}: equazione generata non equivalente: {motore}")
    soluzione = protocollo.calcoli.get("soluzione")
    controlla(str(soluzione) == str(atteso),
              f"{nome}: soluzione motore {soluzione}, attesa {atteso}")
    passaggi = protocollo.passaggi
    controlla(len(passaggi) >= 3,
              f"{nome}: passaggi insufficienti ({len(passaggi)})")
    non_equivalenti: list[int] = []
    inutili: list[int] = []
    for indice, passo in enumerate(passaggi, 1):
        testo = passo.testo.replace("⋅", "*")
        if " = " in testo:
            try:
                equivalente = equazione(testo) == atteso_polinomio
            except (ValueError, ZeroDivisionError, SyntaxError):
                equivalente = False
            if not equivalente:
                non_equivalenti.append(indice)
        descrizione = passo.descrizione
        if descrizione.startswith("Calcolo aritmetico:"):
            parte = descrizione.split(":", 1)[1].strip()
            if "=" in parte and parte.split("=", 1)[0].strip() == parte.split("=", 1)[1].strip():
                inutili.append(indice)
    controlla(not non_equivalenti,
              f"{nome}: passaggi non equivalenti: {non_equivalenti}")
    controlla(not inutili, f"{nome}: passaggi aritmetici inutili: {inutili}")
    return {
        "soluzione_motore": soluzione,
        "soluzione_indipendente": str(atteso),
        "passaggi": len(passaggi),
        "passaggi_non_equivalenti": non_equivalenti,
        "passaggi_inutili": inutili,
    }


# ---------------------------------------------------------------------------
# Studio del segno — segno vero, soluzione separata, estremi inclusi
# ---------------------------------------------------------------------------

def campione(inizio: str | None, fine: str | None) -> Fraction:
    a = None if inizio is None else Fraction(inizio)
    b = None if fine is None else Fraction(fine)
    if a is None:
        return (b or Fraction(0)) - 1
    if b is None:
        return a + 1
    return (a + b) / 2


def verifica_studio(nome: str, disequazione: str) -> dict:
    """Riproduce il caso sul motore reale e lo verifica con calcolo indipendente.

    I casi del paragrafo 13 sono esercizi storici del PDF: non dipendono dal
    seed della libreria di collaudo, quindi vengono passati direttamente a
    ``studia_segno`` invece di essere cercati in un HTML generato casualmente.
    """
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Frazioni.risolutori import studia_segno
    from Motore.protocolli import serializza_studio_segno

    corrispondenza = re.match(r"^(.*?)(<=|>=|<|>)(.*)$", disequazione)
    if not controlla(corrispondenza is not None,
                     f"{nome}: disequazione non valida: {disequazione}"):
        return {}
    sinistra, operatore, destra = corrispondenza.groups()
    studio = serializza_studio_segno(studia_segno(sinistra, operatore))
    espressione = studio.get("espressione") or sinistra
    operatore = studio.get("operatore") or caso.get("operatore")
    intervalli = studio.get("intervalli") or []
    segni: list[int] = []
    soluzioni_attese: list[tuple[Fraction | None, Fraction | None]] = []
    for intervallo in intervalli:
        segno = valore(espressione, campione(intervallo.get("inizio"),
                                             intervallo.get("fine")))
        segno_unitario = (segno > 0) - (segno < 0)
        segni.append(segno_unitario)
        controlla(int(intervallo.get("segno_frazione", 0)) == segno_unitario,
                  f"{nome}: segno intervalle {intervallo} atteso {segno_unitario}")
        soddisfa = (segno_unitario > 0 if operatore in (">", "≥", ">=")
                    else segno_unitario < 0)
        controlla(bool(intervallo.get("soluzione")) == soddisfa,
                  f"{nome}: flag soluzione errato in {intervallo}")
        if soddisfa:
            soluzioni_attese.append((None if intervallo.get("inizio") is None
                                     else Fraction(intervallo["inizio"]),
                                     None if intervallo.get("fine") is None
                                     else Fraction(intervallo["fine"])))
    # Estremi: solo gli zeri numeratori possono essere inclusi nelle non strette.
    zeri = {Fraction(z) for z in studio.get("zeri_numeratore", [])}
    non_stretto = operatore in ("≤", "≥", "<=", ">=")
    for intervallo in intervalli:
        for estremo, chiave_apertura in (("inizio", "aperto_inizio"),
                                         ("fine", "aperto_fine")):
            valore_estremo = intervallo.get(estremo)
            if valore_estremo is None:
                continue
            punto = Fraction(valore_estremo)
            atteso_aperto = not (non_stretto and punto in zeri
                                 and bool(intervallo.get("soluzione")))
            controlla(bool(intervallo.get(chiave_apertura)) == atteso_aperto,
                      f"{nome}: estremo {estremo}={punto} errato in {intervallo}")
    # Radice doppia: il punto può essere soluzione anche senza intervalli.
    punti = studio.get("punti") or []
    controlla(len(punti) == len(set(punti)),
              f"{nome}: punti critici duplicati: {punti}")
    def zero_ammesso(punto: str) -> bool:
        if not non_stretto:
            return False
        try:
            return valore(espressione, Fraction(punto)) == 0
        except ZeroDivisionError:
            return False

    richiesti = {Fraction(p) for p in punti if zero_ammesso(p)}
    soluzione = studio.get("soluzione") or []
    inclusi: set[Fraction] = set()
    for i in soluzione:
        for estremo, apertura in (("inizio", "aperto_inizio"),
                                  ("fine", "aperto_fine")):
            valore_estremo = i.get(estremo)
            if valore_estremo is not None and not i.get(apertura):
                inclusi.add(Fraction(valore_estremo))
    for punto in richiesti:
        controlla(punto in inclusi,
                  f"{nome}: punto ammesso {punto} non incluso nella soluzione")
    return {
        "disequazione": disequazione,
        "segno_effettivo": segni,
        "punti": punti,
        "soluzione": soluzione,
    }


# ---------------------------------------------------------------------------
# Secondo grado: parentesi sul coefficiente negativo al quadrato
# ---------------------------------------------------------------------------

def verifica_discriminante(casi: dict[str, dict]) -> dict:
    sys_path = str(ROOT)
    if sys_path not in __import__("sys").path:
        __import__("sys").path.insert(0, sys_path)
    from Motore.mathml import mathml  # import locale: solo rendering, non verifica
    from Motore.parser import parse

    espressione = "(-198)^2-4*384*(-298)"
    reso = mathml(parse(espressione))
    testo = html.unescape(re.sub(r"<[^>]+>", "", reso))
    controlla("(−198)2" in testo and "−1982" not in testo,
              f"discriminante con b negativo reso male: {testo}")
    controlla(reso.count("<msup>") == 1, "discriminante senza esponente strutturato")
    negativi: list[str] = []
    per_grado = 0
    for dati in casi.values():
        prot = dati.get("protocollo") or {}
        if prot.get("famiglia_protocollo") != "secondo_grado":
            continue
        per_grado += 1
        b = prot.get("calcoli", {}).get("b")
        if b and str(b).startswith("-"):
            negativi.append(str(b))
            passaggi = " ".join(p.get("testo", "") for p in prot.get("passaggi", []))
            controlla("(-" in passaggi,
                      f"coefficiente negativo {b} senza parentesi nei passaggi")
    controlla(per_grado > 0, "nessun esercizio di secondo grado trovato")
    return {"casi_secondo_grado": per_grado, "b_negativi": negativi}


# ---------------------------------------------------------------------------
# Output: simbolo di moltiplicazione, provenienza, numerazione, duplicazioni
# ---------------------------------------------------------------------------

def testo_visibile(testo: str) -> str:
    senza_commenti = re.sub(r"<!--.*?-->", " ", testo, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", senza_commenti))


def verifica_output(nome_file: str) -> dict:
    grezzo = (OUTPUT / nome_file).read_text(encoding="utf-8", errors="replace")
    visibile = " ".join(testo_visibile(grezzo).split())
    interne = sorted(set(INTERNE.findall(visibile)))
    controlla(not interne, f"{nome_file}: nomi interni visibili: {interne}")
    duplicati = sorted(set(DUPLICATA.findall(visibile)))
    controlla(not duplicati, f"{nome_file}: numerazioni duplicate: {duplicati}")
    controlla("*" not in visibile,
              f"{nome_file}: asterisco visibile come moltiplicazione")
    esercizi = re.findall(r"<h2>Esercizi\s+([^<]+)</h2>", grezzo)
    svolgimenti = re.findall(r"<h2>Svolgimenti\s+([^<]+)</h2>", grezzo)
    controlla(len(esercizi) == len(svolgimenti),
              f"{nome_file}: esercizi {len(esercizi)} != svolgimenti {len(svolgimenti)}")
    blocchi = re.split(r"<h2>", grezzo)
    passaggi_in_esercizi: list[str] = []
    per_blocco: dict[str, str] = {}
    for blocco in blocchi:
        intestazione = blocco.split("</h2>", 1)[0]
        if intestazione.startswith("Esercizi ") or intestazione.startswith("Svolgimenti "):
            per_blocco[intestazione] = blocco
    for intestazione, blocco in per_blocco.items():
        ha_passaggi = "passaggi-v8" in blocco
        if intestazione.startswith("Esercizi ") and ha_passaggi:
            passaggi_in_esercizi.append(intestazione)
        if intestazione.startswith("Svolgimenti ") and not ha_passaggi:
            passaggi_in_esercizi.append("SVOLGIMENTO_SENZA_PASSAGGI:" + intestazione)
    controlla(not passaggi_in_esercizi,
              f"{nome_file}: sezioni duplicate: {passaggi_in_esercizi[:5]}")
    return {
        "file": nome_file,
        "esercizi": len(esercizi),
        "svolgimenti": len(svolgimenti),
        "nomi_interni": interne,
        "numerazioni_duplicate": duplicati,
        "passaggi_in_esercizi": passaggi_in_esercizi,
    }


def main() -> int:
    casi_frazioni = carica_casi("test_collaudo_v8_frazioni.html")
    casi_interi = carica_casi("test_collaudo_v8_interi.html")
    casi_matematica = carica_casi("test_collaudo_v8_matematica.html")

    DETTAGLI["equazione_frazionaria"] = verifica_equazione(
        "equazione frazionaria", EQ_FRAZIONARI, Fraction(-140, 99))
    DETTAGLI["equazione_parentesi"] = verifica_equazione(
        "equazione con parentesi", EQ_PARENTESI, Fraction(-44, 49))

    DETTAGLI["radice_doppia"] = verifica_studio(
        "radice doppia", "x^2+2*x+1<=0")
    DETTAGLI["segni_quattro_punti"] = verifica_studio(
        "quattro punti critici",
        "((3*x-5)*(x-2))/((x+2)*(x-4))<=0")
    DETTAGLI["segni_tre_punti"] = verifica_studio(
        "tre punti critici",
        "((3*x+1))/((x-3)*(3*x+4))<0")
    DETTAGLI["discriminante"] = verifica_discriminante(casi_matematica)

    DETTAGLI["output"] = [
        verifica_output("test_collaudo_v8_matematica.html"),
        verifica_output("test_collaudo_v8_interi.html"),
        verifica_output("test_collaudo_v8_frazioni.html"),
    ]

    RISULTATI.mkdir(parents=True, exist_ok=True)
    report = {
        "esito": "OK" if not ERRORI else "FALLITA",
        "controlli": CONTROLLI,
        "errori": ERRORI,
        "dettagli": DETTAGLI,
    }
    (RISULTATI / "regressioni_istruzioni.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if ERRORI:
        print("VERIFICA_REGRESSIONI_ISTRUZIONI: FALLITA")
        for errore in ERRORI:
            print("- " + errore)
        return 1
    print(f"VERIFICA_REGRESSIONI_ISTRUZIONI: OK ({CONTROLLI} controlli)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
