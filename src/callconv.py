import capstone
from dataclasses import dataclass
from .regs import canon_reg, ABI_PARAMS

_PARAM_NAMES = ["a", "b", "c", "d", "e", "f", "g", "h"]


@dataclass
class Param:
    reg: str
    name: str


def recover_params(blocks: dict) -> list:
    written = set()
    candidates = set()
    seen_call = False
    for b in sorted(blocks.values(), key=lambda x: x.start):
        for ins in b.instrs:
            if capstone.CS_GRP_CALL in ins.groups:
                seen_call = True
            ops = ins.operands
            reads = set()
            writes = set()
            for idx, op in enumerate(ops):
                if op.type == capstone.CS_OP_REG:
                    c = canon_reg(ins.reg_name(op.reg))
                    if idx == 0:
                        writes.add(c)
                    else:
                        reads.add(c)
            if ins.mnemonic in ("cmp", "test"):
                if ops and ops[0].type == capstone.CS_OP_REG:
                    reads.add(canon_reg(ins.reg_name(ops[0].reg)))
            if not seen_call:
                for c in reads:
                    if c not in written:
                        candidates.add(c)
            if ins.mnemonic in ("cdq", "cqo", "cqto"):
                written.add("rdx")
            if ins.mnemonic in ("idiv", "div"):
                written.add("rax")
                written.add("rdx")
            if ins.mnemonic in ("mul", "imul") and len(ops) == 1:
                written.add("rax")
                written.add("rdx")
            written |= writes
    found = set()
    for r in ABI_PARAMS:
        if r in candidates:
            found.add(r)
    return [Param(r, _PARAM_NAMES[i]) for i, r in enumerate(ABI_PARAMS) if r in found]
