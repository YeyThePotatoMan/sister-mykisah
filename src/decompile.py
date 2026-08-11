from dataclasses import dataclass, field
from .elf_loader import ElfFile, Function
from .disassembler import disassemble
from .cfg import build_cfg
from .stack_vars import detect_stack_vars
from .callconv import recover_params
from .ir import Translator, RetStmt, Reg
from .structurer import Structurer
from .emitter import Emitter


@dataclass
class InstructionView:
    addr: int
    bytes: bytes
    mnemonic: str
    op_str: str


@dataclass
class DecompileResult:
    name: str
    addr: int
    size: int
    asm: list
    code_lines: list
    call_sites: dict
    error: str = None


def load_binary(path: str) -> ElfFile:
    return ElfFile(path)


def disassemble_function(elf: ElfFile, func: Function):
    data = elf.get_function_bytes(func)
    return disassemble(data, func.addr)


def decompile_function(elf: ElfFile, func: Function) -> DecompileResult:
    try:
        data = elf.get_function_bytes(func)
        if not data:
            raise ValueError("empty function bytes")
        insns, blocks = build_cfg(data, func.addr)
        asm = [InstructionView(i.address, bytes(i.bytes), i.mnemonic, i.op_str) for i in insns]
        stack_vars = detect_stack_vars(blocks)
        params = recover_params(blocks)
        translator = Translator(elf, stack_vars, params)
        struct = Structurer(blocks, func.addr)
        returns_value = False
        for b in blocks.values():
            plain, term = translator.translate(b)
            struct.set_block_info(b.start, plain, term)
            if isinstance(term, RetStmt) and not (isinstance(term.value, Reg) and term.value.name == "rax"):
                returns_value = True
            for s in plain:
                if isinstance(s, RetStmt) and not (isinstance(s.value, Reg) and s.value.name == "rax"):
                    returns_value = True
        ast = struct.structure()
        emitter = Emitter()
        text, lines = emitter.emit_function(func, ast, params, returns_value)
        call_sites = {}
        for b in blocks.values():
            plain, term = struct.info.get(b.start, ([], None))
            for s in plain:
                if s.__class__.__name__ == "CallStmt":
                    call_sites[s.addr] = s.name
        return DecompileResult(func.name, func.addr, func.size, asm, lines, call_sites)
    except Exception as e:
        import traceback
        return DecompileResult(func.name, func.addr, func.size, [], [], {},
                               error="%s\n%s" % (e, traceback.format_exc()))
