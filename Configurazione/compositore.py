"""Motore di composizione e generazione indipendente delle verifiche."""

from __future__ import annotations

import copy
import random
from typing import Any

from Configurazione.modelli import (
    ConfigurazioneGenerazione,
    DatoEsercizioGenerato,
    ElementoComposizione,
    InfoEsercizio,
    VerificaGenerata,
)


def distribuisci_alternative_bilanciate(
    candidati: list[InfoEsercizio],
    numero_versioni: int,
) -> list[InfoEsercizio]:
    """Utility storica mantenuta per compatibilità.

    La generazione delle verifiche non la usa più: le istruzioni richiedono
    una scelta casuale indipendente per ogni verifica, con ripetizioni ammesse.
    """
    if not candidati:
        raise ValueError("Nessun candidato fornito per la distribuzione.")

    k = len(candidati)
    quota_base = numero_versioni // k
    resto = numero_versioni % k

    # Crea un pool bilanciato
    pool: list[InfoEsercizio] = []
    # Mescola prima l'elenco dei candidati in modo che il resto non favorisca sempre il primo
    candidati_shuffled = list(candidati)
    random.shuffle(candidati_shuffled)

    for idx, c in enumerate(candidati_shuffled):
        quante_volte = quota_base + (1 if idx < resto else 0)
        pool.extend([c] * quante_volte)

    # Mescola le assegnazioni attraverso le N versioni
    random.shuffle(pool)
    return pool


