"""Test obbligatori 1-14 dell'editor grafico parametrico.

Esecuzione::

    python -m unittest discover -s tests -v

Non viene usato pytest: la suite è basata solo su ``unittest``.
"""

from __future__ import annotations

import math
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")

from core.composti import (  # noqa: E402
    converti_generato_nativo, converti_nativo_generato, raggruppa,
)
from core.geometria import Punto, punto_polare  # noqa: E402
from core.importatori import importa_da_verifichissimo  # noqa: E402
from core.modello import (  # noqa: E402
    Collegamento, Documento, Oggetto, Parametro, Riferimento, Vincolo, nuovo_id,
    riferimento_ancoraggio, riferimento_parametro,
)
from core.motore import MotoreParametrico  # noqa: E402
from core.primitive import (  # noqa: E402
    FABBRICHE_NATIVE, nuovo_ellisse, nuovo_rettangolo, nuovo_segmento,
    nuovo_sistema_riferimento, nuovo_vettore,
)
from core.serializzazione import (  # noqa: E402
    carica_documento, salva_documento, verifica_ricostruzione,
)

VERIFICHISSIMO = Path(
    r"C:\Users\ghiso\OneDrive\Documents\verifichissimo")


def aggiorna(documento: Documento):
    motore = MotoreParametrico(documento)
    report = motore.aggiorna()
    return motore, report


def vicino(a: float, b: float, tolleranza: float = 1e-6) -> bool:
    return math.isclose(float(a), float(b), abs_tol=tolleranza, rel_tol=1e-9)


def punto_vicino(a: Punto, b: Punto, tolleranza: float = 1e-6) -> bool:
    return a.distanza(b) <= tolleranza


def prodotto_scalare(a: Punto, b: Punto) -> float:
    return a.x * b.x + a.y * b.y


def documento_base() -> tuple[Documento, Oggetto, Oggetto]:
    documento = Documento("Collaudo")
    rettangolo = nuovo_rettangolo(Punto(100.0, 100.0), 80.0, 50.0, 0.0, "Blocco")
    vettore = nuovo_vettore(Punto(10.0, 10.0), 60.0, 0.0, "Vettore")
    documento.oggetti = [rettangolo, vettore]
    return documento, rettangolo, vettore


