from dataclasses import dataclass, field
import capstone
from .disassembler import disassemble_with_detail


@dataclass
class BasicBlock:
    start: int
    end: int
    instrs: list = field(default_factory=list)
    succs: list = field(default_factory=list)
    preds: list = field(default_factory=list)


def _terminator(ins):
    groups = ins.groups
    if capstone.CS_GRP_RET in groups:
        return "ret"
    if capstone.CS_GRP_JUMP in groups:
        if ins.mnemonic == "jmp":
            return "jmp"
        return "jcc"
    return "none"


def _jump_target(ins):
    for op in ins.operands:
        if op.type == capstone.CS_OP_IMM:
            return op.imm
    return None


def build_cfg(data: bytes, start_addr: int):
    insns = disassemble_with_detail(data, start_addr)
    if not insns:
        return [], {}
    end_addr = insns[-1].address + insns[-1].size
    leaders = {start_addr}
    for ins in insns:
        t = _terminator(ins)
        if t in ("jmp", "jcc"):
            tgt = _jump_target(ins)
            if tgt is not None:
                leaders.add(tgt)
        if t in ("ret", "jmp", "jcc"):
            nxt = ins.address + ins.size
            if nxt < end_addr:
                leaders.add(nxt)
    leader_list = sorted(leaders)
    blocks: dict[int, BasicBlock] = {}
    for i, ls in enumerate(leader_list):
        be = leader_list[i + 1] if i + 1 < len(leader_list) else end_addr
        blocks[ls] = BasicBlock(ls, be)
    for ins in insns:
        b = _block_for(blocks, leader_list, ins.address)
        b.instrs.append(ins)
    for b in blocks.values():
        b.instrs.sort(key=lambda x: x.address)
        if not b.instrs:
            b.succs = []
            continue
        term = b.instrs[-1]
        t = _terminator(term)
        next_start = _next_leader(leader_list, b.start)
        if t == "ret":
            b.succs = []
        elif t == "jmp":
            tgt = _jump_target(term)
            b.succs = [tgt] if tgt is not None else []
        elif t == "jcc":
            tgt = _jump_target(term)
            b.succs = [next_start, tgt] if tgt is not None else [next_start]
        else:
            if next_start is not None:
                b.succs = [next_start]
            else:
                b.succs = []
    for b in blocks.values():
        for s in b.succs:
            if s in blocks:
                blocks[s].preds.append(b.start)
    return insns, blocks


def _block_for(blocks, leader_list, addr):
    for ls in reversed(leader_list):
        if ls <= addr:
            return blocks[ls]
    return blocks[leader_list[0]]


def _next_leader(leader_list, start):
    for ls in leader_list:
        if ls > start:
            return ls
    return None
