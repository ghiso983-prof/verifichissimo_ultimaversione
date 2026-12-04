"""Motore geometrico parametrico: parametri, collegamenti e vincoli."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .geometria import (
    Punto, angolo_da, baricentro, intersezione_retta_ellisse, punto_polare,
    punti_tangenza_cerchio_cerchio, punti_tangenza_cerchio_retta, ruota,
)
from .modello import (
    Documento, Oggetto, Riferimento, e_riferimento_ancoraggio,
    e_riferimento_parametro,
)
from .parametri import ValutatoreParametri
from .primitive import Geometria, calcola_primitive, tipo_geometrico
from .vincoli import applica_vincolo


class DipendenzaNonRisolta(ValueError):
    pass


@dataclass
class ReportAggiornamento:
    iterazioni_collegamenti: int = 0
    iterazioni_vincoli: int = 0
    modifiche: list[str] = field(default_factory=list)
    avvisi: list[str] = field(default_factory=list)


class MotoreParametrico:
    """Risolve il documento e mantiene coerenti geometria e collegamenti."""

    def __init__(self, documento: Documento):
        self.documento = documento
        self.parametri: dict[str, Any] = {}
        self.geometrie: dict[str, Geometria] = {}
        self.report = ReportAggiornamento()

    # ------------------------------------------------------------------
    # API principale
    # ------------------------------------------------------------------
    def aggiorna(self) -> ReportAggiornamento:
        self.report = ReportAggiornamento()
        self.parametri = ValutatoreParametri(self.documento).valuta()
        self.geometrie = {}
        self._calcola_tutti()
        self._applica_collegamenti()
        self._applica_vincoli()
        return self.report

    def punto_ancoraggio(self, identificativo: str, nome: str) -> Punto | None:
        geometria = self.geometrie.get(identificativo)
        if geometria is None:
            return None
        return geometria.ancoraggi.get(nome)

    def angolo_oggetto(self, identificativo: str) -> float | None:
        geometria = self.geometrie.get(identificativo)
        if geometria is None:
            return None
        valore = geometria.proprieta.get("angolo")
        if valore is None:
            valore = geometria.proprieta.get("rotazione")
        if valore is not None:
            return float(valore)
        a = geometria.proprieta.get("estremita_1")
        b = geometria.proprieta.get("estremita_2")
        if isinstance(a, Punto) and isinstance(b, Punto):
            return angolo_da(a, b)
        return None

    def lunghezza_oggetto(self, identificativo: str) -> float | None:
        geometria = self.geometrie.get(identificativo)
        if geometria is None:
            return None
        valore = geometria.proprieta.get("lunghezza")
        if valore is None:
            a = geometria.proprieta.get("estremita_1")
            b = geometria.proprieta.get("estremita_2")
            if isinstance(a, Punto) and isinstance(b, Punto):
                return a.distanza(b)
        return None if valore is None else float(valore)

    def forma_html(self, selezionato: str | None = None,
                   mostra_ancoraggi: bool = True,
                   titolo: str | None = None) -> str:
        from .svg import genera_html
        return genera_html(
            self.documento, self.geometrie, selezionato=selezionato,
            mostra_ancoraggi=mostra_ancoraggi, titolo=titolo or self.documento.nome,
        )

    # ------------------------------------------------------------------
    # Calcolo delle geometrie
    # ------------------------------------------------------------------
    def _calcola_tutti(self) -> None:
        in_attesa: dict[str, Oggetto] = {o.id: o for o in self.documento.oggetti}
        for _ in range(50):
            se_risolti: list[str] = []
            for identificativo, oggetto in list(in_attesa.items()):
                try:
                    self.geometrie[identificativo] = self._calcola_oggetto(
                        oggetto, {identificativo})
                except DipendenzaNonRisolta:
                    continue
                se_risolti.append(identificativo)
            if not se_risolti:
                break
            for identificativo in se_risolti:
                in_attesa.pop(identificativo, None)
        if in_attesa:
            raise DipendenzaNonRisolta(
                "Impossibile risolvere le dipendenze di: " + ", ".join(sorted(in_attesa))
            )

    def _calcola_oggetto(self, oggetto: Oggetto, visitati: set[str]) -> Geometria:
        risolti = self._parametri_risolti(oggetto, visitati)
        tipo = tipo_geometrico(oggetto)
        if tipo == "composto":
            geometrie_componenti: list[Geometria] = []
            for componente in oggetto.componenti:
                if componente.id in visitati:
                    raise DipendenzaNonRisolta("Ciclo tra oggetti composti")
                geometria_componente = self._calcola_oggetto(
                    componente, visitati | {componente.id})
                # I componenti restano disponibili per i riferimenti ad
                # ancoraggi interni (per esempio l'origine di una forza che
                # segue il centro del blocco).
                self.geometrie[componente.id] = geometria_componente
                geometrie_componenti.append(geometria_componente)
            forme = [dict(f) for g in geometrie_componenti for f in g.forme]
            ancoraggi: dict[str, Punto] = {}
            for geometria in geometrie_componenti:
                for nome, punto in geometria.ancoraggi.items():
                    ancoraggi[f"{geometria.id}::{nome}"] = punto
                    if nome not in ancoraggi:
                        ancoraggi[nome] = punto
            centri = [g.ancoraggi.get("centro") for g in geometrie_componenti]
            centri = [c for c in centri if isinstance(c, Punto)]
            masse = risolti.get("masse") or {}
            pesi = [float(masse.get(g.id, 1.0)) for g in geometrie_componenti
                    if g.ancoraggi.get("centro") is not None]
            centro = baricentro(centri, pesi) if centri else Punto(0.0, 0.0)
            geometria = Geometria(oggetto.id, "composto", forme, ancoraggi, {
                "componenti": [g.id for g in geometrie_componenti],
                "centro": centro,
                "masse": masse,
                "baricentro": centro,
            })
            return geometria
        return calcola_primitive(oggetto, risolti)

    def _parametri_risolti(self, oggetto: Oggetto, visitati: set[str]) -> dict[str, Any]:
        risolti: dict[str, Any] = {}
        for chiave, valore in oggetto.parametri.items():
            risolti[chiave] = self._risolvi_valore(valore, visitati)
        risolti["punto_rotazione"] = self._risolvi_valore(
            oggetto.punto_rotazione, visitati)
        return risolti

    def _risolvi_valore(self, valore: Any, visitati: set[str]) -> Any:
        if isinstance(valore, Punto):
            return valore
        if e_riferimento_parametro(valore):
            nome = str(valore["nome"])
            if nome not in self.parametri:
                raise DipendenzaNonRisolta(f"Parametro condiviso sconosciuto: {nome}")
            return self.parametri[nome]
        if e_riferimento_ancoraggio(valore):
            identificativo = str(valore["oggetto"])
            nome = str(valore["ancoraggio"])
            if identificativo in visitati or identificativo not in self.geometrie:
                raise DipendenzaNonRisolta(f"Ancoraggio non disponibile: {identificativo}.{nome}")
            geometria = self.geometrie[identificativo]
            if nome not in geometria.ancoraggi:
                raise DipendenzaNonRisolta(f"Ancoraggio inesistente: {identificativo}.{nome}")
            return geometria.ancoraggi[nome]
        if isinstance(valore, dict) and "x" in valore and "y" in valore:
            return Punto.da_dato(valore)
        if isinstance(valore, dict):
            return {k: self._risolvi_valore(v, visitati) for k, v in valore.items()}
        if isinstance(valore, list):
            return [self._risolvi_valore(v, visitati) for v in valore]
        if isinstance(valore, str):
            try:
                return float(valore)
            except ValueError:
                return valore
        return valore

    def _ricalcola(self, identificativo: str) -> None:
        oggetto = self.documento.trova(identificativo)
        if oggetto is None:
            return
        try:
            self.geometrie[identificativo] = self._calcola_oggetto(oggetto, {identificativo})
            for geometria in self.geometrie.values():
                if geometria.id == identificativo:
                    continue
            for oggetto_padre in self.documento.oggetti:
                if any(figlio.id == identificativo for figlio in oggetto_padre.componenti):
                    self.geometrie[oggetto_padre.id] = self._calcola_oggetto(
                        oggetto_padre, {oggetto_padre.id, identificativo})
        except (DipendenzaNonRisolta, ValueError) as exc:
            self.report.avvisi.append(f"Ricalcolo di {identificativo} non riuscito: {exc}")

    # ------------------------------------------------------------------
    # Collegamenti
    # ------------------------------------------------------------------
    def _applica_collegamenti(self) -> None:
        collegamenti = [(o, c) for o, c in self.documento.tutti_collegamenti()
                        if c.attivo and c.tipo == "coincidenza"]
        for iterazione in range(12):
            cambiato = False
            for _, collegamento in collegamenti:
                origine = collegamento.origine
                destinazione = collegamento.destinazione
                punto = self.punto_ancoraggio(destinazione.oggetto, destinazione.ancoraggio)
                if punto is None:
                    self.report.avvisi.append(
                        f"Collegamento non risolto: {destinazione.oggetto}.{destinazione.ancoraggio}")
                    continue
                attuale = self.punto_ancoraggio(origine.oggetto, origine.ancoraggio)
                if attuale is None:
                    self.report.avvisi.append(
                        f"Collegamento non risolto: {origine.oggetto}.{origine.ancoraggio}")
                    continue
                if attuale.distanza(punto) < 1e-7:
                    continue
                modifiche = self.sposta_ancoraggio(origine, punto)
                for modifica in modifiche:
                    self.report.modifiche.append(f"collegamento: {modifica}")
                self._ricalcola(origine.oggetto)
                cambiato = True
            self.report.iterazioni_collegamenti = iterazione + 1
            if not cambiato:
                break
        else:
            self.report.avvisi.append(
                "I collegamenti non sono convergienti: controllare eventuali cicli")

    def sposta_ancoraggio(self, riferimento: Riferimento, punto: Punto) -> list[str]:
        """Sposta l'oggetto in modo che il suo ancoraggio coincida con ``punto``."""
        oggetto = self.documento.trova(riferimento.oggetto)
        if oggetto is None:
            raise ValueError(f"Oggetto non trovato: {riferimento.oggetto}")
        attuale = self.punto_ancoraggio(riferimento.oggetto, riferimento.ancoraggio)
        if attuale is None:
            raise ValueError(
                f"Ancoraggio inesistente: {riferimento.oggetto}.{riferimento.ancoraggio}")
        delta = punto - attuale
        nome = riferimento.ancoraggio
        tipo = tipo_geometrico(oggetto)

        if tipo == "vettore":
            if nome in ("fine", "punta"):
                origine = self.punto_ancoraggio(oggetto.id, "origine")
                if origine is None:
                    raise ValueError("Vettore senza origine")
                lunghezza = origine.distanza(punto)
                angolo = angolo_da(origine, punto)
                oggetto.parametri["lunghezza"] = lunghezza
                oggetto.parametri["angolo"] = angolo
                return [f"{oggetto.id}: estremità portata in {punto}"]
            self._trasla_parametri(oggetto, delta)
            return [f"{oggetto.id}: origine traslata di {delta}"]

        if tipo == "segmento":
            if nome in ("estremita_2", "fine"):
                if str(oggetto.parametri.get("modalita", "polare")) == "estremita":
                    oggetto.parametri["estremita_2"] = punto
                else:
                    origine = self.punto_ancoraggio(oggetto.id, "origine")
                    if origine is None:
                        raise ValueError("Segmento senza origine")
                    oggetto.parametri["lunghezza"] = origine.distanza(punto)
                    oggetto.parametri["angolo"] = angolo_da(origine, punto)
                return [f"{oggetto.id}: estremità portata in {punto}"]
            self._trasla_parametri(oggetto, delta)
            return [f"{oggetto.id}: segmento traslato di {delta}"]

        modificati = self._trasla_parametri(oggetto, delta)
        if modificati == 0:
            raise ValueError(
                f"{oggetto.id}: posizione determinata da un riferimento; "
                "il collegamento non può sovrascriverla senza perderlo")
        return [f"{oggetto.id}: {nome} portato in {punto}"]

    def _trasla_parametri(self, oggetto: Oggetto, delta: Punto) -> int:
        modificati = 0
        for chiave, valore in list(oggetto.parametri.items()):
            if isinstance(valore, Punto):
                oggetto.parametri[chiave] = valore + delta
                modificati += 1
            elif isinstance(valore, dict) and "x" in valore and "y" in valore:
                oggetto.parametri[chiave] = Punto.da_dato(valore) + delta
                modificati += 1
            elif isinstance(valore, dict) and valore.get("tipo") == "ancoraggio":
                # Un parametro ancorato segue l'oggetto di destinazione: non
                # viene riscritto, altrimenti si perderebbe il collegamento.
                continue
        for figlio in oggetto.componenti:
            modificati += self._trasla_parametri(figlio, delta)
        if isinstance(oggetto.punto_rotazione, Punto):
            oggetto.punto_rotazione = oggetto.punto_rotazione + delta
            modificati += 1
        return modificati

    # ------------------------------------------------------------------
    # Vincoli
    # ------------------------------------------------------------------
    def _applica_vincoli(self) -> None:
        vincoli = [(o, v) for o, v in self.documento.tutti_vincoli() if v.attivo]
        for iterazione in range(12):
            cambiato = False
            for oggetto, vincolo in vincoli:
                # La perpendicolarità interna del sistema di riferimento è
                # già garantita dalla generazione del secondo asse.
                if (vincolo.tipo == "perpendicolarita" and vincolo.destinazione
                        and vincolo.origine.oggetto == vincolo.destinazione.oggetto):
                    continue
                risultato = applica_vincolo(self, oggetto, vincolo)
                for avviso in risultato.avvisi:
                    if avviso not in self.report.avvisi:
                        self.report.avvisi.append(avviso)
                for modifica in risultato.modifiche:
                    if modifica not in self.report.modifiche:
                        self.report.modifiche.append(f"vincolo {vincolo.tipo}: {modifica}")
                        cambiato = True
                if risultato.modifiche:
                    self._ricalcola(vincolo.origine.oggetto)
            self.report.iterazioni_vincoli = iterazione + 1
            if not cambiato:
                break

    def imposta_angolo(self, identificativo: str, angolo: float) -> list[str]:
        oggetto = self.documento.trova(identificativo)
        if oggetto is None:
            raise ValueError(f"Oggetto non trovato: {identificativo}")
        tipo = tipo_geometrico(oggetto)
        if "angolo" in oggetto.parametri:
            precedente = float(oggetto.parametri["angolo"])
            oggetto.parametri["angolo"] = float(angolo)
            return [f"{identificativo}: angolo {precedente:g}° → {float(angolo):g}°"]
        if "rotazione" in oggetto.parametri:
            precedente = float(oggetto.parametri["rotazione"])
            oggetto.parametri["rotazione"] = float(angolo)
            return [f"{identificativo}: rotazione {precedente:g}° → {float(angolo):g}°"]
        if tipo == "segmento" and str(oggetto.parametri.get("modalita")) == "estremita":
            origine = self.punto_ancoraggio(identificativo, "estremita_1")
            fine = self.punto_ancoraggio(identificativo, "estremita_2")
            if origine is None or fine is None:
                raise ValueError("Estremi del segmento non disponibili")
            oggetto.parametri["estremita_2"] = punto_polare(
                origine, origine.distanza(fine), angolo)
            return [f"{identificativo}: orientamento aggiornato"]
        if tipo == "composto":
            attuale = self.angolo_oggetto(identificativo) or 0.0
            delta = float(angolo) - attuale
            perno = self.punto_ancoraggio(identificativo, "centro") or Punto(0.0, 0.0)
            for figlio in oggetto.componenti:
                self._ruota_parametri(figlio, perno, delta)
            return [f"{identificativo}: composto ruotato di {delta:g}°"]
        raise ValueError(f"Angolo non modificabile per {tipo}")

    def _ruota_parametri(self, oggetto: Oggetto, perno: Punto, angolo: float) -> None:
        for chiave, valore in list(oggetto.parametri.items()):
            if isinstance(valore, Punto):
                oggetto.parametri[chiave] = ruota(valore, perno, angolo)
            elif isinstance(valore, dict) and "x" in valore and "y" in valore:
                oggetto.parametri[chiave] = ruota(Punto.da_dato(valore), perno, angolo)
        for figlio in oggetto.componenti:
            self._ruota_parametri(figlio, perno, angolo)
        if isinstance(oggetto.punto_rotazione, Punto):
            oggetto.punto_rotazione = ruota(oggetto.punto_rotazione, perno, angolo)

    def imposta_lunghezza(self, identificativo: str, lunghezza: float) -> list[str]:
        oggetto = self.documento.trova(identificativo)
        if oggetto is None:
            raise ValueError(f"Oggetto non trovato: {identificativo}")
        tipo = tipo_geometrico(oggetto)
        chiavi = {
            "vettore": "lunghezza",
            "segmento": "lunghezza",
            "rettangolo": "larghezza",
            "ellisse": "semiasse_x",
            "sistema_riferimento": "lunghezza_asse_x",
        }
        chiave = chiavi.get(tipo)
        if chiave is None:
            raise ValueError(f"Lunghezza non modificabile per {tipo}")
        precedente = oggetto.parametri.get(chiave)
        oggetto.parametri[chiave] = max(0.0, float(lunghezza))
        return [f"{identificativo}: {chiave} {precedente:g} → {float(lunghezza):g}"]

    # ------------------------------------------------------------------
    # Intersezioni e tangenze calcolate dal modello
    # ------------------------------------------------------------------
    def intersezioni(self, id_a: str, id_b: str) -> list[Punto]:
        """Intersezioni tra retta di un oggetto ed ellisse dell'altro."""
        a, b = self.geometrie.get(id_a), self.geometrie.get(id_b)
        if a is None or b is None:
            return []
        risultati: list[Punto] = []
        for primo, secondo in ((a, b), (b, a)):
            linee = [f for f in primo.forme if f.get("tipo") == "linea"
                     and isinstance(f.get("a"), Punto) and isinstance(f.get("b"), Punto)]
            ellissi = [f for f in secondo.forme if f.get("tipo") == "ellisse"]
            for ellisse in ellissi:
                centro = ellisse.get("centro")
                if not isinstance(centro, Punto):
                    continue
                for linesa in linee:
                    punti = intersezione_retta_ellisse(
                        centro, float(ellisse.get("rx", 0.0)),
                        float(ellisse.get("ry", 0.0)),
                        float(ellisse.get("rotazione", 0.0)),
                        linesa["a"], linesa["b"],
                    )
                    for punto in punti:
                        if all(punto.distanza(q) > 1e-6 for q in risultati):
                            risultati.append(punto)
        return risultati

    def tangenze(self, id_a: str, id_b: str) -> list[Punto]:
        """Punti di tangenza tra circonferenze o circonferenza e retta."""
        a, b = self.geometrie.get(id_a), self.geometrie.get(id_b)
        if a is None or b is None:
            return []
        centro_a, centro_b = a.proprieta.get("centro"), b.proprieta.get("centro")
        raggio_a = a.proprieta.get("semiasse_x", a.proprieta.get("semiasse_y"))
        raggio_b = b.proprieta.get("semiasse_x", b.proprieta.get("semiasse_y"))
        if (isinstance(centro_a, Punto) and isinstance(centro_b, Punto)
                and raggio_a is not None and raggio_b is not None):
            return punti_tangenza_cerchio_cerchio(
                centro_a, float(raggio_a), centro_b, float(raggio_b))
        risultati: list[Punto] = []
        for cerchio, retta in ((a, b), (b, a)):
            centro = cerchio.proprieta.get("centro")
            raggio = cerchio.proprieta.get("semiasse_x", cerchio.proprieta.get("semiasse_y"))
            if not isinstance(centro, Punto) or raggio is None:
                continue
            for forma in retta.forme:
                if (forma.get("tipo") in ("linea", "freccia")
                        and isinstance(forma.get("a"), Punto)
                        and isinstance(forma.get("b"), Punto)):
                    for punto in punti_tangenza_cerchio_retta(
                            centro, float(raggio), forma["a"], forma["b"]):
                        if all(punto.distanza(q) > 1e-6 for q in risultati):
                            risultati.append(punto)
        return risultati
