# DOCUMENTAZIONE_TECNICA_FILE.md

Documento tecnico permanente del progetto (merge Verifichissimo + StudioEspressioni).
Aggiornare questo file durante il lavoro: ogni modifica/correzione/scoperta va registrata.

## Stato aggiornamento
- Data ultimo aggiornamento: 2026-12-04 (intervento correttivo layout “Genera esercizi”)
- Cartella di lavoro: `C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_modificabile`
- Regola: non inventare; distinguere VERIFICATO / PARZIALMENTE VERIFICATO / DA VERIFICARE / PRESUMIBILMENTE NON UTILIZZATO / NECESSARIO.

## Ambito merge (VERIFICATO)
- Obiettivo: integrare StudioEspressioni in Verifichissimo (app principale) mantenendo funzionalit?.
- Base usata esclusivamente: `verifichissimo_modificabile` (nessuna copia/variante usata).
- Editor parametrico attuale (`editor_grafico_parametrico/`) e `editor_grafico/`: NON integrati, NON corretti, NON eliminati. Stato: DA VERIFICARE per pulizia futura.
- Nessuna pulizia generale eseguita; nessun file eliminato salvo un file temporaneo creato per errore in questa sessione (`ui/studio_espressioni_widget.py`, rimosso subito, mai usato).

## Mappa file/gruppi

### Entry point / bootstrap
- `verifichissimo.py` ? VERIFICATO/NECESSARIO. Avvio app, gestione venv/dipendenze, `--check`, carica `ui.main_window.MainWindow`, applica `stile_moderno.qss`. Dipendenze: PySide6, core.paths, layout.configurazione, ui.main_window. Rischio modifica: alto (entrypoint).

### Core/servizi
- `core/paths.py` ? VERIFICATO/NECESSARIO. Definisce ROOT/DATI/LIBRERIE/CONFIG/OUTPUT/TEMP e crea cartelle su import.
- `services/services.py` ? VERIFICATO/NECESSARIO. `V2Services`: gestore librerie (`GestoreLibrerie(ROOT)`), scansione/cartelle esterne (`ricarica_librerie`), classi, misure, preferenze, output, backup.
- `services/esercizi.py` ? VERIFICATO/NECESSARIO. Selezione/analisi impaginazione/generazione PDF raccolte; usa `motore_esercizi` e `Impaginazione.generatore_pdf`.
- `services/generazione.py` ? VERIFICATO/NECESSARIO. Generazione verifiche.
- `services/livelli.py`, `services/ordinamento.py` ? PARZIALMENTE VERIFICATO/NECESSARI (usati da UI/generazione).

### Configurazione/librerie (VLIB)
- `Configurazione/librerie_vlib.py` ? VERIFICATO/NECESSARIO. Parser/caricatore VLB reale: `analizza_testo`, `analizza_file`, `EsecutoreLibrerieVlb` (`ottieni_namespace`, `funzione`), `genera_contesto_ai`, `carica_libreria_vlib`. NON espone `salva_libreria_vlib` n? `normalizza_codice_python` (verifica diretta). 
- `Configurazione/gestore_librerie.py` ? VERIFICATO/NECESSARIO. Scansione `.vlib` in `Dati/Librerie/<Materia>` e radici extra (`rglob("*.vlib")`), caricamento via `carica_libreria_vlib`.
- `Configurazione/sicurezza_librerie.py` ? VERIFICATO/NECESSARIO. Allowlist import: `random, math, fractions, itertools, functools, metodi, metodi.calcoli, metodi.generazione, metodi.svolgimento, metodi.visualizzazione`.
- `Configurazione/modelli.py`, `Configurazione/compositore.py`, `Configurazione/guida_ai_librerie.py` ? PARZIALMENTE VERIFICATO/NECESSARI per dominio.

### Motori matematici/rendering (NON riscrivere)
- `metodi/calcoli.py`, `metodi/generazione.py`, `metodi/svolgimento.py`, `metodi/visualizzazione.py`, `metodi/__init__.py` ? VERIFICATO/NECESSARIO. API usate da generazione esercizi/librerie e da fallback/adattamento StudioEspressioni.
- `Motore/*` ? PARZIALMENTE VERIFICATO/NECESSARIO. Motore simbolico/MathML/parser/equazioni.
- `Frazioni/*` ? PARZIALMENTE VERIFICATO/NECESSARIO.
- `Grafica/*` ? PARZIALMENTE VERIFICATO/NECESSARIO per figure/grafici; non usato direttamente da StudioEspressioni.

