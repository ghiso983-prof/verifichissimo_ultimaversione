# Resoconto finale — Editor grafico parametrico (10 punti)

Data: 29 novembre 2026. Progetto: `C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_v8\editor_grafico_parametrico`.

1. **Autonomia e sicurezza.** Il CAD 2D è stato realizzato in una cartella nuova, fuori dall'albero di Verifichissimo. Non sono stati toccati V7, le versioni storiche, le librerie di produzione/fisiche di collaudo, `Output`, `Temp`, cache, PDF o verifiche generate. Verifichissimo viene letto solo su richiesta esplicita dell'utente e mai modificato.

2. **Architettura a motore unico.** Il catena è `Documento` Python → `MotoreParametrico` → geometrie calcolate → SVG generato da `core/svg.py` → HTML contenitore → `QWebEngineView`. Non esiste un secondo motore grafico: l'SVG è prodotto una sola volta in Python e visualizzato tale e quale. JavaScript è usato solo per notificare selezioni a Python tramite QWebChannel; non calcola e non disegna.

3. **Cinque nativi completi.** Vettore, segmento, rettangolo, ellisse e sistema di riferimento sono creabili e modificabili. Ciascuno espone ancoraggi nominati (estremità, vertici, centri, fuochi, punte di frecce), parametri geometrici e stili. Il sistema di riferimento mantiene le due assi perpendicolari per ogni rotazione, con vincolo permanente registrato nel modello.

4. **Parametri condivisi e relazioni.** Le espressioni sono valutate con `ast` in un ambiente ristretto (nessuna esecuzione di codice arbitrario). Parametri come `angolo_normale = angolo_inclinazione - 90` collegano più oggetti: cambiando il valore comune, vettori, segmenti, rettangoli e assi si aggiornano insieme. Dipendenze circolari e nomi sconosciuti vengono segnalati, non risolti silenziosamente.

5. **Ancoraggi e collegamenti parametrici.** Gli ancoraggi sono selezionabili nell'anteprima; due selezioni creano un collegamento di coincidenza. Un parametro può anche essere un riferimento ad ancoraggio di un altro oggetto: se il blocco si sposta o viene ridimensionato, l'origine del vettore collegato segue il suo centro. I collegamenti sopravvivono a rotazioni e ridimensionamenti.

6. **Registro dei vincoli estensibile.** `core/vincoli.py` registra i tipi con una decoratore: coincidenza, parallelismo, perpendicolarità, allineamento, tangenza, uguale lunghezza, uguale angolo, distanza fissa, angolo fisso. Nuovi tipi si aggiungono senza riscrivere il motore; un vincolo non implementato produce un avviso esplicito e nessuna modifica invisibile.

7. **Composti e conversioni verificabili.** Duplicazione con rimappatura di ID, raggruppamento con componenti e masse per componente. Le conversioni nativo → generato conservano il tipo geometrico interno; generato → nativo avviene solo se la conversione è esatta, altrimenti viene rifiutata con motivazione. Nel test 12 la conversione inversa conserva geometria, ancoraggi, vincoli e collegamenti; lo svolgimento di un composto restituisce due nativi.

8. **JSON strutturato e provenienza.** Documenti e librerie vengono salvati come JSON completo di oggetti, parametri, componenti, collegamenti, vincoli, stili e metadati di provenienza. `verifica_ricostruzione()` controlla che ID e riferimenti siano ricostruibili. Dopo il ricaricamento l'SVG viene generato di nuovo dal modello: il test 10 verifica la validità XML e la presenza di linee, ellissi, poligoni e cerchi attesi.

9. **Importazione reale e inventario.** Scansione in sola lettura di 6.696 file candidati e 909 funzioni Python trovate con `ast`. Importati 5 oggetti parametrici da V8 (`piano_inclinato`, `vettore_componenti`, `freccia_da_centro`, `cartesio.vettore`, `svg.freccia`), ciascuno con percorso, funzione, righe e modalità di lettura. Esclusi output generati, collaudi, backup, PDF e vecchio editor. Dettagli in `Documentazione/inventario_oggetti.md`.

10. **Interfaccia e collaudo.** UI PySide6 in italiano con stile Fusion, libreria Nativi/Generati a sinistra, anteprima centrale, proprietà/parametri/collegamenti a destra, aggiornamento automatico con timer da 80 ms, annulla/ripristina e menu Modifica. Smoke test in modalità offscreen: finestra `Editor grafico parametrico — Verifichissimo`, 5 oggetti iniziali, 5 generati in libreria, `window.v8cad = object` e 44 elementi SVG con ancoraggi nell'anteprima. **I 14 test obbligatori sono stati eseguiti con `unittest`: `Ran 14 tests`, `OK`.** Command: `python -B -m unittest discover -s tests -p "test_*.py" -v`.

## Limiti dichiarati

- Trascinamento interattivo degli ancoraggi non ancora implementato: i collegamenti si creano selezionando due ancoraggi.
- La carrucola con arco avvolto non è ancora un nativo; le intersezioni e le tangenze necessarie sono già calcolate dal motore.
- La tangenza sull'ellisse usa il semiasse minore come approssimazione dichiarata; sulla circonferenza è esatta.
- Distribuzioni di massa non uniformi non ancora implementate.
- Figure specialistiche censite ma non importate come oggetti iniziali: studio del segno, retta numerica, piano cartesiano, diagramma corpo libero.
- I messaggi GLES3 di QtWebEngine in modalità offscreen sono diagnostici dell'ambiente senza GPU; il rendering SVG e il ponte QWebChannel funzionano, come verificato dal test 14 e dallo smoke test.
