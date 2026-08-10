import capstone
from dataclasses import dataclass, field
from .regs import canon_reg, ABI_PARAMS
from .symbols import resolve_call
from .strings import string_at


@dataclass
class Reg:
    name: str


@dataclass
class Imm:
    value: int


@dataclass
class Mem:
    base: str
    disp: int
    index: str
    scale: int
    target: int = None
    name: str = None
    segment: str = None


@dataclass
class StackVarRef:
    offset: int
    name: str


@dataclass
class StringLit:
    value: str


@dataclass
class BinOp:
    op: str
    left: object
    right: object


@dataclass
class UnaryOp:
    op: str
    operand: object


@dataclass
class CallExpr:
    name: str
    args: list


@dataclass
class Ternary:
    cond: object
    a: object
    b: object


@dataclass
class Assign:
    dst: object
    src: object
    addr: int = 0


@dataclass
class CallStmt:
    name: str
    args: list
    addr: int = 0


@dataclass
class RetStmt:
    value: object
    addr: int = 0


@dataclass
class CondJump:
    cond: object
    target: int
    addr: int = 0


@dataclass
class Jump:
    target: int
    addr: int = 0


_JCC_OP = {
    "je": "==", "jne": "!=", "jz": "==", "jnz": "!=",
    "jg": ">", "jge": ">=", "jl": "<", "jle": "<=",
    "ja": ">", "jae": ">=", "jb": "<", "jbe": "<=",
    "js": "<", "jns": ">=",
}
_BIN = {"add": "+", "sub": "-", "and": "&", "or": "|", "xor": "^",
        "shl": "<<", "shr": ">>", "sar": ">>"}


def _jump_target(ins):
    for op in ins.operands:
        if op.type == capstone.CS_OP_IMM:
            return op.imm
    return None


