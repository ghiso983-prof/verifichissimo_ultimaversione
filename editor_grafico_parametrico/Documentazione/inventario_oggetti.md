# Inventario degli oggetti grafici individuati in Verifichissimo

Analisi eseguita in sola lettura su `C:\Users\ghiso\OneDrive\Documents\verifichissimo`.
Nessun file originale è stato modificato, spostato, rinominato o cancellato; nessun
modulo Python del progetto originale è stato importato o eseguito.

## Criteri applicati

- Sorgenti idonee: codice sorgente nelle cartelle `verifichissimo_v8\Grafica` e
  `verifichissimo_v7\Grafica`, più i generatori sorgente realmente presenti.
- Fonti escluse: `Output`, `Temp`, `risultati`, `Backup`, `checkpoint_*`,
  `.venv`, PDF, log, HTML generati, verifiche e collaudi, editor QGraphics storico.
- Le funzioni Python sono state lette con `ast`, non eseguite.
- Ogni oggetto importato conserva `percorso`, `elemento`, `righe` e modalità di lettura.

## Risultato della ricerca

- File con estensione `.svg`: **0**.
- SVGInline generati dinamicamente: presenti in molte pagine HTML di output;
  sono risultati rigenerabili e quindi **non usati come sorgente**.
- Motore grafico più completo: `verifichissimo_v8\Grafica`.
- Baseline storica: `verifichissimo_v7\Grafica`, sottoinsieme della versione 8.

| Oggetto / famiglia | Provenienza reale | Parametrizzabile | Stato nel nuovo editor |
|---|---|---|---|
| Primitive SVG (`linea`, `freccia`, `rettangolo`, `cerchio`, `poligono`, `testo`) | `verifichissimo_v8\Grafica\svg.py`, classi `SVG` e metodi L37-168 | Sì | Recuperate come concetto; il nuovo editor usa le proprie primitive native dal modello Python |
| Vettore cartesiano | `verifichissimo_v8\Grafica\cartesio.py`, `vettore()` L350 | Sì | **Importato** come oggetto generato parametrico |
| Freccia generica | `verifichissimo_v8\Grafica\svg.py`, `freccia()` L139 | Sì | **Importato** come oggetto generato parametrico |
| Freccia dal centro di un corpo | `verifichissimo_v8\Grafica\fisica.py`, `freccia_da_centro()` L11 | Sì | **Importato** come oggetto generato parametrico |
| Vettore con componenti | `verifichissimo_v8\Grafica\fisica.py`, `vettore_componenti()` L101 | Sì | **Importato** come oggetto generato parametrico |
| Piano inclinato con blocco, peso, normale, componente parallela e assi | `verifichissimo_v8\Grafica\fisica.py`, `piano_inclinato()` L122 | Sì | **Importato** come composto parametrico: angolo, massa e vettori collegati |
| Diagramma corpo libero | `verifichissimo_v8\Grafica\fisica.py`, `diagramma_corpo_libero()` L46 | Parziale | Individuato; non importato automaticamente perché la scena dipende da liste di corpi/forze non deducibili in modo univoco dalla firma |
| Asse del moto | `verifichissimo_v8\Grafica\fisica.py`, `asse_moto()` L191 | Parziale | Individuato; non importato automaticamente perché richiede una sequenza di posizioni |
| Retta numerica e intervalli | `verifichissimo_v8\Grafica\retta.py`, `retta_numerica()` L75 | Sì | Individuata; specializzazione didattica non inclusa nella libreria iniziale |
| Studio del segno / tabella / diagramma | `verifichissimo_v8\Grafica\studio_segno.py` L131/L195 e `tabella_segni.py` L66 | Sì | Individuate; specializzazioni didattiche non incluse nella libreria iniziale |
| Piano cartesiano, rette, parabole, funzioni | `verifichissimo_v8\Grafica\cartesio.py` L69-L385 | Sì | Individuati; non importati automaticamente perché richiedono espressioni e finestre di dominio |
| Figure esercizio/soluzione con seed | `verifichissimo_v8\Grafica\figure.py`, `Figura` L63 | Sì | Individuate; il seed resta una futura estensione |
| Scene di collaudo fisico (carrucola, Atwood, tavolo, ascensore) | `verifichissimo_v8\metodi\collaudo_v8_fisica.py` | Parziale | **Escluse**: codice di collaudo, non libreria di produzione |
| Vecchio editor QGraphics | `verifichissimo_v3 - editor grafico\...` | No | **Escluso**: UI storica, non libreria geometrica riutilizzabile |
| SVG inline in HTML generati | `verifichissimo_v7\Output\*.html`, `verifichissimo_v8\Output\*.html`, `tests\risultati\*.html` | No | **Esclusi**: risultati rigenerabili |
| Icone data-URI nei QSS | `stile_moderno.qss` delle varie versioni | No | **Escluse**: icone di interfaccia, non geometria |

## Oggetti effettivamente importati

La funzione `core.importatori.importa_da_verifichissimo()` produce:

1. `Piano inclinato con blocco e vettori (importato)` — composto di 6 componenti,
   proveniente da `piano_inclinato()`; parametri condivisi
   `angolo_inclinazione`, `angolo_normale`, `angolo_parallelo`, `angolo_peso`.
2. `Vettore con componenti (importato)` — da `vettore_componenti()`.
3. `Freccia dal centro (importata)` — da `freccia_da_centro()`.
4. `Vettore cartesiano (importato)` — da `cartesio.vettore()`.
5. `Freccia (importata)` — da `svg.freccia()`.

Tutti sono nella categoria **Generati** e sono parametrico-riutilizzabili.
Nessun oggetto è stato importato come statico: non esistono file `.svg`
sorgente idonei e gli SVG negli HTML sono output generati, esclusi per regola.
Il supporto agli oggetti statici resta disponibile per importazioni future di
SVG non convertibili.

## Provenienza e sicurezza

Esempio di metadati conservati in ogni oggetto importato:

```json
{
  "sorgente": "Verifichissimo",
  "percorso": "C:\\Users\\ghiso\\OneDrive\\Documents\\verifichissimo\\verifichissimo_v8\\Grafica\\fisica.py",
  "elemento": "piano_inclinato",
  "righe": "122",
  "modalita": "lettura sola; modulo non eseguito",
  "adattamento": "composto parametrico da piano_inclinato()"
}
```
