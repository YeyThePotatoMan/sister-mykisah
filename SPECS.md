# AGENTS.md — SRE Decompiler Framework (ELF x86-64 → C++ Pseudocode)

Panduan kerja untuk agent yang akan membangun repo ini. Baca seluruh file ini sebelum menulis kode apa pun.

## 1. Ringkasan Tugas

Bangun aplikasi desktop GUI yang menerima binary ELF64 x86-64 hasil kompilasi C++ (g++, `-O1 -fno-inline -fno-omit-frame-pointer -no-pie`, tanpa obfuscation) dan menghasilkan rekonstruksi kode C++ per fungsi, lengkap dengan daftar fungsi, quick search, tampilan address+line, tampilan assembly/opcode mentah, dan navigasi antar fungsi lewat klik pada function call. Program tidak wajib menangani exception, template kompleks, multiple inheritance, virtual function, RTTI, atau optimasi -O2/-O3 tingkat lanjut (semua itu masuk kategori bonus/best-effort).

## 2. Batasan Wajib (jangan dilanggar)

- Input **wajib** ELF64, x86-64 little-endian, System V AMD64 ABI. Asumsikan symbol table (`.symtab`) tidak di-strip — ini konsisten dengan output default `g++` tanpa flag `-s`.
- Harus **GUI desktop**, bukan CLI/TUI/web.
- **Dilarang** pakai library/framework decompiler siap pakai (Ghidra headless, Binary Ninja API, r2/radare2 bindings, retdec, angr sebagai decompiler). Tujuannya membangun sendiri logika disassembly-to-pseudocode.
- Library **disassembler instruksi x86-64 boleh dipakai** (lihat rasionalisasi di bagian 3) — tapi seluruh logika CFG recovery, structuring, stack/type recovery, dan code emission harus buatan sendiri, bukan dari library.
- Fokus utama harus tuntas dulu sebelum bonus. Urutan prioritas: (1) load binary + daftar fungsi + quick search, (2) tampilan asm/opcode + address/line, (3) navigasi antar fungsi via klik call, (4) rekonstruksi C++ (CFG → struktur if/while/for → ekspresi), baru (5) bonus call graph, (6) bonus O2/O3 + PIE, (7) bonus binary patching.
- **Jangan overkill.** Tidak perlu type inference lengkap ala Hex-Rays, tidak perlu SSA form, tidak perlu decompile lintas compiler (cukup g++). Heuristik yang "masuk akal" lebih diutamakan daripada precision sempurna — soal sudah eksplisit bilang hasil tidak harus identik.

## 3. Keputusan Teknis

- **Bahasa: Python 3.11+.** Bahasa dibebaskan; Python dipilih karena iterasi cepat untuk logika parsing/CFG/structuring yang berat di logika, bukan di performa runtime, dan ekosistem GUI-nya matang.
- **GUI framework: PySide6 (Qt for Python).** Alasan: binding resmi Qt (LGPL, aman dipakai bebas), widget siap pakai untuk tree/list/text-edit dengan syntax highlight custom, dan `QGraphicsView` cocok untuk call graph yang bisa di-zoom/pan (bonus).
- **ELF parsing: hand-rolled, pakai modul `struct` bawaan Python — bukan `pyelftools`.** Alasan: format ELF64 header/section header/symbol table adalah struct biner tetap yang terdokumentasi jelas (System V ABI spec), parsing manual tidak makan banyak kode, dan ini bagian inti dari "mengerti reverse engineering" yang dinilai — jadi tidak pantas diserahkan ke library.
- **Disassembly instruksi: Capstone (`capstone` engine, mode `CS_ARCH_X86 + CS_MODE_64`).** Alasan: tabel decoding x86-64 penuh dengan encoding varian (prefix, ModRM, SIB, immediate berbagai ukuran) yang kalau ditulis manual akan menghabiskan sebagian besar waktu proyek tanpa menambah nilai pembelajaran inti (nilai pembelajaran ada di CFG recovery & structuring, bukan di instruction decoding). Ini sama seperti memakai OpenSSL untuk primitif crypto pada proyek VPN — primitif rendah boleh dari library, logika sistemnya buatan sendiri.
- **Tidak pakai** pyelftools, tidak pakai decompiler/IR framework siap pakai (LLVM IR, Ghidra P-code, dsb).