class Translator:
    def __init__(self, elf, stack_vars, params):
        self.elf = elf
        self.stack_vars = stack_vars
        self.params = params
        self.param_names = {p.reg: p.name for p in params}
        self.written = set()
        self.last_val = {}

    def _expr(self, ins, op):
        if op.type == capstone.CS_OP_IMM:
            return Imm(op.imm)
        if op.type == capstone.CS_OP_REG:
            return self._reg_ref(canon_reg(ins.reg_name(op.reg)))
            if op.type == capstone.CS_OP_MEM:
                base = ins.reg_name(op.mem.base) if op.mem.base else None
                index = ins.reg_name(op.mem.index) if op.mem.index else None
                disp = op.mem.disp
                scale = op.mem.scale
                seg = ins.reg_name(op.mem.segment) if op.mem.segment else None
                if seg:
                    return Mem(seg, disp, index, scale, segment=seg)
                if base in ("rbp", "ebp") and not index:
                    sv = self.stack_vars.get(disp)
                    name = sv.name if sv else f"var_{abs(disp):x}"
                    return StackVarRef(disp, name)
            if base == "rip":
                tgt = ins.address + ins.size + disp
                lit = string_at(self.elf, tgt)
                if lit is not None:
                    return StringLit(lit)
                nm = self.elf.symbol_name(tgt)
                return Mem("rip", disp, None, scale, tgt, nm)
            return Mem(base, disp, index, scale)
        return Imm(0)

    def _reg_ref(self, c):
        if c in self.param_names and c not in self.written:
            return Reg(self.param_names[c])
        return Reg(c)

    def _reg_raw(self, ins, op):
        return Reg(canon_reg(ins.reg_name(op.reg)))

    def _read_value(self, dst):
        if isinstance(dst, Reg):
            return self._reg_ref(canon_reg(dst.name))
        return dst

    def _write(self, c, expr):
        self.written.add(c)
        self.last_val[c] = expr

    def translate(self, block):
        stmts = []
        term = None
        pending = None
        for ins in block.instrs:
            m = ins.mnemonic
            ops = ins.operands
            groups = ins.groups
            if capstone.CS_GRP_RET in groups:
                val = self.last_val.get("rax", Reg("rax"))
                term = RetStmt(val, ins.address)
                break
            if capstone.CS_GRP_JUMP in groups:
                if m == "jmp":
                    term = Jump(_jump_target(ins), ins.address)
                else:
                    cond = self._cond(pending, m)
                    term = CondJump(cond, _jump_target(ins), ins.address)
                break
            if m == "nop" or m in ("push", "pop", "pushf", "popf", "leave", "cdqe", "cqo", "cqto", "endbr64"):
                continue
            if len(ops) >= 2 and m in ("mov", "movzx", "movsx", "movsxd", "movabs", "lea"):
                dst = self._dst(ins, ops[0])
                src = self._expr(ins, ops[1])
                stmts.append(Assign(dst, src, ins.address))
                if isinstance(dst, Reg):
                    self._write(canon_reg(dst.name), src)
                continue
            if len(ops) >= 2 and m in _BIN:
                dst = self._dst(ins, ops[0])
                src = self._expr(ins, ops[1])
                left = self._read_value(dst)
                expr = BinOp(_BIN[m], left, src)
                stmts.append(Assign(dst, expr, ins.address))
                if isinstance(dst, Reg):
                    self._write(canon_reg(dst.name), expr)
                    pending = ("sign", expr, expr)
                continue
            if m == "imul":
                if len(ops) == 3:
                    dst = self._dst(ins, ops[0])
                    left = self._expr(ins, ops[1])
                    right = self._expr(ins, ops[2])
                    expr = BinOp("*", left, right)
                    stmts.append(Assign(dst, expr, ins.address))
                    if isinstance(dst, Reg):
                        self._write(canon_reg(dst.name), expr)
                elif len(ops) == 2:
                    dst = self._dst(ins, ops[0])
                    left = self._read_value(dst)
                    right = self._expr(ins, ops[1])
                    expr = BinOp("*", left, right)
                    stmts.append(Assign(dst, expr, ins.address))
                    if isinstance(dst, Reg):
                        self._write(canon_reg(dst.name), expr)
                continue
            if m in ("inc", "dec"):
                dst = self._dst(ins, ops[0])
                left = self._read_value(dst)
                op = "+" if m == "inc" else "-"
                expr = BinOp(op, left, Imm(1))
                stmts.append(Assign(dst, expr, ins.address))
                if isinstance(dst, Reg):
                    self._write(canon_reg(dst.name), expr)
                    pending = ("sign", expr, expr)
                continue
            if m == "neg":
                dst = self._dst(ins, ops[0])
                left = self._read_value(dst)
                expr = UnaryOp("-", left)
                stmts.append(Assign(dst, expr, ins.address))
                if isinstance(dst, Reg):
                    self._write(canon_reg(dst.name), expr)
                    pending = ("sign", expr, expr)
                continue
            if m == "not":
                dst = self._dst(ins, ops[0])
                left = self._read_value(dst)
                expr = UnaryOp("~", left)
                stmts.append(Assign(dst, expr, ins.address))
                if isinstance(dst, Reg):
                    self._write(canon_reg(dst.name), expr)
                continue
            if m == "cmp" or m == "test":
                if len(ops) >= 2:
                    pending = (m, self._expr(ins, ops[0]), self._expr(ins, ops[1]))
                continue
            if m.startswith("cmov"):
                if len(ops) >= 2 and pending is not None:
                    dst = self._dst(ins, ops[0])
                    src = self._expr(ins, ops[1])
                    jcc = "j" + m[4:]
                    cond = self._cond(pending, jcc)
                    cur = self._read_value(dst)
                    expr = Ternary(cond, src, cur)
                    stmts.append(Assign(dst, expr, ins.address))
                    if isinstance(dst, Reg):
                        self._write(canon_reg(dst.name), expr)
                    pending = None
                continue
            if capstone.CS_GRP_CALL in groups:
                tgt = _jump_target(ins)
                name = resolve_call(self.elf, tgt) if tgt is not None else "call"
                args = []
                for r in ABI_PARAMS:
                    v = self.last_val.get(r)
                    is_bare = r in self.param_names and r not in self.written
                    if v is not None and not (isinstance(v, Reg) and v.name in self.param_names):
                        args.append(v)
                    elif is_bare:
                        args.append(Reg(self.param_names[r]))
                while args and isinstance(args[-1], Reg) and args[-1].name in self.param_names:
                    args.pop()
                stmts.append(CallStmt(name, args, ins.address))
                for r in ("rax", "rdx", "rcx", "rsi", "rdi", "r8", "r9", "r10", "r11"):
                    self.written.add(r)
                    self.last_val[r] = None
                continue
            stmts.append(Assign(Reg("unknown"), Imm(0), ins.address))
        if term is None:
            last = block.instrs[-1].address if block.instrs else block.start
            term = ("fall", None, last)
        return stmts, term

    def _dst(self, ins, op):
        if op.type == capstone.CS_OP_REG:
            return Reg(canon_reg(ins.reg_name(op.reg)))
        return self._expr(ins, op)

    def _cond(self, pending, m):
        if pending is None:
            return None
        kind, a, b = pending
        op = _JCC_OP.get(m)
        if op is None:
            return None
        if kind == "test":
            if repr(a) == repr(b):
                return BinOp(op, a, Imm(0))
            return BinOp(op, BinOp("&", a, b), Imm(0))
        if kind == "sign":
            return BinOp(op, a, Imm(0))
        return BinOp(op, a, b)
