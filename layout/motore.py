"""Motore di layout condiviso tra programma principale ed editor grafico.

Usa esclusivamente i dock nativi di PySide6: le pagine reali vengono spostate
nei dock senza riscrivere i loro controlli. La configurazione è salvata in
formato versionato e validato da ``layout.configurazione``.
"""

from __future__ import annotations

import copy

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDockWidget, QMainWindow, QStackedWidget, QWidget

from layout.configurazione import (
    area_qt,
    nome_area,
    nuova_configurazione,
    profilo_iniziale,
    valida_configurazione,
)
from layout.identificatori import (
    ID_PAGINE,
    nome_dock,
    nome_widget_pagina,
    titolo_dock,
)

# I dock agganciati a sinistra/destra sono impilati in verticale, quindi le
# loro proporzioni si regolano sull'asse verticale; quelli in alto/in basso
# sono affiancati in orizzontale.
ORIENTAMENTO_AREA = {
    Qt.LeftDockWidgetArea: Qt.Vertical,
    Qt.RightDockWidgetArea: Qt.Vertical,
    Qt.TopDockWidgetArea: Qt.Horizontal,
    Qt.BottomDockWidgetArea: Qt.Horizontal,
}


class MotoreLayout:
    def __init__(
        self,
        finestra: QMainWindow,
        pages: QStackedWidget | None = None,
        nav=None,
        centrale: QWidget | None = None,
        configurazione: dict | None = None,
    ) -> None:
        self.finestra = finestra
        self.pages = pages
        self.nav = nav
        self.centrale = centrale
        self.configurazione, avvisi = valida_configurazione(
            configurazione or nuova_configurazione()
        )
        self.avvisi = list(avvisi)
        self.profilo = profilo_iniziale(self.configurazione, finestra)
        self._docks: dict[str, QDockWidget] = {}
        self._widget_originali: dict[str, QWidget] = {}
        self._segnali_collegati: set[str] = set()
        self._callback_cambiamento = None
        self._in_applicazione = False
        self._raccogli_widget()

    # ------------------------------------------------------------------
    # Proprietà
    # ------------------------------------------------------------------
    @property
    def modalita_dock(self) -> bool:
        return self.profilo.get("modalita") == "dock"

    def dock_pagina(self, identificativo: str) -> QDockWidget | None:
        return self._docks.get(identificativo)

    def elenco_dock(self) -> dict[str, QDockWidget]:
        return dict(self._docks)

    def widget_pagina(self, identificativo: str) -> QWidget | None:
        return self._widget_originali.get(identificativo)

    # ------------------------------------------------------------------
    # Raccolta e creazione widget
    # ------------------------------------------------------------------
    def _raccogli_widget(self) -> None:
        for indice, identificativo in enumerate(ID_PAGINE):
            widget = None
            if self.pages is not None and indice < self.pages.count():
                widget = self.pages.widget(indice)
            if widget is None:
                widget = self.finestra.findChild(
                    QWidget, nome_widget_pagina(identificativo)
                )
            if widget is not None:
                self._widget_originali[identificativo] = widget

    def _crea_dock(self, identificativo: str) -> QDockWidget:
        dock = QDockWidget(titolo_dock(identificativo), self.finestra)
        dock.setObjectName(nome_dock(identificativo))
        dock.setFeatures(
            QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetFloatable
            | QDockWidget.DockWidgetClosable
        )
        dock.setToolTip(
            f"{titolo_dock(identificativo)} — trascina il titolo per spostare il pannello."
        )
        return dock

    def _promuovi_a_dock(self, docks: list[dict]) -> None:
        self.finestra.setDockOptions(
            QMainWindow.AnimatedDocks
            | QMainWindow.AllowTabbedDocks
            | QMainWindow.AllowNestedDocks
            | QMainWindow.GroupedDragging
        )
        for voce in docks:
            identificativo = str(voce["id"])
            widget = self._widget_originali.get(identificativo)
            if widget is None:
                self.avvisi.append(f"Pagina '{identificativo}' non trovata: dock non creato.")
                continue
            dock = self._docks.get(identificativo)
            if dock is None:
                dock = self._crea_dock(identificativo)
                self.finestra.addDockWidget(Qt.LeftDockWidgetArea, dock)
                self._docks[identificativo] = dock
            if dock.widget() is not widget:
                vecchio = dock.widget()
                if vecchio is not None:
                    dock.setWidget(None)
                    if self.pages is not None:
                        self.pages.addWidget(vecchio)
                if widget.parent() is self.pages:
                    self.pages.removeWidget(widget)
                dock.setWidget(widget)
                widget.show()
        if self.pages is not None:
            self.pages.hide()

    def _ripristina_navigazione(self) -> None:
        for identificativo, dock in list(self._docks.items()):
            widget = dock.widget()
            if widget is not None:
                dock.setWidget(None)
                if self.pages is not None:
                    indice = ID_PAGINE.index(identificativo)
                    self.pages.insertWidget(indice, widget)
                widget.show()
            dock.hide()
            self.finestra.removeDockWidget(dock)
            self._segnali_collegati.discard(identificativo)
            del self._docks[identificativo]
        if self.pages is not None:
            self.pages.show()

    # ------------------------------------------------------------------
    # Applicazione della configurazione
    # ------------------------------------------------------------------
    def applica(self, configurazione: dict | None = None) -> list[str]:
        if configurazione is not None:
            self.configurazione, avvisi = valida_configurazione(configurazione)
            self.avvisi.extend(avvisi)
        self.profilo = profilo_iniziale(self.configurazione, self.finestra)
        self._in_applicazione = True
        try:
            if self.modalita_dock:
                docks = self.profilo["docks"]
                self._promuovi_a_dock(docks)
                self._posiziona_docks(docks)
                self._applica_tab_groups(docks)
                self._applica_stato()
                self._applica_dimensioni(docks)
                self._applica_proporzioni()
                self._applica_geometria()
            else:
                self._ripristina_navigazione()
                self._applica_geometria()
        finally:
            self._in_applicazione = False
        self.collega_cambiamenti(self._callback_cambiamento)
        return list(self.avvisi)

    def _posiziona_docks(self, docks: list[dict]) -> None:
        for voce in docks:
            dock = self._docks.get(str(voce["id"]))
            if dock is None:
                continue
            area = area_qt(voce["area"])
            self.finestra.addDockWidget(area, dock)
            if voce["flottante"]:
                dock.setFloating(True)
            dock.setVisible(bool(voce["visibile"]))
            geometria = str(voce.get("geometria", ""))
            if geometria:
                dati = QByteArray.fromHex(geometria.encode("ascii", errors="ignore"))
                if not dati.isEmpty():
                    dock.restoreGeometry(dati)

    def _applica_tab_groups(self, docks: list[dict]) -> None:
        padroni: dict[str, QDockWidget] = {}
        for voce in docks:
            gruppo = voce.get("tab_group")
            if not gruppo:
                continue
            dock = self._docks.get(str(voce["id"]))
            if dock is None:
                continue
            if gruppo not in padroni:
                padroni[gruppo] = dock
            else:
                self.finestra.tabifyDockWidget(padroni[gruppo], dock)

    def _applica_stato(self) -> None:
        stato = str(self.profilo.get("stato", ""))
        if not stato:
            return
        dati = QByteArray.fromHex(stato.encode("ascii", errors="ignore"))
        if dati.isEmpty() or not self.finestra.restoreState(dati, 1):
            self.avvisi.append("Stato dei pannelli non valido: disposizione ricostruita dai metadati.")

    def _applica_dimensioni(self, docks: list[dict]) -> None:
        for voce in docks:
            dock = self._docks.get(str(voce["id"]))
            if dock is None:
                continue
            minimo = voce.get("min_size", [0, 0])
            massimo = voce.get("max_size", [0, 0])
            dock.setMinimumSize(QSize(int(minimo[0]), int(minimo[1])))
            if int(massimo[0]) > 0 or int(massimo[1]) > 0:
                dock.setMaximumSize(
                    QSize(
                        int(massimo[0]) or 16777215,
                        int(massimo[1]) or 16777215,
                    )
                )
            else:
                dock.setMaximumSize(QSize(16777215, 16777215))

    def _applica_proporzioni(self) -> None:
        contenuto = self.finestra.contentsRect()
        for voce in self.profilo.get("proporzioni", []):
            ids = [str(i) for i in voce["ids"]]
            docks = [self._docks[i] for i in ids if i in self._docks]
            pesi = [int(p) for p in voce["pesi"][:len(docks)]]
            if len(docks) < 2 or len(pesi) != len(docks):
                continue
            area = area_qt(voce["area"])
            orientamento = ORIENTAMENTO_AREA.get(area, Qt.Horizontal)
            # resizeDocks accetta dimensioni in pixel, non pesi relativi:
            # convertire i pesi evita che valori come 3 e 1 vengano interpretati
            # come 3 e 1 pixel e portino tutti i pannelli al minimo.
            disponibile = (
                max(1, contenuto.height())
                if orientamento == Qt.Vertical
                else max(1, contenuto.width())
            )
            somma_pesi = sum(pesi) or 1
            dimensioni = [
                max(
                    dock.minimumHeight() if orientamento == Qt.Vertical else dock.minimumWidth(),
                    int(disponibile * peso / somma_pesi),
                )
                for dock, peso in zip(docks, pesi)
            ]
            self.finestra.resizeDocks(docks, dimensioni, orientamento)

    def _applica_geometria(self) -> None:
        geometria = str(self.profilo.get("geometria", ""))
        if not geometria:
            return
        dati = QByteArray.fromHex(geometria.encode("ascii", errors="ignore"))
        if dati.isEmpty() or not self.finestra.restoreGeometry(dati):
            self.avvisi.append("Geometria della finestra non valida: dimensioni predefinite.")
            return
        schermo = QGuiApplication.primaryScreen()
        if schermo is None:
            return
        disponibile = schermo.availableGeometry()
        geo = self.finestra.geometry()
        larghezza = min(max(geo.width(), 320), max(320, disponibile.width()))
        altezza = min(max(geo.height(), 240), max(240, disponibile.height()))
        if (larghezza, altezza) != (geo.width(), geo.height()):
            self.finestra.resize(larghezza, altezza)
        x = min(max(geo.x(), disponibile.x()), max(disponibile.x(), disponibile.right() - larghezza))
        y = min(max(geo.y(), disponibile.y()), max(disponibile.y(), disponibile.bottom() - altezza))
        self.finestra.move(x, y)

    # ------------------------------------------------------------------
    # Cattura dello stato
    # ------------------------------------------------------------------
    def cattura(self) -> dict:
        configurazione = copy.deepcopy(self.configurazione)
        self.profilo["geometria"] = bytes(self.finestra.saveGeometry()).hex()
        self.profilo["stato"] = bytes(self.finestra.saveState(1)).hex()
        self.profilo["modalita"] = "dock" if self.modalita_dock else "navigazione"
        if self.modalita_dock:
            elenco = []
            for identificativo, dock in self._docks.items():
                vecchio = next(
                    (v for v in self.profilo["docks"] if v["id"] == identificativo), {}
                )
                elenco.append({
                    **copy.deepcopy(vecchio),
                    "id": identificativo,
                    "area": nome_area(self.finestra.dockWidgetArea(dock)),
                    "visibile": not dock.isHidden(),
                    "flottante": dock.isFloating(),
                    "geometria": bytes(dock.saveGeometry()).hex(),
                    "min_size": [dock.minimumWidth(), dock.minimumHeight()],
                    "max_size": [dock.maximumWidth(), dock.maximumHeight()],
                    "tab_group": vecchio.get("tab_group"),
                })
            self.profilo["docks"] = elenco
        else:
            self.profilo["docks"] = []
        for indice, profilo in enumerate(configurazione["profiles"]):
            if profilo["id"] == self.profilo["id"]:
                configurazione["profiles"][indice] = copy.deepcopy(self.profilo)
                break
        configurazione["ultimo_profilo"] = self.profilo["id"]
        self.configurazione, _ = valida_configurazione(configurazione)
        self.profilo = next(
            p for p in self.configurazione["profiles"]
            if p["id"] == self.profilo["id"]
        )
        return copy.deepcopy(self.configurazione)

    def snapshot(self) -> dict:
        return copy.deepcopy(self.cattura())

    def ripristina_predefinita(self) -> dict:
        self.applica(nuova_configurazione())
        return copy.deepcopy(self.configurazione)

    # ------------------------------------------------------------------
    # Operazioni sull'editor
    # ------------------------------------------------------------------
    def _voce_profilo(self, identificativo: str) -> dict | None:
        return next(
            (v for v in self.profilo["docks"] if str(v["id"]) == identificativo),
            None,
        )

    def sposta_dock(self, identificativo: str, area: str) -> None:
        dock = self._docks.get(identificativo)
        if dock is None:
            return
        self.finestra.addDockWidget(area_qt(area), dock)
        voce = self._voce_profilo(identificativo)
        if voce is not None:
            voce["area"] = area if area in {
                "LeftDockWidgetArea", "RightDockWidgetArea",
                "TopDockWidgetArea", "BottomDockWidgetArea",
            } else "LeftDockWidgetArea"
            voce["flottante"] = False
        dock.show()
        dock.raise_()

    def raggruppa_in_schede(self, identificativi: list[str], nome_gruppo: str | None = None) -> None:
        docks = [self._docks[i] for i in identificativi if i in self._docks]
        if len(docks) < 2:
            return
        gruppo = nome_gruppo or "schede_" + "_".join(identificativi[:2])
        padrone = docks[0]
        for dock in docks[1:]:
            self.finestra.tabifyDockWidget(padrone, dock)
        for identificativo in identificativi:
            voce = self._voce_profilo(identificativo)
            if voce is not None:
                voce["tab_group"] = gruppo
        padrone.raise_()

    def separa_dal_gruppo(self, identificativo: str) -> None:
        dock = self._docks.get(identificativo)
        if dock is None:
            return
        # In PySide6 non esiste untabifyDockWidget: spostare il dock in un'altra
        # area con addDockWidget lo separa dal gruppo di schede.
        self.finestra.addDockWidget(Qt.RightDockWidgetArea, dock)
        voce = self._voce_profilo(identificativo)
        if voce is not None:
            voce["tab_group"] = None
            voce["area"] = "RightDockWidgetArea"
        dock.show()

    def dividi_area(self, identificativi: list[str], pesi: list[int], area: str = "LeftDockWidgetArea") -> None:
        self.sposta_dock(identificativi[0], area)
        for identificativo in identificativi[1:]:
            self.sposta_dock(identificativo, area)
        self.profilo["proporzioni"].append({
            "area": area,
            "ids": list(identificativi),
            "pesi": [int(p) for p in pesi],
        })
        self._applica_proporzioni()

    def mostra_pagina(self, indice: int) -> None:
        if not 0 <= indice < len(ID_PAGINE):
            return
        identificativo = ID_PAGINE[indice]
        if not self.modalita_dock:
            if self.pages is not None:
                self.pages.setCurrentIndex(indice)
            return
        dock = self._docks.get(identificativo)
        if dock is None:
            return
        dock.show()
        dock.raise_()
        dock.setFocus()
        for voce in self.profilo["docks"]:
            if (
                voce["tab_group"]
                and voce["tab_group"] == next(
                    (v.get("tab_group") for v in self.profilo["docks"]
                     if v["id"] == identificativo), None
                )
            ):
                altro = self._docks.get(str(voce["id"]))
                if altro is not None and altro is not dock:
                    altro.raise_()
        dock.raise_()

    # ------------------------------------------------------------------
    # Segnali di modifica (per annullamento)
    # ------------------------------------------------------------------
    def collega_cambiamenti(self, callback) -> None:
        self._callback_cambiamento = callback
        for identificativo, dock in self._docks.items():
            if identificativo in self._segnali_collegati:
                continue
            dock.dockLocationChanged.connect(self._notifica_cambiamento)
            dock.topLevelChanged.connect(self._notifica_cambiamento)
            self._segnali_collegati.add(identificativo)

    def _notifica_cambiamento(self, *_args) -> None:
        if self._in_applicazione or self._callback_cambiamento is None:
            return
        self._callback_cambiamento()