### UI principale
- `ui/main_window.py` ? VERIFICATO/NECESSARIO. Contiene MainWindow e tab (Generate/Levels/Test/Measures/Libraries/Modify). Collega servizi e pagine; chiama `ExercisesTab._chiudi_anteprima_hover()` al cambio pagina/chiusura (compatibilit? mantenuta).
- `ui/exercises_tab.py` ? VERIFICATO/NECESSARIO (modificato, intervento correttivo). Pagina ?Genera esercizi? ora contiene SOLO lo StudioEspressioni (sezione C). Rimossa completamente dalla UI la raccolta/composizione PDF (ex A/B) e i relativi contenitori/layout.
- `ui/costruttori_interfaccia.py` ? VERIFICATO/NECESSARIO. Costruisce pagine reali; importa `ExercisesTab`.
- `ui/forms/ExercisesTab.ui` ? PARZIALMENTE VERIFICATO/PRESUMIBILMENTE NON UTILIZZATO dalla pagina runtime dopo il correttivo. Non eliminato (nessuna pulizia). Definiva i vecchi A/B; `ExercisesTab` non lo carica pi?.
- `ui/forms/*.ui`, `ui/ui_caricamento.py`, `ui/widgets.py`, `ui/disposizione_finestre.py`, `ui/anteprima_hover.py` ? VERIFICATO/NECESSARI in generale; `ExercisesTab` non usa pi? `carica_ui`/widget raccolta.
- `ui/classes_tab.py`, `ui/facilitation_dialog.py`, `ui/levels_position.py` ? PARZIALMENTE VERIFICATO/NECESSARI.

### Impaginazione/output
- `Impaginazione/generatore_pdf.py` ? VERIFICATO/NECESSARIO. Genera PDF verifiche/raccolte.
- `Impaginazione/layout_anteprima.py`, `layout_soluzioni.py`, `riepilogo_facilitati.py` ? PARZIALMENTE VERIFICATO.
- `motore_esercizi.py` ? VERIFICATO/NECESSARIO. Serializzazione/HTML raccolta; usato da services/UI.
- `motore_verifica.py` ? PARZIALMENTE VERIFICATO/NECESSARIO.

### StudioEspressioni (sorgente integrato)
- `generatore grafico librerie.py` ? VERIFICATO/PARZIALMENTE VERIFICATO/NECESSARIO. Monolite storico con logica/GUI StudioEspressioni. Modifica tecnica indispensabile: estratta GUI principale riusabile in `StudioEspressioniWidget(QWidget)`; `StudioEspressioniWindow(QMainWindow)` mantenuta come wrapper standalone per compatibilit? (`main()` invariato come comportamento). Aggiunto `imposta_cartella_librerie()` per puntare alla cartella librerie dell'app. Nessuna riscrittura algoritmica.
- `studio_espressioni.py` ? VERIFICATO/NECESSARIO (nuovo, integrazione). Wrapper che carica una sola volta il monolite e riespone API (`StudioEspressioniWidget`, `StudioEspressioniWindow`, ecc.) senza duplicare logica.
- Funzioni/comandi Studio preservati nel codice sorgente: normalizzazione MathML/`cdot`, generazione livello (`genera_livello_da_obiettivo`), modello `NodoTermine`, dialogo opzioni termine, click termine -> espansione (`_clic_su_termine`), rigenerazione/eliminazione sotto-livelli, ricostruzione espressione completa, pannello soluzioni/passaggi, pannello librerie VLIB (browse/carica lista/salva nuovo/aggiungi/modifica), rendering formula (QWebEngine con fallback QTextBrowser).

### Editor parametrico (ESCLUSO DAL MERGE)
- `editor_grafico_parametrico/*`, `editor_grafico/*` ? DA VERIFICARE/PRESUMIBILMENTE NON UTILIZZATO nel flusso principale attuale; esclusi dal merge per richiesta utente. Non eliminare.

