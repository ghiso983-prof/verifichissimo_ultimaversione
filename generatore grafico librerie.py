from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import math
from pathlib import Path
import random
import re
import sys
import traceback
from typing import Any

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsTextItem,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView as _QWebEngineView
except Exception:
    _QWebEngineView = None


# ---------------------------------------------------------------------------
# Import opzionali / sicuri da metodi.* con fallback autonomo
# ---------------------------------------------------------------------------
try:
    from metodi.calcoli import calcolo_totale as _lib_calcolo_totale
    from metodi.calcoli import gruppo as _lib_gruppo
    from metodi.calcoli import numero as _lib_numero
    from metodi.calcoli import prodotto as _lib_prodotto
    from metodi.calcoli import valore_elemento as _lib_valore_elemento
except Exception:
    _lib_calcolo_totale = None
    _lib_gruppo = None
    _lib_numero = None
    _lib_prodotto = None
    _lib_valore_elemento = None

try:
    from metodi.generazione import casuale_intero as _lib_casuale_intero
    from metodi.generazione import shuffle_espressione as _lib_shuffle_espressione
except Exception:
    _lib_casuale_intero = None
    _lib_shuffle_espressione = None

try:
    from metodi.svolgimento import svolgimento_passo_passo as _lib_passo_passo
    from metodi.svolgimento import svolgimento_stesso_livello as _lib_stesso_livello
except Exception:
    _lib_passo_passo = None
    _lib_stesso_livello = None

try:
    from metodi.visualizzazione import (
        mat as _lib_mat,
        mn as _lib_mn,
        mostra_espressione as _lib_mostra_espressione,
        normalizza_matematica_html as _lib_norm_html,
        riga as _lib_riga,
    )
except Exception:
    _lib_mat = None
    _lib_mn = None
    _lib_mostra_espressione = None
    _lib_norm_html = None
    _lib_riga = None


# ---------------------------------------------------------------------------
# Normalizzazione HTML/MathML con gestione esplicita di · (cdot)
# ---------------------------------------------------------------------------
_ENTITA_MATHML_NON_HTML5 = {
    "&mathbb;R": "ℝ",
    "&mathbb;Z": "ℤ",
    "&AND;": "∧",
    "&middot;": "·",
    "&CenterDot;": "·",
    "&dot;": "·",
}


def normalizza_con_cdot(testo_o_mml: Any) -> str:
    s = "" if testo_o_mml is None else str(testo_o_mml)
    if callable(_lib_norm_html):
        try:
            s = str(_lib_norm_html(s))
        except Exception:
            pass
    s = s.replace("\u22c5", "·").replace("\u00b7", "·").replace("⋅", "·")
    for k, v in _ENTITA_MATHML_NON_HTML5.items():
        s = s.replace(k, v)
    s = re.sub(
        r"<mo[^>]*>\s*·\s*</mo>",
        '<mo style="font-family:\'DejaVu Sans\',Arial,sans-serif;font-weight:bold;">·</mo>',
        s,
    )
    return re.sub(r"\s+", " ", s).strip()


def _mn_sicuro(val: Any) -> str:
    if callable(_lib_mn):
        try:
            return str(_lib_mn(val))
        except Exception:
            pass
    if isinstance(val, Fraction):
        if val.denominator == 1:
            return f"<mn>{val.numerator}</mn>"
        segno = "<mo>−</mo>" if val < 0 else ""
        num = abs(int(val.numerator))
        den = int(val.denominator)
        return f"{segno}<mfrac><mn>{num}</mn><mn>{den}</mn></mfrac>"
    return f"<mn>{normalizza_con_cdot(val)}</mn>"


def _riga_sicura(cont: Any) -> str:
    if callable(_lib_riga):
        try:
            return str(_lib_riga(cont))
        except Exception:
            pass
    return f"<mrow>{cont}</mrow>"


def _mat_sicuro(cont: Any) -> str:
    if callable(_lib_mat):
        try:
            return str(_lib_mat(cont))
        except Exception:
            pass
    return f"<math>{cont}</math>"


def _nodo_da_fraction(val: Fraction) -> dict:
    if callable(_lib_numero):
        try:
            nodo = _lib_numero(val)
            if isinstance(nodo, dict):
                return nodo
        except Exception:
            pass
    if val.denominator == 1:
        return {"tipo": "numero", "valore": int(val.numerator)}
    segno = -1 if val.numerator < 0 else 1
    return {"tipo": "frac", "n": abs(int(val.numerator)), "d": int(val.denominator), "segno": segno}


def _nodo_prodotto_sicuro(a_nodo: dict, b_nodo: dict, fallback_val: Fraction) -> dict:
    if callable(_lib_prodotto):
        try:
            p = _lib_prodotto(a_nodo, b_nodo)
            if isinstance(p, dict):
                return p
        except Exception:
            pass
    return {"tipo": "prodotto", "fattori": [a_nodo, b_nodo], "valore_atteso": fallback_val}


def _nodo_gruppo_sicuro(figli: list[dict], segno: int = 1) -> dict:
    if callable(_lib_gruppo):
        try:
            g = _lib_gruppo(figli, segno=segno)
            if isinstance(g, dict):
                return g
        except Exception:
            pass
    return {"tipo": "gruppo", "elementi": figli, "segno": segno}


def _valore_da_nodo_o_fraction(el: Any) -> Fraction:
    if isinstance(el, Fraction):
        return el
    if isinstance(el, int) and not isinstance(el, bool):
        return Fraction(el, 1)
    if callable(_lib_valore_elemento):
        try:
            v = _lib_valore_elemento(el)
            if isinstance(v, Fraction):
                return v
            if isinstance(v, (int, float)):
                return Fraction(str(v))
        except Exception:
            pass
    if isinstance(el, dict):
        if "valore_atteso" in el and isinstance(el["valore_atteso"], Fraction):
            return el["valore_atteso"]
        tipo = el.get("tipo")
        if tipo == "numero":
            return Fraction(str(el.get("valore", 0)))
        if tipo == "frac":
            segno = int(el.get("segno", 1))
            return Fraction(segno * int(el.get("n", 0)), int(el.get("d", 1)))
        if tipo == "prodotto":
            acc = Fraction(1, 1)
            for f in el.get("fattori", []):
                acc *= _valore_da_nodo_o_fraction(f)
            return acc
        if tipo == "gruppo":
            acc = sum((_valore_da_nodo_o_fraction(x) for x in el.get("elementi", [])), Fraction(0, 1))
            return -acc if int(el.get("segno", 1)) < 0 else acc
    return Fraction(0, 1)


def _calcola_totale_sicuro(vettore: list[dict]) -> Fraction:
    if not vettore:
        return Fraction(0, 1)
    if callable(_lib_calcolo_totale):
        try:
            t = _lib_calcolo_totale(vettore)
            if isinstance(t, Fraction):
                return t
            if isinstance(t, (int, float)):
                return Fraction(str(t))
        except Exception:
            pass
    return sum((_valore_da_nodo_o_fraction(x) for x in vettore), Fraction(0, 1))


def _mostra_elemento_mml(el: dict) -> str:
    tipo = el.get("tipo")
    if tipo == "numero":
        v = int(el.get("valore", 0))
        segno = "<mo>−</mo>" if v < 0 else ""
        return f"{segno}<mn>{abs(v)}</mn>"
    if tipo == "frac":
        segno = "<mo>−</mo>" if int(el.get("segno", 1)) < 0 else ""
        n = abs(int(el.get("n", 0)))
        d = int(el.get("d", 1))
        if d == 1:
            return f"{segno}<mn>{n}</mn>"
        return f"{segno}<mfrac><mn>{n}</mn><mn>{d}</mn></mfrac>"
    if tipo == "prodotto":
        fattori = el.get("fattori", [])
        parti = [_mostra_elemento_mml(f) for f in fattori]
        return "<mo>·</mo>".join(parti)
    if tipo == "gruppo":
        segno = "<mo>−</mo>" if int(el.get("segno", 1)) < 0 else ""
        figli = el.get("elementi", [])
        interno = _mostra_vettore_mml(figli)
        return f"{segno}<mo>(</mo>{interno}<mo>)</mo>"
    val = _valore_da_nodo_o_fraction(el)
    return _mn_sicuro(val)


def _mostra_vettore_mml(vettore: list[dict]) -> str:
    if not vettore:
        return "<mn>0</mn>"
    parti: list[str] = []
    for idx, el in enumerate(vettore):
        val = _valore_da_nodo_o_fraction(el)
        if idx > 0 and val >= 0 and el.get("tipo") not in ("gruppo",) or (idx > 0 and val >= 0):
            parti.append("<mo>+</mo>")
        parti.append(_mostra_elemento_mml(el))
    return "".join(parti)


def _mostra_espressione_sicura(vettore: list[dict]) -> str:
    if not vettore:
        return ""
    if callable(_lib_mostra_espressione):
        try:
            res = _lib_mostra_espressione(vettore)
            if isinstance(res, str) and res.strip():
                return normalizza_con_cdot(res)
        except Exception:
            pass
    return _mat_sicuro(_riga_sicura(_mostra_vettore_mml(vettore)))


def _esegui_passo_sicuro(vettore: list[dict], *, stesso_livello: bool) -> list[dict]:
    fn = _lib_stesso_livello if stesso_livello else _lib_passo_passo
    if callable(fn):
        try:
            res = fn([dict(x) for x in vettore])
            if isinstance(res, list) and res and res != vettore:
                return res
        except Exception:
            pass

    # Fallback didattico passo-passo / stesso livello se la libreria non è caricata
    nuovo: list[dict] = []
    ridotto_una_volta = False
    for el in vettore:
        tipo = el.get("tipo")
        if tipo == "gruppo" and (not ridotto_una_volta or stesso_livello):
            figli = list(el.get("elementi", []))
            segno_g = int(el.get("segno", 1))
            while len(figli) > 1:
                a = _valore_da_nodo_o_fraction(figli[0])
                b = _valore_da_nodo_o_fraction(figli[1])
                figli = [_nodo_da_fraction(a + b)] + figli[2:]
                if not stesso_livello:
                    break
            if len(figli) == 1:
                val_g = _valore_da_nodo_o_fraction(figli[0])
                if segno_g < 0:
                    val_g = -val_g
                nuovo.append(_nodo_da_fraction(val_g))
                ridotto_una_volta = True
                continue
        if tipo == "prodotto" and (not ridotto_una_volta or stesso_livello):
            val_p = _valore_da_nodo_o_fraction(el)
            nuovo.append(_nodo_da_fraction(val_p))
            ridotto_una_volta = True
            continue
        nuovo.append(el)

    if not ridotto_una_volta and len(nuovo) > 1:
        a = _valore_da_nodo_o_fraction(nuovo[0])
        b = _valore_da_nodo_o_fraction(nuovo[1])
        return [_nodo_da_fraction(a + b)] + nuovo[2:]

    if not ridotto_una_volta and len(nuovo) == 1:
        val_u = _valore_da_nodo_o_fraction(nuovo[0])
        return [_nodo_da_fraction(val_u)]

    return nuovo


