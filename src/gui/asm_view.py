from PySide6.QtGui import QFont
from PySide6.QtWidgets import QPlainTextEdit


class AsmView(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Monospace", 10))

    def set_asm(self, instructions):
        out = []
        for ins in instructions:
            hexbytes = ins.bytes.hex()
            out.append("%08x  %-20s  %s  %s" % (ins.addr, hexbytes, ins.mnemonic, ins.op_str))
        self.setPlainText("\n".join(out))
