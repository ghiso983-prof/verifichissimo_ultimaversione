"""Genera il prontuario statico dei metodi disponibili per creare librerie VLB."""

from __future__ import annotations

import ast
from pathlib import Path


FAMIGLIe = (
    "metodi/calcoli.py",
    "metodi/generazione.py",
    "metodi/svolgimento.py",
    "metodi/visualizzazione.py",
)

GUIDA = Path(__file__).resolve().parent / "guida_ai_librerie.txt"


def _firma_funzione(nodo: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    argomenti = ast.arguments(
        posonlyargs=nodo.args.posonlyargs,
        args=nodo.args.args,
        vararg=nodo.args.vararg,
        kwonlyargs=nodo.args.kwonlyargs,
        kw_defaults=nodo.args.kw_defaults,
        kwarg=nodo.args.kwarg,
        defaults=nodo.args.defaults,
    )
    testo = ast.unparse(argomenti)
    if nodo.returns is not None:
        testo += " -> " + ast.unparse(nodo.returns)
    return testo


def ispeziona_modulo(percorso: Path) -> list[tuple[str, str, str]]:
    albero = ast.parse(percorso.read_text(encoding="utf-8"), filename=str(percorso))
    risultati: list[tuple[str, str, str]] = []
    for nodo in albero.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not nodo.name.startswith("_"):
                doc = ast.get_docstring(nodo, clean=True) or "Nessuna docstring disponibile."
                risultati.append((nodo.name, _firma_funzione(nodo), doc))
        elif isinstance(nodo, ast.ClassDef) and not nodo.name.startswith("_"):
            doc = ast.get_docstring(nodo, clean=True) or "Nessuna docstring disponibile."
            risultati.append((nodo.name, "classe", doc))
    return risultati


def _genera_guida(radice: Path | None = None) -> Path:
    """Aggiorna la guida usando esclusivamente AST, senza eseguire codice."""
    radice = Path(radice).resolve() if radice is not None else Path(__file__).resolve().parent.parent
    righe = [
        "# Guida AI per librerie Verifichissimo",
        "",
        "Formato ammesso: `.vlib`. Dichiarare le funzioni condivise in "
        "`METODI ESTERNI`, senza copiarne il codice.",
        "",
        "Struttura minima:",
        "```text",
        "LIBRERIA identificativo",
        '  NOME "Nome"',
        '  DESCRIZIONE "Descrizione"',
        "  VERSIONE 1",
        "  METODI ESTERNI",
        "    METODO nome_funzione DA metodi.modulo",
        "  FINE METODI ESTERNI",
        "  ESERCIZIO \"Nome esercizio\"",
        '    DESCRIZIONE "Descrizione"',
        "    LIVELLO livellobase",
        "    DATI",
        "      parametro = valore",
        "    FINE DATI",
        "    CODICE",
        "def genera(dati):",
        '    return crea_esercizio(dati["annidata"], dati["modalita"])',
        "FINE CODICE",
        "  FINE ESERCIZIO",
        "FINE LIBRERIA",
        "```",
        "",
    ]
    for relativo in FAMIGLIe:
        percorso = radice / relativo
        righe.append("## " + relativo)
        if not percorso.is_file():
            righe.append("- Modulo non trovato.")
            righe.append("")
            continue
        for nome, firma, doc in ispeziona_modulo(percorso):
            righe.append("### " + nome)
            righe.append("- Firma: `" + firma + "`")
            righe.append("- Docstring:")
            for linea in doc.splitlines():
                righe.append("  " + linea)
            modulo = relativo.replace("/", ".").removesuffix(".py")
            righe.append("- Dichiarazione: `METODO " + nome + " DA " + modulo + "`")
            righe.append("")
    destinazione = radice / "Configurazione" / "guida_ai_librerie.txt"
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text("\n".join(righe).rstrip() + "\n", encoding="utf-8")
    return destinazione


def aggiorna_guida_ai_librerie() -> Path:
    """Nome pubblico richiesto dai servizi Verifichissimo."""
    return _genera_guida(Path(__file__).resolve().parent.parent)


def leggi_guida_ai_librerie(radice: Path | None = None) -> str:
    """Aggiorna la guida e restituisce il testo completo."""
    radice_effettiva = (
        Path(radice).resolve() if radice is not None else Path(__file__).resolve().parent.parent
    )
    _genera_guida(radice_effettiva)
    destinazione = radice_effettiva / "Configurazione" / "guida_ai_librerie.txt"
    return destinazione.read_text(encoding="utf-8")


if __name__ == "__main__":
    print(aggiorna_guida_ai_librerie())