## 4. Arsitektur

```
                    ┌────────────┐
   binary.elf ───►  │ elf_loader │  parse header, sections, symtab → List[Function{name,addr,size}]
                    └─────┬──────┘
                          ▼
                    ┌────────────┐
                    │disassembler│  capstone linear sweep per fungsi → List[Instruction]
                    └─────┬──────┘
                          ▼
                    ┌────────────┐
                    │    cfg     │  leader detection → List[BasicBlock], edges
                    └─────┬──────┘
                          ▼
                    ┌────────────┐
                    │     ir     │  instruksi asm → IR statement sederhana per block
                    └─────┬──────┘
              ┌───────────┼───────────┐
              ▼           ▼           ▼
        stack_vars   callconv    structurer      (dominator/back-edge → if/while/for AST)
              └───────────┼───────────┘
                          ▼
                    ┌────────────┐
                    │  emitter   │  AST → teks pseudocode C++ + mapping line→address
                    └─────┬──────┘
                          ▼
                    ┌────────────┐
                    │    gui     │  function list + search, code view, asm view, (bonus) graph view, (bonus) patcher
                    └────────────┘
```

Semua fungsi diproses lazy (on-demand saat user klik fungsi di list), bukan seluruh binary di-decompile di awal — supaya binary besar tetap responsif dibuka.

## 5. Struktur Proyek

```
decompiler/
├── requirements.txt          # pyside6, capstone
├── README.md
├── explanation.md
├── src/
│   ├── main.py                # entry point, buka QApplication + MainWindow
│   ├── elf_loader.py          # ELF64 header/section/symtab parser manual
│   ├── disassembler.py        # wrap capstone, disassemble per function range
│   ├── cfg.py                 # BasicBlock, leader detection, edges, (bonus) dominator utk deteksi back-edge
│   ├── ir.py                  # IRStmt/IRExpr node, translate instruksi umum -O1 ke IR
│   ├── stack_vars.py          # deteksi operand [rbp±imm] → StackVar, naming var_XX/arg_XX
│   ├── callconv.py            # live-in register analysis rdi/rsi/rdx/rcx/r8/r9 → parameter list
│   ├── structurer.py          # CFG+IR → AST (If, While, DoWhile, Block, Return, Goto fallback)
│   ├── emitter.py             # AST → string pseudocode C++, simpan line→address map
│   ├── strings.py             # scan .rodata utk string literal, resolve lea [rip+disp] → literal
│   ├── symbols.py             # resolve call target → nama fungsi / nama PLT (printf@plt, dst)
│   ├── callgraph.py           # (bonus) bangun edge antar fungsi dari instruksi call
│   ├── patcher.py             # (bonus) live binary patching, in-memory buffer + export
│   └── gui/
│       ├── main_window.py     # layout utama: panel kiri function list, kanan tab code/asm/(graph)
│       ├── function_list.py   # QListWidget + QLineEdit filter (quick search)
│       ├── code_view.py       # QPlainTextEdit read-only + gutter address/line, klik call → navigate
│       ├── asm_view.py        # tabel address | opcode bytes | mnemonic | operand
│       ├── graph_view.py      # (bonus) QGraphicsView zoomable, node = fungsi, klik → navigate
│       └── patch_dialog.py    # (bonus) form edit operand/byte, apply live
├── test/
│   ├── samples/                       # source .cpp uji
│   │   ├── basic_arith.cpp
│   │   ├── control_flow.cpp
│   │   ├── functions_calls.cpp
│   │   ├── arrays_strings.cpp
│   │   ├── structs_basic.cpp
│   │   └── zeta.cpp                   # program gabungan, dipakai sbg contoh utama di demo
│   ├── build.sh                       # compile semua sample dgn flag wajib + varian bonus (O2/O3/PIE)
│   └── manual-test-notes.md           # checklist verifikasi manual per binary (GUI susah diotomasi penuh)
└── proof/
    └── screenshots/
```