class TestEditorParametrico(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. Cinque oggetti nativi
    # ------------------------------------------------------------------
    def test_01_creazione_e_modifica_cinque_nativi(self) -> None:
        self.assertEqual(
            set(FABBRICHE_NATIVE),
            {"vettore", "segmento", "rettangolo", "ellisse", "sistema_riferimento"},
        )
        documento = Documento("Nativi")
        vettore = nuovo_vettore(Punto(10.0, 20.0), 60.0, 0.0, "V")
        segmento = nuovo_segmento(Punto(80.0, 20.0), 60.0, 0.0, "S")
        rettangolo = nuovo_rettangolo(Punto(180.0, 80.0), 100.0, 60.0, 0.0, "R")
        ellisse = nuovo_ellisse(Punto(300.0, 80.0), 60.0, 40.0, 0.0, "E")
        assi = nuovo_sistema_riferimento(Punto(400.0, 120.0), 90.0, 70.0, 0.0, "A")
        documento.oggetti = [vettore, segmento, rettangolo, ellisse, assi]

        vettore.parametri.update({
            "origine": Punto(15.0, 25.0), "lunghezza": 80.0, "angolo": 30.0,
        })
        segmento.parametri.update({
            "origine": Punto(80.0, 20.0), "lunghezza": 100.0, "angolo": 45.0,
        })
        rettangolo.parametri.update({
            "centro": Punto(180.0, 80.0), "larghezza": 120.0,
            "altezza": 70.0, "rotazione": 20.0,
        })
        ellisse.parametri.update({
            "centro": Punto(300.0, 80.0), "semiasse_x": 70.0,
            "semiasse_y": 30.0, "rotazione": 15.0,
        })
        assi.parametri.update({
            "origine": Punto(400.0, 120.0), "lunghezza_asse_x": 110.0,
            "lunghezza_asse_y": 75.0, "angolo": 10.0,
        })

        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        self.assertEqual(len(motore.geometrie), 5)

        gv = motore.geometrie[vettore.id]
        self.assertTrue(punto_vicino(gv.ancoraggi["fine"],
                                     punto_polare(Punto(15.0, 25.0), 80.0, 30.0)))
        self.assertIn("punta", gv.ancoraggi)
        self.assertTrue(punto_vicino(gv.proprieta["punta"][1], gv.ancoraggi["fine"]))

        gs = motore.geometrie[segmento.id]
        self.assertFalse(gs.proprieta["freccia"])
        self.assertIn("estremita_1", gs.ancoraggi)
        self.assertIn("estremita_2", gs.ancoraggi)
        self.assertIn("punto_medio", gs.ancoraggi)
        self.assertTrue(vicino(gs.proprieta["lunghezza"], 100.0))

        gr = motore.geometrie[rettangolo.id]
        self.assertEqual(len([gr.ancoraggi[f"v{i}"] for i in range(1, 5)]), 4)
        self.assertTrue(all(f"l{i}" in gr.ancoraggi for i in range(1, 5)))
        self.assertIn("centro", gr.ancoraggi)

        ge = motore.geometrie[ellisse.id]
        for nome in ("centro", "asse_x_pos", "asse_x_neg", "asse_y_pos",
                     "asse_y_neg", "fuoco1", "fuoco2"):
            self.assertIn(nome, ge.ancoraggi)
        self.assertTrue(vicino(ge.proprieta["semiasse_x"], 70.0))

        ga = motore.geometrie[assi.id]
        self.assertEqual(sum(1 for f in ga.forme if f.get("classe") == "asse-x"), 1)
        self.assertEqual(sum(1 for f in ga.forme if f.get("classe") == "asse-y"), 1)
        self.assertEqual(sum(1 for f in ga.forme if f.get("tipo") == "testo"), 2)
        self.assertTrue(ga.proprieta["perpendicolare"])
        self.assertEqual(len(assi.vincoli), 1)
        self.assertEqual(assi.vincoli[0].tipo, "perpendicolarita")

    # ------------------------------------------------------------------
    # 2. Modifica dei parametri geometrici
    # ------------------------------------------------------------------
    def test_02_modifica_parametri_geometrici(self) -> None:
        documento = Documento("Parametri")
        vettore = nuovo_vettore(Punto(0.0, 0.0), 50.0, 0.0)
        rettangolo = nuovo_rettangolo(Punto(100.0, 0.0), 80.0, 40.0)
        ellisse = nuovo_ellisse(Punto(200.0, 0.0), 50.0, 30.0)
        documento.oggetti = [vettore, rettangolo, ellisse]
        motore, _ = aggiorna(documento)

        motore.imposta_lunghezza(vettore.id, 125.0)
        motore.imposta_angolo(vettore.id, 60.0)
        vettore.parametri["origine"] = Punto(5.0, 7.0)
        motore.imposta_lunghezza(rettangolo.id, 140.0)
        ellisse.parametri["semiasse_x"] = 90.0
        ellisse.parametri["semiasse_y"] = 20.0
        motore.aggiorna()

        gv = motore.geometrie[vettore.id]
        self.assertTrue(punto_vicino(gv.ancoraggi["fine"],
                                     punto_polare(Punto(5.0, 7.0), 125.0, 60.0)))
        self.assertTrue(vicino(motore.lunghezza_oggetto(vettore.id), 125.0))
        self.assertTrue(vicino(motore.geometrie[rettangolo.id].proprieta["larghezza"], 140.0))
        ge = motore.geometrie[ellisse.id]
        self.assertTrue(vicino(ge.proprieta["semiasse_x"], 90.0))
        self.assertTrue(vicino(ge.proprieta["semiasse_y"], 20.0))

    # ------------------------------------------------------------------
    # 3. Rotazione e ridimensionamento
    # ------------------------------------------------------------------
    def test_03_rotazione_e_ridimensionamento(self) -> None:
        documento = Documento("Trasformazioni")
        rettangolo = nuovo_rettangolo(Punto(100.0, 100.0), 100.0, 60.0)
        rettangolo.punto_rotazione = "v1"
        ellisse = nuovo_ellisse(Punto(300.0, 100.0), 60.0, 40.0)
        documento.oggetti = [rettangolo, ellisse]
        motore, _ = aggiorna(documento)
        v1_iniziale = motore.geometrie[rettangolo.id].ancoraggi["v1"]
        diagonale_iniziale = (motore.geometrie[rettangolo.id]
                              .ancoraggi["v1"].distanza(
                                  motore.geometrie[rettangolo.id].ancoraggi["v3"]))

        motore.imposta_angolo(rettangolo.id, 35.0)
        motore.aggiorna()
        gr = motore.geometrie[rettangolo.id]
        self.assertTrue(punto_vicino(gr.ancoraggi["v1"], v1_iniziale))
        diagonale_ruotata = gr.ancoraggi["v1"].distanza(gr.ancoraggi["v3"])
        self.assertTrue(vicino(diagonale_ruotata, diagonale_iniziale))

        motore.imposta_lunghezza(rettangolo.id, 150.0)
        motore.aggiorna()
        self.assertTrue(vicino(motore.geometrie[rettangolo.id]
                               .proprieta["larghezza"], 150.0))

        ellisse.parametri["rotazione"] = 40.0
        motore.aggiorna()
        ge = motore.geometrie[ellisse.id]
        asse_atteso = punto_polare(Punto(300.0, 100.0), 60.0, 40.0)
        self.assertTrue(punto_vicino(ge.ancoraggi["asse_x_pos"], asse_atteso))

    # ------------------------------------------------------------------
    # 4. Perpendicolarità permanente
    # ------------------------------------------------------------------
    def test_04_perpendicolarita_sistema_riferimento(self) -> None:
        documento = Documento("Perpendicolarità")
        assi = nuovo_sistema_riferimento(Punto(20.0, 30.0), 100.0, 80.0, 0.0)
        documento.oggetti = [assi]
        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        for angolo in (0.0, 37.0, 123.0, -50.0, 359.0):
            assi.parametri["angolo"] = angolo
            motore.aggiorna()
            g = motore.geometrie[assi.id]
            origine = g.proprieta["origine"]
            vx = g.proprieta["fine_x"] - origine
            vy = g.proprieta["fine_y"] - origine
            self.assertTrue(vicino(prodotto_scalare(vx, vy), 0.0, 1e-6))
            differenza = (g.proprieta["angolo_asse_y"] -
                          g.proprieta["angolo"]) % 360.0
            self.assertTrue(vicino(differenza, 90.0))

    # ------------------------------------------------------------------
    # 5. Parametri condivisi e relazioni
    # ------------------------------------------------------------------
    def test_05_condivisione_parametri(self) -> None:
        documento = Documento("Parametri condivisi")
        documento.aggiungi_parametro("angolo_inclinazione", 20.0)
        documento.aggiungi_parametro("angolo_normale",
                                     espressione="angolo_inclinazione + 90")
        documento.aggiungi_parametro("lunghezza_segmento", 60.0)
        documento.aggiungi_parametro("lunghezza_vettore",
                                     espressione="2 * lunghezza_segmento")

        vettore = nuovo_vettore(Punto(0.0, 0.0), 50.0, 0.0)
        segmento = nuovo_segmento(Punto(120.0, 0.0), 50.0, 0.0)
        rettangolo = nuovo_rettangolo(Punto(240.0, 50.0), 80.0, 50.0)
        assi = nuovo_sistema_riferimento(Punto(350.0, 100.0), 80.0, 60.0)
        documento.oggetti = [vettore, segmento, rettangolo, assi]

        for oggetto, chiave in ((vettore, "angolo"), (segmento, "angolo"),
                                (rettangolo, "rotazione")):
            oggetto.parametri[chiave] = riferimento_parametro("angolo_inclinazione")
        assi.parametri["angolo"] = riferimento_parametro("angolo_normale")
        vettore.parametri["lunghezza"] = riferimento_parametro("lunghezza_vettore")
        segmento.parametri["lunghezza"] = riferimento_parametro("lunghezza_segmento")

        motore, _ = aggiorna(documento)
        self.assertTrue(vicino(motore.parametri["angolo_normale"], 110.0))
        self.assertTrue(vicino(motore.parametri["lunghezza_vettore"], 120.0))
        self.assertTrue(vicino(motore.angolo_oggetto(vettore.id), 20.0))
        self.assertTrue(vicino(motore.angolo_oggetto(assi.id), 110.0))

        documento.parametri["angolo_inclinazione"].valore = 55.0
        documento.parametri["lunghezza_segmento"].valore = 80.0
        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        for oggetto in (vettore, segmento, rettangolo):
            self.assertTrue(vicino(motore.angolo_oggetto(oggetto.id), 55.0))
        self.assertTrue(vicino(motore.angolo_oggetto(assi.id), 145.0))
        self.assertTrue(vicino(motore.lunghezza_oggetto(segmento.id), 80.0))
        self.assertTrue(vicino(motore.lunghezza_oggetto(vettore.id), 160.0))

    # ------------------------------------------------------------------
    # 6. Aggiornamento automatico degli oggetti collegati
    # ------------------------------------------------------------------
    def test_06_aggiornamento_automatico_collegati(self) -> None:
        documento = Documento("Collegamento parametrico")
        blocco = nuovo_rettangolo(Punto(100.0, 100.0), 80.0, 50.0, 0.0, "Blocco")
        vettore = nuovo_vettore(Punto(100.0, 100.0), 70.0, 90.0, "Vettore")
        vettore.parametri["origine"] = riferimento_ancoraggio(blocco.id, "centro")
        documento.oggetti = [blocco, vettore]

        motore, _ = aggiorna(documento)
        self.assertTrue(punto_vicino(motore.geometrie[vettore.id].ancoraggi["origine"],
                                     Punto(100.0, 100.0)))
        blocco.parametri["centro"] = Punto(260.0, 175.0)
        blocco.parametri["larghezza"] = 140.0
        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        self.assertTrue(punto_vicino(motore.geometrie[vettore.id].ancoraggi["origine"],
                                     Punto(260.0, 175.0)))

    # ------------------------------------------------------------------
    # 7. Collegamento tra punti di ancoraggio
    # ------------------------------------------------------------------
    def test_07_collegamento_ancoraggi(self) -> None:
        documento = Documento("Ancoraggi")
        vettore = nuovo_vettore(Punto(10.0, 10.0), 60.0, 0.0, "Vettore")
        segmento = nuovo_segmento(Punto(200.0, 100.0), 30.0, 0.0, "Segmento")
        vettore.collegamenti.append(Collegamento(
            Riferimento(vettore.id, "origine"),
            Riferimento(segmento.id, "estremita_2"),
        ))
        documento.oggetti = [vettore, segmento]
        motore, report = aggiorna(documento)
        fine = motore.geometrie[segmento.id].ancoraggi["estremita_2"]
        origine = motore.geometrie[vettore.id].ancoraggi["origine"]
        self.assertTrue(punto_vicino(origine, fine))
        self.assertTrue(any("collegamento" in m for m in report.modifiche))
        self.assertEqual(len(documento.tutti_collegamenti()), 1)

    # ------------------------------------------------------------------
    # 8. Collegamenti mantenuti durante le trasformazioni
    # ------------------------------------------------------------------
    def test_08_collegamenti_durante_trasformazioni(self) -> None:
        documento = Documento("Trasformazioni collegate")
        vettore = nuovo_vettore(Punto(10.0, 10.0), 60.0, 0.0, "Vettore")
        segmento = nuovo_segmento(Punto(200.0, 100.0), 30.0, 0.0, "Segmento")
        segmento.parametri["modalita"] = "estremita"
        vettore.collegamenti.append(Collegamento(
            Riferimento(vettore.id, "origine"),
            Riferimento(segmento.id, "estremita_2"),
        ))
        documento.oggetti = [vettore, segmento]
        motore, _ = aggiorna(documento)

        segmento.parametri["estremita_2"] = Punto(300.0, 50.0)
        motore.aggiorna()
        self.assertTrue(punto_vicino(
            motore.geometrie[vettore.id].ancoraggi["origine"], Punto(300.0, 50.0)))

        motore.imposta_angolo(segmento.id, 135.0)
        motore.aggiorna()
        self.assertTrue(punto_vicino(
            motore.geometrie[vettore.id].ancoraggi["origine"],
            motore.geometrie[segmento.id].ancoraggi["estremita_2"]))
        self.assertEqual(len(vettore.collegamenti), 1)
        self.assertEqual(vettore.collegamenti[0].tipo, "coincidenza")

    # ------------------------------------------------------------------
    # 9. Salvataggio e ricaricamento JSON
    # ------------------------------------------------------------------
    def test_09_salvataggio_e_ricaricamento_json(self) -> None:
        documento, rettangolo, vettore = documento_base()
        documento.aggiungi_parametro("angolo_comune", 30.0)
        vettore.parametri["angolo"] = riferimento_parametro("angolo_comune")
        vettore.parametri["origine"] = riferimento_ancoraggio(rettangolo.id, "centro")
        vettore.collegamenti.append(Collegamento(
            Riferimento(vettore.id, "fine"),
            Riferimento(rettangolo.id, "v3"),
        ))
        vettore.vincoli.append(Vincolo(
            "angolo_fisso", Riferimento(vettore.id, "origine"), None, 30.0))
        vettore.provenienza = {
            "sorgente": "Verifichissimo", "percorso": str(VERIFICHISSIMO),
            "elemento": "collaudo JSON",
        }
        documento.metadati["autore"] = "collaudo automatico"

        ok, messaggio = verifica_ricostruzione(documento)
        self.assertTrue(ok, messaggio)
        with tempfile.TemporaryDirectory() as cartella:
            percorso = Path(cartella) / "disegno.json"
            salva_documento(documento, percorso)
            ricaricato = carica_documento(percorso)
        self.assertEqual(ricaricato.come_dato(), documento.come_dato())
        self.assertEqual(ricaricato.parametri["angolo_comune"].valore, 30.0)
        self.assertEqual(len(ricaricato.tutti_collegamenti()), 1)
        self.assertEqual(ricaricato.tutti_vincoli()[0][1].tipo, "angolo_fisso")
        self.assertEqual(ricaricato.trova(vettore.id).provenienza["sorgente"],
                         "Verifichissimo")

    # ------------------------------------------------------------------
    # 10. Rigenerazione SVG dai dati salvati
    # ------------------------------------------------------------------
    def test_10_rigenerazione_svg_da_json(self) -> None:
        documento = Documento("Rigenerazione")
        vettore = nuovo_vettore(Punto(10.0, 20.0), 100.0, 0.0, "Vettore")
        ellisse = nuovo_ellisse(Punto(250.0, 120.0), 70.0, 40.0, 20.0, "Ellisse")
        sistema = nuovo_sistema_riferimento(Punto(400.0, 250.0), 80.0, 60.0, 0.0)
        documento.oggetti = [vettore, ellisse, sistema]
        with tempfile.TemporaryDirectory() as cartella:
            percorso = Path(cartella) / "disegno.json"
            salva_documento(documento, percorso)
            ricaricato = carica_documento(percorso)
        motore, report = aggiorna(ricaricato)
        self.assertEqual(report.avvisi, [])
        html = motore.forma_html(vettore.id, True, ricaricato.nome)
        blocco = re.search(r"<svg\b.*?</svg>", html, flags=re.S | re.I)
        self.assertIsNotNone(blocco)
        radice = ET.fromstring(blocco.group(0))
        self.assertIn("viewBox", radice.attrib)
        tag = lambda e: e.tag.split("}")[-1]  # noqa: E731
        self.assertGreaterEqual(sum(1 for e in radice.iter() if tag(e) == "line"), 4)
        self.assertGreaterEqual(sum(1 for e in radice.iter() if tag(e) == "ellipse"), 1)
        self.assertGreaterEqual(sum(1 for e in radice.iter() if tag(e) == "polygon"), 2)
        self.assertGreaterEqual(sum(1 for e in radice.iter() if tag(e) == "circle"), 3)
        self.assertIn(vettore.id, html)
        linee = [e for e in radice.iter() if tag(e) == "line"]
        self.assertTrue(any(
            vicino(float(e.attrib.get("x1", -999.0)), 10.0) and
            vicino(float(e.attrib.get("y1", -999.0)), 20.0)
            for e in linee))
        self.assertNotIn("<canvas", html.lower())

    # ------------------------------------------------------------------
    # 11. Conversione nativo → generato
    # ------------------------------------------------------------------
    def test_11_conversione_nativo_generato(self) -> None:
        documento, rettangolo, vettore = documento_base()
        vettore.parametri["origine"] = riferimento_ancoraggio(rettangolo.id, "centro")
        vettore.collegamenti.append(Collegamento(
            Riferimento(vettore.id, "fine"),
            Riferimento(rettangolo.id, "v3"),
        ))
        rettangolo.vincoli.append(Vincolo(
            "angolo_fisso", Riferimento(rettangolo.id, "centro"), None, 15.0))
        motore, _ = aggiorna(documento)
        centro_prima = motore.geometrie[rettangolo.id].ancoraggi["centro"]
        ancoraggi_prima = set(motore.geometrie[rettangolo.id].ancoraggi)

        esito = converti_nativo_generato(documento, rettangolo.id)
        self.assertTrue(esito.riuscita, esito.avvisi)
        self.assertEqual(rettangolo.categoria, "generato")
        self.assertEqual(rettangolo.parametri["__tipo_geometrico__"], "rettangolo")
        self.assertEqual(rettangolo.tipo, "generato")
        self.assertTrue(rettangolo.svg_statico is None)

        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        self.assertTrue(punto_vicino(
            motore.geometrie[rettangolo.id].ancoraggi["centro"], centro_prima))
        self.assertEqual(set(motore.geometrie[rettangolo.id].ancoraggi), ancoraggi_prima)
        self.assertEqual(len(rettangolo.vincoli), 1)
        self.assertTrue(any(
            collegamento.destinazione.oggetto == rettangolo.id
            for _oggetto, collegamento in documento.tutti_collegamenti()))

    # ------------------------------------------------------------------
    # 12. Conversione generato → nativo
    # ------------------------------------------------------------------
    def test_12_conversione_generato_nativo(self) -> None:
        documento, rettangolo, vettore = documento_base()
        collegamento = Collegamento(
            Riferimento(vettore.id, "origine"),
            Riferimento(rettangolo.id, "centro"))
        vettore.collegamenti.append(collegamento)
        motore, _ = aggiorna(documento)
        centro_prima = motore.geometrie[rettangolo.id].ancoraggi["centro"]

        self.assertTrue(converti_nativo_generato(documento, rettangolo.id).riuscita)
        esito = converti_generato_nativo(documento, rettangolo.id)
        self.assertTrue(esito.riuscita, esito.avvisi)
        self.assertEqual(rettangolo.tipo, "rettangolo")
        self.assertEqual(rettangolo.categoria, "nativo")
        self.assertNotIn("__tipo_geometrico__", rettangolo.parametri)
        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        self.assertTrue(punto_vicino(
            motore.geometrie[rettangolo.id].ancoraggi["centro"], centro_prima))
        self.assertIn(collegamento, vettore.collegamenti)

        statico = Oggetto(
            id=nuovo_id("sta"), tipo="statico", categoria="generato",
            nome="SVG non convertibile", svg_statico="<svg viewBox='0 0 10 10'></svg>",
        )
        documento.oggetti.append(statico)
        rifiuto = converti_generato_nativo(documento, statico.id)
        self.assertFalse(rifiuto.riuscita)
        self.assertTrue(any("rifiutata" in a for a in rifiuto.avvisi))

        documento2 = Documento("Composto")
        a = nuovo_vettore(Punto(10.0, 10.0), 40.0, 0.0, "A")
        b = nuovo_segmento(Punto(60.0, 10.0), 50.0, 0.0, "B")
        documento2.oggetti = [a, b]
        composto = raggruppa(documento2, [a.id, b.id], "Gruppo")
        self.assertIsNotNone(composto)
        self.assertEqual(len(composto.componenti), 2)
        scissione = converti_generato_nativo(documento2, composto.id)
        self.assertTrue(scissione.riuscita, scissione.avvisi)
        self.assertEqual(len(scissione.oggetti), 2)
        self.assertTrue(all(o.categoria == "nativo" for o in scissione.oggetti))
        _, report2 = aggiorna(documento2)
        self.assertEqual(report2.avvisi, [])

    # ------------------------------------------------------------------
    # 13. Importazione reale da Verifichissimo
    # ------------------------------------------------------------------
    def test_13_importazione_da_verifichissimo(self) -> None:
        self.assertTrue(VERIFICHISSIMO.is_dir())
        esito = importa_da_verifichissimo(VERIFICHISSIMO)
        self.assertTrue(esito.oggetti, esito.avvisi)
        self.assertGreater(len(esito.candidati), 0)
        piano = next(
            (o for o in esito.oggetti if o.provenienza and
             o.provenienza.get("elemento") == "piano_inclinato"), None)
        self.assertIsNotNone(piano)
        self.assertEqual(len(piano.componenti), 6)
        percorso = Path(piano.provenienza["percorso"])
        self.assertTrue(percorso.exists())
        self.assertEqual(percorso.name, "fisica.py")
        self.assertIn("verifichissimo_v8", percorso.parts)
        self.assertTrue(all(o.categoria == "generato" for o in esito.oggetti))

        documento = Documento("Importazione reale")
        for nome, (valore, espressione) in esito.parametri.items():
            documento.parametri[nome] = Parametro(nome, valore, espressione)
        documento.oggetti = esito.oggetti
        motore, report = aggiorna(documento)
        self.assertEqual(report.avvisi, [])
        self.assertTrue(vicino(motore.parametri["angolo_inclinazione"], -30.0))
        self.assertTrue(vicino(motore.parametri["angolo_normale"], -120.0))
        self.assertEqual(len(motore.geometrie[piano.id].proprieta["componenti"]), 6)
        self.assertTrue(all(
            componente.id in motore.geometrie for componente in piano.componenti))

    # ------------------------------------------------------------------
    # 14. Visualizzazione SVG nell'HTML
    # ------------------------------------------------------------------
    def test_14_visualizzazione_html(self) -> None:
        documento = Documento("HTML")
        documento.oggetti = [
            nuovo_vettore(Punto(20.0, 30.0), 80.0, 20.0, "Vettore"),
            nuovo_rettangolo(Punto(200.0, 100.0), 90.0, 60.0, 15.0, "Rettangolo"),
            nuovo_ellisse(Punto(350.0, 100.0), 60.0, 35.0, 0.0, "Ellisse"),
        ]
        motore, _ = aggiorna(documento)
        html = motore.forma_html(None, True, documento.nome)
        self.assertIn("<svg", html)
        self.assertNotIn("<canvas", html.lower())
        self.assertIn("v8cad", html.lower())
        blocco = re.search(r"<svg\b.*?</svg>", html, flags=re.S | re.I)
        self.assertIsNotNone(blocco)
        ET.fromstring(blocco.group(0))

        valore = self._render_con_qwebengine(html)
        self.assertTrue(valore, "QWebEngineView non ha restituito il conteggio SVG")
        parti = valore.split("|")
        self.assertEqual(len(parti), 2)
        self.assertGreater(int(parti[0]), 0)
        self.assertTrue(parti[1].count(" ") == 3, parti[1])

    @staticmethod
    def _render_con_qwebengine(html: str) -> str:
        from PySide6.QtCore import QEventLoop, QTimer
        from PySide6.QtWebEngineWidgets import QWebEngineView
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        vista = QWebEngineView()
        vista.resize(900, 600)
        risultato: dict[str, str] = {}
        ciclo = QEventLoop()

        def raccolto(valore) -> None:
            risultato["valore"] = str(valore)
            ciclo.quit()

        def pronto(_ok) -> None:
            vista.page().runJavaScript(
                "(function(){var s=document.querySelector('svg');"
                "return (s ? s.querySelectorAll('line,polygon,ellipse,circle,text').length : 0)"
                " + '|' + (s ? s.getAttribute('viewBox') : '');})()",
                raccolto,
            )

        vista.page().loadFinished.connect(pronto)
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(ciclo.quit)
        timer.start(15000)
        vista.setHtml(html)
        ciclo.exec()
        vista.close()
        vista.deleteLater()
        app.processEvents()
        return risultato.get("valore", "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
