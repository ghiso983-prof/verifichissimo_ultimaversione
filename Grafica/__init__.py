"""Motore grafico comune per matematica e fisica di Verifichissimo V7.

Nessuna dipendenza da JavaScript o da risorse esterne: le figure sono SVG
inline, quindi restano nitide nell'anteprima HTML e nel PDF stampato.
"""

from .catalogo import CATEGORIE, disponibili, disegna
from .figure import Figura, applica_annotazioni, risolvi_parametri
from .fisica import diagramma_corpo_libero, freccia_da_centro
from .retta import IntervalloGrafico, PuntoRetta, da_studio_segno, retta_numerica
from .studio_segno import diagramma_segno, tabella_segno
from .svg import SVG
from .tabella_segni import tabella_segni_insiemi

__all__ = [
    "SVG", "Figura", "disegna", "disponibili", "CATEGORIE",
    "PuntoRetta", "IntervalloGrafico", "retta_numerica", "da_studio_segno",
    "tabella_segno", "diagramma_segno", "tabella_segni_insiemi", "risolvi_parametri",
    "applica_annotazioni", "freccia_da_centro", "diagramma_corpo_libero",
]