## 6. Model Data Inti

```python
class Function:  name: str; addr: int; size: int; end: int

class Instruction:  addr: int; bytes: bytes; mnemonic: str; op_str: str

class BasicBlock:  start: int; end: int; instrs: list[Instruction]; succs: list[int]; preds: list[int]

class StackVar:  offset: int; name: str; size: int   # name = f"var_{abs(offset):x}" atau f"arg_{n}"

class IRStmt: ...  # Assign(dst_expr, src_expr) | Cmp(a,b) | Call(target, args) | Ret(val|None) | CondJump(cond, true_blk, false_blk) | Jump(blk)
class IRExpr: ...  # Reg | Imm | StackVarRef | MemRef | BinOp(op,l,r) | CallExpr

class ASTNode: ...  # Block([stmt]) | If(cond, then, else_) | While(cond, body) | DoWhile(cond, body) | ExprStmt(e) | ReturnStmt(e) | Goto(label) | Label(name)
```

## 7. Spesifikasi Alur Tiap Modul

### elf_loader.py
Parse `Elf64_Ehdr` (magic, `e_type` utk deteksi `ET_EXEC` vs `ET_DYN`/PIE, `e_machine` harus `EM_X86_64`), iterasi `Elf64_Shdr` cari `.text`/`.rodata`/`.symtab`/`.strtab`. Dari `.symtab` ambil entry `st_info` bertipe `STT_FUNC` dengan `st_shndx` menunjuk `.text` → jadi `Function`. Kalau `.symtab` kosong (edge case), fallback minimal: cari `_start`/`main` lewat entry point saja, sisanya boleh unsupported (bukan fokus penilaian utama).

### disassembler.py
Untuk tiap `Function`, linear sweep pakai `capstone` dari `addr` sampai `addr+size`. Simpan list `Instruction` mentah — ini juga yang langsung dipakai untuk panel asm/opcode (requirement wajib "tampilkan opcode pada format assembly").

### cfg.py
Leader = instruksi pertama fungsi, target `jmp`/`jcc`, instruksi setelah `jcc`/`ret`. Bentuk `BasicBlock` per rentang leader-ke-leader-berikutnya, isi `succs`/`preds` dari instruksi terakhir tiap block (`jmp` unconditional → 1 succ, `jcc` → 2 succ, `ret` → 0 succ, fallthrough → succ berikutnya).

### stack_vars.py
Scan seluruh operand instruksi tiap fungsi untuk pola `[rbp - 0x..]` atau `[rbp + 0x..]`. Offset negatif → local var, offset positif kecil (setelah saved rbp/return addr, umumnya mulai `+0x10`) → argumen yang di-spill compiler ke stack. Kumpulkan mapping offset→`StackVar` sekali per fungsi supaya nama konsisten dipakai ulang.

### callconv.py
Analisis live-in sederhana: scan instruksi awal fungsi (sebelum register tsb ditulis), tandai register argumen (`rdi/edi`, `rsi/esi`, `rdx/edx`, `rcx/ecx`, `r8d/r8`, `r9d/r9`) yang dibaca duluan sebagai parameter dengan urutan tetap ABI. Tidak perlu deteksi jumlah argumen sempurna — heuristik "dipakai sebelum ditulis di awal fungsi" cukup untuk kasus -O1 tanpa optimasi agresif.

### ir.py
Translate pola instruksi umum gcc -O1 (bukan seluruh ISA x86-64):
- `mov/movzx/movsx/lea` → `Assign`
- `add/sub/imul/idiv/and/or/xor/shl/shr` → `Assign(dst, BinOp(op, dst, src))`
- `cmp/test` diikuti `jcc` → `CondJump` dengan operator hasil translasi kondisi (`je→==`, `jne→!=`, `jg/jnle→>`, `jl/jnge→<`, `jge→>=`, `jle→<=`, dst)
- `call` → `Call` (resolve target via `symbols.py`)
- `ret` → `Ret(eax/rax kalau dipakai sebelum return, else None)`
- Instruksi yang tidak dikenali (tanda O2/O3/vectorized best-effort) → di-skip dari IR tapi tetap muncul di panel asm, dan diberi komentar placeholder di pseudocode (`/* unhandled: <mnemonic> */`) daripada bikin decompiler crash.

