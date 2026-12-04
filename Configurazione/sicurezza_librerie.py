"""Regole comuni di sicurezza per il caricamento delle librerie VLB."""

import builtins
import importlib
from pathlib import Path


MODULI_CONSENTITI = frozenset({
    "random",
    "math",
    "fractions",
    "itertools",
    "functools",
    "metodi",
    "metodi.calcoli",
    "metodi.generazione",
    "metodi.svolgimento",
    "metodi.visualizzazione",
})


def import_limitato(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name.split(".")[0] not in MODULI_CONSENTITI:
        raise ImportError("Import non consentito in una libreria: " + str(name))
    return importlib.import_module(name)


def builtins_limitati():
    nomi = (
        "__build_class__", "__import__", "abs", "all", "any", "assert",
        "bool", "dict", "enumerate", "float", "format", "int", "isinstance",
        "len", "list", "locals", "max", "min", "object", "range", "round",
        "set", "sorted", "staticmethod", "str", "sum", "tuple", "zip",
        "AssertionError", "Exception", "ImportError", "IndexError",
        "KeyError", "RuntimeError", "TypeError", "ValueError",
        "ZeroDivisionError",
    )
    risultato = {
        nome: getattr(builtins, nome)
        for nome in nomi
        if nome != "__import__" and hasattr(builtins, nome)
    }
    risultato["__import__"] = import_limitato
    return risultato


def percorso_consentito(percorso: Path, radici: tuple[Path, ...]) -> bool:
    risolto = percorso.resolve()
    return any(
        risolto == radice.resolve() or radice.resolve() in risolto.parents
        for radice in radici
    )


def modulo_consentito(nome: str) -> bool:
    return bool(nome) and (
        nome in MODULI_CONSENTITI
        or nome.split(".")[0] in MODULI_CONSENTITI
    )
