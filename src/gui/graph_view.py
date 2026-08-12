from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPen, QFont
from PySide6.QtWidgets import (
    QGraphicsLineItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QMainWindow,
)

from src.callgraph import build_call_graph


class CallGraphWindow(QMainWindow):
    def __init__(self, elf, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Call Graph")
        self.resize(900, 700)
        scene = QGraphicsScene(self)
        view = QGraphicsView(scene)
        view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setCentralWidget(view)
        self._draw(elf, scene)

    def _draw(self, elf, scene):
        nodes, edges = build_call_graph(elf)
        pos = {}
        names = sorted(nodes, key=lambda n: (n != "main", n))
        cols = max(1, int(len(names) ** 0.5) + 1)
        w, h = 130, 40
        for i, name in enumerate(names):
            r, c = divmod(i, cols)
            pos[name] = (c * (w + 40) + 20, r * (h + 30) + 20)
        pen = QPen(QColor(120, 160, 255))
        for src, targets in edges.items():
            if src not in pos:
                continue
            x0, y0 = pos[src]
            for tgt in targets:
                if tgt not in pos:
                    continue
                x1, y1 = pos[tgt]
                line = QGraphicsLineItem(x0 + w / 2, y0 + h / 2, x1 + w / 2, y1 + h / 2)
                line.setPen(pen)
                scene.addItem(line)
        font = QFont("Monospace", 8)
        for name, (x, y) in pos.items():
            rect = QGraphicsRectItem(x, y, w, h)
            rect.setBrush(QBrush(QColor(40, 50, 70)))
            rect.setPen(QPen(QColor(120, 160, 255)))
            scene.addItem(rect)
            label = QGraphicsTextItem(name)
            label.setFont(font)
            label.setDefaultTextColor(QColor(220, 230, 255))
            label.setPos(x + 4, y + h / 2 - 6)
            scene.addItem(label)
        scene.setSceneRect(scene.itemsBoundingRect())
