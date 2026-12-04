"""Orchestrazione della generazione: assegnazioni, semplificate e numerazione."""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Iterable

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.modelli import (
    AssegnazioneVerifica,
    ConfigurazioneGenerazione,
    ElementoComposizione,
    InfoEsercizio,
    VerificaGenerata,
)
from Impaginazione.generatore_pdf import analizza_spazio
from services.ordinamento import chiave_ordinamento_alunno, ordina_alunni
from services.services import V2Services

CATEGORIE_FACILITATE = frozenset({"BES", "PDP", "DSA", "DSA/PDP", "PEI"})


def chiave_alunno(alunno: dict) -> str:
    """Chiave stabile usata per assegnazioni, personalizzazioni e riepiloghi."""
    return (
        f"{str(alunno.get('cognome', '')).strip()} "
        f"{str(alunno.get('nome', '')).strip()}"
    ).strip()


def categoria_visualizzata(categoria: str) -> str:
    """Mostra DSA e PDP con la dicitura richiesta dal PDF riepilogativo."""
    valore = str(categoria or "").strip().upper().replace(" ", "/")
    if valore in {"DSA", "PDP", "DSA/PDP", "PDP/DSA"}:
        return "DSA/PDP"
    return valore or "NO"


def codici_misure_alunno(alunno: dict) -> tuple[str, ...]:
    codici: list[str] = []
    for tipo in ("compensative", "dispensative"):
        for codice in alunno.get(tipo, []) or []:
            valore = str(codice).strip().upper()
            if valore and valore not in codici:
                codici.append(valore)
    return tuple(codici)


def classificazioni_alunno(alunno: dict) -> tuple[str, ...]:
    """Classificazioni effettivamente registrate, comprese quelle combinate."""
    valori: list[object] = []
    for campo in ("classificazioni", "categoria"):
        valore = alunno.get(campo)
        if isinstance(valore, (list, tuple, set)):
            valori.extend(valore)
        elif valore not in (None, ""):
            valori.append(valore)
    risultato: list[str] = []
    for valore in valori:
        parti = str(valore or "").replace(",", "/").replace(";", "/").split("/")
        for parte in parti:
            testo = parte.strip().upper()
            if testo and testo != "NO" and testo not in risultato:
                risultato.append(testo)
    return tuple(risultato)


def codici_misure_per_tipo(alunno: dict, tipo: str) -> tuple[str, ...]:
    codici: list[str] = []
    for codice in alunno.get(tipo, []) or []:
        valore = str(codice).strip().upper()
        if valore and valore not in codici:
            codici.append(valore)
    return tuple(codici)


def alunni_facilitati(
    alunni: Iterable[dict] | None,
    services: V2Services | None = None,
) -> list[dict]:
    """Restituisce gli alunni BES/PDP/DSA/PEI, ordinati e senza duplicati."""
    risultato: list[dict] = []
    visti: set[str] = set()
    for alunno in alunni or []:
        copia = dict(alunno)
        categoria = (
            services.normalizza_categoria(copia.get("categoria", "NO"))
            if services is not None
            else str(copia.get("categoria", "NO") or "NO").strip().upper()
        )
        copia["categoria"] = categoria
        if categoria not in CATEGORIE_FACILITATE:
            continue
        chiave = chiave_alunno(copia)
        if not chiave or chiave in visti:
            continue
        visti.add(chiave)
        risultato.append(copia)
    risultato.sort(key=chiave_ordinamento_alunno)
    return risultato


def conta_alunni_facilitati(
    alunni: Iterable[dict] | None,
    services: V2Services | None = None,
) -> int:
    """Conta ogni alunno una sola volta, indipendentemente dalle misure."""
    return len(alunni_facilitati(alunni, services))


def assegna_nomi(verifiche: list[VerificaGenerata], nomi: Iterable[str]) -> None:
    """Associa ogni nominativo a una verifica, nell'ordine indicato."""
    for verifica, nome in zip(verifiche, [n.strip() for n in nomi if str(n).strip()]):
        verifica.etichetta_studente = nome


def descrizioni_misure(alunno: dict, catalogo: dict) -> str:
    parti = []
    for tipo in ("compensative", "dispensative"):
        for codice in alunno.get(tipo, []) or []:
            chiave = str(codice).strip().upper()
            misura = catalogo.get(tipo, {}).get(chiave)
            if misura:
                parti.append(f"{chiave} - {misura.get('nome', '')}")
    return "; ".join(parti)


