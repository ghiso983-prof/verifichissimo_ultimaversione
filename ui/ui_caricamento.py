"""Caricamento dei file .ui della V4 tramite QUiLoader.

Le interfacce sono definite nei file ``ui/forms/*.ui``, modificabili con Qt
Designer. Il codice Python conserva soltanto la logica e i collegamenti: in
fase di costruzione carica il file .ui corrispondente e recupera i widget
attraverso il loro ``objectName``.

Il percorso è sempre risolto rispetto a questo modulo, quindi funziona anche
quando il programma viene avviato da un'altra directory.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from PySide6.QtCore import QDir, QFile, Qt
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QDockWidget, QMainWindow, QToolBar, QWidget

FORMS = Path(__file__).resolve().parent / "forms"

_T = TypeVar("_T", bound=QWidget)


def _registra(loader: QUiLoader) -> None:
    """Registra i widget personalizzati usati nei file .ui."""
    from editor_grafico.catalogo import CatalogoDatiSolaLettura
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from ui.disposizione_finestre import SplitterProporzionale
    from ui.widgets import GroupBox, NamesSelector, NamesSelectorGenera, OutputSelector

    for classe in (
        GroupBox,
        OutputSelector,
        NamesSelector,
        NamesSelectorGenera,
        SplitterProporzionale,
        CatalogoDatiSolaLettura,
        QWebEngineView,
    ):
        loader.registerCustomWidget(classe)


def carica_ui(istanza: _T, nome: str) -> _T:
    """Carica ``nome.ui`` dentro ``istanza`` e restituisce l'istanza stessa.

    Solleva un errore esplicito con il percorso del file quando il .ui non è
    presente, non è leggibile o non può essere caricato.
    """
    percorso = FORMS / f"{nome}.ui"
    if not percorso.is_file():
        raise FileNotFoundError(f"File .ui mancante per {nome}: {percorso}")

    loader = QUiLoader()
    _registra(loader)
    loader.setWorkingDirectory(QDir(str(FORMS)))
    file_ui = QFile(str(percorso))
    if not file_ui.open(QFile.ReadOnly):
        raise OSError(f"Impossibile aprire {percorso}: {loader.errorString()}")
    try:
        caricato = loader.load(file_ui, None)
    finally:
        file_ui.close()
    if caricato is None:
        raise RuntimeError(f"Caricamento .ui fallito per {percorso}: {loader.errorString()}")

    # Mantieni vivi il loader e il widget radice temporaneo: PySide6 può
    # invalidare i wrapper Python dei figli quando il proprietario C++ viene
    # distrutto, anche dopo il riparentaggio nel layout.
    istanza._ui_loader = loader
    istanza._ui_radice = caricato

    # Proprietà del widget radice: geometria iniziale e stili devono seguire
    # ciò che l'utente modifica in Designer.
    for nome_proprieta in (
        "objectName",
        "windowTitle",
        "geometry",
        "minimumSize",
        "maximumSize",
        "sizePolicy",
        "styleSheet",
        "enabled",
    ):
        istanza.setProperty(nome_proprieta, caricato.property(nome_proprieta))
    for nome_proprieta in caricato.dynamicPropertyNames():
        nome_testo = bytes(nome_proprieta).decode("utf-8", errors="replace") if isinstance(nome_proprieta, bytes) else str(nome_proprieta)
        istanza.setProperty(nome_testo, caricato.property(nome_testo))

    if isinstance(istanza, QMainWindow) and isinstance(caricato, QMainWindow):
        centrale = caricato.centralWidget()
        if centrale is not None:
            istanza.setCentralWidget(centrale)
        for barra in caricato.findChildren(QToolBar, options=Qt.FindDirectChildrenOnly):
            istanza.addToolBar(barra)
        barra_stato = caricato.statusBar()
        if barra_stato is not None:
            istanza.setStatusBar(barra_stato)
        for dock in caricato.findChildren(QDockWidget, options=Qt.FindDirectChildrenOnly):
            istanza.addDockWidget(Qt.LeftDockWidgetArea, dock)
    else:
        layout = caricato.layout()
        if layout is not None:
            istanza.setLayout(layout)
        for figlio in caricato.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            figlio.setParent(istanza)

    return istanza


def w(istanza: QWidget, nome: str, tipo: type[_T]) -> _T:
    """Restituisce il widget con ``objectName`` ``nome``, con errore esplicito."""
    trovato = istanza.findChild(tipo, nome)
    if trovato is None:
        raise KeyError(f"Widget {nome} ({tipo.__name__}) non trovato in {type(istanza).__name__}")
    return trovato
