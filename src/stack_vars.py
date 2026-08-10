import capstone
from dataclasses import dataclass
from .regs import canon_reg


@dataclass
class StackVar:
    offset: int
    name: str
    size: int


def detect_stack_vars(blocks: dict) -> dict:
    offsets = set()
    for b in blocks.values():
        for ins in b.instrs:
            for op in ins.operands:
                if op.type == capstone.CS_OP_MEM:
                    base = ins.reg_name(op.mem.base) if op.mem.base else None
                    index = ins.reg_name(op.mem.index) if op.mem.index else None
                    if base in ("rbp", "ebp") and not index:
                        offsets.add(op.mem.disp)
    out: dict = {}
    pos = sorted(o for o in offsets if o >= 0 and o not in (0, 8))
    neg = sorted(o for o in offsets if o < 0)
    for o in neg:
        out[o] = StackVar(o, f"var_{abs(o):x}", 8)
    for i, o in enumerate(pos):
        out[o] = StackVar(o, f"arg_{i}", 8)
    return out