def costruisci_assegnazioni(
    modalita: str,
    alunni: Iterable[dict] | None,
    totale_manuale: int,
    numero_semplificate: int = 0,
    tipo_assegnazione: str = "crescente",
    nomi_manuali: Iterable[str] | None = None,
    services: V2Services | None = None,
) -> list[AssegnazioneVerifica]:
    """Costruisce la sequenza finale di assegnazioni alunno/verifica."""
    catalogo = services.carica_misure() if services is not None else {}

    if str(modalita).strip().lower() == "classe":
        elenco: list[tuple[int, dict]] = []
        visti: set[str] = set()
        # Un unico criterio, indipendente dalla modalità di assegnazione:
        # la numerazione segue sempre cognome e poi nome.
        for posizione, alunno in enumerate(ordina_alunni(alunni), start=1):
            copia = dict(alunno)
            categoria = (
                services.normalizza_categoria(copia.get("categoria", "NO"))
                if services is not None
                else str(copia.get("categoria", "NO") or "NO").strip().upper()
            )
            copia["categoria"] = categoria
            chiave = chiave_alunno(copia)
            if not chiave or chiave in visti:
                continue
            visti.add(chiave)
            elenco.append((posizione, copia))

        assegnazioni: list[AssegnazioneVerifica] = []
        for numero, (posizione_originale, alunno) in enumerate(elenco, start=1):
            categoria = str(alunno.get("categoria", "NO")).strip().upper()
            assegnazioni.append(AssegnazioneVerifica(
                chiave=chiave_alunno(alunno),
                numero_verifica=numero,
                semplificata=categoria in CATEGORIE_FACILITATE,
                nome=chiave_alunno(alunno),
                categoria=categoria,
                posizione_classe=posizione_originale,
                misure=descrizioni_misure(alunno, catalogo),
                codici_misure=codici_misure_alunno(alunno),
                classificazioni=classificazioni_alunno(alunno),
                compensative=codici_misure_per_tipo(alunno, "compensative"),
                dispensative=codici_misure_per_tipo(alunno, "dispensative"),
            ))
        return assegnazioni

    totale = max(0, int(totale_manuale or 0))
    semp = min(max(0, int(numero_semplificate or 0)), totale)
    nomi = [str(nome).strip() for nome in (nomi_manuali or []) if str(nome).strip()]
    assegnazioni = []
    for numero in range(1, totale + 1):
        nome = nomi[numero - 1] if numero <= len(nomi) else ""
        assegnazioni.append(AssegnazioneVerifica(
            chiave=nome,
            numero_verifica=numero,
            semplificata=numero <= semp,
            nome=nome,
        ))
    return assegnazioni


