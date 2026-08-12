# Manual test notes

The decompiler has no automated test suite. Verify the GUI manually.

## Build samples

```bash
bash test/build.sh
```

Produces `test/samples/bin/` (required `-O1 -fno-inline -fno-omit-frame-pointer -no-pie`),
plus `bin_O2`, `bin_O3`, `bin_pie` bonus variants.

## Launch

```bash
python src/main.py
```

## Checklist

1. File > Open binary, pick `test/samples/bin/control_flow`.
2. Function list shows `fact`, `sum_to`, `countdown`, `max3`, `abs_val`, `main`.
3. Click `fact` -> pseudocode shows `int fact(int a) { ... do { ... } while (...) }`.
4. Click `main` -> pseudocode + asm panel both populate; call sites in pseudocode
   (`_Z3fibi`, `_Z8is_primei`) are clickable and jump to the function.
5. Tools > Call graph opens a window with nodes per function and call edges.
6. Tools > Live patch: enter an address + hex bytes, apply, the current function
   re-decompiles with the patch in memory.
7. Cross-check asm panel against `objdump -d <binary>`.

## Known limitations

- Pseudocode is best-effort; loop conditions may appear inverted and empty
  then/else branches can occur.
- `main`/`_start` include stack canary (`fs:[0x28]`) and register moves.
- O2/O3/PIE binaries decompile but produce lower-quality output (bonus target).
