"""Motore geometrico e modello dati dell'editor grafico parametrico."""

from .geometria import Punto
from .modello import (
    Collegamento, Documento, Oggetto, Parametro, Riferimento, Vincolo,
    nuovo_id, riferimento_ancoraggio, riferimento_parametro,
)
from .motore import MotoreParametrico
from .primitive import (
    FABBRICHE_NATIVE, Geometria, nuovo_ellisse, nuovo_rettangolo,
    nuovo_segmento, nuovo_sistema_riferimento, nuovo_vettore,
)
from .serializzazione import (
    carica_documento, carica_libreria, salva_documento, salva_libreria,
    verifica_ricostruzione,
)
from .svg import genera_html, genera_svg

__all__ = [
    "Collegamento", "Documento", "FABBRICHE_NATIVE", "Geometria", "Oggetto",
    "Parametro", "Punto", "Riferimento", "Vincolo", "MotoreParametrico",
    "carica_documento", "carica_libreria", "genera_html", "genera_svg",
    "nuovo_ellisse", "nuovo_id", "nuovo_rettangolo", "nuovo_segmento",
    "nuovo_sistema_riferimento", "nuovo_vettore", "riferimento_ancoraggio",
    "riferimento_parametro", "salva_documento", "salva_libreria",
    "verifica_ricostruzione",
]