def genera_verifiche_da_assegnazioni(
    compositore: CompositoreVerifiche,
    configurazione: ConfigurazioneGenerazione,
    assegnazioni: list[AssegnazioneVerifica],
    personalizzazioni: dict[str, set[int]] | None = None,
    services: V2Services | None = None,
    tipo_assegnazione: str = "crescente",
    *,
    pianificazioni: list[list[tuple[ElementoComposizione, list[InfoEsercizio]]]]
    | None = None,
) -> list[VerificaGenerata]:
    """Genera ogni verifica nella propria posizione, con le esclusioni scelte.

    ``pianificazioni`` è opzionale e viene usato solo dalla pagina
    «Verifiche per livelli»: contiene un vettore nuovo per ciascuna verifica.
    Se è ``None``, il comportamento resta identico a quello storico.
    """
    if not assegnazioni:
        return []
    if not compositore.elementi:
        raise ValueError("Nessun esercizio presente nella composizione della verifica.")
    if pianificazioni is not None and len(pianificazioni) != len(assegnazioni):
        raise ValueError(
            "Il numero di vettori di esercizi non corrisponde al numero "
            "di verifiche da generare."
        )

    posizioni_valide = {elemento.id_posizione for elemento in compositore.elementi}
    personalizzazioni = personalizzazioni or {}
    stato_casuale = random.getstate()
    seed = getattr(configurazione, "seed", None)
    if seed is not None:
        random.seed(seed)

    risultato: list[VerificaGenerata] = []
    try:
        for indice, assegnazione in enumerate(assegnazioni):
            posizioni: set[int] | None = None
            if assegnazione.semplificata:
                scelte = personalizzazioni.get(assegnazione.chiave_personalizzazione)
                if scelte is None:
                    posizioni = set(posizioni_valide)
                else:
                    posizioni = set(scelte) & posizioni_valide
                    if not posizioni:
                        raise ValueError(
                            "La verifica semplificata "
                            f"{assegnazione.numero_verifica} non ha posizioni attive."
                        )

            cfg_verifica = replace(
                configurazione,
                numero_versioni=1,
                seed=None,
            )
            # Lo stato casuale è gestito una sola volta per l'intero gruppo:
            # ripristinarlo qui farebbe ripartire ogni verifica dalla stessa
            # permutazione quando gli esercizi non consumano casualità.
            piano = None if pianificazioni is None else pianificazioni[indice]
            generate = compositore.genera_verifiche(
                cfg_verifica,
                posizioni_facilitate=posizioni,
                ripristina_stato=False,
                pianificazione=piano,
            )
            if not generate:
                continue
            verifica = generate[0]
            verifica.numero_versione = assegnazione.numero_verifica
            for esercizio in verifica.esercizi:
                esercizio.numero_versione = assegnazione.numero_verifica

            if (
                str(tipo_assegnazione).strip().lower() == "per nome"
                and assegnazione.nome
            ):
                verifica.etichetta_studente = assegnazione.nome
            else:
                verifica.etichetta_studente = (
                    f"Verifica n. {assegnazione.numero_verifica}"
                )

            if assegnazione.semplificata:
                verifica.semplificata = True
                verifica.chiave_alunno = assegnazione.chiave

            risultato.append(verifica)
    finally:
        random.setstate(stato_casuale)

    return risultato


def crea_verifiche_facilitate(
    verifiche: list[VerificaGenerata],
    compositore: CompositoreVerifiche,
    alunni: list[dict],
    services: V2Services,
    mescola: bool = False,
    personalizzazioni: dict[str, set[int]] | None = None,
) -> list[VerificaGenerata]:
    """API storica: crea le semplificate per gli alunni facilitati.

    Mantiene la regola della misura M (metà posizioni) quando non viene
    fornita una personalizzazione esplicita dalla finestra dedicata.
    """
    if not alunni or not compositore.elementi:
        return []
    facilitati = alunni_facilitati(alunni, services)
    if not facilitati:
        return []
    catalogo = services.carica_misure()
    posizioni_totali = {elemento.id_posizione for elemento in compositore.elementi}

    if personalizzazioni is None:
        personalizzazioni = {}
        for alunno in facilitati:
            codici = set(codici_misure_alunno(alunno))
            if "M" in codici and len(compositore.elementi) > 1:
                posizioni = {
                    elemento.id_posizione for elemento in compositore.elementi[::2]
                }
            else:
                posizioni = set(posizioni_totali)
            personalizzazioni[chiave_alunno(alunno)] = posizioni

    assegnazioni = [
        AssegnazioneVerifica(
            chiave=chiave_alunno(alunno),
            numero_verifica=indice,
            semplificata=True,
            nome=chiave_alunno(alunno),
            categoria=str(alunno.get("categoria", "NO")).upper(),
            misure=descrizioni_misure(alunno, catalogo),
            codici_misure=codici_misure_alunno(alunno),
            classificazioni=classificazioni_alunno(alunno),
            compensative=codici_misure_per_tipo(alunno, "compensative"),
            dispensative=codici_misure_per_tipo(alunno, "dispensative"),
        )
        for indice, alunno in enumerate(facilitati, start=1)
    ]
    cfg = ConfigurazioneGenerazione(
        numero_versioni=1,
        mescola_esercizi=mescola,
    )
    return genera_verifiche_da_assegnazioni(
        compositore, cfg, assegnazioni, personalizzazioni, services
    )


def verifica_spazio(verifiche: list[VerificaGenerata], configurazione) -> tuple[int, list[str], bool]:
    """Restituisce (verifiche_per_pagina, messaggi, presenza_problemi)."""
    analisi = analizza_spazio(verifiche, configurazione)
    configurazione.versioni_per_pagina = analisi.verifiche_per_pagina
    return analisi.verifiche_per_pagina, analisi.messaggi, analisi.ha_problemi
