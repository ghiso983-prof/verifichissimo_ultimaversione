from __future__ import annotations

import copy
import json
import os
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Iterable

from Configurazione.gestore_librerie import GestoreLibrerie
from Configurazione.modelli import ConfigurazioneGenerazione, InfoEsercizio
from core.paths import (
    BACKUP_DIR,
    CLASSI,
    EXTERNAL_LIBRARIES_FILE,
    HIDDEN_LIBRARIES_FILE,
    LIBRERIE,
    MISURE_FILE,
    OUTPUT,
    PREFERENCES_FILE,
    ROOT,
)

# Identificativo versione delle preferenze: non memorizza la posizione della
# cartella, così la configurazione resta valida dopo uno spostamento.
PREFERENCES_MARKER = "verifichissimo_v2"
CATEGORIE_ALUNNO = frozenset({"NO", "DSA", "PDP", "DSA/PDP", "BES", "PEI"})
CATEGORIE_FACILITATE = frozenset({"DSA", "PDP", "DSA/PDP", "BES", "PEI"})


def _scrivi_testo_atomico(percorso: Path, contenuto: str) -> None:
    """Scrive testo con sostituzione atomica, evitando file parziali."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    temporaneo = percorso.with_name(percorso.name + f".tmp-{uuid.uuid4().hex[:8]}")
    try:
        temporaneo.write_text(contenuto, encoding="utf-8")
        os.replace(temporaneo, percorso)
    finally:
        if temporaneo.exists():
            temporaneo.unlink()


def _scrivi_json_atomico(percorso: Path, dati: object) -> None:
    """Scrive JSON con sostituzione atomica, evitando file parziali."""
    _scrivi_testo_atomico(
        percorso, json.dumps(dati, ensure_ascii=False, indent=2)
    )


class V2Services:
    def __init__(self) -> None:
        self.avvisi: list[str] = []
        self._avvisi_visti: set[str] = set()
        # Importare il package ``metodi`` dalla radice. Non inserire
        # ROOT/metodi in sys.path: in quel caso Python caricherebbe il file
        # Importa il package ``metodi`` dalla radice del progetto.
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        self.gestore = GestoreLibrerie(ROOT)
        self.ricarica_librerie()

    def _avvisa(self, messaggio: str) -> None:
        """Rende visibile un problema di configurazione senza interrompere l'avvio."""
        if messaggio not in self._avvisi_visti:
            self._avvisi_visti.add(messaggio)
            self.avvisi.append(messaggio)

    # ------------------------------------------------------------------
    # Librerie
    # ------------------------------------------------------------------
    def ricarica_librerie(self) -> list:
        lista = []
        esterne = []
        for voce in self.cartelle_esterne():
            radice = Path(voce["percorso"])
            if radice.is_dir():
                esterne.append(radice)
        self.gestore.radici_librerie_extra = tuple(esterne)

        for materia in ("Matematica", "Fisica"):
            radice = LIBRERIE / materia
            if not radice.is_dir():
                continue
            for percorso in self.gestore._percorsi_libreria(radice):
                try:
                    info = self.gestore._carica_singola_libreria(materia, percorso)
                    lista.append(info)
                except Exception as exc:
                    from Configurazione.modelli import InfoLibreria
                    lista.append(InfoLibreria(percorso.stem, materia, percorso, errore=str(exc)))
        for voce in self.cartelle_esterne():
            radice = Path(voce["percorso"])
            if not radice.is_dir():
                continue
            for percorso in self.gestore._percorsi_libreria(radice):
                try:
                    lista.append(self.gestore._carica_singola_libreria(voce["materia"], percorso))
                except Exception as exc:
                    from Configurazione.modelli import InfoLibreria
                    lista.append(InfoLibreria(percorso.stem, voce["materia"], percorso, errore=str(exc)))
        uniche = []
        chiavi = set()
        for lib in lista:
            chiave = (lib.materia.casefold(), lib.percorso.resolve().as_posix().casefold())
            if chiave not in chiavi:
                uniche.append(lib)
                chiavi.add(chiave)
        self.gestore.librerie = uniche
        try:
            from Configurazione.guida_ai_librerie import aggiorna_guida_ai_librerie
            aggiorna_guida_ai_librerie()
        except Exception as exc:
            self._avvisa(f"Guida AI librerie non aggiornata: {exc}")
        return uniche

    def cartelle_esterne(self) -> list[dict[str, str]]:
        if not EXTERNAL_LIBRARIES_FILE.is_file():
            return []
        try:
            dati = json.loads(EXTERNAL_LIBRARIES_FILE.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            self._avvisa(
                f"Configurazione cartelle librerie non valida "
                f"({EXTERNAL_LIBRARIES_FILE.name}): {exc}"
            )
            return []
        if not isinstance(dati, list):
            self._avvisa(
                f"Configurazione cartelle librerie non valida: "
                f"atteso un elenco in {EXTERNAL_LIBRARIES_FILE.name}."
            )
            return []
        voci = []
        for voce in dati:
            if not isinstance(voce, dict) or "percorso" not in voce or "materia" not in voce:
                self._avvisa(f"Voce non valida in {EXTERNAL_LIBRARIES_FILE.name}: {voce!r}")
                continue
            cartella = Path(voce["percorso"])
            if not cartella.is_dir():
                self._avvisa(f"Cartella librerie non disponibile: {cartella}")
                continue
            voci.append({"percorso": str(cartella), "materia": str(voce["materia"])})
        return voci

    def aggiungi_cartella_estera(self, percorso: str, materia: str = "Matematica") -> None:
        cartella = Path(percorso).resolve()
        if not cartella.is_dir():
            raise ValueError("Cartella inesistente.")
        if cartella == LIBRERIE.resolve():
            raise ValueError("Usa le librerie interne della cartella verifichissimo_v2.")
        voci = self.cartelle_esterne()
        if any(Path(v["percorso"]).resolve() == cartella for v in voci):
            raise ValueError("Cartella gia registrata.")
        voci.append({"percorso": str(cartella), "materia": materia})
        _scrivi_json_atomico(EXTERNAL_LIBRARIES_FILE, voci)

    def rimuovi_cartella_estera(self, percorso: str) -> None:
        target = Path(percorso).resolve()
        voci = [v for v in self.cartelle_esterne() if Path(v["percorso"]).resolve() != target]
        _scrivi_json_atomico(EXTERNAL_LIBRARIES_FILE, voci)

    # ------------------------------------------------------------------
    # Classi e misure
    # ------------------------------------------------------------------
    def classi(self) -> list[dict]:
        risultato = []
        for percorso in sorted(CLASSI.glob("*.json")):
            try:
                dato = json.loads(percorso.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                self._avvisa(f"Classe non leggibile ({percorso.name}): {exc}")
                continue
            if not isinstance(dato, dict):
                self._avvisa(f"Classe non valida ({percorso.name}): atteso un oggetto JSON.")
                continue
            risultato.append({"percorso": percorso, **dato})
        return risultato

    def classe(self, percorso: Path) -> dict:
        dato = json.loads(Path(percorso).read_text(encoding="utf-8"))
        return {"percorso": Path(percorso), **dato}

    def salva_classe(self, percorso: Path, dati: dict) -> None:
        payload = {k: v for k, v in dati.items() if k != "percorso"}
        _scrivi_json_atomico(Path(percorso), payload)

    def elimina_classe(self, percorso: Path) -> None:
        if Path(percorso).is_file():
            Path(percorso).unlink()

    def carica_misure(self) -> dict:
        risultato = {"compensative": {}, "dispensative": {}}
        categoria = None
        if not MISURE_FILE.is_file():
            return risultato
        for riga in MISURE_FILE.read_text(encoding="utf-8").splitlines():
            riga = riga.strip()
            if riga.upper().startswith("[MISURE COMPENSATIVE"):
                categoria = "compensative"
            elif riga.upper().startswith("[MISURE DISPENSATIVE"):
                categoria = "dispensative"
            elif categoria and "|" in riga:
                parti = riga.split("|", 2)
                if len(parti) == 3:
                    codice, nome, descrizione = (x.strip() for x in parti)
                    risultato[categoria][codice.upper()] = {"nome": nome, "descrizione": descrizione}
        return risultato

    def salva_misure(self, catalogo: dict) -> None:
        righe = []
        for titolo, chiave in (("[MISURE COMPENSATIVE]", "compensative"), ("[MISURE DISPENSATIVE]", "dispensative")):
            righe.append(titolo)
            for codice, misura in catalogo[chiave].items():
                righe.append(f"{codice}|{misura['nome']}|{misura['descrizione']}")
            righe.append("")
        _scrivi_testo_atomico(MISURE_FILE, "\n".join(righe).rstrip() + "\n")

    def salva_testo(self, percorso: str | Path, contenuto: str) -> None:
        """Salvataggio atomico usato dall'editor di testo/generale."""
        _scrivi_testo_atomico(Path(percorso), contenuto)

    def nuovo_codice_misura(self, catalogo: dict) -> str:
        usati = {c for tipo in catalogo.values() for c in tipo}
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for lettera in alphabet:
            if lettera not in usati:
                return lettera
        for a in alphabet:
            for b in alphabet:
                codice = a + b
                if codice not in usati:
                    return codice
        raise ValueError("Codici misura esauriti.")

    @staticmethod
    def sigle_misura(codici: Iterable[str]) -> str:
        """Le sigle del catalogo sono già brevi, alfabetiche e univoche."""
        return ", ".join(str(c).strip().upper() for c in codici if str(c).strip())

    @staticmethod
    def normalizza_categoria(valore: str) -> str:
        valore = str(valore or "NO").strip().upper().replace(" ", "/")
        return valore if valore in CATEGORIE_ALUNNO else "NO"

    def alunni_normalizzati(self, dati: dict) -> list[dict]:
        """Restituisce gli alunni con la categoria normalizzata, senza modificarli."""
        risultato = []
        for alunno in dati.get("alunni", []) or []:
            copia = dict(alunno)
            copia["categoria"] = self.normalizza_categoria(
                copia.get("categoria", "NO")
            )
            risultato.append(copia)
        return risultato

    @staticmethod
    def copia_classe(dati: dict) -> dict:
        return copy.deepcopy({k: v for k, v in dati.items() if k != "percorso"})

    # ------------------------------------------------------------------
    # Preferenze e cartella output centralizzata
    # ------------------------------------------------------------------
    def preferences(self) -> dict:
        if not PREFERENCES_FILE.is_file():
            return {}
        try:
            dati = json.loads(PREFERENCES_FILE.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            self._avvisa(f"Preferenze non leggibili ({PREFERENCES_FILE.name}): {exc}")
            return {}
        if not isinstance(dati, dict):
            self._avvisa(f"Preferenze non valide ({PREFERENCES_FILE.name}): atteso un oggetto JSON.")
            return {}
        return dati

    @staticmethod
    def _percorso_relativo_se_possibile(percorso: str | Path) -> str:
        candidato = Path(percorso).expanduser()
        # Un percorso già relativo è sempre riferito alla radice
        # dell'applicazione, mai alla cartella di lavoro corrente.
        if not candidato.is_absolute():
            return candidato.as_posix()
        assoluto = candidato.resolve()
        try:
            return assoluto.relative_to(ROOT).as_posix()
        except ValueError:
            return str(assoluto)

    def save_preferences(self, dati: dict) -> None:
        dati = dict(dati)
        if "cartella_output" in dati:
            dati["cartella_output"] = self._percorso_relativo_se_possibile(
                dati["cartella_output"]
            )
        dati["_root"] = PREFERENCES_MARKER
        _scrivi_json_atomico(PREFERENCES_FILE, dati)

    def _preferenze_aggiornate(self) -> dict:
        preferenze = self.preferences()
        if preferenze.get("_root") != PREFERENCES_MARKER:
            # Preferenze di una versione precedente: i percorsi assoluti
            # salvati non sono più affidabili, quindi si torna al predefinito.
            preferenze["cartella_output"] = "Output"
            self.save_preferences(preferenze)
        return preferenze

    def cartella_output(self) -> Path:
        preferenze = self._preferenze_aggiornate()
        percorso = Path(preferenze.get("cartella_output", str(OUTPUT))).expanduser()
        if not percorso.is_absolute():
            percorso = ROOT / percorso
        return percorso.resolve()

    def imposta_cartella_output(self, percorso: str | Path) -> Path:
        cartella = Path(percorso).expanduser().resolve()
        if not cartella.is_dir():
            raise ValueError(f"Cartella non accessibile: {cartella}")
        preferenze = self._preferenze_aggiornate()
        preferenze["cartella_output"] = str(cartella)
        self.save_preferences(preferenze)
        return cartella

    def ripristina_cartella_output(self) -> Path:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        preferenze = self._preferenze_aggiornate()
        preferenze["cartella_output"] = "Output"
        self.save_preferences(preferenze)
        return OUTPUT

    def valida_cartella_output(self) -> tuple[bool, str]:
        cartella = self.cartella_output()
        if not cartella.is_dir():
            return False, f"La cartella di destinazione non esiste più:\n{cartella}"
        if not os.access(cartella, os.W_OK):
            return False, f"La cartella di destinazione non è scrivibile:\n{cartella}"
        return True, ""

    def configurazione(self, **valori) -> ConfigurazioneGenerazione:
        parametri = dict(
            nome_verifica="verifica",
            numero_versioni=28,
            font_size=20,
            formato_pagina="A4",
            mescola_esercizi=False,
            cartella_output=self.cartella_output(),
        )
        parametri.update(valori)
        parametri["cartella_output"] = self.cartella_output()
        return ConfigurazioneGenerazione(**parametri)

    # ------------------------------------------------------------------
    # Backup
    # ------------------------------------------------------------------
    def crea_backup(self, descrizione: str, percorsi: Iterable[Path]) -> Path:
        nome = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
        destinazione = BACKUP_DIR / nome
        destinazione.mkdir(parents=False)
        copie = []
        for indice, percorso in enumerate(percorsi):
            percorso = Path(percorso)
            if percorso.is_file():
                copia = destinazione / f"{indice:03d}_{percorso.name}"
                shutil.copy2(percorso, copia)
                copie.append({"originale": str(percorso), "copia": copia.name})
        (destinazione / "manifest.json").write_text(json.dumps({
            "data": datetime.now().isoformat(timespec="seconds"),
            "descrizione": descrizione,
            "root": str(ROOT),
            "voci": copie,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return destinazione

    def backup_elenco(self) -> list[dict]:
        risultato = []
        for percorso in sorted(BACKUP_DIR.iterdir(), reverse=True):
            if not percorso.is_dir():
                continue
            try:
                manifest = json.loads((percorso / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                self._avvisa(f"Backup non leggibile ({percorso.name}): {exc}")
                manifest = {}
            if not isinstance(manifest, dict):
                self._avvisa(f"Backup non valido ({percorso.name}): atteso un oggetto JSON.")
                manifest = {}
            risultato.append({"percorso": percorso, **manifest})
        return risultato

    def ripristina_backup(self, cartella: Path) -> list[str]:
        manifest = json.loads((Path(cartella) / "manifest.json").read_text(encoding="utf-8"))
        radice_backup = Path(manifest["root"]) if manifest.get("root") else None
        ripristinati = []
        for voce in manifest.get("voci", []):
            origine = Path(cartella) / voce["copia"]
            bersaglio = Path(voce["originale"])
            if (
                radice_backup
                and radice_backup != ROOT
                and bersaglio.is_relative_to(radice_backup)
            ):
                bersaglio = ROOT / bersaglio.relative_to(radice_backup)
            bersaglio.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origine, bersaglio)
            ripristinati.append(str(bersaglio))
        return ripristinati


# Compatibilità con il codice storico.
BetaServices = V2Services