# ---------------------------------------------------------------------------
# Visualizzatore HTML (QWebEngineView se disponibile, con fallback QTextBrowser)
# ---------------------------------------------------------------------------
def prepara_html_esercizio(frammento_html_o_mathml: str, font_size: int = 18) -> str:
    testo = normalizza_con_cdot(frammento_html_o_mathml)
    return (
        "<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'>"
        "<style>"
        f"body{{font-family:'DejaVu Sans',Arial,sans-serif;font-size:{font_size}px;line-height:1.35;"
        "margin:6px 10px;background:#ffffff;color:#111111;}}"
        "math,mrow,mi,mn,mo,mfrac{font-family:'DejaVu Sans',Arial,sans-serif;}"
        "</style></head><body>"
        f"{testo}"
        "</body></html>"
    )


class VistaFormulaHtml(QWidget):
    def __init__(self, *, min_h: int = 58, max_h: int = 105, font_size: int = 18, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.font_size = font_size
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._web = None
        self._browser = None

        if _QWebEngineView is not None:
            try:
                self._web = _QWebEngineView(self)
                self._web.setMinimumHeight(min_h)
                self._web.setMaximumHeight(max_h)
                self._web.setStyleSheet("background:#ffffff; border:none;")
                lay.addWidget(self._web)
            except Exception:
                self._web = None

        if self._web is None:
            self._browser = QTextBrowser(self)
            self._browser.setStyleSheet("background:#ffffff; color:#111111; border:none;")
            self._browser.setMinimumHeight(min_h)
            self._browser.setMaximumHeight(max_h)
            lay.addWidget(self._browser)

    def _html_fallback_leggibile(self, frammento: str) -> str:
        s = normalizza_con_cdot(frammento)
        s = re.sub(
            r"<mfrac\b[^>]*>\s*(?:<mrow\b[^>]*>)?\s*(.*?)\s*(?:</mrow>)?\s*(?:<mrow\b[^>]*>)?\s*(.*?)\s*(?:</mrow>)?\s*</mfrac>",
            r"(\1/\2)",
            s,
            flags=re.DOTALL | re.IGNORECASE,
        )
        s = re.sub(r"</?(?:math|mrow|mn|mi|mo)\b[^>]*>", "", s, flags=re.IGNORECASE)
        return (
            "<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'>"
            "<style>"
            f"body{{font-family:'DejaVu Sans',Arial,sans-serif;font-size:{self.font_size}px;"
            "margin:6px 10px;background:#ffffff;color:#111111;}}"
            "</style></head><body>"
            f"<p>{s}</p>"
            "</body></html>"
        )

    def imposta_contenuto(self, contenuto: str) -> None:
        if self._web is not None:
            self._web.setHtml(prepara_html_esercizio(contenuto, font_size=self.font_size))
        elif self._browser is not None:
            self._browser.setHtml(self._html_fallback_leggibile(contenuto))


# ---------------------------------------------------------------------------
# Generazione casuale autonoma (Fraction + random + math)
# ---------------------------------------------------------------------------
def _intero_random(min_v: int, max_v: int, escludi_zero: bool = True) -> int:
    if callable(_lib_casuale_intero):
        try:
            v = int(_lib_casuale_intero(min_v, max_v, escludi_zero=escludi_zero))
            if not (escludi_zero and v == 0):
                return v
        except Exception:
            pass
    while True:
        v = random.randint(min_v, max_v)
        if not (escludi_zero and v == 0):
            return v


def _denominatori_da_primi(p1: int = 2, p2: int = 3, max_den: int = 24) -> tuple[int, ...]:
    valori: set[int] = set()
    a = 0
    while p1**a <= max_den:
        b = 0
        while (p1**a) * (p2**b) <= max_den:
            d = (p1**a) * (p2**b)
            if d > 1:
                valori.add(d)
            b += 1
        a += 1
    return tuple(sorted(valori)) or (2, 3, 4, 6, 8, 9, 12)


def _estrai_valore_casuale(tipo_numero: str, max_den: int = 24) -> Fraction:
    if tipo_numero == "interi":
        return Fraction(_intero_random(-12, 12, escludi_zero=True), 1)
    semi = _denominatori_da_primi(2, 3, max_den=max(4, min(max_den, 36)))
    for _ in range(100):
        num = _intero_random(-9, 9, escludi_zero=True)
        den = random.choice(semi)
        f = Fraction(num, den)
        if f != 0 and f.denominator <= max_den:
            return f
    return Fraction(_intero_random(-9, 9, escludi_zero=True), random.choice(semi))


def _shuffle_sicuro(vettore: list[dict]) -> list[dict]:
    if len(vettore) <= 1:
        return list(vettore)
    if callable(_lib_shuffle_espressione):
        try:
            s = _lib_shuffle_espressione(list(vettore))
            if isinstance(s, list) and len(s) == len(vettore):
                return s
        except Exception:
            pass
    copia = list(vettore)
    random.shuffle(copia)
    return copia


def genera_livello_da_obiettivo(
    *,
    obiettivo: Fraction,
    tipo_numero: str,
    n_termini: int,
    n_prodotti: int,
    num_max: int = 10,
    max_den: int = 33,
    soglia_segno: int = 30,
    tetto_num_prod: int = 35,
    tetto_num_ult: int = 75,
    applica_shuffle: bool = True,
    permissivo: bool = False,
) -> tuple[list[dict], int]:
    n_termini_ok = max(2, min(8, int(n_termini)))
    n_prod = max(0, min(int(n_prodotti), n_termini_ok - 1))
    n_singoli = max(0, n_termini_ok - n_prod - 1)

    t_prod = tetto_num_prod * 2 if permissivo else tetto_num_prod
    t_ult_num = tetto_num_ult * 2 if permissivo else tetto_num_ult
    t_ult_den = max_den * 2 if permissivo else max_den
    soglia = soglia_segno * 2 if permissivo else soglia_segno
    max_tentativi = 250 if not permissivo else 500
    semi = _denominatori_da_primi(2, 3, max_den=max(4, max_den))

    scarti = 0
    for _ in range(max_tentativi):
        termini: list[dict] = []
        somma_corrente = Fraction(0, 1)
        mcm_corrente = 1
        fallito = False

        tipo_effettivo = (
            "frazioni" if (tipo_numero == "frazioni" or obiettivo.denominator != 1) else "interi"
        )

        if tipo_effettivo == "interi":
            for _ in range(n_prod):
                a = _intero_random(-num_max, num_max, escludi_zero=True)
                b = _intero_random(-num_max, num_max, escludi_zero=True)
                val_p = Fraction(a * b, 1)
                if abs(val_p.numerator) > t_prod:
                    fallito = True
                    break
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_p > 0 and segno_voluto < 0) or (val_p < 0 and segno_voluto > 0):
                        a = -a
                        val_p = Fraction(a * b, 1)
                termini.append(
                    _nodo_prodotto_sicuro(_nodo_da_fraction(Fraction(a)), _nodo_da_fraction(Fraction(b)), val_p)
                )
                somma_corrente += val_p

            if fallito:
                scarti += 1
                continue

            for _ in range(n_singoli):
                v = _intero_random(-num_max, num_max, escludi_zero=True)
                val_f = Fraction(v, 1)
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_f > 0 and segno_voluto < 0) or (val_f < 0 and segno_voluto > 0):
                        v = -v
                        val_f = Fraction(v, 1)
                termini.append(_nodo_da_fraction(val_f))
                somma_corrente += val_f

            ultimo = obiettivo - somma_corrente
            if ultimo == 0 or ultimo.denominator != 1:
                scarti += 1
                continue
            if not permissivo and (
                abs(ultimo.numerator) > t_ult_num or abs(ultimo.numerator) > max(20, num_max * 4)
            ):
                scarti += 1
                continue
            termini.append(_nodo_da_fraction(ultimo))
        else:
            for _ in range(n_prod):
                f1 = Fraction(_intero_random(-min(9, num_max), min(9, num_max), True), random.choice(semi))
                f2 = Fraction(_intero_random(-min(9, num_max), min(9, num_max), True), random.choice(semi))
                val_p = f1 * f2
                if val_p == 0 or abs(val_p.numerator) > t_prod or val_p.denominator > max_den:
                    fallito = True
                    break
                if math.lcm(mcm_corrente, val_p.denominator) > max_den:
                    fallito = True
                    break
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_p > 0 and segno_voluto < 0) or (val_p < 0 and segno_voluto > 0):
                        f1 = -f1
                        val_p = f1 * f2
                termini.append(_nodo_prodotto_sicuro(_nodo_da_fraction(f1), _nodo_da_fraction(f2), val_p))
                somma_corrente += val_p
                mcm_corrente = math.lcm(mcm_corrente, val_p.denominator)

            if fallito:
                scarti += 1
                continue

            for _ in range(n_singoli):
                val_f = Fraction(
                    _intero_random(-min(9, num_max), min(9, num_max), True),
                    random.choice(semi),
                )
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_f > 0 and segno_voluto < 0) or (val_f < 0 and segno_voluto > 0):
                        val_f = -val_f
                if math.lcm(mcm_corrente, val_f.denominator) > max_den:
                    fallito = True
                    break
                termini.append(_nodo_da_fraction(val_f))
                somma_corrente += val_f
                mcm_corrente = math.lcm(mcm_corrente, val_f.denominator)

            if fallito:
                scarti += 1
                continue

            ultimo = obiettivo - somma_corrente
            if ultimo == 0:
                scarti += 1
                continue
            if abs(ultimo.numerator) > t_ult_num or ultimo.denominator > t_ult_den:
                scarti += 1
                continue
            termini.append(_nodo_da_fraction(ultimo))

        if applica_shuffle:
            termini = _shuffle_sicuro(termini)
        return termini, scarti

    if not permissivo:
        return genera_livello_da_obiettivo(
            obiettivo=obiettivo,
            tipo_numero=tipo_numero,
            n_termini=n_termini_ok,
            n_prodotti=n_prod,
            num_max=num_max,
            max_den=max_den,
            soglia_segno=soglia_segno,
            tetto_num_prod=tetto_num_prod,
            tetto_num_ult=tetto_num_ult,
            applica_shuffle=applica_shuffle,
            permissivo=True,
        )

    parte_a = Fraction(
        _intero_random(-6, 6, escludi_zero=True),
        obiettivo.denominator if tipo_numero == "frazioni" else 1,
    )
    parte_b = obiettivo - parte_a
    if parte_b == 0:
        parte_a = obiettivo / 2
        parte_b = obiettivo - parte_a
    return [_nodo_da_fraction(parte_a), _nodo_da_fraction(parte_b)], scarti


