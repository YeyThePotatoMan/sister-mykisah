import capstone

from src.elf_loader import ElfFile
from src.disassembler import disassemble_with_detail


def _call_target(ins):
    if ins.mnemonic != "call":
        return None
    for op in ins.operands:
        if op.type == capstone.CS_OP_IMM:
            return op.imm
    return None


def build_call_graph(elf: ElfFile):
    edges = {}
    nodes = set()
    for fn in elf.functions:
        nodes.add(fn.name)
        data = elf.get_function_bytes(fn)
        called = set()
        if data:
            for ins in disassemble_with_detail(data, fn.addr):
                tgt = _call_target(ins)
                if tgt is None:
                    continue
                name = elf.symbol_name(tgt) or elf.plt_map.get(tgt) or ("0x%x" % tgt)
                called.add(name)
        edges[fn.name] = called
    return nodes, edges
