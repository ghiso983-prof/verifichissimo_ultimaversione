"""Valutatore sicuro dei parametri condivisi e delle loro relazioni.

Le espressioni sono analizzate con ``ast``: non viene usato ``eval`` e sono
amesse solo operazioni aritmetiche e funzioni geometriche esplicite.
"""

from __future__ import annotations

import ast
import math
from typing import Any

from .modello import Documento, Parametro

_FUNZIONI = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "sqrt": math.sqrt,
    "abs": abs,
    "min": min,
    "max": max,
    "radians": math.radians,
    "degrees": math.degrees,
    "atan2": math.atan2,
    "pow": pow,
}

_COSTANTI = {
    "pi": math.pi,
    "e": math.e,
}


class ErroreEspressione(ValueError):
    pass


class ValutatoreParametri:
    def __init__(self, documento: Documento):
        self.documento = documento
        self._valori: dict[str, Any] = {}
        self._in_corso: set[str] = set()

    def valuta(self) -> dict[str, Any]:
        self._valori = {}
        self._in_corso = set()
        for nome in self.documento.parametri:
            self._valuta_parametro(nome)
        return dict(self._valori)

    def _valuta_parametro(self, nome: str) -> Any:
        if nome in self._valori:
            return self._valori[nome]
        if nome in self._in_corso:
            catena = " → ".join(sorted(self._in_corso | {nome}))
            raise ErroreEspressione(f"Dipendenza circolare tra parametri: {catena}")
        parametro: Parametro = self.documento.parametri[nome]
        self._in_corso.add(nome)
        try:
            if parametro.espressione:
                valore = self.valuta_espressione(parametro.espressione, self._valori,
                                                 self._valuta_parametro)
            else:
                valore = parametro.valore
            self._valori[nome] = valore
            return valore
        finally:
            self._in_corso.discard(nome)

    @classmethod
    def valuta_espressione(cls, espressione: str, valori: dict[str, Any],
                           risolvi: Any | None = None) -> float:
        """Valuta un'espressione aritmetica con sole operazioni consentite."""
        try:
            albero = ast.parse(espressione.strip(), mode="eval")
        except SyntaxError as exc:
            raise ErroreEspressione(f"Sintassi non valida in {espressione!r}: {exc}") from exc
        return cls._valuta_nodo(albero.body, valori, risolvi)

    @classmethod
    def _valuta_nodo(cls, nodo: ast.AST, valori: dict[str, Any],
                     risolvi: Any | None) -> float:
        if isinstance(nodo, ast.Constant):
            if isinstance(nodo.value, bool) or not isinstance(nodo.value, (int, float)):
                raise ErroreEspressione(f"Costante non numerica: {nodo.value!r}")
            return float(nodo.value)
        if isinstance(nodo, ast.Name):
            if nodo.id in _COSTANTI:
                return float(_COSTANTI[nodo.id])
            if nodo.id in valori:
                return cls._come_numero(valori[nodo.id], nodo.id)
            if risolvi is not None:
                return cls._come_numero(risolvi(nodo.id), nodo.id)
            raise ErroreEspressione(f"Parametro sconosciuto: {nodo.id}")
        if isinstance(nodo, ast.UnaryOp):
            operando = cls._valuta_nodo(nodo.operand, valori, risolvi)
            if isinstance(nodo.op, ast.UAdd):
                return operando
            if isinstance(nodo.op, ast.USub):
                return -operando
            raise ErroreEspressione("Operatore unario non consentito")
        if isinstance(nodo, ast.BinOp):
            sinistra = cls._valuta_nodo(nodo.left, valori, risolvi)
            destra = cls._valuta_nodo(nodo.right, valori, risolvi)
            if isinstance(nodo.op, ast.Add):
                return sinistra + destra
            if isinstance(nodo.op, ast.Sub):
                return sinistra - destra
            if isinstance(nodo.op, ast.Mult):
                return sinistra * destra
            if isinstance(nodo.op, ast.Div):
                if destra == 0:
                    raise ErroreEspressione("Divisione per zero")
                return sinistra / destra
            if isinstance(nodo.op, ast.Pow):
                return sinistra ** destra
            if isinstance(nodo.op, ast.Mod):
                if destra == 0:
                    raise ErroreEspressione("Modulo per zero")
                return sinistra % destra
            raise ErroreEspressione("Operatore binario non consentito")
        if isinstance(nodo, ast.Call):
            if not isinstance(nodo.func, ast.Name) or nodo.func.id not in _FUNZIONI:
                raise ErroreEspressione("Funzione non consentita")
            funzione = _FUNZIONI[nodo.func.id]
            argomenti = [cls._valuta_nodo(a, valori, risolvi) for a in nodo.args]
            if nodo.keywords:
                raise ErroreEspressione("Argomenti nominati non consentiti")
            try:
                return float(funzione(*argomenti))
            except Exception as exc:  # noqa: BLE001 - errore di dominio geometrico
                raise ErroreEspressione(f"Errore in {nodo.func.id}: {exc}") from exc
        raise ErroreEspressione(f"Nodo non consentito: {type(nodo).__name__}")

    @staticmethod
    def _come_numero(valore: Any, nome: str) -> float:
        try:
            return float(valore)
        except (TypeError, ValueError) as exc:
            raise ErroreEspressione(f"Il parametro {nome} non è numerico") from exc