### structurer.py
1. Hitung dominator tree sederhana (iterative dataflow) untuk deteksi back-edge (edge ke block yang men-dominasi block asal) → tandai sebagai loop (while/do-while tergantung posisi condition check di awal/akhir).
2. Untuk sisa CFG acyclic, cari pola diamond (satu `CondJump` yang dua cabangnya konvergen ke block yang sama) → `If`/`If-Else`.
3. Block yang tidak match pola dikenali (irreducible/switch kompleks) → fallback emit sebagai `Label` + `Goto` apa adanya. Ini eksplisit diperbolehkan oleh soal ("tidak harus identik... asal alur kontrol masuk akal").

### emitter.py
Traverse AST, emit teks C++ dengan indentasi standar, setiap statement dicatat range address sumbernya → dipakai `code_view.py` untuk highlight sinkron dgn `asm_view.py` dan untuk klik-navigasi.

### strings.py & symbols.py
`strings.py`: baca `.rodata`, untuk tiap `lea reg, [rip+disp]` cek apakah target menunjuk ke byte printable-null-terminated di `.rodata` → substitusi jadi literal string di emitter.
`symbols.py`: resolve alamat target `call` — kalau match `Function` lokal pakai namanya, kalau match entri PLT (butuh baca `.rela.plt`+`.dynsym`) pakai `nama@plt` (mis. `printf@plt`), kalau tidak dikenali pakai `sub_<hex>`.

## 8. Spesifikasi GUI (requirement wajib)

- **Panel kiri**: daftar fungsi (`function_list.py`), dgn kotak search di atas yang filter live by substring (quick search, requirement wajib). Klik nama fungsi → load/decompile on-demand → tampil di panel kanan.
- **Panel kanan, tab "Pseudocode"** (`code_view.py`): teks C++ hasil rekonstruksi, gutter kiri tampilkan nomor line dan address heksadesimal (requirement wajib "address pada binary, tampilan line"). Nama fungsi yang dipanggil (`foo(...)`) di-highlight dan clickable → navigate ke fungsi tsb (requirement wajib "forward ke tampilan antarmuka fungsi lain").
- **Panel kanan, tab "Assembly"** (`asm_view.py`): tabel `address | opcode bytes | mnemonic operand` (requirement wajib "opcode pada format assembly"), baris ter-highlight sinkron kalau user klik line di tab Pseudocode.
- **(Bonus) tab "Call Graph"** (`graph_view.py`): `QGraphicsView` + `QGraphicsScene`, node per fungsi, edge dari hasil `callgraph.py`. Zoom via scroll wheel (`scale()` pada view), pan via drag. Klik node → pindah ke tab Pseudocode fungsi tsb.
- **(Bonus) Binary Patching** (`patch_dialog.py` + `patcher.py`): dari tab Assembly, user pilih instruksi → dialog edit (ganti immediate operand, atau NOP-kan instruksi). Scope dibatasi ke patch yang **tidak mengubah panjang instruksi** (immediate replace dalam ukuran sama, atau overwrite jadi `0x90` NOP sepanjang instruksi asli) supaya tidak perlu re-linker/relocator penuh. Setelah apply: buffer biner di memori di-update, re-disassemble fungsi terkait, refresh tab Pseudocode + Assembly, dan kalau tab Call Graph pernah dibuka, refresh label/tooltip node terkait juga (real-time sesuai requirement bonus). Sediakan tombol "Save patched binary as...".

## 9. Cakupan yang Sengaja Tidak Ditangani

