from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QLabel,
)


class PatchDialog(QDialog):
    def __init__(self, elf, parent=None):
        super().__init__(parent)
        self.elf = elf
        self.setWindowTitle("Live Patch")
        self.addr = QLineEdit()
        self.addr.setPlaceholderText("0x401234")
        self.hexbytes = QLineEdit()
        self.hexbytes.setPlaceholderText("90 90 eb 00")
        self.note = QLabel("patches the loaded binary in memory and re-decompiles the function")
        form = QFormLayout()
        form.addRow("address", self.addr)
        form.addRow("bytes (hex)", self.hexbytes)
        box = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Close)
        box.button(QDialogButtonBox.Apply).clicked.connect(self._apply)
        box.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.note)
        layout.addLayout(form)
        layout.addWidget(box)

    def _apply(self):
        try:
            vaddr = int(self.addr.text().strip(), 16)
            raw = self.hexbytes.text().strip().replace(" ", "")
            if not raw:
                raise ValueError("no bytes")
            new_bytes = bytes.fromhex(raw)
            self.elf.patch(vaddr, new_bytes)
            QMessageBox.information(self, "patched", "applied %d bytes at 0x%x" % (len(new_bytes), vaddr))
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "patch failed", str(e))