### Test
- `tests/verifica_regressioni_istruzioni.py` ? VERIFICATO come presente; esecuzione BLOCCATA da fixture mancante (`Output/test_collaudo_v8_frazioni.html` assente in questa cartella). Non ? un errore introdotto dal merge.
- `tests/verifica_D2_disequazioni_fratte.py` ? VERIFICATO/ESEGUITO: PASS.

## Modifiche eseguite
- Creato questo documento tecnico.
- `studio_espressioni.py`: nuovo wrapper di integrazione che carica `generatore grafico librerie.py` come modulo e riespone le classi/funzioni Studio senza duplicazione.
- `generatore grafico librerie.py`: refactor minimo indispensabile per embedding GUI.
  - `StudioEspressioniWindow` rinominata/trasformata in `StudioEspressioniWidget(QWidget)` (stessa logica, stesso layout interno a tab: Lavagna/Soluzioni/Librerie & Salvataggio).
  - Aggiunti `QVBoxLayout` interno, `_cartella_librerie_default()`, `imposta_cartella_librerie()` per usare la cartella librerie reale dell'app.
  - Reintrodotta `StudioEspressioniWindow(QMainWindow)` come wrapper standalone che contiene `StudioEspressioniWidget` (compatibilit? con `main()`/avvio standalone).
- `ui/exercises_tab.py`: integrazione nella pagina esistente ?Genera esercizi?.
  - Import opzionale di `StudioEspressioniWidget`.
  - Aggiunta integrazione sotto lo splitter esistente (stessa pagina, nessuna nuova finestra/tab di navigazione app).
  - Collegamento cartella salvataggio Studio alla materia selezionata (`Dati/Librerie/<Materia>`).
  - Dopo `Salva modifiche` dello Studio: ricarica librerie in `V2Services` e aggiorna combo librerie della pagina; ricarica elenco `.vlib` nello Studio.
- Corretto documento: rimossa affermazione errata che il sorgente Studio dipenda direttamente da API `salva_libreria_vlib`/`normalizza_codice_python` di `Configurazione.librerie_vlib.py`. Verifica: `Configurazione/librerie_vlib.py` non contiene tali funzioni; il pannello Studio salva costruendo testo VLIB e scrivendo file.

## Verifiche eseguite
- `python verifichissimo.py --check` ? PASS. `dependencies: true`, `libraries: 5`, moduli importati OK (include `ui.exercises_tab`, `ui.main_window`).
- `python -c "from studio_espressioni import StudioEspressioniWidget, StudioEspressioniWindow; print('ok', StudioEspressioniWidget.__name__)"` ? PASS.
- Smoke GUI offscreen: `QT_QPA_PLATFORM=offscreen` + creazione `QApplication`, `V2Services`, `ExercisesTab` ? PASS (`ok True StudioEspressioniWidget`).
- Smoke compatibilit? VLB generato da Studio: costruzione blocco con `_blocco_esercizio_vlib`, parsing con `analizza_testo` reale, esecuzione con `EsecutoreLibrerieVlb.funzione(... )()` ? PASS (genera testo/soluzione/risultato).
- `python tests/verifica_D2_disequazioni_fratte.py` ? PASS (`36 casi, 134 controlli, 0 errori`).
- `python tests/verifica_regressioni_istruzioni.py` ? NON ESEGUITO COMPLETAMENTE: manca fixture `Output/test_collaudo_v8_frazioni.html` (FileNotFoundError). Da rieseguire in ambiente dove le fixture HTML di collaudo sono presenti.

## Problemi / decisioni aperte
- Test GUI manuale richiesto (non automatizzabile completamente qui): aprire app, andare in ?Genera esercizi?, verificare che la raccolta PDF funzioni ancora (aggiungi esercizio, genera PDF) e che lo Studio sotto funzioni (Genera Livello 1, click termine, opzioni/rigenera, Soluzioni, salva VLIB, libreria appare nel menu librerie dopo ricarica). Serve perch? il rendering MathML/QWebEngine e le interazioni mouse sono grafici.
- `ui/forms/ExercisesTab.ui` non ? stato toccato per minimizzare rischio regressioni/layout; integrazione fatta via codice. Se serve rifinitura grafica pura, va fatta in Designer.
- La cartella di salvataggio Studio ? allineata alla materia selezionata (`Dati/Librerie/<Materia>`). Le cartelle librerie esterne configurate non sono esposte nel pannello Studio (per non cambiare il comportamento storico del pannello); restano gestite dalla pagina Librerie/IA esistente.

