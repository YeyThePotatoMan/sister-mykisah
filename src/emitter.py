from .ir import (Reg, Imm, Mem, StackVarRef, StringLit, BinOp, UnaryOp,
                  CallExpr, Assign, CallStmt, RetStmt, Ternary)
from .structurer import Block, If, While, DoWhile, Goto, Label


def _esc(s: str) -> str:
    out = ""
    for c in s:
        if c == "\n":
            out += "\\n"
        elif c == "\t":
            out += "\\t"
        elif c == '"':
            out += '\\"'
        elif 32 <= ord(c) < 127:
            out += c
        else:
            out += "\\x%02x" % ord(c)
    return out


def render_expr(e) -> str:
    if e is None:
        return ""
    if isinstance(e, Reg):
        return e.name
    if isinstance(e, Imm):
        if abs(e.value) >= 4096:
            return hex(e.value)
        return str(e.value)
    if isinstance(e, StackVarRef):
        return e.name
    if isinstance(e, StringLit):
        return '"%s"' % _esc(e.value)
    if isinstance(e, Mem):
        if e.name:
            return e.name
        if e.base == "rip":
            return "rip+%d" % e.disp
        if e.segment:
            return "*(%s:0x%x)" % (e.segment, e.disp)
        parts = []
        if e.base:
            parts.append(e.base)
        if e.index:
            parts.append("%s*%d" % (e.index, e.scale))
        if e.disp:
            if e.disp > 0:
                parts.append("+%d" % e.disp)
            else:
                parts.append("-%d" % abs(e.disp))
        inner = " + ".join(parts) if parts else "0"
        return "*(%s)" % inner
    if isinstance(e, BinOp):
        return "(%s %s %s)" % (render_expr(e.left), e.op, render_expr(e.right))
    if isinstance(e, UnaryOp):
        return "(%s%s)" % (e.op, render_expr(e.operand))
    if isinstance(e, Ternary):
        return "(%s ? %s : %s)" % (render_expr(e.cond), render_expr(e.a), render_expr(e.b))
    if isinstance(e, CallExpr):
        args = ", ".join(render_expr(a) for a in e.args)
        return "%s(%s)" % (e.name, args)
    return "?"


class Emitter:
    def __init__(self):
        self.lines = []

    def emit_function(self, func, ast, params, returns_value):
        rtype = "int" if returns_value else "void"
        if params:
            pargs = ", ".join("int %s" % p.name for p in params)
        else:
            pargs = ""
        self.lines.append(("%s %s(%s) {" % (rtype, func.name, pargs), func.addr))
        self._emit(ast, 1)
        self.lines.append(("}", func.addr))
        text = "\n".join(t for t, _ in self.lines)
        return text, self.lines

    def _emit(self, node, indent):
        pad = "    " * indent
        if node is None:
            return
        if isinstance(node, Block):
            for c in node.body:
                self._emit(c, indent)
            return
        if isinstance(node, Assign):
            if isinstance(node.dst, Reg) and node.dst.name == "unknown":
                return
            self.lines.append(("%s%s = %s;" % (pad, render_expr(node.dst), render_expr(node.src)), node.addr))
            return
        if isinstance(node, CallStmt):
            self.lines.append(("%s%s(%s);" % (pad, node.name, ", ".join(render_expr(a) for a in node.args)), node.addr))
            return
        if isinstance(node, RetStmt):
            if node.value is not None and not (isinstance(node.value, Reg) and node.value.name == "rax"):
                self.lines.append(("%sreturn %s;" % (pad, render_expr(node.value)), node.addr))
            else:
                self.lines.append(("%sreturn;" % pad, node.addr))
            return
        if isinstance(node, If):
            self.lines.append(("%sif (%s) {" % (pad, render_expr(node.cond)), node.addr))
            self._emit(node.then_, indent + 1)
            if node.else_ is not None and not (isinstance(node.else_, Block) and not node.else_.body):
                self.lines.append(("%s} else {" % pad, node.addr))
                self._emit(node.else_, indent + 1)
            self.lines.append(("%s}" % pad, node.addr))
            return
        if isinstance(node, While):
            self.lines.append(("%swhile (%s) {" % (pad, render_expr(node.cond)), node.addr))
            self._emit(node.body, indent + 1)
            self.lines.append(("%s}" % pad, node.addr))
            return
        if isinstance(node, DoWhile):
            self.lines.append(("%sdo {" % pad, node.addr))
            self._emit(node.body, indent + 1)
            self.lines.append(("%s} while (%s);" % (pad, render_expr(node.cond)), node.addr))
            return
        if isinstance(node, (Goto, Label)):
            return
