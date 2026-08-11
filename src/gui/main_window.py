from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.decompile import DecompileResult, decompile_function, load_binary
from src.gui.asm_view import AsmView
from src.gui.code_view import CodeView
from src.gui.function_list import FunctionList
from src.gui.graph_view import CallGraphWindow
from src.gui.patch_dialog import PatchDialog


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.elf = None
        self._current = None
        self.setWindowTitle("Sister - SRE Decompiler")
        self.resize(1200, 800)
        self._build_menu()
        self._build_ui()

    def _build_menu(self):
        bar = QMenuBar()
        file_menu = bar.addMenu("File")
        open_act = file_menu.addAction("Open binary...")
        open_act.triggered.connect(self._open)
        tools_menu = bar.addMenu("Tools")
        graph_act = tools_menu.addAction("Call graph")
        graph_act.triggered.connect(self._call_graph)
        patch_act = tools_menu.addAction("Live patch...")
        patch_act.triggered.connect(self._patch)
        self.setMenuBar(bar)

    def _build_ui(self):
        self.functions = FunctionList()
        self.functions.function_selected.connect(self._on_function)
        self.code = CodeView()
        self.code.navigate.connect(self._on_navigate)
        self.asm = AsmView()
        self.asm.setMinimumHeight(150)
        right = QSplitter()
        right.setOrientation(Qt.Vertical)
        right.addWidget(self.code)
        right.addWidget(self.asm)
        split = QSplitter()
        split.addWidget(self.functions)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        self.setCentralWidget(split)

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open ELF binary", "", "ELF (*);;All (*.*)")
        if not path:
            return
        try:
            self.elf = load_binary(path)
            self.functions.set_functions(self.elf.functions)
        except Exception as e:
            QMessageBox.critical(self, "load failed", str(e))

    def _on_function(self, fn):
        if self.elf is None:
            return
        self._current = fn
        try:
            result = decompile_function(self.elf, fn)
        except Exception as e:
            self.code.set_fallback(str(e))
            self.asm.setPlainText("")
            return
        if result.error:
            self.code.set_fallback(result.error)
        else:
            self.code.set_code(result.code_lines, result.call_sites)
        self.asm.set_asm(result.asm)

    def _on_navigate(self, name):
        if self.elf is None:
            return
        fn = next((f for f in self.elf.functions if f.name == name), None)
        if fn is not None:
            self._on_function(fn)

    def _call_graph(self):
        if self.elf is None:
            QMessageBox.information(self, "call graph", "open a binary first")
            return
        self._graph = CallGraphWindow(self.elf)
        self._graph.show()

    def _patch(self):
        if self.elf is None:
            QMessageBox.information(self, "live patch", "open a binary first")
            return
        dlg = PatchDialog(self.elf, self)
        if dlg.exec() == QDialog.Accepted and self._current is not None:
            self._on_function(self._current)
