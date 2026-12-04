# Editor grafico parametrico per Verifichissimo

Piccolo CAD 2D desktop, indipendente da Verifichissimo. Il modello geometrico,
i parametri, le trasformazioni, i collegamenti e i vincoli sono calcolati in
Python; l'SVG è una proiezione generata dal modello e viene incorporato in HTML
per l'anteprima QtWebEngine. Non esiste un secondo motore di disegno.

## Avvio

Ambiente verificato: Python 3.12.0, PySide6 6.12.0 con QtWebEngine.

```powershell
cd "C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_v8\editor_grafico_parametrico"
& "C:\Users\ghiso\AppData\Local\Programs\Python\Python312\python.exe" editor_grafico_parametrico.py
```

L'applicazione non richiede che Verifichissimo sia installato o avviato.

## Test

```powershell
cd "C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_v8\editor_grafico_parametrico"
& "C:\Users\ghiso\AppData\Local\Programs\Python\Python312\python.exe" -B -m unittest discover -s tests -p "test_*.py" -v
```

La suite contiene i 14 test obbligatori (incluso un controllo di rendering
reale in `QWebEngineView`). Non richiede `pytest`.

## Struttura

```text
editor_grafico_parametrico/
├── editor_grafico_parametrico.py   # entrypoint
├── core/
│   ├── geometria.py                # punti, rotazioni, intersezioni, tangenze
│   ├── modello.py                  # Documento, Oggetto, Parametro, collegamenti, vincoli
│   ├── primitive.py                # cinque nativi + calcolo geometrie
│   ├── parametri.py                # valutatore sicuro delle espressioni (ast)
│   ├── vincoli.py                  # registro estensibile dei vincoli
│   ├── motore.py                   # risoluzione, collegamenti, trasformazioni
│   ├── serializzazione.py          # JSON documenti e librerie
│   ├── svg.py                      # unico generatore SVG/HTML
│   ├── composti.py                 # raggruppamento e conversioni
│   └── importatori.py              # lettura sicura di Verifichissimo
├── ui/
│   ├── finestra.py                 # finestra principale e anteprima
│   ├── proprieta.py                # proprietà e parametri condivisi
│   ├── ponte.py                    # QWebChannel per selezioni
│   └── cronologia.py               # annulla/ripristina
├── Dati/libreria_generati.json     # cinque oggetti importati dalla libreria V8
├── Documentazione/                 # inventario e resoconti
└── tests/test_editor_parametrico.py
```

## Uso essenziale

- **Libreria a sinistra**: doppio clic su un nativo per aggiungerlo; doppio clic
  su un generato per aggiungerne una copia.
- **Anteprima centrale**: clic su un oggetto per selezionarlo; clic su un
  ancoraggio (cerchio blu) per avviare/collegare un collegamento.
- **Proprietà a destra**: valori, punto di rotazione, parametri condivisi.
  Fare doppio clic su un parametro condiviso per cambiare valore o espressione.
- **Collegamenti e vincoli**: elenco degli elementi dell'oggetto selezionato;
  "Aggiungi vincolo" usa il registro estensibile dei tipi supportati.
- **Menu Modifica**: duplica, raggruppa, converti, salva nella libreria,
  importa da Verifichissimo.
- **Barra strumenti**: Nuovo, Apri, Salva, Esporta HTML, Annulla, Ripristina.
  I file JSON conservano tutti i dati strutturati; l'SVG viene rigenerato.

## Architettura

1. `Documento` → parametri e oggetti con ID univoco, geometria concettuale,
   parametri, ancoraggi, vincoli, collegamenti, provenienza e componenti.
2. `MotoreParametrico` → valuta espressioni con `ast`, risolve riferimenti a
   parametri/ancoraggi, applica collegamenti e vincoli, ricalcola geometrie.
3. `svg.py` → converte le geometrie calcolate in SVG inline e lo inserisce in un
   HTML contenitore. Lo stesso HTML viene usato dall'anteprima.
4. JavaScript è presente solo per notificare a Python selezioni di oggetti e
   ancoraggi tramite QWebChannel: non calcola e non disegna nulla.

## Limiti della prima versione

- Non è ancora presente il trascinamento interattivo degli ancoraggi: i
  collegamenti si creano selezionando due ancoraggi nell'anteprima.
- La carrucola con arco avvolto è prevista dall'architettura (punti di tangenza
  e intersezioni sono già calcolati dal motore) ma non è ancora un nativo.
- La tangenza sull'ellisse usa il semiasse minore come approssimazione
  esplicita e segnalata; per la circonferenza è esatta.
- Le distribuzioni di massa non uniformi non sono ancora implementate; i
  composti usano masse per componente.
- L'importazione da Verifichissimo è su richiesta e usa solo sorgenti sicure;
  gli HTML generati di output non vengono importati automaticamente.
- Alcune figure specialistiche (studio del segno, rette numeriche, piani
  cartesiani, diagramma corpo libero) sono state censite ma non importate come
  oggetti parametrici iniziali.
