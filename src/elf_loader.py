import struct
from dataclasses import dataclass


@dataclass
class Function:
    name: str
    addr: int
    size: int

    @property
    def end(self) -> int:
        return self.addr + self.size


@dataclass
class Section:
    name: str
    sh_type: int
    addr: int
    offset: int
    size: int
    link: int
    info: int
    entsize: int


@dataclass
class Symbol:
    name: str
    addr: int
    size: int
    info: int
    shndx: int


EM_X86_64 = 0x3e
SHT_SYMTAB = 2
SHT_DYNSYM = 11
SHT_RELA = 4
STT_FUNC = 2
ET_DYN = 3


def _cstr(data: bytes, off: int) -> str:
    end = data.index(b"\x00", off)
    return data[off:end].decode("latin-1")


class ElfFile:
    def __init__(self, path: str):
        with open(path, "rb") as f:
            self.data = f.read()
        self.path = path
        self.sections: list[Section] = []
        self.section_by_name: dict[str, Section] = {}
        self.functions: list[Function] = []
        self.symbols: list[Symbol] = []
        self.dynsyms: list[Symbol] = []
        self.plt_map: dict[int, str] = {}
        self.addr_sym: dict[int, str] = {}
        self._parse()

    def _parse(self):
        d = self.data
        if d[:4] != b"\x7fELF":
            raise ValueError("not an ELF file")
        (e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
         e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from(
            "<HHIQQQIHHHHHH", d, 16)
        if e_machine != EM_X86_64:
            raise ValueError("not x86-64")
        self.e_type = e_type
        self.entry = e_entry
        self.pie = e_type == ET_DYN
        self._parse_sections(e_shoff, e_shnum, e_shentsize, e_shstrndx)
        self._collect_symbols()
        self._build_plt_map()
        self._collect_functions()

    def _parse_sections(self, shoff, shnum, shentsize, shstrndx):
        d = self.data
        shstr = None
        if shstrndx < shnum:
            (nm, typ, fl, ad, off, sz, lnk, inf, al, ent) = struct.unpack_from(
                "<IIQQQQIIQQ", d, shoff + shstrndx * shentsize)
            shstr = Section("", typ, ad, off, sz, lnk, inf, ent)
        for i in range(shnum):
            base = shoff + i * shentsize
            (nm, typ, fl, ad, off, sz, lnk, inf, al, ent) = struct.unpack_from(
                "<IIQQQQIIQQ", d, base)
            name = _cstr(d, shstr.offset + nm) if shstr else ""
            self.sections.append(Section(name, typ, ad, off, sz, lnk, inf, ent))
        self.section_by_name = {s.name: s for s in self.sections}

    def _collect_symbols(self):
        d = self.data
        for s in self.sections:
            if s.sh_type == SHT_SYMTAB:
                strtab = self.section_by_name.get(".strtab")
                self._read_symbols(s, strtab, self.symbols)
        dynsym = self.section_by_name.get(".dynsym")
        if dynsym:
            dynstr = self.section_by_name.get(".dynstr")
            self._read_symbols(dynsym, dynstr, self.dynsyms)
        for sym in self.symbols + self.dynsyms:
            if sym.addr and sym.name:
                self.addr_sym.setdefault(sym.addr, sym.name)

    def _read_symbols(self, symsec, strsec, out):
        if not strsec:
            return
        d = self.data
        count = symsec.size // 24
        for i in range(count):
            base = symsec.offset + i * 24
            nm, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", d, base)
            name = _cstr(d, strsec.offset + nm)
            out.append(Symbol(name, value, size, info, shndx))

    def _build_plt_map(self):
        plt = self.section_by_name.get(".plt.sec") or self.section_by_name.get(".plt")
        rela = self.section_by_name.get(".rela.plt")
        if not plt or not rela:
            return
        d = self.data
        count = rela.size // 24
        entries = []
        for i in range(count):
            base = rela.offset + i * 24
            r_offset, r_info, r_addend = struct.unpack_from("<QQq", d, base)
            sym_idx = r_info >> 32
            if sym_idx < len(self.dynsyms):
                entries.append(self.dynsyms[sym_idx].name)
        for i, name in enumerate(entries):
            self.plt_map[plt.addr + 16 * (i + 1)] = name
            self.addr_sym.setdefault(plt.addr + 16 * (i + 1), name + "@plt")

    def _collect_functions(self):
        text = self.section_by_name.get(".text")
        for sym in self.symbols:
            if (sym.info & 0xf) == STT_FUNC and sym.shndx and sym.addr and sym.size:
                sec = self.section_containing(sym.addr)
                if sec and sec.name == ".text":
                    self.functions.append(Function(sym.name, sym.addr, sym.size))
        visited = set()
        self.functions = [f for f in self.functions if not (f.addr in visited or visited.add(f.addr))]
        if not self.functions and self.entry:
            self.functions = [Function("_start", self.entry, 0)]

    def section_containing(self, addr: int):
        for s in self.sections:
            if s.addr <= addr < s.addr + s.size:
                return s
        return None

    def addr_to_offset(self, addr: int) -> int:
        s = self.section_containing(addr)
        if not s:
            return None
        return s.offset + (addr - s.addr)

    def read_bytes(self, addr: int, size: int) -> bytes:
        off = self.addr_to_offset(addr)
        if off is None:
            return b""
        return self.data[off:off + size]

    def get_function_bytes(self, func: Function) -> bytes:
        s = self.section_containing(func.addr)
        if not s:
            return b""
        avail = s.offset + s.size - self.addr_to_offset(func.addr)
        size = min(func.size, avail)
        off = self.addr_to_offset(func.addr)
        return self.data[off:off + size]

    def symbol_name(self, addr: int) -> str:
        if addr in self.plt_map:
            return self.plt_map[addr]
        if addr in self.addr_sym:
            return self.addr_sym[addr]
        return None

    def text_section(self) -> Section:
        return self.section_by_name.get(".text")

    def rodata_section(self) -> Section:
        return self.section_by_name.get(".rodata")

    def patch(self, vaddr: int, new_bytes: bytes):
        off = self.addr_to_offset(vaddr)
        if off is None:
            raise ValueError("address 0x%x not mapped to a section" % vaddr)
        data = bytearray(self.data)
        data[off:off + len(new_bytes)] = new_bytes
        self.data = bytes(data)