class CompositoreVerifiche:
    def __init__(self, configurazione: ConfigurazioneGenerazione | None = None) -> None:
        self.configurazione = configurazione or ConfigurazioneGenerazione()
        self.elementi: list[ElementoComposizione] = []

    def aggiungi_posizione(
        self,
        candidati: list[InfoEsercizio],
        punteggio: float = 2.0,
        numero_estrazioni: int = 1,
    ) -> ElementoComposizione:
        """Aggiunge una posizione, con estrazione singola o multipla senza ripetizioni."""
        if not candidati:
            raise ValueError("Impossibile aggiungere una posizione senza esercizi candidati.")
        quantita = max(1, int(numero_estrazioni))
        if quantita > len(candidati):
            raise ValueError(
                "Il numero di estrazioni non può superare gli esercizi selezionati."
            )
        pos_id = len(self.elementi) + 1
        elem = ElementoComposizione(
            id_posizione=pos_id,
            candidati=list(candidati),
            punteggio=float(punteggio),
            numero_estrazioni=quantita,
        )
        self.elementi.append(elem)
        return elem

    def rimuovi_posizione(self, id_posizione: int) -> None:
        """Rimuove una posizione e rinumera le rimanenti preservando l'ordine."""
        self.elementi = [e for e in self.elementi if e.id_posizione != id_posizione]
        for idx, e in enumerate(self.elementi, start=1):
            e.id_posizione = idx

    def sposta_posizione(self, da_indice: int, a_indice: int) -> None:
        """Modifica l'ordine di una posizione nella sequenza di selezione."""
        if 0 <= da_indice < len(self.elementi) and 0 <= a_indice < len(self.elementi):
            elem = self.elementi.pop(da_indice)
            self.elementi.insert(a_indice, elem)
            for idx, e in enumerate(self.elementi, start=1):
                e.id_posizione = idx

    def svuota(self) -> None:
        self.elementi.clear()

    def _elementi_selezionati(
        self,
        posizioni_facilitate: set[int] | None = None,
    ) -> list[ElementoComposizione]:
        """Restituisce le posizioni da generare, senza modificare l'originale."""
        if posizioni_facilitate is None:
            return list(self.elementi)
        return [
            elemento for elemento in self.elementi
            if elemento.id_posizione in posizioni_facilitate
        ]

    def pianifica_selezioni(
        self,
        numero_versioni: int,
        posizioni_facilitate: set[int] | None = None,
    ) -> list[list[tuple[ElementoComposizione, list[InfoEsercizio]]]]:
        """Sceglie in modo indipendente gli esercizi di ogni posizione e verifica.

        Con ``numero_estrazioni == 1`` viene usata ``random.choice`` (alternative
        della verifica ordinaria). Con valori maggiori viene usato
        ``random.sample``: gli esercizi estratti sono diversi tra loro nella
        stessa posizione, mentre verifiche diverse possono condividerli.
        """
        if numero_versioni < 1:
            raise ValueError("Il numero di verifiche deve essere almeno 1.")
        elementi = self._elementi_selezionati(posizioni_facilitate)
        pianificazione: list[list[tuple[ElementoComposizione, list[InfoEsercizio]]]] = []
        for _ in range(numero_versioni):
            riga_versione: list[tuple[ElementoComposizione, list[InfoEsercizio]]] = []
            for elemento in elementi:
                quantita = max(1, int(elemento.numero_estrazioni))
                if quantita == 1:
                    scelti = [
                        random.choice(elemento.candidati)
                        if elemento.is_alternativa
                        else elemento.candidati[0]
                    ]
                else:
                    scelti = random.sample(elemento.candidati, quantita)
                riga_versione.append((elemento, scelti))
            pianificazione.append(riga_versione)
        return pianificazione

    def genera_verifiche(
        self,
        configurazione: ConfigurazioneGenerazione | None = None,
        posizioni_facilitate: set[int] | None = None,
        *,
        ripristina_stato: bool = True,
        pianificazione: list[list[tuple[ElementoComposizione, list[InfoEsercizio]]]]
        | None = None,
    ) -> list[VerificaGenerata]:
        """Esegue la generazione reale delle verifiche.

        ``posizioni_facilitate`` consente di generare una verifica semplificata
        senza alterare la composizione originale. Se ``configurazione.seed`` è
        impostato, lo stato casuale viene ripristinato al termine.

        ``pianificazione`` è un parametro opzionale usato solo dalla pagina
        «Verifiche per livelli»: quando è ``None`` il comportamento resta
        esattamente quello storico.

        Con ``ripristina_stato=False`` il richiamante gestisce lo stato casuale
        dell'intero gruppo: necessario per non far ripartire ogni verifica
        dallo stesso punto quando il compositore viene chiamato più volte in
        sequenza (percorso delle assegnazioni e delle semplificate).
        """
        cfg = configurazione or self.configurazione
        if ripristina_stato:
            stato_casuale = random.getstate()
            seed = getattr(cfg, "seed", None)
            if seed is not None:
                random.seed(seed)
        try:
            return self._genera_verifiche_con_configurazione(
                cfg, posizioni_facilitate, pianificazione
            )
        finally:
            if ripristina_stato:
                random.setstate(stato_casuale)

    def _genera_verifiche_con_configurazione(
        self,
        cfg: ConfigurazioneGenerazione,
        posizioni_facilitate: set[int] | None = None,
        pianificazione: list[list[tuple[ElementoComposizione, list[InfoEsercizio]]]]
        | None = None,
    ) -> list[VerificaGenerata]:
        """Genera le verifiche con la configurazione già risolta."""
        elementi = self._elementi_selezionati(posizioni_facilitate)
        if not elementi:
            raise ValueError("Nessun esercizio disponibile per la verifica.")

        if pianificazione is None:
            piano_verifiche = self.pianifica_selezioni(
                cfg.numero_versioni, posizioni_facilitate
            )
        else:
            ammesse = {elemento.id_posizione for elemento in elementi}
            piano_verifiche = [
                [
                    (elemento, scelti)
                    for elemento, scelti in riga
                    if elemento.id_posizione in ammesse
                ]
                for riga in pianificazione
            ]
        risultati_verifiche: list[VerificaGenerata] = []

        for v_idx, elenco_posizioni in enumerate(piano_verifiche, start=1):
            esercizi_generati: list[DatoEsercizioGenerato] = []

            for elem, scelti in elenco_posizioni:
                for info_es in scelti:
                    # Esecuzione singola e diretta del generatore
                    try:
                        output = info_es.funzione()
                    except Exception as e:
                        raise RuntimeError(
                            f"Errore durante l'esecuzione dell'esercizio {info_es.nome_visualizzato} "
                            f"della libreria {info_es.libreria} ({info_es.etichetta_livello}) per la verifica {v_idx}: {e}"
                        ) from e

                    if not isinstance(output, (list, tuple)) or len(output) < 2:
                        raise TypeError(
                            f"L'esercizio {info_es.nome_visualizzato} ({info_es.libreria}) ha restituito un formato non valido. "
                            "Atteso [testo, soluzione]."
                        )

                    testo = "" if output[0] is None else str(output[0])
                    soluzione = "" if output[1] is None else str(output[1])

                    dato = DatoEsercizioGenerato(
                        id_esercizio=info_es.id_esercizio,
                        numero_esercizio=elem.id_posizione,  # provvisorio
                        materia=info_es.materia,
                        libreria=info_es.libreria,
                        livello=info_es.livello,
                        etichetta_livello=info_es.etichetta_livello,
                        posizione_originale=elem.id_posizione,
                        punteggio=elem.punteggio,
                        testo=testo,
                        soluzione=soluzione,
                        numero_versione=v_idx,
                        descrizione=info_es.descrizione,
                        nome=info_es.nome_visualizzato,
                    )
                    esercizi_generati.append(dato)

            # Opzione Mescola Esercizi: altera l'ordine per questa versione se richiesto
            if cfg.mescola_esercizi:
                random.shuffle(esercizi_generati)

            # Assegna la numerazione progressiva d'ordine all'interno della verifica (1, 2, 3...)
            for num_ord, es_gen in enumerate(esercizi_generati, start=1):
                es_gen.numero_esercizio = num_ord

            risultati_verifiche.append(VerificaGenerata(
                numero_versione=v_idx,
                esercizi=esercizi_generati,
            ))

        return risultati_verifiche

    def genera_vettore_fila(
        self,
        quantita: int,
        mescola_esercizi: bool = False,
        posizioni_facilitate: set[int] | None = None,
    ) -> list[VerificaGenerata]:
        """Genera più verifiche indipendenti, eventualmente su posizioni filtrate.

        Il nome storico del metodo è mantenuto per compatibilità, ma il
        comportamento ora è lo stesso della generazione ordinaria: ogni verifica
        estrae le proprie alternative senza replicare un vettore comune.
        """
        if quantita < 1:
            raise ValueError("La quantità deve essere almeno 1.")
        cfg = ConfigurazioneGenerazione(
            numero_versioni=quantita,
            mescola_esercizi=mescola_esercizi,
        )
        return self.genera_verifiche(cfg, posizioni_facilitate=posizioni_facilitate)

    def genera_esercizi_singoli(
        self,
        quantita: int,
    ) -> list[DatoEsercizioGenerato]:
        """Genera tutti i candidati di tutte le posizioni.

        Le alternative non sono selezioni esclusive: ogni candidato riceve lo
        stesso numero di copie richiesto dall'utente.
        """
        if not isinstance(quantita, int) or isinstance(quantita, bool) or quantita < 1:
            raise ValueError("La quantità degli esercizi singoli deve essere un intero positivo.")
        if not self.elementi:
            raise ValueError("Nessun esercizio presente nella composizione.")

        risultati: list[DatoEsercizioGenerato] = []
        for elem in self.elementi:
            for info_es in elem.candidati:
                for _copiainumerata in range(1, quantita + 1):
                    try:
                        output = info_es.funzione()
                    except Exception as e:
                        raise RuntimeError(
                            f"Errore durante l'esercizio {info_es.nome_visualizzato} "
                            f"della libreria {info_es.libreria}: {e}"
                        ) from e
                    if not isinstance(output, (list, tuple)) or len(output) < 2:
                        raise TypeError(
                            f"L'esercizio {info_es.nome_visualizzato} ({info_es.libreria}) "
                            "ha restituito un formato non valido. Atteso [testo, soluzione]."
                        )
                    testo = "" if output[0] is None else str(output[0])
                    soluzione = "" if output[1] is None else str(output[1])
                    risultati.append(DatoEsercizioGenerato(
                        id_esercizio=info_es.id_esercizio,
                        numero_esercizio=len(risultati) + 1,
                        materia=info_es.materia,
                        libreria=info_es.libreria,
                        livello=info_es.livello,
                        etichetta_livello=info_es.etichetta_livello,
                        posizione_originale=elem.id_posizione,
                        punteggio=elem.punteggio,
                        testo=testo,
                        soluzione=soluzione,
                        numero_versione=1,
                        descrizione=info_es.descrizione,
                        nome=info_es.nome_visualizzato,
                    ))
        return risultati