# ---------------------------------------------------------------------------
# Modello ad albero con colore di selezione dedicato per ogni numero espanso
# ---------------------------------------------------------------------------
PALETTE_SELEZIONE: list[dict[str, Any]] = [
    {
        "pill_bg": QColor("#2563eb"),
        "pill_hov": QColor("#1d4ed8"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#eff6ff"),
        "box_border": QColor("#93c5fd"),
    },
    {
        "pill_bg": QColor("#059669"),
        "pill_hov": QColor("#047857"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#ecfdf5"),
        "box_border": QColor("#6ee7b7"),
    },
    {
        "pill_bg": QColor("#7c3aed"),
        "pill_hov": QColor("#6d28d9"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#f5f3ff"),
        "box_border": QColor("#c4b5fd"),
    },
    {
        "pill_bg": QColor("#d97706"),
        "pill_hov": QColor("#b45309"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#fffbeb"),
        "box_border": QColor("#fcd34d"),
    },
    {
        "pill_bg": QColor("#db2777"),
        "pill_hov": QColor("#be185d"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#fdf2f8"),
        "box_border": QColor("#f9a8d4"),
    },
    {
        "pill_bg": QColor("#0891b2"),
        "pill_hov": QColor("#0e7490"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#ecfeff"),
        "box_border": QColor("#67e8f9"),
    },
]

COLORE_NON_SELEZIONATO_BG = QColor("#e2e8f0")
COLORE_NON_SELEZIONATO_HOV = QColor("#cbd5e1")
COLORE_NON_SELEZIONATO_FG = QColor("#1e293b")


@dataclass
class NodoTermine:
    livello: int
    valore: Fraction
    nodo_base: dict
    espansione: list["NodoTermine"] = field(default_factory=list)
    parametri: dict[str, Any] = field(default_factory=dict)
    racchiudi_parentesi: bool = True
    indice_colore: int = -1
    # Sotto-nodi dei fattori di un prodotto. Servono solo alla lavagna
    # interattiva per rendere cliccabili i singoli operandi; il modello
    # matematico resta quello di ``nodo_base``.
    fattori: list["NodoTermine"] = field(default_factory=list)
    genitore: "NodoTermine | None" = field(default=None, repr=False, compare=False)
    indice_fattore: int = -1

    def as_nodo_composto(self) -> dict:
        if not self.espansione:
            return self.nodo_base
        figli_nodi = [figlio.as_nodo_composto() for figlio in self.espansione]
        if len(figli_nodi) == 1 and not self.racchiudi_parentesi:
            return figli_nodi[0]
        return _nodo_gruppo_sicuro(figli_nodi, segno=1)

    def svuota_sottolivelli(self) -> None:
        for f in self.espansione:
            f.svuota_sottolivelli()
        self.espansione.clear()
        self.indice_colore = -1
        self.sincronizza_antenati()

    def assicura_fattori(self) -> list["NodoTermine"]:
        """Crea/riusa i nodi cliccabili dei fattori di un prodotto."""
        if self.nodo_base.get("tipo") != "prodotto":
            return []
        fattori_base = list(self.nodo_base.get("fattori", []) or [])
        if len(self.fattori) != len(fattori_base):
            self.fattori = []
            for idx, el in enumerate(fattori_base):
                self.fattori.append(
                    NodoTermine(
                        livello=self.livello,
                        valore=_valore_da_nodo_o_fraction(el),
                        nodo_base=el,
                        parametri=dict(self.parametri or {}),
                        racchiudi_parentesi=True,
                        indice_colore=-1,
                        genitore=self,
                        indice_fattore=idx,
                    )
                )
        else:
            for idx, figlio in enumerate(self.fattori):
                figlio.genitore = self
                figlio.indice_fattore = idx
        return self.fattori

    def sincronizza_antenati(self) -> None:
        """Riallinea i prodotti contenitori dopo una modifica al sottoalbero.

        La lavagna può espandere un singolo fattore (es. -3 -> -1 + -2).
        L'espressione completa usa ancora il dizionario ``nodo_base``: qui il
        fattore viene sostituito con il relativo gruppo, senza alterare il
        valore totale del prodotto. La risalita copre anche i termini interni
        a un gruppo, così un'espansione annidata resta equivalente.
        """
        corrente: NodoTermine | None = self
        while corrente is not None:
            genitore = corrente.genitore
            if genitore is None:
                break
            if corrente.indice_fattore >= 0:
                base = genitore.nodo_base
                if isinstance(base, dict) and base.get("tipo") == "prodotto":
                    fattori = list(base.get("fattori", []) or [])
                    if 0 <= corrente.indice_fattore < len(fattori):
                        fattori[corrente.indice_fattore] = corrente.as_nodo_composto()
                        genitore.nodo_base = {**base, "fattori": fattori}
            corrente = genitore

    def rigenera_ricorsivo(self, tipo_numero: str) -> None:
        if not self.espansione:
            return
        p = self.parametri or {
            "n_termini": len(self.espansione),
            "n_prodotti": 1,
            "num_max": 10,
            "max_den": 33,
            "soglia_segno": 30,
            "tetto_num_prod": 35,
            "tetto_num_ult": 75,
            "applica_shuffle": True,
            "racchiudi_parentesi": self.racchiudi_parentesi,
        }
        nuovi_vettori, _ = genera_livello_da_obiettivo(
            obiettivo=self.valore,
            tipo_numero=tipo_numero,
            n_termini=int(p.get("n_termini", 4)),
            n_prodotti=int(p.get("n_prodotti", 1)),
            num_max=int(p.get("num_max", 10)),
            max_den=int(p.get("max_den", 33)),
            soglia_segno=int(p.get("soglia_segno", 30)),
            tetto_num_prod=int(p.get("tetto_num_prod", 35)),
            tetto_num_ult=int(p.get("tetto_num_ult", 75)),
            applica_shuffle=bool(p.get("applica_shuffle", True)),
        )

        vecchie_espansioni = [f.espansione for f in self.espansione]
        vecchi_parametri = [f.parametri for f in self.espansione]
        vecchi_parentesi = [f.racchiudi_parentesi for f in self.espansione]
        vecchi_colori = [f.indice_colore for f in self.espansione]

        nuova_lista: list[NodoTermine] = []
        for idx, el in enumerate(nuovi_vettori):
            val_nuovo = _valore_da_nodo_o_fraction(el)
            figlio = NodoTermine(
                livello=self.livello + 1,
                valore=val_nuovo,
                nodo_base=el,
                espansione=vecchie_espansioni[idx] if idx < len(vecchie_espansioni) else [],
                parametri=dict(vecchi_parametri[idx]) if idx < len(vecchi_parametri) else dict(p),
                racchiudi_parentesi=vecchi_parentesi[idx] if idx < len(vecchi_parentesi) else True,
                indice_colore=vecchi_colori[idx] if idx < len(vecchi_colori) else -1,
                genitore=self,
            )
            if figlio.espansione:
                figlio.rigenera_ricorsivo(tipo_numero)
            nuova_lista.append(figlio)

        self.espansione = nuova_lista


def ricostruisci_espressione_completa(radice: NodoTermine | None) -> list[dict]:
    if radice is None:
        return []
    if not radice.espansione:
        return [radice.nodo_base]
    return [f.as_nodo_composto() for f in radice.espansione]


@dataclass
class EsercizioRandomVlib:
    nome: str
    descrizione: str
    livello_vlib: str
    tipo_numero: str
    modalita_salvataggio: str
    libreria_target: str
    esercizio_da_sostituire: str = ""
    annidata: bool = True
    mescola: bool = True
    max_den: int = 40
    numero_numeri: int = 4
    numeri_moltiplicati: int = 1
    modalita_soluzione: str = "livelli"
    dati_extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Dialogo opzioni/parametri del termine cliccato
# ---------------------------------------------------------------------------
class DialogoOpzioniTermine(QDialog):
    def __init__(
        self,
        *,
        valore_bersaglio: Fraction,
        tipo_numero: str,
        parametri_iniziali: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Opzioni per {valore_bersaglio} ({tipo_numero})")
        self.resize(470, 385)

        self.valore_bersaglio = valore_bersaglio
        self.tipo_numero = tipo_numero
        self.vettore_anteprima: list[dict] = []
        self.ultimo_scarti: int = 0

        cfg = parametri_iniziali or {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)

        form = QFormLayout()
        form.setVerticalSpacing(3)

        self.spin_termini = QSpinBox()
        self.spin_termini.setRange(2, 8)
        self.spin_termini.setValue(int(cfg.get("n_termini", 4)))

        self.spin_prodotti = QSpinBox()
        self.spin_prodotti.setRange(0, 4)
        self.spin_prodotti.setValue(int(cfg.get("n_prodotti", 1)))

        self.spin_num_max = QSpinBox()
        self.spin_num_max.setRange(1, 25)
        self.spin_num_max.setValue(int(cfg.get("num_max", 10)))

        self.spin_max_den = QSpinBox()
        self.spin_max_den.setRange(4, 120)
        self.spin_max_den.setValue(int(cfg.get("max_den", 33)))

        self.spin_soglia_segno = QSpinBox()
        self.spin_soglia_segno.setRange(5, 300)
        self.spin_soglia_segno.setValue(int(cfg.get("soglia_segno", 30)))

        self.spin_tetto_prod = QSpinBox()
        self.spin_tetto_prod.setRange(5, 300)
        self.spin_tetto_prod.setValue(int(cfg.get("tetto_num_prod", 35)))

        self.spin_tetto_ult = QSpinBox()
        self.spin_tetto_ult.setRange(5, 600)
        self.spin_tetto_ult.setValue(int(cfg.get("tetto_num_ult", 75)))

        self.chk_parentesi = QCheckBox("Racchiudi tra parentesi nell'espressione generale")
        self.chk_parentesi.setChecked(bool(cfg.get("racchiudi_parentesi", True)))

        self.chk_shuffle = QCheckBox("Shuffle finale per rompere alternanza segni")
        self.chk_shuffle.setChecked(bool(cfg.get("applica_shuffle", True)))

        form.addRow("Termini:", self.spin_termini)
        form.addRow("Moltiplicazioni:", self.spin_prodotti)
        form.addRow("Num max ([-n, +n]):", self.spin_num_max)
        if tipo_numero == "frazioni":
            form.addRow("Max den:", self.spin_max_den)
        form.addRow("Soglia segno:", self.spin_soglia_segno)
        form.addRow("Tetto num prodotti:", self.spin_tetto_prod)
        form.addRow("Tetto num ultimo:", self.spin_tetto_ult)
        form.addRow("", self.chk_parentesi)
        form.addRow("", self.chk_shuffle)

        layout.addLayout(form)

        self.lbl_info = QLabel("")
        layout.addWidget(self.lbl_info)

        self.vista_anteprima = VistaFormulaHtml(min_h=64, max_h=88, font_size=17, parent=self)
        layout.addWidget(self.vista_anteprima)

        pulsanti = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout.addWidget(pulsanti)

        for w in (
            self.spin_termini,
            self.spin_prodotti,
            self.spin_num_max,
            self.spin_max_den,
            self.spin_soglia_segno,
            self.spin_tetto_prod,
            self.spin_tetto_ult,
        ):
            w.valueChanged.connect(self._aggiorna_anteprima)
        self.chk_shuffle.stateChanged.connect(self._aggiorna_anteprima)
        self.chk_parentesi.stateChanged.connect(self._aggiorna_anteprima)

        self._aggiorna_anteprima()

    def parametri_correnti(self) -> dict[str, Any]:
        return {
            "n_termini": self.spin_termini.value(),
            "n_prodotti": self.spin_prodotti.value(),
            "num_max": self.spin_num_max.value(),
            "max_den": self.spin_max_den.value(),
            "soglia_segno": self.spin_soglia_segno.value(),
            "tetto_num_prod": self.spin_tetto_prod.value(),
            "tetto_num_ult": self.spin_tetto_ult.value(),
            "applica_shuffle": self.chk_shuffle.isChecked(),
            "racchiudi_parentesi": self.chk_parentesi.isChecked(),
        }

    def _aggiorna_anteprima(self) -> None:
        p = self.parametri_correnti()
        try:
            vettore, scarti = genera_livello_da_obiettivo(
                obiettivo=self.valore_bersaglio,
                tipo_numero=self.tipo_numero,
                n_termini=p["n_termini"],
                n_prodotti=p["n_prodotti"],
                num_max=p["num_max"],
                max_den=p["max_den"],
                soglia_segno=p["soglia_segno"],
                tetto_num_prod=p["tetto_num_prod"],
                tetto_num_ult=p["tetto_num_ult"],
                applica_shuffle=p["applica_shuffle"],
            )
            self.vettore_anteprima = vettore
            self.ultimo_scarti = scarti
            nodo_preview = _nodo_gruppo_sicuro(vettore, segno=1) if p["racchiudi_parentesi"] else vettore
            mml = _mostra_espressione_sicura([nodo_preview] if isinstance(nodo_preview, dict) else nodo_preview)
            self.lbl_info.setText(f"Anteprima aggiornata (scarti: {scarti})")
            self.vista_anteprima.imposta_contenuto(mml)
        except Exception as exc:
            self.lbl_info.setText(f"Avviso: {exc}")
            self.vista_anteprima.imposta_contenuto(f"<p style='color:#a00;'>{exc}</p>")


# ---------------------------------------------------------------------------
# Pillola arrotondata SENZA bordo e CON colore diverso dallo sfondo, testo dentro
# ---------------------------------------------------------------------------
class _PillolaNumeroItem(QGraphicsPathItem):
    def __init__(
        self,
        rect: QRectF,
        testo: str,
        font: QFont,
        colore_sfondo: QColor,
        colore_hover: QColor,
        colore_testo: QColor,
        nodo: NodoTermine,
        on_clic: Any,
    ) -> None:
        super().__init__()
        self.rect = rect
        self.testo = testo
        self.font = font
        self.colore_sfondo = colore_sfondo
        self.colore_hover = colore_hover
        self.colore_testo = colore_testo
        self.nodo = nodo
        self.on_clic = on_clic
        self._hover = False

        raggio = min(rect.height() / 2.0, 9.0)
        path = QPainterPath()
        path.addRoundedRect(rect, raggio, raggio)
        self.setPath(path)

        self.setPen(QPen(Qt.NoPen))
        self.setBrush(QBrush(self.colore_sfondo))
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)

    def paint(self, painter: QPainter, option: Any, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(Qt.NoPen))
        painter.setBrush(QBrush(self.colore_hover if self._hover else self.colore_sfondo))
        painter.drawPath(self.path())

        painter.setPen(QPen(self.colore_testo))
        painter.setFont(self.font)
        painter.drawText(self.rect, Qt.AlignCenter, self.testo)

    def hoverEnterEvent(self, event: Any) -> None:
        self._hover = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event: Any) -> None:
        self._hover = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.LeftButton and callable(self.on_clic):
            self.on_clic(self.nodo)
            event.accept()
            return
        super().mousePressEvent(event)


# ---------------------------------------------------------------------------
# Lavagna a riquadri colorati ravvicinati
# ---------------------------------------------------------------------------
class LavagnaAlberoWidget(QWidget):
    termine_cliccato = Signal(object)
    elimina_livello_richiesto = Signal(object)
    refresh_livello_richiesto = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._lay_outer = QVBoxLayout(self)
        self._lay_outer.setContentsMargins(0, 0, 0, 0)
        self._lay_outer.setSpacing(0)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet("background:#ffffff; border:none;")
        self._lay_outer.addWidget(self._scroll)

        self._contenitore = QWidget()
        self._contenitore.setStyleSheet("background:#ffffff;")
        self._lay_righe = QVBoxLayout(self._contenitore)
        self._lay_righe.setContentsMargins(4, 3, 4, 3)
        self._lay_righe.setSpacing(2)
        self._lay_righe.setAlignment(Qt.AlignTop)
        self._lay_righe.addStretch()
        self._scroll.setWidget(self._contenitore)

    def _formatta_valore(self, val: Fraction) -> str:
        if val.denominator == 1:
            return normalizza_con_cdot(str(val.numerator))
        return normalizza_con_cdot(f"{val.numerator}/{val.denominator}")

    def _tokenizza_vettore(
        self,
        nodi: list[NodoTermine],
        *,
        inline: bool = False,
    ) -> list[tuple[str, str, NodoTermine | None]]:
        """Trasforma un livello in pillole e operatori, senza calcolare i prodotti."""
        token: list[tuple[str, str, NodoTermine | None]] = []
        for idx, nd in enumerate(nodi):
            if idx > 0:
                if nd.valore >= 0:
                    token.append(("op", "+", None))
                else:
                    token.append(("gap", "", None))
            token.extend(self._tokenizza_nodo(nd, inline=inline))
        return token

    def _tokenizza_gruppo(self, nodi: list[NodoTermine]) -> list[tuple[str, str, NodoTermine | None]]:
        token: list[tuple[str, str, NodoTermine | None]] = [("paren", "(", None)]
        token.extend(self._tokenizza_vettore(nodi, inline=True))
        token.append(("paren", ")", None))
        return token

    def _tokenizza_nodo(
        self,
        nd: NodoTermine,
        *,
        inline: bool = False,
    ) -> list[tuple[str, str, NodoTermine | None]]:
        base = nd.nodo_base if isinstance(nd.nodo_base, dict) else {}
        if base.get("tipo") == "prodotto":
            token: list[tuple[str, str, NodoTermine | None]] = []
            fattori = nd.assicura_fattori()
            for idx, fattore in enumerate(fattori):
                if idx > 0:
                    token.append(("op", "×", None))
                token.extend(self._tokenizza_fattore(fattore))
            return token or [("pill", self._formatta_valore(nd.valore), nd)]
        if inline and nd.espansione:
            return self._tokenizza_gruppo(nd.espansione)
        return [("pill", self._formatta_valore(nd.valore), nd)]

    def _tokenizza_fattore(self, fattore: NodoTermine) -> list[tuple[str, str, NodoTermine | None]]:
        if fattore.espansione:
            return self._tokenizza_gruppo(fattore.espansione)
        base = fattore.nodo_base if isinstance(fattore.nodo_base, dict) else {}
        if base.get("tipo") == "prodotto":
            token: list[tuple[str, str, NodoTermine | None]] = [("paren", "(", None)]
            sotto_fattori = fattore.assicura_fattori()
            for idx, sotto in enumerate(sotto_fattori):
                if idx > 0:
                    token.append(("op", "×", None))
                token.extend(self._tokenizza_fattore(sotto))
            token.append(("paren", ")", None))
            return token
        return [("pill", self._formatta_valore(fattore.valore), fattore)]

    def _larghezza_token(self, tipo: str, testo: str, fm: QFontMetrics) -> float:
        if tipo == "pill":
            return max(44.0, float(fm.horizontalAdvance(testo)) + 22.0)
        if tipo == "gap":
            return 7.0
        base = float(fm.horizontalAdvance(testo))
        if tipo == "paren":
            return max(8.0, base + 5.0)
        return max(12.0, base + 9.0)

    def _costruisci_riga_pills(
        self,
        *,
        nodo_controllo: NodoTermine,
        nodi_riga: list[NodoTermine],
        etichetta: str,
        profondita: int,
        stile_riquadro: dict[str, Any] | None = None,
    ) -> QWidget:
        riga_w = QWidget()
        riga_w.setStyleSheet("background:#ffffff;")
        riga_w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay = QHBoxLayout(riga_w)
        lay.setContentsMargins(profondita * 12, 0, 2, 0)
        lay.setSpacing(4)

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(20, 20)
        btn_del.setToolTip("Cancella questo livello e tutti i sottolivelli sottostanti")
        btn_del.setStyleSheet(
            "background:#fdecec; color:#991b1b; border:none; border-radius:5px; font-weight:bold;"
        )
        btn_del.clicked.connect(lambda _c=False, nd=nodo_controllo: self.elimina_livello_richiesto.emit(nd))
        lay.addWidget(btn_del)

        btn_ref = QPushButton("↻")
        btn_ref.setFixedSize(20, 20)
        btn_ref.setToolTip("Rigenera i numeri a caso di questo livello e aggiorna i sottolivelli sottostanti")
        btn_ref.setStyleSheet(
            "background:#e8f0fe; color:#1d4ed8; border:none; border-radius:5px; font-weight:bold;"
        )
        btn_ref.clicked.connect(lambda _c=False, nd=nodo_controllo: self.refresh_livello_richiesto.emit(nd))
        lay.addWidget(btn_ref)

        lbl = QLabel(normalizza_con_cdot(etichetta))
        lbl.setFixedHeight(20)
        lbl.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        lbl.setStyleSheet("color:#222222; font-weight:bold;")
        lay.addWidget(lbl)

        font_nodo = QFont("DejaVu Sans", 10, QFont.DemiBold)
        fm = QFontMetrics(font_nodo)

        token = self._tokenizza_vettore(nodi_riga)
        larghezze = [self._larghezza_token(tipo, testo, fm) for tipo, testo, _nd in token]
        gap = 2.0
        larghezza_contenuto = sum(larghezze) + gap * max(0, len(larghezze) - 1)

        ha_box = stile_riquadro is not None
        pad_x = 8.0 if ha_box else 0.0
        pad_y = 3.0 if ha_box else 0.0
        alt_vista = int(26.0 + pad_y * 2.0 + 4.0)
        larg_vista = int(max(110.0, larghezza_contenuto + pad_x * 2.0 + 10.0))

        # Altezza fissa: il layout verticale non deve allungare le righe né
        # spingere l'espressione completa fuori dalla vista.
        riga_w.setFixedHeight(alt_vista + 2)

        scene = QGraphicsScene(riga_w)
        scene.setBackgroundBrush(QBrush(QColor("#ffffff")))
        view = QGraphicsView(scene, riga_w)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setFrameShape(QGraphicsView.NoFrame)
        view.setStyleSheet("background:#ffffff; border:none;")
        view.setRenderHint(QPainter.Antialiasing, True)
        view.setFixedSize(larg_vista, alt_vista)

        if ha_box and stile_riquadro is not None:
            box_rect = QRectF(1.0, 1.0, larg_vista - 4.0, alt_vista - 3.0)
            box_path = QPainterPath()
            box_path.addRoundedRect(box_rect, 10.0, 10.0)
            box_item = QGraphicsPathItem(box_path)
            box_item.setBrush(QBrush(stile_riquadro["box_bg"]))
            box_item.setPen(QPen(stile_riquadro["box_border"], 1.4))
            box_item.setZValue(0)
            scene.addItem(box_item)

        x_pos = 4.0 + pad_x
        y_pill = 1.0 + pad_y
        y_testo = y_pill + max(0.0, (26.0 - float(fm.height())) / 2.0)

        for (tipo, testo, nd), w in zip(token, larghezze):
            if tipo == "pill" and nd is not None:
                if nd.indice_colore >= 0:
                    st = PALETTE_SELEZIONE[nd.indice_colore % len(PALETTE_SELEZIONE)]
                    c_bg, c_hov, c_fg = st["pill_bg"], st["pill_hov"], st["pill_fg"]
                else:
                    c_bg, c_hov, c_fg = (
                        COLORE_NON_SELEZIONATO_BG,
                        COLORE_NON_SELEZIONATO_HOV,
                        COLORE_NON_SELEZIONATO_FG,
                    )

                rect = QRectF(x_pos, y_pill, w, 26.0)
                pillola = _PillolaNumeroItem(
                    rect=rect,
                    testo=testo,
                    font=font_nodo,
                    colore_sfondo=c_bg,
                    colore_hover=c_hov,
                    colore_testo=c_fg,
                    nodo=nd,
                    on_clic=self.termine_cliccato.emit,
                )
                pillola.setZValue(2)
                pillola.setToolTip(f"Valore: {testo} — clicca per selezionare colore e generare livello")
                scene.addItem(pillola)
            elif tipo in ("op", "paren") and testo:
                item = QGraphicsSimpleTextItem(testo)
                item.setFont(font_nodo)
                item.setBrush(QBrush(QColor("#333333")))
                item.setAcceptedMouseButtons(Qt.NoButton)
                item.setZValue(1)
                item.setPos(x_pos + max(0.0, (w - float(fm.horizontalAdvance(testo))) / 2.0), y_testo)
                scene.addItem(item)
            x_pos += w + gap

        scene.setSceneRect(0.0, 0.0, float(larg_vista), float(alt_vista))
        lay.addWidget(view)
        lay.addStretch()
        return riga_w

    def disegna_albero(self, radice: NodoTermine | None) -> None:
        while self._lay_righe.count() > 1:
            item = self._lay_righe.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if radice is None:
            return

        def _aggiungi_sottoalbero(
            nodo_ctrl: NodoTermine,
            nodi_riga: list[NodoTermine],
            titolo: str,
            prof: int,
            stile_riquadro: dict[str, Any] | None,
        ) -> None:
            riga_w = self._costruisci_riga_pills(
                nodo_controllo=nodo_ctrl,
                nodi_riga=nodi_riga,
                etichetta=titolo,
                profondita=prof,
                stile_riquadro=stile_riquadro,
            )
            self._lay_righe.insertWidget(self._lay_righe.count() - 1, riga_w)
            for nd in nodi_riga:
                if nd.espansione:
                    st_figlio = (
                        PALETTE_SELEZIONE[nd.indice_colore % len(PALETTE_SELEZIONE)]
                        if nd.indice_colore >= 0
                        else None
                    )
                    _aggiungi_sottoalbero(
                        nodo_ctrl=nd,
                        nodi_riga=nd.espansione,
                        titolo=f"Lv {nd.livello + 1}:",
                        prof=prof + 1,
                        stile_riquadro=st_figlio,
                    )

        _aggiungi_sottoalbero(
            nodo_ctrl=radice,
            nodi_riga=[radice],
            titolo="Lv 1:",
            prof=0,
            stile_riquadro=None,
        )


# ---------------------------------------------------------------------------
# Vista 2: Soluzioni con passaggi visibili (HTML), '+' e 'Svolgi tutto'
# ---------------------------------------------------------------------------
class PannelloSoluzioniWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.livelli_vettori: list[list[dict]] = []
        self.risultato_finale: Fraction = Fraction(0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        box_top = QGroupBox("Espressione iniziale")
        lay_top = QVBoxLayout(box_top)
        lay_top.setContentsMargins(6, 4, 6, 4)
        self.vista_espressione = VistaFormulaHtml(min_h=56, max_h=78, font_size=18, parent=self)
        lay_top.addWidget(self.vista_espressione)
        layout.addWidget(box_top)

        barra_alg = QHBoxLayout()
        self.combo_algoritmo = QComboBox()
        self.combo_algoritmo.addItems([
            "Stesso livello (svolgimento_stesso_livello)",
            "Passo singolo (svolgimento_passo_passo)",
        ])
        self.btn_piu = QPushButton("+ Aggiungi passaggio")
        self.btn_piu.clicked.connect(self._aggiungi_passaggio)

        self.btn_svolgi_tutto = QPushButton("Svolgi tutto")
        self.btn_svolgi_tutto.clicked.connect(self._svolgi_tutto)

        self.btn_reset = QPushButton("Azzera passaggi")
        self.btn_reset.clicked.connect(self._azzera_passaggi)

        barra_alg.addWidget(self.combo_algoritmo)
        barra_alg.addWidget(self.btn_piu)
        barra_alg.addWidget(self.btn_svolgi_tutto)
        barra_alg.addWidget(self.btn_reset)
        layout.addLayout(barra_alg)

        box_passaggi = QGroupBox("Passaggi di svolgimento")
        lay_passaggi = QVBoxLayout(box_passaggi)
        lay_passaggi.setContentsMargins(4, 4, 4, 4)

        self._scroll_passaggi = QScrollArea(self)
        self._scroll_passaggi.setWidgetResizable(True)
        self._scroll_passaggi.setStyleSheet("background:#ffffff; border:1px solid #d0d7de;")
        lay_passaggi.addWidget(self._scroll_passaggi)

        self._cont_passaggi = QWidget()
        self._cont_passaggi.setStyleSheet("background:#ffffff;")
        self._lay_passaggi = QVBoxLayout(self._cont_passaggi)
        self._lay_passaggi.setContentsMargins(6, 6, 6, 6)
        self._lay_passaggi.setSpacing(6)
        self._lay_passaggi.addStretch()
        self._scroll_passaggi.setWidget(self._cont_passaggi)

        layout.addWidget(box_passaggi, stretch=3)

        box_res = QGroupBox("Risultato finale")
        lay_res = QVBoxLayout(box_res)
        lay_res.setContentsMargins(6, 4, 6, 4)
        self.vista_risultato = VistaFormulaHtml(min_h=52, max_h=72, font_size=18, parent=self)
        lay_res.addWidget(self.vista_risultato)
        layout.addWidget(box_res)

    def _e_ridotto_finale(self, vec: list[dict]) -> bool:
        if len(vec) != 1:
            return False
        el = vec[0]
        if el.get("barrato"):
            return False
        tipo = el.get("tipo")
        if tipo == "numero":
            return True
        if tipo == "frac":
            d = int(el.get("d", 1))
            n = abs(int(el.get("n", 0)))
            return d > 1 and math.gcd(n, d) == 1
        return False

    def carica_espressione(self, vettore: list[dict]) -> None:
        self.livelli_vettori = [vettore] if vettore else []
        self.risultato_finale = _calcola_totale_sicuro(vettore) if vettore else Fraction(0)
        self.vista_espressione.imposta_contenuto(_mostra_espressione_sicura(vettore) if vettore else "")
        self.vista_risultato.imposta_contenuto("")
        self._ricostruisci_vista_passaggi()

    def _azzera_passaggi(self) -> None:
        if self.livelli_vettori:
            self.livelli_vettori = [self.livelli_vettori[0]]
            self.vista_risultato.imposta_contenuto("")
            self._ricostruisci_vista_passaggi()

    def _ricostruisci_vista_passaggi(self) -> None:
        while self._lay_passaggi.count() > 1:
            item = self._lay_passaggi.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for idx, vec in enumerate(self.livelli_vettori):
            riga_w = QWidget()
            riga_w.setStyleSheet("background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px;")
            lay = QHBoxLayout(riga_w)
            lay.setContentsMargins(8, 4, 8, 4)
            lay.setSpacing(8)

            lbl = QLabel(f"Passaggio {idx}:")
            lbl.setFixedWidth(100)
            lbl.setStyleSheet("font-weight:bold; color:#1e293b; border:none; background:transparent;")
            lay.addWidget(lbl)

            vista = VistaFormulaHtml(min_h=48, max_h=66, font_size=17, parent=riga_w)
            vista.imposta_contenuto(_mostra_espressione_sicura(vec))
            lay.addWidget(vista, stretch=1)

            self._lay_passaggi.insertWidget(self._lay_passaggi.count() - 1, riga_w)

        if self.livelli_vettori and self._e_ridotto_finale(self.livelli_vettori[-1]):
            self.vista_risultato.imposta_contenuto(
                _mat_sicuro(_riga_sicura(_mn_sicuro(self.risultato_finale)))
            )

    def _aggiungi_passaggio(self) -> None:
        if not self.livelli_vettori:
            return
        corrente = self.livelli_vettori[-1]
        if self._e_ridotto_finale(corrente):
            self.vista_risultato.imposta_contenuto(
                _mat_sicuro(_riga_sicura(_mn_sicuro(self.risultato_finale)))
            )
            return

        stesso_livello = self.combo_algoritmo.currentIndex() == 0
        nuovo = _esegui_passo_sicuro(corrente, stesso_livello=stesso_livello)
        if not nuovo or nuovo == corrente:
            nuovo = [_nodo_da_fraction(self.risultato_finale)]
        self.livelli_vettori.append(nuovo)
        self._ricostruisci_vista_passaggi()

    def _svolgi_tutto(self) -> None:
        if not self.livelli_vettori:
            return
        stesso_livello = self.combo_algoritmo.currentIndex() == 0
        for _ in range(80):
            if self._e_ridotto_finale(self.livelli_vettori[-1]):
                break
            corrente = self.livelli_vettori[-1]
            nuovo = _esegui_passo_sicuro(corrente, stesso_livello=stesso_livello)
            if not nuovo or nuovo == corrente:
                self.livelli_vettori.append([_nodo_da_fraction(self.risultato_finale)])
                break
            self.livelli_vettori.append(nuovo)
        self._ricostruisci_vista_passaggi()


# ---------------------------------------------------------------------------
# Vista 3: Librerie (.vlib) con generazione RANDOM + svolgimento completo
# ---------------------------------------------------------------------------
class PannelloLibrerieVlibWidget(QWidget):
    def __init__(self, cartella_librerie: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cartella_librerie = cartella_librerie
        self.esercizi_memoria: list[EsercizioRandomVlib] = []
        self.tipo_corrente: str = "frazioni"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        box_es = QGroupBox("Algoritmo RANDOM + svolgimento per libreria (.vlib)")
        form = QFormLayout(box_es)
        form.setVerticalSpacing(3)

        self.edit_nome_es = QLineEdit()
        self.edit_nome_es.setPlaceholderText("Nome univoco esercizio")

        self.edit_desc_es = QLineEdit()
        self.edit_desc_es.setPlaceholderText("Descrizione esercizio")

        self.edit_livello_vlib = QLineEdit("livellobase")

        self.combo_modalita_sol = QComboBox()
        self.combo_modalita_sol.addItems(["livelli", "passo"])

        self.spin_num_termini = QSpinBox()
        self.spin_num_termini.setRange(2, 8)
        self.spin_num_termini.setValue(4)

        self.spin_num_moltiplicati = QSpinBox()
        self.spin_num_moltiplicati.setRange(0, 4)
        self.spin_num_moltiplicati.setValue(1)

        self.spin_max_den = QSpinBox()
        self.spin_max_den.setRange(4, 120)
        self.spin_max_den.setValue(40)

        self.chk_annidata = QCheckBox("Genera parentesi annidata random (genera_annidata)")
        self.chk_annidata.setChecked(True)

        self.chk_mescola = QCheckBox("Mescola ordine random (shuffle_espressione)")
        self.chk_mescola.setChecked(True)

        self.combo_azione = QComboBox()
        self.combo_azione.addItems([
            "Nuova libreria (.vlib)",
            "Aggiungi a libreria esistente",
            "Modifica / sovrascrivi esercizio in libreria esistente",
        ])
        self.combo_azione.currentIndexChanged.connect(self._aggiorna_stato_libreria_target)

        riga_lib = QHBoxLayout()
        self.combo_lib_esistente = QComboBox()
        self.btn_sfoglia_lib = QPushButton("Sfoglia...")
        self.btn_sfoglia_lib.clicked.connect(self._sfoglia_vlib)
        riga_lib.addWidget(self.combo_lib_esistente)
        riga_lib.addWidget(self.btn_sfoglia_lib)

        self.edit_nuova_lib_id = QLineEdit()
        self.edit_nuova_lib_id.setPlaceholderText("ID nuova libreria")
        self.edit_nuova_lib_nome = QLineEdit()
        self.edit_nuova_lib_nome.setPlaceholderText("Nome nuova libreria")
        self.combo_es_esistente = QComboBox()

        self.btn_aggiungi_memoria = QPushButton("Metti algoritmo random in memoria")
        self.btn_aggiungi_memoria.clicked.connect(self._aggiungi_in_memoria)

        form.addRow("Nome:", self.edit_nome_es)
        form.addRow("Descrizione:", self.edit_desc_es)
        form.addRow("Livello:", self.edit_livello_vlib)
        form.addRow("Modalità svolgimento:", self.combo_modalita_sol)
        form.addRow("Termini random:", self.spin_num_termini)
        form.addRow("Prodotti random:", self.spin_num_moltiplicati)
        form.addRow("Max den random:", self.spin_max_den)
        form.addRow("", self.chk_annidata)
        form.addRow("", self.chk_mescola)
        form.addRow("Destinazione:", self.combo_azione)
        form.addRow("Libreria:", riga_lib)
        form.addRow("ID nuova lib:", self.edit_nuova_lib_id)
        form.addRow("Nome nuova lib:", self.edit_nuova_lib_nome)
        form.addRow("Esercizio target:", self.combo_es_esistente)
        form.addRow("", self.btn_aggiungi_memoria)

        layout.addWidget(box_es)

        box_mem = QGroupBox("Esercizi random in memoria")
        lay_mem = QVBoxLayout(box_mem)
        lay_mem.setContentsMargins(6, 3, 6, 3)
        self.lista_memoria = QListWidget()
        lay_mem.addWidget(self.lista_memoria)

        riga_salva = QHBoxLayout()
        self.btn_rimuovi_mem = QPushButton("Rimuovi")
        self.btn_rimuovi_mem.clicked.connect(self._rimuovi_selezionato)
        self.btn_salva_modifiche = QPushButton("Salva modifiche")
        self.btn_salva_modifiche.clicked.connect(self._salva_modifiche)
        riga_salva.addWidget(self.btn_rimuovi_mem)
        riga_salva.addWidget(self.btn_salva_modifiche)
        lay_mem.addLayout(riga_salva)

        layout.addWidget(box_mem)

        self._ricarica_librerie_esistenti()
        self._aggiorna_stato_libreria_target()

    def imposta_tipo_corrente(self, tipo_numero: str) -> None:
        self.tipo_corrente = tipo_numero

    def _ricarica_librerie_esistenti(self) -> None:
        self.combo_lib_esistente.clear()
        if self.cartella_librerie.exists():
            for p in sorted(self.cartella_librerie.rglob("*.vlib")):
                self.combo_lib_esistente.addItem(str(p.relative_to(self.cartella_librerie)), str(p))
        self._popola_esercizi_da_libreria()

    def _sfoglia_vlib(self) -> None:
        percorso, _ = QFileDialog.getOpenFileName(
            self, "Seleziona file .vlib", str(self.cartella_librerie), "File VLIB (*.vlib)"
        )
        if percorso:
            idx = self.combo_lib_esistente.findData(percorso)
            if idx == -1:
                self.combo_lib_esistente.addItem(Path(percorso).name, percorso)
                idx = self.combo_lib_esistente.count() - 1
            self.combo_lib_esistente.setCurrentIndex(idx)
            self._popola_esercizi_da_libreria()

    def _popola_esercizi_da_libreria(self) -> None:
        self.combo_es_esistente.clear()
        percorso_str = self.combo_lib_esistente.currentData()
        if not percorso_str:
            return
        p = Path(percorso_str)
        if not p.exists():
            return
        testo = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"^ESERCIZIO\s+(.+)$", testo, flags=re.MULTILINE):
            self.combo_es_esistente.addItem(m.group(1).strip())

    def _aggiorna_stato_libreria_target(self) -> None:
        idx = self.combo_azione.currentIndex()
        is_nuova = idx == 0
        is_modifica = idx == 2
        self.edit_nuova_lib_id.setEnabled(is_nuova)
        self.edit_nuova_lib_nome.setEnabled(is_nuova)
        self.combo_lib_esistente.setEnabled(not is_nuova)
        self.btn_sfoglia_lib.setEnabled(not is_nuova)
        self.combo_es_esistente.setEnabled(is_modifica)
        if not is_nuova:
            self._popola_esercizi_da_libreria()

    def _nomi_esercizi_esistenti_in_libreria(self, percorso: Path | None) -> set[str]:
        nomi: set[str] = set()
        if percorso and percorso.exists():
            testo = percorso.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"^ESERCIZIO\s+(.+)$", testo, flags=re.MULTILINE):
                nomi.add(m.group(1).strip().casefold())
        for item in self.esercizi_memoria:
            if item.libreria_target == (str(percorso) if percorso else ""):
                nomi.add(item.nome.strip().casefold())
        return nomi

    def _aggiungi_in_memoria(self) -> None:
        nome = self.edit_nome_es.text().strip()
        desc = self.edit_desc_es.text().strip()
        livello = self.edit_livello_vlib.text().strip() or "livellobase"
        if not nome or not desc:
            QMessageBox.warning(self, "Campi obbligatori", "Inserisci Nome e Descrizione.")
            return

        idx_az = self.combo_azione.currentIndex()
        if idx_az == 0:
            cod_az = "nuova_libreria"
            lib_id = self.edit_nuova_lib_id.text().strip()
            lib_nome = self.edit_nuova_lib_nome.text().strip()
            if not lib_id or not lib_nome:
                QMessageBox.warning(self, "Nuova libreria", "Specifica ID e Nome della nuova libreria.")
                return
            percorso_target = self.cartella_librerie / f"{lib_id}.vlib"
            nomi_occupati = {
                x.nome.strip().casefold()
                for x in self.esercizi_memoria
                if x.libreria_target == str(percorso_target)
            }
            if nome.casefold() in nomi_occupati:
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già presente.")
                return
            es_sost = ""
        elif idx_az == 1:
            cod_az = "aggiungi_esistente"
            percorso_str = self.combo_lib_esistente.currentData()
            if not percorso_str:
                QMessageBox.warning(self, "Libreria mancante", "Seleziona una libreria esistente.")
                return
            percorso_target = Path(percorso_str)
            if nome.casefold() in self._nomi_esercizi_esistenti_in_libreria(percorso_target):
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già esistente.")
                return
            es_sost = ""
        else:
            cod_az = "modifica_esistente"
            percorso_str = self.combo_lib_esistente.currentData()
            if not percorso_str:
                QMessageBox.warning(self, "Libreria mancante", "Seleziona una libreria esistente.")
                return
            percorso_target = Path(percorso_str)
            es_sost = self.combo_es_esistente.currentText().strip()
            if not es_sost:
                QMessageBox.warning(self, "Esercizio mancante", "Seleziona l'esercizio da modificare.")
                return
            nomi_es = self._nomi_esercizi_esistenti_in_libreria(percorso_target) - {es_sost.casefold()}
            if nome.casefold() in nomi_es:
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già esistente.")
                return
            lib_id, lib_nome = percorso_target.stem, percorso_target.stem

        item = EsercizioRandomVlib(
            nome=nome,
            descrizione=desc,
            livello_vlib=livello,
            tipo_numero=self.tipo_corrente,
            modalita_salvataggio=cod_az,
            libreria_target=str(percorso_target),
            esercizio_da_sostituire=es_sost,
            annidata=self.chk_annidata.isChecked(),
            mescola=self.chk_mescola.isChecked(),
            max_den=self.spin_max_den.value(),
            numero_numeri=self.spin_num_termini.value(),
            numeri_moltiplicati=self.spin_num_moltiplicati.value(),
            modalita_soluzione=self.combo_modalita_sol.currentText(),
            dati_extra={"lib_id": lib_id, "lib_nome": lib_nome},
        )
        self.esercizi_memoria.append(item)
        self.lista_memoria.addItem(
            f"[{cod_az}] {nome} ({self.tipo_corrente}, {item.modalita_soluzione}) -> {percorso_target.name}"
        )

    def _rimuovi_selezionato(self) -> None:
        row = self.lista_memoria.currentRow()
        if row >= 0:
            self.lista_memoria.takeItem(row)
            self.esercizi_memoria.pop(row)

    def _blocco_esercizio_vlib(self, item: EsercizioRandomVlib) -> str:
        annidata_str = "true" if item.annidata else "false"
        mescola_str = "true" if item.mescola else "false"
        return (
            f"ESERCIZIO {item.nome}\n"
            f'DESCRIZIONE "{item.descrizione}"\n'
            f"LIVELLO {item.livello_vlib}\n"
            f"DATI\n"
            f'tipo_numero = "{item.tipo_numero}"\n'
            f'modalita = "{item.modalita_soluzione}"\n'
            f"annidata = {annidata_str}\n"
            f"mescola = {mescola_str}\n"
            f"max_den = {item.max_den}\n"
            f"numero_numeri = {item.numero_numeri}\n"
            f"numeri_moltiplicati = {item.numeri_moltiplicati}\n"
            f"FINE DATI\n"
            f"CODICE\n"
            f"def genera(dati):\n"
            f"    import math\n"
            f"    vettore = (\n"
            f"        genera_annidata(tipo_numero=dati['tipo_numero'], max_den=dati['max_den'])\n"
            f"        if dati['annidata'] else\n"
            f"        genera_espressione(\n"
            f"            tipo_numero=dati['tipo_numero'],\n"
            f"            numero_numeri=dati['numero_numeri'],\n"
            f"            numeri_moltiplicati=dati['numeri_moltiplicati'],\n"
            f"            max_den=dati['max_den'],\n"
            f"        )\n"
            f"    )\n"
            f"    if dati['mescola']:\n"
            f"        vettore = shuffle_espressione(vettore)\n"
            f"    risultato = calcolo_totale(vettore)\n"
            f"    corrente = vettore\n"
            f"    passaggi = ['<p>' + mostra_espressione(corrente) + '</p>']\n"
            f"    passo_fn = svolgimento_stesso_livello if dati.get('modalita') == 'livelli' else svolgimento_passo_passo\n"
            f"    for _ in range(200):\n"
            f"        if len(corrente) == 1 and not corrente[0].get('barrato') and (\n"
            f"            corrente[0].get('tipo') == 'numero'\n"
            f"            or (corrente[0].get('tipo') == 'frac' and int(corrente[0].get('d', 1)) > 1 and math.gcd(abs(int(corrente[0].get('n', 0))), int(corrente[0].get('d', 1))) == 1)\n"
            f"        ):\n"
            f"            break\n"
            f"        nuovo = passo_fn(corrente)\n"
            f"        if nuovo == corrente:\n"
            f"            break\n"
            f"        corrente = nuovo\n"
            f"        passaggi.append('<p>' + mostra_espressione(corrente) + '</p>')\n"
            f"    testo = '<p>Calcola: ' + mostra_espressione(vettore) + '</p>'\n"
            f"    soluzione = ''.join(passaggi) + '<p>Risultato: ' + mat(riga(mn(risultato))) + '</p>'\n"
            f"    return [testo, soluzione, str(risultato)]\n"
            f"FINE CODICE\n"
            f"FINE ESERCIZIO\n"
        )

    def _salva_modifiche(self) -> None:
        if not self.esercizi_memoria:
            QMessageBox.information(self, "Nulla da salvare", "Non ci sono esercizi in memoria.")
            return

        self.cartella_librerie.mkdir(parents=True, exist_ok=True)
        raggruppati: dict[Path, list[EsercizioRandomVlib]] = {}
        for item in self.esercizi_memoria:
            raggruppati.setdefault(Path(item.libreria_target), []).append(item)

        try:
            for percorso, items in raggruppati.items():
                if not percorso.exists():
                    lib_id = items[0].dati_extra.get("lib_id") or percorso.stem
                    lib_nome = items[0].dati_extra.get("lib_nome") or lib_id
                    blocchi = "\n".join(self._blocco_esercizio_vlib(it) for it in items)
                    contenuto = (
                        f"LIBRERIA {lib_id}\n"
                        f'NOME "{lib_nome}"\n'
                        f'DESCRIZIONE "Libreria con generatori random e svolgimento per passaggi."\n'
                        f"VERSIONE 1\n"
                        f"METODI ESTERNI\n"
                        f"METODO genera_espressione DA metodi.generazione\n"
                        f"METODO genera_annidata DA metodi.generazione\n"
                        f"METODO shuffle_espressione DA metodi.generazione\n"
                        f"METODO calcolo_totale DA metodi.calcoli\n"
                        f"METODO svolgimento_passo_passo DA metodi.svolgimento\n"
                        f"METODO svolgimento_stesso_livello DA metodi.svolgimento\n"
                        f"METODO mostra_espressione DA metodi.visualizzazione\n"
                        f"METODO mat DA metodi.visualizzazione\n"
                        f"METODO riga DA metodi.visualizzazione\n"
                        f"METODO mn DA metodi.visualizzazione\n"
                        f"FINE METODI ESTERNI\n"
                        f"{blocchi}"
                        f"FINE LIBRERIA\n"
                    )
                    percorso.write_text(contenuto, encoding="utf-8")
                else:
                    testo = percorso.read_text(encoding="utf-8")
                    for it in items:
                        nuovo_blocco = self._blocco_esercizio_vlib(it).strip()
                        if it.modalita_salvataggio == "modifica_esistente" and it.esercizio_da_sostituire:
                            pattern = re.compile(
                                rf"^ESERCIZIO\s+{re.escape(it.esercizio_da_sostituire)}\b.*?^FINE ESERCIZIO\s*$",
                                flags=re.MULTILINE | re.DOTALL,
                            )
                            if pattern.search(testo):
                                testo = pattern.sub(nuovo_blocco, testo, count=1)
                            else:
                                testo = testo.replace("FINE LIBRERIA", nuovo_blocco + "\nFINE LIBRERIA", 1)
                        else:
                            testo = testo.replace("FINE LIBRERIA", nuovo_blocco + "\nFINE LIBRERIA", 1)
                    percorso.write_text(testo, encoding="utf-8")

            QMessageBox.information(
                self,
                "Salvataggio completato",
                f"Salvati {len(self.esercizi_memoria)} algoritmi random su {len(raggruppati)} file .vlib.",
            )
            self.esercizi_memoria.clear()
            self.lista_memoria.clear()
            self._ricarica_librerie_esistenti()
        except Exception as exc:
            QMessageBox.critical(self, "Errore salvataggio", str(exc))


# ---------------------------------------------------------------------------
# Widget/finestra principale
# ---------------------------------------------------------------------------
class StudioEspressioniWidget(QWidget):
    """Widget riusabile: contiene lavagna, soluzioni e salvataggio VLIB.

    La logica è la stessa dello studio storico; la differenza è solo il
    contenitore Qt, necessario per integrare lo strumento nella pagina
    «Genera esercizi» senza aprire una seconda applicazione.
    """

    espressione_pronta = Signal(list)
    tipo_cambiato = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.radice: NodoTermine | None = None
        self.tipo_numero_corrente: str = "frazioni"
        self._contatore_colore: int = 0

        tabs = QTabWidget()
        tabs.setDocumentMode(True)

        tab_lavagna = QWidget()
        lay_lav = QHBoxLayout(tab_lavagna)
        lay_lav.setContentsMargins(5, 5, 5, 5)
        lay_lav.setSpacing(5)

        splitter = QSplitter(Qt.Horizontal)
        lay_lav.addWidget(splitter)

        sx_widget = QWidget()
        lay_sx = QVBoxLayout(sx_widget)
        lay_sx.setContentsMargins(2, 2, 2, 2)
        lay_sx.setSpacing(4)

        # "Selettore" storico: duplicava soltanto il combo "Tipo" qui sotto.
        # L'oggetto resta disponibile per compatibilita', ma non occupa piu'
        # spazio nella colonna sinistra.
        self.albero_selettori = QTreeWidget()
        self.albero_selettori.setHeaderLabels(["Selettore"])
        self.albero_selettori.setMaximumHeight(125)
        item_esp = QTreeWidgetItem(self.albero_selettori, ["Espressioni"])
        QTreeWidgetItem(item_esp, ["Interi"])
        QTreeWidgetItem(item_esp, ["Frazioni"])
        self.albero_selettori.expandAll()
        self.albero_selettori.itemClicked.connect(self._on_albero_clic)
        self.albero_selettori.hide()

        box_avvio = QGroupBox("Livello 1 (random)")
        form_avvio = QFormLayout(box_avvio)
        form_avvio.setContentsMargins(6, 3, 6, 3)
        form_avvio.setVerticalSpacing(3)

        self.combo_tipo_avvio = QComboBox()
        self.combo_tipo_avvio.addItems(["frazioni", "interi"])

        self.btn_genera_risultato = QPushButton("Genera Livello 1 (random)")
        self.btn_genera_risultato.clicked.connect(self._genera_livello_1_random)

        self.btn_genera_esercizio = QPushButton("Apri Librerie & Salvataggio")
        self.btn_genera_esercizio.clicked.connect(self._apri_sezione_salvataggio)

        form_avvio.addRow("Tipo:", self.combo_tipo_avvio)
        form_avvio.addRow("", self.btn_genera_risultato)
        form_avvio.addRow("", self.btn_genera_esercizio)
        lay_sx.addWidget(box_avvio)
        lay_sx.addStretch()

        splitter.addWidget(sx_widget)

        dx_widget = QWidget()
        lay_dx = QVBoxLayout(dx_widget)
        lay_dx.setContentsMargins(2, 2, 2, 2)
        lay_dx.setSpacing(3)

        self.lbl_risultato_alto = QLabel("Livello 1 — Risultato: —")
        self.lbl_risultato_alto.setStyleSheet(
            "background:#ffffff; color:#111111; border:1px solid #c5c5c5; padding:3px 8px; font-weight:bold;"
        )
        lay_dx.addWidget(self.lbl_risultato_alto)

        self.lavagna_albero = LavagnaAlberoWidget(self)
        self.lavagna_albero.termine_cliccato.connect(self._clic_su_termine)
        self.lavagna_albero.elimina_livello_richiesto.connect(self._elimina_livello_e_sotto)
        self.lavagna_albero.refresh_livello_richiesto.connect(self._refresh_livello_e_sotto)
        lay_dx.addWidget(self.lavagna_albero, stretch=3)

        box_gen = QGroupBox("Espressione generale completa (come su HTML esercizio)")
        lay_gen = QVBoxLayout(box_gen)
        lay_gen.setContentsMargins(6, 3, 6, 3)
        self.vista_espressione_generale = VistaFormulaHtml(min_h=64, max_h=105, font_size=18, parent=self)
        lay_gen.addWidget(self.vista_espressione_generale)
        lay_dx.addWidget(box_gen, stretch=1)

        splitter.addWidget(dx_widget)
        splitter.setSizes([240, 900])

        tabs.addTab(tab_lavagna, "Lavagna a livelli")

        self.pannello_soluzioni = PannelloSoluzioniWidget()
        tabs.addTab(self.pannello_soluzioni, "Soluzioni")

        cartella_lib = self._cartella_librerie_default()
        self.pannello_librerie = PannelloLibrerieVlibWidget(cartella_lib)
        tabs.addTab(self.pannello_librerie, "Librerie & Salvataggio")

        self.tabs = tabs
        self.espressione_pronta.connect(self.pannello_soluzioni.carica_espressione)
        self.tipo_cambiato.connect(self.pannello_librerie.imposta_tipo_corrente)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(tabs)

    def _cartella_librerie_default(self) -> Path:
        # Percorso di default storico; l'integrazione Verifichissimo può
        # sovrascriverlo tramite imposta_cartella_librerie().
        return Path(__file__).resolve().parent / "Dati" / "Librerie"

    def imposta_cartella_librerie(self, cartella: Path | str) -> None:
        cartella = Path(cartella)
        self.pannello_librerie.cartella_librerie = cartella
        try:
            cartella.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self.pannello_librerie._ricarica_librerie_esistenti()

    def _on_albero_clic(self, item: QTreeWidgetItem, _col: int) -> None:
        testo = item.text(0).lower()
        if "interi" in testo:
            self.combo_tipo_avvio.setCurrentText("interi")
        elif "frazioni" in testo:
            self.combo_tipo_avvio.setCurrentText("frazioni")

    def _genera_livello_1_random(self) -> None:
        try:
            tipo = self.combo_tipo_avvio.currentText()
            self.tipo_numero_corrente = tipo
            self.tipo_cambiato.emit(tipo)
            self._contatore_colore = 0

            ris = _estrai_valore_casuale(tipo)
            self.radice = NodoTermine(
                livello=1,
                valore=ris,
                nodo_base=_nodo_da_fraction(ris),
                parametri={"n_termini": 4, "n_prodotti": 1, "num_max": 10, "max_den": 33, "soglia_segno": 30},
                racchiudi_parentesi=False,
                indice_colore=-1,
            )
            self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore generazione Livello 1", f"{exc}\n\n{traceback.format_exc()}")

    def _clic_su_termine(self, nodo: NodoTermine) -> None:
        try:
            dlg = DialogoOpzioniTermine(
                valore_bersaglio=nodo.valore,
                tipo_numero=self.tipo_numero_corrente,
                parametri_iniziali=nodo.parametri,
                parent=self,
            )
            if dlg.exec() == QDialog.Accepted and dlg.vettore_anteprima:
                params = dlg.parametri_correnti()
                nodo.parametri = params
                nodo.racchiudi_parentesi = bool(params.get("racchiudi_parentesi", True))
                if nodo.indice_colore < 0:
                    nodo.indice_colore = self._contatore_colore
                    self._contatore_colore += 1
                nodo.espansione = [
                    NodoTermine(
                        livello=nodo.livello + 1,
                        valore=_valore_da_nodo_o_fraction(el),
                        nodo_base=el,
                        parametri=dict(params),
                        racchiudi_parentesi=True,
                        indice_colore=-1,
                        genitore=nodo,
                    )
                    for el in dlg.vettore_anteprima
                ]
                # Se il click riguarda un fattore di un prodotto, sostituisce
                # quel fattore con il gruppo equivalente nell'espressione
                # completa; il valore totale del prodotto non cambia.
                nodo.sincronizza_antenati()
                self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore espansione", f"{exc}\n\n{traceback.format_exc()}")

    def _elimina_livello_e_sotto(self, nodo: NodoTermine) -> None:
        if self.radice is None:
            return
        if nodo is self.radice:
            self.radice.svuota_sottolivelli()
            self.radice = None
        else:
            nodo.svuota_sottolivelli()
        self._ridisegna_lavagna()

    def _refresh_livello_e_sotto(self, nodo: NodoTermine) -> None:
        try:
            if self.radice is None:
                return
            if nodo is self.radice and not nodo.espansione:
                nuovo_n = _estrai_valore_casuale(self.tipo_numero_corrente)
                self.radice.valore = nuovo_n
                self.radice.nodo_base = _nodo_da_fraction(nuovo_n)
            else:
                nodo.rigenera_ricorsivo(self.tipo_numero_corrente)
            self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore refresh", f"{exc}\n\n{traceback.format_exc()}")

    def _ridisegna_lavagna(self) -> None:
        if not self.radice:
            self.lbl_risultato_alto.setText("Livello 1 — Risultato: —")
            self.lavagna_albero.disegna_albero(None)
            self.vista_espressione_generale.imposta_contenuto("")
            return

        self.lbl_risultato_alto.setText(f"Livello 1 — Risultato: {self.radice.valore}")
        self.lavagna_albero.disegna_albero(self.radice)

        esp_completa = ricostruisci_espressione_completa(self.radice)
        if esp_completa:
            mml = _mostra_espressione_sicura(esp_completa)
            self.vista_espressione_generale.imposta_contenuto(mml)
            self.espressione_pronta.emit(esp_completa)

    def _apri_sezione_salvataggio(self) -> None:
        self.tipo_cambiato.emit(self.tipo_numero_corrente)
        self.tabs.setCurrentWidget(self.pannello_librerie)


class StudioEspressioniWindow(QMainWindow):
    """Compatibilità standalone: ospita il widget riusabile in una finestra."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Studio Espressioni — Riquadri a Colori per Livello")
        self.resize(1160, 740)
        self.widget = StudioEspressioniWidget(self)
        self.setCentralWidget(self.widget)
        # Compatibilità con i segnali usati dal widget storico.
        self.espressione_pronta = self.widget.espressione_pronta
        self.tipo_cambiato = self.widget.tipo_cambiato


def main() -> int:
    app = QApplication(sys.argv)
    finestra = StudioEspressioniWindow()
    finestra.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())