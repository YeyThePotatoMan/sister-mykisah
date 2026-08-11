from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QPlainTextEdit


class CodeView(QPlainTextEdit):
    navigate = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Monospace", 10))
        self._lines = []
        self._call_sites = {}
        self.blockCountChanged.connect(lambda: None)
        self.cursorPositionChanged.connect(self._on_cursor)

    def set_code(self, lines, call_sites):
        self._lines = lines
        self._call_sites = call_sites
        self.setPlainText("\n".join(t for t, _ in lines))

    def _on_cursor(self):
        block = self.textCursor().block()
        idx = block.blockNumber()
        if 0 <= idx < len(self._lines):
            addr = self._lines[idx][1]
            name = self._call_sites.get(addr)
            if name is not None:
                self.navigate.emit(name)

    def set_fallback(self, error):
        self._lines = []
        self._call_sites = {}
        self.setPlainText("raw asm only, decompile failed\n\n%s" % error)
