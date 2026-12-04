# Collaudo finale — Editor grafico parametrico

Data: 29 novembre 2026. Python 3.12.0, PySide6 6.12.0, piattaforma Qt `offscreen` per i test automatici.

Comando eseguito dalla radice del progetto:

```powershell
$env:PYTHONIOENCODING='utf-8'
python -B -m unittest discover -s tests -p "test_*.py" -v
```

Risultato: **`Ran 14 tests in 2.138s` — `OK`**.

| # | Test | Verifica | Esito |
|---|---|---|---|
| 1 | `test_01_creazione_e_modifica_cinque_nativi` | Cinque nativi, parametri, ancoraggi, frecce, vincolo di perpendicolarità | OK |
| 2 | `test_02_modifica_parametri_geometrici` | Lunghezza, angolo, semissi e origine modificabili | OK |
| 3 | `test_03_rotazione_e_ridimensionamento` | Rotazione attorno a `v1`, diagonale conservata, ellisse ruotata | OK |
| 4 | `test_04_perpendicolarita_sistema_riferimento` | Prodotto scalare nullo su cinque angoli diversi | OK |
| 5 | `test_05_condivisione_parametri` | Parametri condivisi ed espressioni applicati a quattro oggetti | OK |
| 6 | `test_06_aggiornamento_automatico_collegati` | Origine vettore segue centro del blocco | OK |
| 7 | `test_07_collegamento_ancoraggi` | Collegamento fra due ancoraggi | OK |
| 8 | `test_08_collegamenti_durante_trasformazioni` | Collegamento preservato dopo modifica e rotazione | OK |
| 9 | `test_09_salvataggio_e_ricaricamento_json` | JSON identico dopo ricaricamento, provenienza e vincoli conservati | OK |
| 10 | `test_10_rigenerazione_svg_da_json` | SVG XML valido, forme attese e assenza di `<canvas>` | OK |
| 11 | `test_11_conversione_nativo_generato` | Geometria, ancoraggi, vincoli e collegamenti conservati | OK |
| 12 | `test_12_conversione_generato_nativo` | Conversione esatta, rifiuto esplicito, svolgimento composto | OK |
| 13 | `test_13_importazione_da_verifichissimo` | 6.696 candidati, oggetti reali con provenienza V8, geometrie risolte | OK |
| 14 | `test_14_visualizzazione_html` | SVG in HTML e rendering reale in `QWebEngineView` | OK |

Smoke test aggiuntivo dell'interfaccia reale (offscreen):

- finestra: `Editor grafico parametrico — Verifichissimo`;
- 5 oggetti nel disegno iniziale, 5 generati in libreria;
- parametri condivisi iniziali: `angolo_inclinazione`, `angolo_normale`;
- ponte: `typeof window.v8cad = object`, 44 elementi SVG selezionabili nell'anteprima.

I messaggi `Failed to create GLES3 context` emessi da Chromium in modalità offscreen sono diagnostici dell'assenza di GPU; non hanno impedito il rendering né i controlli.
