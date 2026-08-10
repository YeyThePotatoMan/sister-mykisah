from dataclasses import dataclass


@dataclass
class FuncRef:
    addr: int
    name: str


def resolve_call(elf, target: int) -> str:
    name = elf.symbol_name(target)
    if name:
        return name
    return f"sub_{target:x}"
