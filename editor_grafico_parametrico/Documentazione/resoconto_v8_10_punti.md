# Resoconto V8 in 10 punti (riepilogo del lavoro già consegnato)

Il resoconto analitico completo è `C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_v8\tests\risultati\rapporto_finale_v8.md`. Il presente file è solo un riepilogo in 10 punti, scritto nel nuovo progetto: **non modifica Verifichissimo**.

1. **Ambito.** Tutto il lavoro V8 è stato eseguito nella sola cartella `verifichissimo_v8`. V7, le altre versioni, il motore fisico e le librerie fisiche di collaudo non sono stati modificati.

2. **Copie di sicurezza.** Prima delle modifiche sono state create `Configurazione/Backup/generatore_ricorsivo_studio_segni_20261129`, `Configurazione/Backup/revisione_matematica_20261129` e, per la GUI, `Configurazione/Backup/anteprima_finestra_20261129`.

3. **Generatore sull'AST esistente.** Sono stati aggiunti a `Motore/espressioni.py` i metodi `testo_compatto()`, `da_valore()`, `genera_somma()`, `genera_prodotto()` e `genera_livelli()`, usando i nodi e gli strumenti già presenti nel progetto. Non è stato introdotto un generatore parallelo.

4. **Somme esatte.** Il numero di termini e i valori sono scelti entro limiti configurabili; l'ultimo residuo viene verificato esattamente. `_intervallo_termini()` scarta a priori le configurazioni impossibili (`|obiettivo| > termini × limite`) invece di entrare in cicli inutili.

5. **Prodotti esatti.** Ricerca tra divisori ammessi, gestione esplicita di segno, zero, ±1, numeri primi, composti e potenze perfette. Le richieste senza scomposizione ammissibile vengono segnalate come impossibilità controllata, non come errore o risultato approssimato.

6. **Livelli ricorsivi verificati.** Il livello 1 è sempre una somma, il livello 2 introduce i prodotti, dal livello 3 la scelta del nodo e dell'algoritmo è casuale con seed riproducibile. Ogni sostituzione conserva lo stesso valore esatto (`Fraction`/interi) e l'intera espressione viene rivalutata a ogni livello.

7. **Collaudo del generatore.** **30.000 generazioni** (10.000 somme, 10.000 prodotti, 10.000 ricorsive), limiti M = 5/9/20, livelli fino a 8, **0 errori**, 16,72 s; 2.735 prodotti impossibili gestiti correttamente. Rapporto JSON con 33 campioni e seed; HTML/PDF di collaudo prodotti.

8. **Famiglie e verifica indipendente.** `colaudo_famiglie_v8.py`: **1.000 casi**, **15.507 controlli MathML OK**, **2.160 tabelle del segno in SVG**, PDF generati e validi. Verifica indipendente su 690 esercizi in 6 HTML: **0 errori** e conteggi coerenti per segno negativo/nullo/positivo. `verifica_studio_segni_v8.py`, `verifica_mcm_v8.py`, `verifica_classificazione_v8.py` e `verifica_correzioni_v8.py` superati.

9. **Grafica del segno.** Tabella compatta con simboli `+`/`−` a 18 px in grassetto e colori ad alto contrasto; nuovo `diagramma_segno()` che legge gli stessi dati di `StudioSegno` (nessuna seconda valutazione della funzione). Rimosso il CSS globale che forzava `font-size:12px` e corretti i casi di intervallo, fattore comune e simboli sovrapposti. 18 casi, 619 controlli, 0 errori; verifica anteprima GUI `OK (71 controlli)`.

10. **Regressioni e limiti.** `colaudo_completo_v8.py` e `verifichissimo_v8.py --check` eseguiti con esito OK; script diagnostici temporanei rimossi. Restano per costruzione le scomposizioni prodotto impossibili e le radici non razionali segnalate come parziali; la rasterizzazione PDF non rende il testo SVG selezionabile. La verifica GUI è stata fatta con Qt offscreen, quindi il comportamento visivo finale resta confermabile avviando l'app sul desktop.