## Intervento correttivo lavagna interattiva (2026-12-04)

### Cause verificate
- Le righe della lavagna venivano allungate dal layout verticale: una riga con contenuto alto circa 30 px occupava 138 px, perche' la `QLabel` interna e il widget riga non avevano altezza fissata. Questo spingeva in basso l'espressione completa e rendeva necessario scorrere.
- I prodotti erano visualizzati usando solo `NodoTermine.valore`: un prodotto `-3 * 2` appariva come `-6`. I fattori originali non erano presenti come pillole, quindi non erano selezionabili e mancava l'operatore di moltiplicazione.
- I testi degli operatori erano nello stesso scene layer delle pillole e potevano intercettare/oscurare il mouse; la larghezza della scena non era calcolata sui singoli token.

### Correzioni applicate (solo zona superiore interattiva)
- Aggiunti a `NodoTermine` i nodi dei fattori (`fattori`, `genitore`, `indice_fattore`) e i metodi `assicura_fattori()` / `sincronizza_antenati()`. Il modello matematico e `ricostruisci_espressione_completa()` non sono stati riscritti.
- La riga ora viene costruita con token: pillole per i numeri/fattori, `×` tra i fattori, `+` tra i termini positivi, parentesi per i gruppi generati dall'espansione di un fattore. Non viene mai sostituito il prodotto con il suo risultato.
- Ogni fattore e' una pillola cliccabile, inclusi i valori negativi (`-3`, `-2`). Il click apre lo stesso dialogo gia' esistente.
- Se si espande un fattore, il relativo dizionario nel prodotto viene sostituito da un gruppo equivalente; il valore totale resta invariato e l'espressione completa continua a usare il dizionario originale aggiornato.
- Altezza riga fissata (32 px senza riquadro, 38 px con riquadro), spaziatura verticale ridotta a 2 px, margini ridotti, righe allineate in alto; la vista non viene piu' allungata dal layout.
- Operatori e parentesi sono `QGraphicsSimpleTextItem` senza mouse e con z-order inferiore alle pillole; le pillole hanno z-order superiore. La scena viene dimensionata sulla larghezza reale dei token.
- La zona inferiore "Espressione generale completa" e il pannello Soluzioni NON sono stati modificati in questo intervento.

### Analisi "Selettore"
- `albero_selettori` contiene solo la radice "Espressioni" e i figli "Interi"/"Frazioni".
- L'unico effetto di `_on_albero_clic()` e' impostare `combo_tipo_avvio` su "interi" o "frazioni".
- `combo_tipo_avvio` e' gia' presente nel gruppo "Livello 1 (random)" e viene usato direttamente da `_genera_livello_1_random()`.
- Conclusione: il "Selettore" e' un duplicato del combo "Tipo"; non aggiunge stato, dati o azioni. La rimozione dalla UI e' sicura; l'oggetto puo' restare disponibile per compatibilita' ma non occupare spazio.
- Applicato: rimosso `albero_selettori` dal layout e nascosto (`hide()`); l'oggetto e il callback restano per compatibilita'. La colonna sinistra parte ora dal gruppo "Livello 1 (random)".
- Applicato: pulsante "Genera esercizio -> Salva" rinominato "Apri Librerie & Salvataggio" per descrivere l'azione reale (cambio tab, nessuna generazione/salvataggio).

### Classificazione controlli "Librerie & Salvataggio"
- NECESSARI: Nome, Descrizione, Livello, Modalita' svolgimento, Termini random, Prodotti random, Max den, Annidata, Mescola, Destinazione, Libreria, ID/Nome nuova libreria, Esercizio target, "Metti algoritmo random in memoria", lista memoria, "Rimuovi", "Salva modifiche", "Sfoglia...".
- DUPLICATO/AMBIGUO: il pulsante "Genera esercizio -> Salva" non genera ne' salva: apre soltanto la tab "Librerie & Salvataggio". Va rinominato per chiarire l'azione, senza rimuoverlo.
- NON VERIFICATO: l'uso reale del campo "Livello" con valori diversi da `livellobase` e la necessita' del pulsante "Sfoglia..." quando la libreria e' gia' elencata; restano invariati per non cambiare il flusso storico.
- Nessuna rimozione di controlli Librerie in questo intervento.
