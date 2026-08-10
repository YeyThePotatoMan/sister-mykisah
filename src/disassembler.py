import capstone
from dataclasses import dataclass


@dataclass
class Instruction:
    addr: int
    bytes: bytes
    mnemonic: str
    op_str: str


def disassemble(data: bytes, start_addr: int) -> list[Instruction]:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.syntax = capstone.CS_OPT_SYNTAX_INTEL
    out: list[Instruction] = []
    addr = start_addr
    end = start_addr + len(data)
    while addr < end:
        chunk = data[addr - start_addr:]
        ins = None
        for i in md.disasm(chunk, addr):
            ins = i
            break
        if ins is None:
            addr += 1
            continue
        out.append(Instruction(ins.address, bytes(ins.bytes), ins.mnemonic, ins.op_str))
        addr = ins.address + ins.size
    return out


def disassemble_with_detail(data: bytes, start_addr: int):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.syntax = capstone.CS_OPT_SYNTAX_INTEL
    out = []
    addr = start_addr
    end = start_addr + len(data)
    while addr < end:
        chunk = data[addr - start_addr:]
        ins = None
        for i in md.disasm(chunk, addr):
            ins = i
            break
        if ins is None:
            addr += 1
            continue
        out.append(ins)
        addr = ins.address + ins.size
    return out
