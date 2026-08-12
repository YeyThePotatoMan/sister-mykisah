# Sister - SRE Decompiler

A desktop GUI that loads an ELF64 x86-64 C++ binary and reconstructs per-function
C++ pseudocode. CFG recovery, structuring, stack/type recovery, and code emission
are all hand-built; only Capstone is used for instruction disassembly.

## Constraints

- Input: ELF64 x86-64, System V AMD64 ABI, non-stripped symbol table.
- Forbidden: Ghidra, Binary Ninja, r2/radare2, retdec, angr, LLVM IR, pyelftools.
- Allowed: Capstone (`CS_ARCH_X86 + CS_MODE_64`) for disassembly only.
- ELF parsing is hand-rolled with the stdlib `struct` module.

## Build and run

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt   # PySide6, capstone
bash test/build.sh                # compile samples into test/samples/bin/
python src/main.py
```

## Features

- Load an ELF binary, browse a function list with quick search.
- Per-function C++ reconstruction (lazy, on click) with asm/opcode panel.
- Clickable call sites for call navigation.
- Call graph view and live patching (bonus).

## Layout

- `src/elf_loader.py` - hand-rolled ELF64 parser.
- `src/disassembler.py` - Capstone linear sweep.
- `src/cfg.py` - basic blocks and control-flow edges.
- `src/ir.py` - instruction-to-IR translator.
- `src/structurer.py` - if/while/do-while recovery via dominators.
- `src/emitter.py` - AST to C++ text.
- `src/decompile.py` - pipeline orchestration.
- `src/gui/` - PySide6 desktop UI.
- `src/callgraph.py`, `src/patcher.py` - bonus features.
