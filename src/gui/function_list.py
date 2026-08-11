from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget


class FunctionList(QWidget):
    function_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.search = QLineEdit()
        self.search.setPlaceholderText("search functions...")
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._emit)
        self.search.textChanged.connect(self._filter)
        layout = QVBoxLayout(self)
        layout.addWidget(self.search)
        layout.addWidget(self.list)
        self._functions = []
        self._items = {}

    def set_functions(self, functions):
        self._functions = functions
        self.list.clear()
        self._items = {}
        for fn in functions:
            item = QListWidgetItem("%s  (0x%x)" % (fn.name, fn.addr))
            item.setData(Qt.UserRole, fn)
            self._items[fn.name] = item
            self.list.addItem(item)

    def _filter(self, text):
        t = text.strip().lower()
        for name, item in self._items.items():
            item.setHidden(t not in name.lower())

    def _emit(self, item):
        fn = item.data(Qt.UserRole)
        if fn is not None:
            self.function_selected.emit(fn)

    def select(self, name):
        item = self._items.get(name)
        if item is not None:
            self.list.setCurrentItem(item)
            self.function_selected.emit(item.data(Qt.UserRole))
