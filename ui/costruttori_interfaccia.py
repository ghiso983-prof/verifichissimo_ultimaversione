"""Costruttore condiviso dell'interfaccia grafica di Verifichissimo.

Il programma normale e l'editor grafico ottengono così le **stesse** pagine
reali, con gli stessi widget e gli stessi collegamenti. Le importazioni dei
moduli UI sono differite per evitare cicli con ``ui.main_window``.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QWidget

from layout.adattamento_gui import adatta_pagine
from layout.identificatori import (
    ID_PAGINE,
    PAGINE_SCROLLABILI,
    VOCI_PAGINE,
    nome_widget_pagina,
)


@dataclass(frozen=True)
class InterfacciaCostruita:
    """Risultato della costruzione: widget involucri e istanze reali."""

    voci: tuple[str, ...]
    ids: tuple[str, ...]
    widgets: dict[str, QWidget]
    istanze: dict[str, QWidget]


def costruisci_pagine(services) -> InterfacciaCostruita:
    """Crea le otto pagine effettive senza avviare alcuna generazione."""

    # Import differito: ui.main_window importa questo modulo a sua volta.
    from ui.classes_tab import ClassesTab
    from ui.exercises_tab import ExercisesTab
    from ui.main_window import (
        GenerateTab,
        LevelsTab,
        LibrariesTab,
        MeasuresTab,
        ModifyTab,
        TestLibraryTab,
        area_scorrevole,
    )

    istanze: dict[str, QWidget] = {
        "genera_verifiche": GenerateTab(services),
        "verifiche_per_livelli": LevelsTab(services),
        "genera_esercizi": ExercisesTab(services),
        "testa_libreria": TestLibraryTab(services),
        "gestisci_classi": ClassesTab(services),
        "gestisci_misure": MeasuresTab(services),
        "librerie_ia": LibrariesTab(services),
        "modifica_generale": ModifyTab(services),
    }

    widgets: dict[str, QWidget] = {}
    for identificativo in ID_PAGINE:
        pagina = istanze[identificativo]
        pagina.setObjectName(identificativo)
        if identificativo in PAGINE_SCROLLABILI:
            involucro = area_scorrevole(pagina)
        else:
            involucro = pagina
        involucro.setObjectName(nome_widget_pagina(identificativo))
        widgets[identificativo] = involucro

    # Le pagine reali restano invariate: vengono solo adattati i vincoli
    # geometrici e la presentazione delle liste/combo.
    adatta_pagine(istanze.values())

    return InterfacciaCostruita(
        voci=VOCI_PAGINE,
        ids=tuple(ID_PAGINE),
        widgets=widgets,
        istanze=istanze,
    )
