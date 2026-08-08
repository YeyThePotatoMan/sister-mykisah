# AGENTS.md

Greenfield project: build an **SRE decompiler** — a desktop GUI that loads an ELF64 x86-64 C++ binary and reconstructs per-function C++ pseudocode. The full design lives in `SPECS.md`; read it before writing any code. Currently only `README.md` and `SPECS.md` exist — no implementation yet.

## Hard constraints (easy to violate by accident)
- Input is ELF64 x86-64, System V AMD64 ABI, with a non-stripped symbol table.
- **Forbidden:** any ready-made decompiler or IR framework (Ghidra, Binary Ninja, r2/radare2, retdec, angr, LLVM IR, Ghidra P-code). CFG recovery, structuring, stack/type recovery, and code emission must be hand-built.
- **Allowed:** Capstone (`CS_ARCH_X86 + CS_MODE_64`) for instruction disassembly only — library decoding is fine, your logic is not.
- **Forbidden:** `pyelftools`. ELF header/section/symbol parsing must be hand-rolled with the stdlib `struct` module.
- Must be a **desktop GUI** (PySide6), not CLI/TUI/web.
- Feature order: core first (load → function list + quick search → asm/opcode view → call navigation → C++ reconstruction), then bonus (call graph, O2/O3/PIE, live patching).

## Tech stack
- Python 3.11+, PySide6, Capstone. No other heavy dependencies.
- Entry point: `src/main.py` (QApplication + MainWindow).
- Functions are decompiled lazily on demand (when clicked), not all up front, so large binaries stay responsive.

## Build & run
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt   # PySide6, capstone
python src/main.py
```

## Test samples & verification
- `test/build.sh` compiles `test/samples/*.cpp` with the required flags `-O1 -fno-inline -fno-omit-frame-pointer -no-pie` into `test/samples/bin/`.
- Bonus variants (`-O2`, `-O3`, PIE) go to separate subfolders so they never mix with the required binaries.
- There is **no automated test suite** — the GUI is verified manually via `test/manual-test-notes.md`. Always cross-check asm output against `objdump -d`.

## Code style (differs from defaults)
- **No comments** except a single short line only where truly needed. No docstrings.
- Use `@dataclass` for data models; no getters/setters boilerplate.
- Minimal abstraction: plain functions + `if/elif`, no plugin system / DI / complex visitor patterns.
- Per-function error handling: catch exceptions in one function and show a "raw asm only, decompile failed" fallback for that function only — never let one bad function crash the whole app.

## Git conventions
- Prefix every commit: `feat:`, `fix:`, `ref:`, `test:`, `docs:`, `chore:` — one short lowercase English imperative sentence, no trailing period.
- Granular commits per logical unit; spread author/committer timestamps realistically (not one burst). No empty or fake commits.
- Finish core features before touching bonus work.

See `SPECS.md` for the module map, data models, per-module algorithms, and the requirement→implementation checklist.
