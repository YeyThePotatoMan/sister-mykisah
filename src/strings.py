from dataclasses import dataclass


@dataclass
class StrLit:
    addr: int
    value: str


def _printable(b: int) -> bool:
    return 32 <= b < 127 or b in (9, 10, 13)


def scan_strings(elf) -> list[StrLit]:
    sec = elf.rodata_section()
    out: list[StrLit] = []
    if not sec:
        return out
    raw = elf.data[sec.offset:sec.offset + sec.size]
    i = 0
    n = len(raw)
    while i < n:
        if _printable(raw[i]) and raw[i] != 0:
            j = i
            buf = bytearray()
            while j < n and _printable(raw[j]) and raw[j] != 0:
                buf.append(raw[j])
                j += 1
            if j - i >= 3 and (j >= n or raw[j] == 0):
                out.append(StrLit(sec.addr + i, buf.decode("latin-1")))
            i = j
        else:
            i += 1
    return out


def string_at(elf, addr: int):
    for s in scan_strings(elf):
        if s.addr == addr:
            return s.value
        if s.addr < addr < s.addr + len(s.value) + 1:
            return None
    return None