Sesuai soal, boleh diabaikan (tidak perlu defensive engineering berlebihan, cukup jangan crash — fallback ke asm-only view kalau ketemu): exception handling (`.eh_frame`/landing pad), C++ template kompleks, multiple inheritance (layout vtable ganda), virtual function/vtable dispatch, RTTI (`typeinfo`), serta instruksi hasil optimasi -O2/-O3 tingkat lanjut (auto-vectorization SSE/AVX, aggressive strength reduction). O2/O3 & PIE tetap dicoba best-effort di fase bonus, prioritas rendah.

## 10. Build & Run

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt   # PySide6, capstone
python src/main.py
```

`test/build.sh` mengompilasi seluruh sample di `test/samples/` persis dengan flag wajib dari soal (`-O1 -fno-inline -fno-omit-frame-pointer -no-pie`) ke `test/samples/bin/`, plus varian bonus (`-O2`, `-O3`, tanpa `-no-pie`) ke subfolder terpisah supaya tidak tercampur dengan binary wajib saat testing utama.

## 11. Gaya Kode (wajib diikuti — sama seperti proyek lain)

- **Tanpa komentar** kecuali benar-benar perlu, dan kalau perlu cukup satu baris pendek (mis. `# back-edge = loop, deteksi via dominator`), bukan blok penjelasan panjang.
- Tidak perlu docstring per fungsi ala dokumentasi formal.
- Error handling secukupnya: kalau parsing/disassembly gagal pada satu fungsi, tangkap exception-nya, tampilkan fallback "raw asm only, decompile failed" untuk fungsi itu saja — jangan sampai satu fungsi bermasalah mematikan seluruh aplikasi.
- Hindari abstraksi berlebihan (tidak perlu plugin system, tidak perlu dependency injection, tidak perlu generic visitor pattern rumit — cukup fungsi/dataclass sederhana dan beberapa `if/elif` pada emitter/structurer).
- Dataclass (`@dataclass`) untuk model data di bagian 6, tanpa boilerplate getter/setter.

## 12. Alur Kerja Git & Konvensi Commit

Format sama seperti proyek lain: `feat: ...`, `fix: ...`, `ref: ...`, `test: ...`, `docs: ...`, `chore: ...`, satu kalimat ringkas bahasa Inggris, imperative, huruf kecil, tanpa titik akhir. Commit granular per unit kerja logis, timestamp disebar realistis (bukan burst di satu waktu), pakai:

```
GIT_AUTHOR_DATE="2026-08-14T10:15:00" GIT_COMMITTER_DATE="2026-08-14T10:15:00" \
git commit -m "feat: initialize project skeleton and empty main window"
```

Proyek ini jauh lebih besar dari VPN sebelumnya, jadi jadwal disebar ~3 minggu, dengan fitur inti dituntaskan dulu sebelum menyentuh bonus (call graph, O2/O3/PIE, patching ada di paruh akhir jadwal). Sesuaikan pesan dengan progres aktual — jangan commit kosong/palsu.

