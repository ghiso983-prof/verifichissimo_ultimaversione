"""Scoperta e caricamento esclusivo delle librerie VLB."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from Configurazione.modelli import InfoLibreria


class GestoreLibrerie:
    def __init__(self, cartella_base: Path | None = None) -> None:
        self.cartella_base = (
            Path(__file__).resolve().parent.parent
            if cartella_base is None
            else cartella_base
        )
        self.cartella_librerie = self.cartella_base / "Dati" / "Librerie"
        self.file_descrizioni = self.cartella_base / "Configurazione" / "descrizioni.json"
        self.descrizioni_cache: dict[str, Any] = {}
        self.librerie: list[InfoLibreria] = []
        self.errori_caricamento: list[dict[str, str]] = []
        self.radici_librerie_extra: tuple[Path, ...] = ()
        self._assicura_sys_path()
        self.carica_descrizioni()
        self.scansiona_librerie()

    def _assicura_sys_path(self) -> None:
        percorso = str(self.cartella_base)
        if percorso not in sys.path:
            sys.path.insert(0, percorso)

    def radici_librerie_consentite(self) -> tuple[Path, ...]:
        return (self.cartella_librerie,) + tuple(self.radici_librerie_extra)

    @staticmethod
    def _percorsi_libreria(cartella: Path) -> list[Path]:
        if not cartella.is_dir():
            return []
        return sorted(
            percorso for percorso in cartella.rglob("*.vlib")
            if "__pycache__" not in percorso.parts
        )

    def carica_descrizioni(self) -> None:
        if self.file_descrizioni.is_file():
            try:
                self.descrizioni_cache = json.loads(
                    self.file_descrizioni.read_text(encoding="utf-8")
                )
            except Exception:
                self.descrizioni_cache = {}
        else:
            self.descrizioni_cache = {}

    def ottieni_descrizione(
        self,
        libreria: str,
        livello: str,
        id_es: str,
        docstring: str | None = None,
    ) -> str:
        dati = self.descrizioni_cache.get(libreria)
        if isinstance(dati, dict):
            livello_dati = dati.get(livello)
            if isinstance(livello_dati, dict) and id_es in livello_dati:
                descrizione = str(livello_dati[id_es]).strip()
                if descrizione:
                    return descrizione
            if id_es in dati:
                descrizione = str(dati[id_es]).strip()
                if descrizione:
                    return descrizione
        if docstring:
            prima = docstring.strip().splitlines()[0].strip()
            if prima:
                return prima
        return "Descrizione non disponibile"

    def scansiona_librerie(self) -> list[InfoLibreria]:
        self.librerie.clear()
        self.errori_caricamento.clear()
        for materia in ("Matematica", "Fisica"):
            radice = self.cartella_librerie / materia
            if radice.is_dir():
                for percorso in self._percorsi_libreria(radice):
                    self.librerie.append(
                        self._carica_singola_libreria(materia, percorso)
                    )
        for radice in self.radici_librerie_extra:
            if radice.is_dir():
                for percorso in self._percorsi_libreria(radice):
                    self.librerie.append(
                        self._carica_singola_libreria("Matematica", percorso)
                    )
        return self.librerie

    def _carica_singola_libreria(
        self, materia: str, percorso: Path
    ) -> InfoLibreria:
        nome = percorso.stem
        info = InfoLibreria(nome=nome, materia=materia, percorso=percorso)
        if percorso.suffix.lower() != ".vlib":
            info.errore = "Solo librerie .vlib sono consentite."
            return info
        try:
            from Configurazione.librerie_vlib import carica_libreria_vlib
            return carica_libreria_vlib(
                materia,
                percorso,
                self,
                self.radici_librerie_consentite(),
            )
        except Exception as exc:
            messaggio = f"Errore durante il caricamento VLB di {percorso.name}: {exc}"
            info.errore = messaggio
            self.errori_caricamento.append({
                "libreria": nome,
                "file": str(percorso),
                "errore": str(exc),
            })
            return info
