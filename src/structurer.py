from dataclasses import dataclass, field
from .ir import Assign, CallStmt, RetStmt, CondJump


@dataclass
class Block:
    body: list
    addr: int = 0


@dataclass
class If:
    cond: object
    then_: object
    else_: object
    addr: int = 0


@dataclass
class While:
    cond: object
    body: object
    addr: int = 0


@dataclass
class DoWhile:
    cond: object
    body: object
    addr: int = 0


@dataclass
class Goto:
    target: int
    addr: int = 0


@dataclass
class Label:
    addr: int = 0


EXIT = -1


def _compute_idoms(graph, start, nodes):
    dom = {start: {start}}
    for n in nodes:
        if n != start:
            dom[n] = set(nodes)
    changed = True
    while changed:
        changed = False
        for n in nodes:
            if n == start:
                continue
            preds = [p for p in nodes if n in graph.get(p, [])]
            if not preds:
                continue
            new = set.intersection(*[dom[p] for p in preds]) | {n}
            if new != dom[n]:
                dom[n] = new
                changed = True
    idom = {start: start}
    for n in nodes:
        if n == start:
            continue
        doms = dom[n] - {n}
        cand = None
        for d in doms:
            if all(d2 == d or d in dom[d2] for d2 in doms):
                cand = d
                break
        idom[n] = cand
    return idom, dom


class Structurer:
    def __init__(self, blocks, entry):
        self.blocks = blocks
        self.entry = entry
        self.info = {}
        self.addrs = set(blocks.keys()) | {EXIT}
        self._analyze()
        self.on_stack = set()

    def _analyze(self):
        fwd = {a: list(self.blocks[a].succs) for a in self.blocks}
        self.idom, self.dom = _compute_idoms(fwd, self.entry, set(self.blocks.keys()))
        self.loop_headers = set()
        for a in self.blocks:
            for s in self.blocks[a].succs:
                if s in self.dom.get(a, set()):
                    self.loop_headers.add(s)
        back = set()
        for a in self.blocks:
            for s in self.blocks[a].succs:
                if s in self.loop_headers and a in self.dom.get(s, set()):
                    back.add((a, s))
        fsucc = {a: [s for s in fwd[a] if (a, s) not in back] for a in self.blocks}
        rev = {a: [] for a in self.addrs}
        for a in self.blocks:
            if not fsucc[a]:
                rev[EXIT].append(a)
            for s in fsucc[a]:
                if s in rev:
                    rev[s].append(a)
        self.ipostdom, _ = _compute_idoms(rev, EXIT, self.addrs)
        self.natural_loops = {}
        for h in self.loop_headers:
            back_srcs = [p for p in self.blocks[h].preds if h in self.dom.get(p, set())]
            loop = {h}
            work = list(back_srcs)
            while work:
                n = work.pop()
                if n in loop:
                    continue
                if h not in self.dom.get(n, set()):
                    continue
                loop.add(n)
                for p in self.blocks[n].preds:
                    if p != h:
                        work.append(p)
            self.natural_loops[h] = loop

    def set_block_info(self, addr, plain, term):
        self.info[addr] = (plain, term)

    def structure(self):
        return self._structure(self.entry, EXIT, None, None)

    def _recurse(self, s, follow, stops, skip_header):
        if s == EXIT:
            return None
        if s == follow:
            return None
        if stops and s in stops:
            return None
        if s in self.on_stack:
            return Goto(s)
        return self._structure(s, follow, stops, skip_header)

    def _structure(self, block, follow, stops, skip_header):
        if block == EXIT:
            return None
        if stops is None:
            stops = set()
        if block in self.loop_headers and block != skip_header:
            node = self._loop(block, follow, stops, block)
            rest = self._recurse(self.ipostdom.get(block, EXIT), follow, stops, skip_header)
            return self._wrap(node, rest)
        self.on_stack.add(block)
        plain, term = self.info.get(block, ([], None))
        succ = self.blocks[block].succs
        if isinstance(term, CondJump) and len(succ) == 2:
            node = self._if(block, plain, term, succ, follow, stops, skip_header)
            self.on_stack.discard(block)
            return node
        if len(succ) == 1 and succ[0] != block and succ[0] != follow and succ[0] not in stops:
            nxt = succ[0]
            rest = self._recurse(nxt, follow, stops, skip_header)
            self.on_stack.discard(block)
            return Block(plain + [rest]) if rest else Block(plain)
        self.on_stack.discard(block)
        return Block(plain)

    def _wrap(self, node, rest):
        if rest is None:
            return node
        if isinstance(node, Block):
            return Block(node.body + [rest])
        return Block([node, rest])

    def _if(self, block, plain, term, succ, follow, stops, skip_header):
        jt = term.target
        ft = [s for s in succ if s != jt][0]
        f_if = self.ipostdom.get(block, EXIT)
        then_body = self._recurse(jt, f_if, stops, skip_header)
        else_body = self._recurse(ft, f_if, stops, skip_header)
        cond = term.cond
        if jt == follow or (stops and jt in stops):
            cond = self._negate(term.cond)
            then_body = Block([])
            if else_body is None:
                else_body = Block([])
        else:
            if then_body is None:
                then_body = Block([])
            if else_body is None:
                else_body = Block([])
        node = If(cond, then_body, else_body, block)
        rest = self._recurse(f_if, follow, stops, skip_header)
        if rest is None:
            return Block(plain + [node])
        return Block(plain + [node, rest])

    def _loop(self, header, follow, stops, skip_header):
        post = self.ipostdom.get(header, EXIT)
        succ = self.blocks[header].succs
        plain, term = self.info.get(header, ([], None))
        back = self._back_source(header)
        stops_loop = set(stops) if stops else set()
        stops_loop.update({header, post})
        if back == header:
            cond = term.cond if isinstance(term, CondJump) else self._fake_cond()
            return DoWhile(cond, Block(plain), header)
        if isinstance(term, CondJump) and post in succ and back is not None and back != header:
            body_entry = [s for s in succ if s != post][0]
            body = self._recurse(body_entry, header, stops_loop, header)
            return While(term.cond, body if body else Block([]), header)
        if back is None:
            body_entry = [s for s in succ if s != post and s != header]
            body_entry = body_entry[0] if body_entry else None
            if body_entry is None:
                return Block(plain)
            body = self._recurse(body_entry, header, stops_loop, header)
            return DoWhile(self._fake_cond(), body if body else Block([]), header)
        _, bterm = self.info.get(back, ([], None))
        cond = bterm.cond if isinstance(bterm, CondJump) else self._fake_cond()
        body = self._structure(header, back, stops_loop, header)
        if body is None:
            body = Block([])
        return DoWhile(cond, body, header)

    def _back_source(self, header):
        best = None
        for p in self.blocks[header].preds:
            if header in self.dom.get(p, set()):
                if isinstance(self.info.get(p, (None, None))[1], CondJump):
                    return p
                best = p
        return best

    def _negate(self, cond):
        from .ir import UnaryOp
        return UnaryOp("!", cond)

    def _fake_cond(self):
        from .ir import Imm
        return Imm(1)