| # | Tanggal & jam | Pesan |
|---|---|---|
| 1 | 2026-08-14 09:40 | feat: initialize project skeleton and empty main window |
| 2 | 2026-08-14 11:20 | feat: add elf64 header struct parsing |
| 3 | 2026-08-14 15:50 | feat: parse section headers and locate text/rodata/symtab |
| 4 | 2026-08-14 21:10 | feat: extract function symbols from symtab into function list |
| 5 | 2026-08-15 13:00 | feat: integrate capstone for per-function linear disassembly |
| 6 | 2026-08-15 15:30 | fix: correct function size lookup for last symbol in symtab |
| 7 | 2026-08-16 10:20 | feat: add function list panel with quick search filter |
| 8 | 2026-08-16 14:45 | feat: add assembly view panel with address and opcode bytes |
| 9 | 2026-08-16 20:00 | ref: move disassembly caching to avoid redundant capstone calls |
| 10 | 2026-08-18 11:10 | feat: implement basic block leader detection |
| 11 | 2026-08-18 16:40 | feat: build cfg edges between basic blocks |
| 12 | 2026-08-19 12:15 | feat: add stack variable detection from rbp relative operands |
| 13 | 2026-08-19 19:30 | feat: add parameter recovery via register live-in heuristic |
| 14 | 2026-08-20 10:00 | feat: translate common -O1 instruction patterns into ir |
| 15 | 2026-08-20 14:20 | fix: handle movzx and movsx sign extension in ir translation |
| 16 | 2026-08-20 21:05 | feat: resolve call targets to local function names |
| 17 | 2026-08-21 11:30 | feat: resolve plt stub calls to library function names |
| 18 | 2026-08-21 16:00 | feat: extract string literals referenced via rip relative lea |
| 19 | 2026-08-22 13:40 | feat: implement dominator based back edge detection for loops |
| 20 | 2026-08-22 20:15 | feat: structure diamond patterns into if else nodes |
| 21 | 2026-08-23 15:00 | feat: structure back edges into while and do while nodes |
| 22 | 2026-08-23 22:30 | fix: fallback to goto label for unrecognized control patterns |
| 23 | 2026-08-24 12:00 | feat: emit pseudocode text from structured ast |
| 24 | 2026-08-24 17:45 | feat: map emitted lines to source address ranges |
| 25 | 2026-08-25 10:30 | feat: wire pseudocode view with clickable function calls |
| 26 | 2026-08-25 16:10 | feat: sync highlight between pseudocode and assembly views |
| 27 | 2026-08-26 11:00 | test: add sample cpp sources covering control flow and calls |
| 28 | 2026-08-26 14:30 | test: add build script compiling samples with required flags |
| 29 | 2026-08-26 20:00 | fix: handle unhandled mnemonics without crashing decompiler |
| 30 | 2026-08-27 13:15 | test: verify decompiled output against zeta sample manually |
| 31 | 2026-08-27 19:00 | fix: correct nested if else block boundary detection |
| 32 | 2026-08-28 15:00 | docs: write readme with usage and architecture summary |
| 33 | 2026-08-29 11:20 | feat: build call graph edges from resolved call instructions |
| 34 | 2026-08-29 17:00 | feat: add zoomable call graph view with clickable nodes |
| 35 | 2026-08-30 12:40 | feat: add best effort support for pie relative addressing |
| 36 | 2026-08-30 19:10 | feat: add best effort handling for O2 O3 instruction patterns |
| 37 | 2026-08-31 14:00 | feat: implement live immediate operand patching |
| 38 | 2026-08-31 20:30 | feat: refresh pseudocode and graph view after live patch |
| 39 | 2026-09-01 13:00 | feat: add save patched binary to file |
| 40 | 2026-09-01 18:20 | docs: write explanation document with architecture and demo script |
| 41 | 2026-09-02 11:00 | chore: polish ui spacing and add missing edge case guards |
| 42 | 2026-09-02 15:30 | docs: add manual test notes and screenshots to proof folder |

## 13. Rencana Pengujian & Bukti

GUI susah diuji otomatis penuh, jadi kombinasi: build otomatis + verifikasi manual terdokumentasi.

1. `test/build.sh` compile semua sample → binary wajib (`-O1 -fno-inline -fno-omit-frame-pointer -no-pie`) dan varian bonus.
2. `test/manual-test-notes.md` berisi checklist per binary:
   - Function list muncul lengkap dan quick search berfungsi.
   - Untuk minimal 1 fungsi ber-loop dan 1 fungsi ber-percabangan: bandingkan pseudocode hasil vs source asli, catat kemiripan struktur kontrolnya.
   - Klik function call di pseudocode → berhasil pindah ke fungsi tujuan.
   - Tab Assembly menampilkan address+opcode bytes+mnemonic yang cocok dengan `objdump -d` sebagai sanity check silang.
   - (Bonus) Call graph muncul, bisa zoom in/out, klik node pindah fungsi.
   - (Bonus) Patch satu immediate value / NOP satu instruksi, verifikasi pseudocode+asm+node graph ter-update live, lalu export binary hasil patch dan jalankan untuk konfirmasi perubahan perilaku sesuai patch.
3. Screenshot tiap poin checklist disimpan ke `proof/screenshots/`.
4. Kalau membuat video demo (bonus 3 poin), ikuti skrip di `explanation.md` bagian 15 di bawah — kalau tidak sempat video, dokumen `proof/` + `explanation.md` jadi bukti pengganti.

## 14. Isi README.md yang Harus Dihasilkan

- Fitur yang diimplementasikan (wajib vs bonus, tandai mana yang selesai).
- Pilihan teknis: Python + PySide6 + Capstone, dengan alasan singkat (rujuk bagian 3, tulis ulang dengan bahasa sendiri).
- Cara build & run (bagian 10).
- Batasan yang disadari (bagian 9).
- Struktur folder singkat.

## 15. Isi explanation.md yang Harus Dihasilkan

Dokumen ini untuk dipakai sendiri sebagai bahan baca ulang + naskah demo video, jadi harus lebih naratif dan teknikal dibanding README:

1. **Overview arsitektur** — diagram alur bagian 4, dijelaskan ulang per tahap dengan bahasa naratif.
2. **Penjelasan tiap algoritma kunci**: leader-based basic block detection, dominator-based back-edge/loop detection, diamond-pattern if/else structuring, stack variable recovery via rbp offset, calling convention recovery via live-in register analysis, string/symbol resolution. Untuk tiap algoritma: masalah yang diselesaikan, kenapa heuristik ini dipilih, dan keterbatasannya.
3. **Pemetaan requirement soal → implementasi**: checklist eksplisit tiap poin requirement wajib dan bonus, dengan pointer ke modul/file yang mengimplementasikannya.
4. **Skrip demo langkah-demi-langkah** (dipakai langsung sebagai storyboard video):
   1. Buka aplikasi, load `zeta` (binary hasil `test/build.sh`).
   2. Tunjukkan daftar fungsi + pakai quick search cari salah satu fungsi.
   3. Klik fungsi → tunjukkan tab Pseudocode (address/line di gutter) berdampingan dgn tab Assembly (opcode).
   4. Klik salah satu function call di pseudocode → tunjukkan navigasi ke fungsi lain.
   5. (Bonus) Buka tab Call Graph, zoom in/out, klik node.
   6. (Bonus) Lakukan live patch di tab Assembly, tunjukkan pseudocode+graph ter-update, lalu jalankan hasil export utk buktikan perubahan perilaku.
5. **Keterbatasan yang diketahui** (bagian 9, tulis ulang lebih naratif) supaya jelas saat demo kalau ditanya kenapa sesuatu tidak ditangani.
6. **Perbandingan hasil**: 1-2 contoh side-by-side source asli vs pseudocode hasil rekonstruksi, dengan catatan bagian mana yang cocok dan mana yang berbeda penamaan/struktur.

## 16. Checklist Akhir

- [ ] Bisa load ELF64 x86-64 hasil `g++ -O1 -fno-inline -fno-omit-frame-pointer -no-pie` tanpa error.
- [ ] Daftar fungsi tampil, quick search berfungsi.
- [ ] Klik fungsi → tampil pseudocode dengan address+line, dan tab assembly dengan opcode.
- [ ] Klik function call di pseudocode → navigasi ke fungsi terkait.
- [ ] Struktur kontrol (if/else, while/for) hasil rekonstruksi masuk akal dibanding source asli pada seluruh sample uji.
- [ ] Tidak ada dependency ke decompiler/IR framework siap pakai.
- [ ] Komentar kode minimal, one-liner, hanya di tempat perlu.
- [ ] Histori git bertahap sesuai konvensi, timestamp realistis, bonus dikerjakan setelah fitur wajib tuntas.
- [ ] README.md dan explanation.md lengkap sesuai bagian 14 & 15.
- [ ] (Bonus) Call graph zoomable + clickable node.
- [ ] (Bonus) O2/O3 dan PIE best-effort tidak crash, minimal fallback raw asm.
- [ ] (Bonus) Live binary patching + refresh real-time ke pseudocode/asm/graph + export binary hasil patch.
