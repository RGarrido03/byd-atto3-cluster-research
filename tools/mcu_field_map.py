#!/usr/bin/env python3
"""Symbolic bitfield tracer for the instrument-cluster MCU frames.

Disassembles Instrument::ProcessData_0xNN() from the unstripped Launcher ELF
and recovers, for every written field of the decoded state struct, which bits
of which frame byte it comes from.  Used to generate docs/08-mcu-frame-map.md.

Usage: mcu_field_map.py <Launcher> [--md]
"""
import cxxfilt, struct, sys
from elftools.elf.elffile import ELFFile
from capstone import *
from capstone.arm import *
from capstone.arm_const import (
    ARM_CC_EQ, ARM_CC_NE, ARM_CC_HS, ARM_CC_LO, ARM_CC_MI, ARM_CC_PL,
    ARM_CC_VS, ARM_CC_VC, ARM_CC_HI, ARM_CC_LS, ARM_CC_GE, ARM_CC_LT,
    ARM_CC_GT, ARM_CC_LE, ARM_CC_AL, ARM_CC_INVALID,
    ARM_SFT_INVALID, ARM_SFT_LSL, ARM_SFT_LSR,
)

CCNAME = {
    ARM_CC_EQ: 'eq', ARM_CC_NE: 'ne', ARM_CC_HS: 'cs', ARM_CC_LO: 'cc',
    ARM_CC_MI: 'mi', ARM_CC_PL: 'pl', ARM_CC_VS: 'vs', ARM_CC_VC: 'vc',
    ARM_CC_HI: 'hi', ARM_CC_LS: 'ls', ARM_CC_GE: 'ge', ARM_CC_LT: 'lt',
    ARM_CC_GT: 'gt', ARM_CC_LE: 'le', ARM_CC_AL: 'al',
}

# Global decoded-state struct base (Instrument's static instance).
BASE = 0x1cec68
FRAME_OFF = [4 + 8 * i for i in range(7)]   # frame N data at BASE + FRAME_OFF[N]


BRANCH_CC = ('beq', 'bne', 'bhi', 'bls', 'bgt', 'ble', 'bge', 'blt', 'bcs', 'bcc', 'bmi', 'bpl', 'bvs', 'bvc')


class V:
    """Symbolic 32-bit value: optional per-bit origin list + fallback expr."""
    __slots__ = ('bits', 'expr')

    def __init__(self, bits=None, expr=None):
        self.bits = bits
        self.expr = expr


def unknown(name):
    return V(None, name)


def is_v(x):
    return isinstance(x, V)


def shift_bits(bits, k, left=True):
    out = [None] * 32
    for i, b in enumerate(bits):
        if b is None:
            continue
        j = i + k if left else i - k
        if 0 <= j < 32:
            out[j] = b
    return out


def bitstr(bits):
    """Human-readable origin expression, e.g. 'b2[5:4]<<4 | b3[0]'."""
    groups = {}
    for i, b in enumerate(bits):
        if b is None or b[0] != 'b':
            continue
        _, by, bi = b
        groups.setdefault(by, []).append((i, bi))
    runs = []
    for by in sorted(groups):
        pairs = sorted(groups[by])
        cur = [(by, pairs[0])]
        for p in pairs[1:]:
            if p[0] == cur[-1][1][0] + 1 and p[1] == cur[-1][1][1] + 1:
                cur.append((by, p))
            else:
                runs.append(cur)
                cur = [(by, p)]
        runs.append(cur)
    res = []
    for run in runs:
        by = run[0][0]
        i0, bi0 = run[0][1]
        i1, bi1 = run[-1][1]
        rng = f'{bi1}:{bi0}' if bi1 > bi0 else f'{bi0}'
        # slice value = (byte >> bi0) & mask, placed at output bit i0
        res.append(f'b{by}[{rng}]' + (f'<<{i0}' if i0 > 0 else ''))
    return ' | '.join(res) if res else None


class Machine:
    def __init__(self, path):
        self.e = ELFFile(open(path, 'rb'))
        self.text = [s for s in self.e.iter_sections() if s.name == '.text'][0]
        self.tb = self.text.data()
        self.taddr = self.text['sh_addr']
        self.syms = sorted((s['st_value'], s['st_size'], s.name)
                           for s in self.e.get_section_by_name('.symtab').iter_symbols()
                           if s['st_info']['type'] == 'STT_FUNC' and s['st_value'])
        self.md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        self.md.detail = True
        self.fields = {}
        for s in self.e.get_section_by_name('.symtab').iter_symbols():
            if s['st_info']['type'] == 'STT_OBJECT':
                nm = s.name
                try:
                    nm = cxxfilt.demangle(nm)
                except Exception:
                    pass
                self.fields[s['st_value']] = (s['st_size'], nm)
        self.funcs = {}
        for a, sz, n in self.syms:
            try:
                d = cxxfilt.demangle(n)
            except Exception:
                d = n
            self.funcs[d] = (a, sz)

    def word(self, addr):
        return struct.unpack('<I', self.tb[addr - self.taddr:addr - self.taddr + 4])[0]

    def symaddr(self, addr):
        import bisect
        i = bisect.bisect_right(self.syms, (addr, 1 << 62, '\xff')) - 1
        if i >= 0:
            a, sz, n = self.syms[i]
            try:
                d = cxxfilt.demangle(n)
            except Exception:
                d = n
            return f'{d}+0x{addr - a:x}'
        return None

    def norm_mn(self, ins):
        mn = ins.mnemonic
        cc = ins.cc
        if cc in (ARM_CC_AL, ARM_CC_INVALID):
            suf = ''
            if '.' in mn:
                mn = mn.split('.')[0]
            return mn, suf
        suf = CCNAME.get(cc, '')
        if suf and mn.endswith(suf) and len(mn) > len(suf):
            mn = mn[:-len(suf)]
        return mn, suf

    def field_name(self, off):
        addr = BASE + off
        if addr in self.fields:
            sz, nm = self.fields[addr]
            return nm
        # fall back to containing field
        for a, (sz, nm) in self.fields.items():
            if a <= addr < a + max(sz, 1):
                return f'{nm}+{addr - a}'
        return None

    def simulate(self, a, sz, frame_idx, start_addr=None, init_regs=None, stop_pop=True,
                 path_notes=None, max_steps=2000):
        """Straight-line symbolic execution. For branched code use explore()."""
        regs = [unknown(f'r{i}') for i in range(16)]
        if init_regs:
            for k, v in init_regs.items():
                regs[k] = v
        stack = {}
        stores = []
        last_cmp = None
        guards = []   # (end_addr, description)
        notes = path_notes or []
        pc = start_addr if start_addr is not None else a
        end = a + sz
        step = 0
        toks = list(self.md.disasm(self.tb[a - self.taddr:a - self.taddr + sz], a))
        addr_index = {ins.address: i for i, ins in enumerate(toks)}
        i = addr_index.get(pc, 0)
        while i < len(toks) and step < max_steps:
            ins = toks[i]
            step += 1
            while guards and ins.address >= guards[-1][0]:
                guards.pop()
            raw_m = ins.mnemonic
            mn, suf = self.norm_mn(ins)
            ops = ins.operands
            if mn in ('push', 'pop'):
                if mn == 'pop' and any(o.type == ARM_OP_REG and o.reg == ARM_REG_PC for o in ops):
                    break
                i += 1
                continue
            # helpers
            def rk(reg):
                n = self.md.reg_name(reg)
                return {'sb': 'r9', 'sl': 'r10', 'fp': 'r11', 'ip': 'r12',
                        'sp': 'sp', 'lr': 'lr', 'pc': 'pc'}.get(n, n)

            def getreg(reg):
                k = rk(reg)
                if k == 'sp':
                    return regs[13]
                if k == 'lr':
                    return regs[14]
                if k == 'pc':
                    return regs[15]
                return regs[int(k[1:])] if k.startswith('r') and k[1:].isdigit() else unknown(k)

            def setreg(reg, val):
                k = rk(reg)
                if k == 'sp':
                    regs[13] = val
                elif k == 'lr':
                    regs[14] = val
                elif k == 'pc':
                    regs[15] = val
                elif k.startswith('r') and k[1:].isdigit():
                    regs[int(k[1:])] = val

            def is_sp(reg):
                return reg and rk(reg) == 'sp'

            def opval(op):
                if op.type == ARM_OP_REG:
                    return getreg(op.reg)
                if op.type == ARM_OP_IMM:
                    return op.imm
                return None

            def shifted(val, op):
                if op.type == ARM_OP_REG and op.shift.type not in (ARM_SFT_INVALID,):
                    st, sv = op.shift.type, op.shift.value
                    if isinstance(val, int):
                        if st == ARM_SFT_LSL:
                            return val << sv
                        if st == ARM_SFT_LSR:
                            return val >> sv
                        return val
                    if is_v(val) and val.bits and st in (ARM_SFT_LSL, ARM_SFT_LSR):
                        left = st == ARM_SFT_LSL
                        return V(shift_bits(val.bits, sv, left),
                                 f'({val.expr}{"<<" if left else ">>"}{sv})')
                    if is_v(val):
                        return V(None, f'({val.expr} {"<<" if st == ARM_SFT_LSL else ">>"} {sv})')
                return val

            def ptr_addr(m):
                """Return (base, index, disp) or None for non-mem."""
                if m.type != ARM_OP_MEM:
                    return None
                return m.mem

            if mn in ('movw', 'movt'):
                rd = ops[0].reg
                imm = ops[1].imm
                cur = getreg(rd)
                if mn == 'movw':
                    setreg(rd, imm & 0xffff)
                else:
                    basev = cur if isinstance(cur, int) else 0
                    setreg(rd, (basev & 0xffff) | (imm << 16))
                i += 1
                continue
            if mn in ('mov', 'mvn'):
                v = shifted(opval(ops[1]), ops[1])
                if mn == 'mvn' and isinstance(v, int):
                    v = ~v & 0xffffffff
                setreg(ops[0].reg, v)
                i += 1
                continue
            if mn in ('ldr', 'ldrb', 'ldrh', 'ldrsb', 'ldrsh'):
                rd = ops[0].reg
                m = ops[1]
                mem = ptr_addr(m)
                if mem is None:
                    setreg(rd, unknown(ins.op_str))
                    i += 1
                    continue
                if mem.base and rk(mem.base) == 'pc':
                    addr = ins.address + 8 + mem.disp
                    val = self.word(addr) if self.taddr <= addr < self.taddr + len(self.tb) else 0
                    setreg(rd, val)
                    i += 1
                    continue
                bname = rk(mem.base) if mem.base else ''
                if bname == 'sp' and not mem.index:
                    val = stack.get(mem.disp)
                    if val is None:
                        val = unknown(f'stack[{mem.disp}]')
                    if mn == 'ldrh' and is_v(val) and val.bits:
                        val = V(val.bits[:16] + [None] * 16, f'lo16({val.expr})')
                    setreg(rd, val)
                    i += 1
                    continue
                base = getreg(mem.base) if mem.base else 0
                ridx = getreg(mem.index) if mem.index else 0
                if mem.index and m.shift.type == ARM_SFT_LSL and isinstance(ridx, int):
                    ridx <<= m.shift.value
                if isinstance(base, int) and isinstance(ridx, int):
                    addr = base + mem.disp + ridx
                    if ']!' in ins.op_str and mem.base and not mem.index:
                        setreg(mem.base, addr)
                    fb = addr - (BASE + FRAME_OFF[frame_idx])
                    if 0 <= fb < 8 and mn == 'ldrb':
                        bits = [None] * 32
                        for b in range(8):
                            bits[b] = ('b', fb, b)
                        setreg(rd, V(bits, f'b{fb}'))
                        i += 1
                        continue
                    if 0 <= fb < 8 and mn == 'ldrh':
                        bits = [None] * 32
                        for b in range(8):
                            bits[b] = ('b', fb, b)
                            if fb + 1 < 8:
                                bits[8 + b] = ('b', fb + 1, b)
                        setreg(rd, V(bits, f'b{fb}+1'))
                        i += 1
                        continue
                    setreg(rd, V(None, f'mem[0x{addr:x}]'))
                    i += 1
                    continue
                setreg(rd, V(None, f'load({ins.op_str})'))
                i += 1
                continue
            if mn in ('str', 'strh', 'strb'):
                v = shifted(opval(ops[0]), ops[0])
                m = ops[1]
                mem = ptr_addr(m)
                if mem is not None:
                    if mem.base and is_sp(mem.base) and not mem.index:
                        stack[mem.disp] = v
                        i += 1
                        continue
                    base = getreg(mem.base) if mem.base else 0
                    ridx = getreg(mem.index) if mem.index else 0
                    if isinstance(base, int) and isinstance(ridx, int):
                        addr = base + mem.disp + ridx
                        if ']!' in ins.op_str and mem.base and not mem.index:
                            setreg(mem.base, addr)
                        width = {'strb': 1, 'strh': 2, 'str': 4}[mn]
                        if is_v(v) and v.bits:
                            exprv = bitstr(v.bits[:width * 8]) or v.expr
                        else:
                            exprv = str(getattr(v, 'expr', v))
                        cond = None
                        if suf:
                            cond = (suf, last_cmp)
                        guard = guards[-1][1] if guards else None
                        stores.append({
                            'off': addr - BASE, 'width': width, 'expr': exprv,
                            'cond': cond, 'guard': guard,
                            'note': ' | '.join(notes) if notes else None,
                        })
                        i += 1
                        continue
                stores.append({'off': None, 'width': 0, 'expr': f'store {ins.op_str}',
                               'cond': None, 'guard': None})
                i += 1
                continue
            if mn == 'ubfx':
                rn = opval(ops[1])
                lsb, w = ops[2].imm, ops[3].imm
                if isinstance(rn, int):
                    setreg(ops[0].reg, (rn >> lsb) & ((1 << w) - 1))
                elif is_v(rn) and rn.bits:
                    bits = [None] * 32
                    for k in range(w):
                        bits[k] = rn.bits[lsb + k] if lsb + k < 32 else None
                    setreg(ops[0].reg, V(bits, bitstr(bits) or rn.expr))
                else:
                    setreg(ops[0].reg, V(None, f'ubfx({getattr(rn, "expr", rn)},{lsb},{w})'))
                i += 1
                continue
            if mn == 'and':
                rn = opval(ops[1])
                rm = shifted(opval(ops[2]), ops[2])
                if isinstance(rn, int) and isinstance(rm, int):
                    setreg(ops[0].reg, rn & rm)
                else:
                    sym = rn if is_v(rn) else rm
                    mask = rm if isinstance(rm, int) else (rn if isinstance(rn, int) else None)
                    if mask is not None and is_v(sym) and sym.bits:
                        bits = [sym.bits[k] if (mask >> k) & 1 else None for k in range(32)]
                        setreg(ops[0].reg, V(bits, bitstr(bits) or sym.expr))
                    else:
                        setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)} & {getattr(rm, "expr", rm)})'))
                i += 1
                continue
            if mn in ('lsr', 'lsl'):
                rn = opval(ops[1])
                if len(ops) > 2 and ops[2].type == ARM_OP_IMM:
                    amt = ops[2].imm
                elif ops[1].shift.type in (ARM_SFT_LSL, ARM_SFT_LSR):
                    amt = ops[1].shift.value
                else:
                    amt = 0
                if isinstance(rn, int):
                    setreg(ops[0].reg, (rn >> amt) if mn == 'lsr' else ((rn << amt) & 0xffffffff))
                elif is_v(rn) and rn.bits:
                    bits = shift_bits(rn.bits, amt, left=(mn == 'lsl'))
                    setreg(ops[0].reg, V(bits, f'({rn.expr}{"<<" if mn == "lsl" else ">>"}{amt})'))
                else:
                    setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)} {mn} {amt})'))
                i += 1
                continue
            if mn == 'add':
                rn = opval(ops[1])
                rm = shifted(opval(ops[2]), ops[2])
                if isinstance(rn, int) and isinstance(rm, int):
                    setreg(ops[0].reg, (rn + rm) & 0xffffffff)
                elif is_v(rn) and is_v(rm) and rn.bits and rm.bits:
                    bits = [None] * 32
                    ok = True
                    for k in range(32):
                        x, y = rn.bits[k], rm.bits[k]
                        if x and y:
                            ok = False
                            break
                        bits[k] = x or y
                    if ok:
                        setreg(ops[0].reg, V(bits, bitstr(bits) or f'({rn.expr}+{rm.expr})'))
                        i += 1
                        continue
                    setreg(ops[0].reg, V(None, f'({rn.expr}+{rm.expr})'))
                elif isinstance(rm, int) and rm == 0:
                    setreg(ops[0].reg, rn)
                else:
                    setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}+{getattr(rm, "expr", rm)})'))
                i += 1
                continue
            if mn == 'sub':
                rn = opval(ops[1])
                rm = shifted(opval(ops[2]), ops[2])
                if isinstance(rn, int) and isinstance(rm, int):
                    setreg(ops[0].reg, (rn - rm) & 0xffffffff)
                else:
                    setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}-{getattr(rm, "expr", rm)})'))
                i += 1
                continue
            if mn == 'orr':
                rn = opval(ops[1])
                rm = shifted(opval(ops[2]), ops[2])
                if isinstance(rn, int) and isinstance(rm, int):
                    setreg(ops[0].reg, rn | rm)
                else:
                    setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}|{getattr(rm, "expr", rm)})'))
                i += 1
                continue
            if mn == 'cmp':
                rn = opval(ops[0])
                rm = shifted(opval(ops[1]), ops[1])
                rn_s = rn if isinstance(rn, int) else getattr(rn, 'expr', str(rn))
                rm_s = rm if isinstance(rm, int) else getattr(rm, 'expr', str(rm))
                last_cmp = (rn_s, rm_s)
                i += 1
                continue
            if raw_m == 'b' or (raw_m.startswith('b') and raw_m in BRANCH_CC):
                target = ops[0].imm if ops else None
                if raw_m == 'b':
                    j = addr_index.get(target)
                    if j is not None:
                        i = j
                        continue
                elif target and target > ins.address:
                    opp = {'hi': '<=', 'ls': '>', 'eq': '!=', 'ne': '==', 'ge': '<', 'lt': '>=',
                           'gt': '<=', 'le': '>', 'cs': '<', 'cc': '>='}.get(suf, f'!{suf}')
                    if last_cmp:
                        guards.append((target, f'{last_cmp[0]} {opp} {last_cmp[1]}'))
                    else:
                        guards.append((target, f'!{suf}'))
                i += 1
                continue
            i += 1
        return stores

    # ----- branched / multiplexed decoding (frame 5) -----
    def explore(self, name, frame_idx, max_states=4000):
        """Path-enumerating symbolic execution for branched/multiplexed code."""
        a, sz = self.funcs[name]
        toks = list(self.md.disasm(self.tb[a - self.taddr:a - self.taddr + sz], a))
        index = {ins.address: i for i, ins in enumerate(toks)}
        results = []

        def rk(reg):
            n = self.md.reg_name(reg)
            return {'sb': 'r9', 'sl': 'r10', 'fp': 'r11', 'ip': 'r12',
                    'sp': 'sp', 'lr': 'lr', 'pc': 'pc'}.get(n, n)

        def step(i, regs, stack, guards, notes, last_cmp):
            """Run basic block from index i; return successor work items."""
            regs = regs[:]; stack = dict(stack); guards = list(guards); notes = list(notes)
            steps = 0

            def getreg(reg):
                k = rk(reg)
                if k == 'sp': return regs[13]
                if k == 'lr': return regs[14]
                if k == 'pc': return regs[15]
                return regs[int(k[1:])] if k.startswith('r') and k[1:].isdigit() else unknown(k)

            def setreg(reg, val):
                k = rk(reg)
                if k == 'sp': regs[13] = val
                elif k == 'lr': regs[14] = val
                elif k == 'pc': regs[15] = val
                elif k.startswith('r') and k[1:].isdigit(): regs[int(k[1:])] = val

            def opval(op):
                if op.type == ARM_OP_REG: return getreg(op.reg)
                if op.type == ARM_OP_IMM: return op.imm
                return None

            def shifted(val, op):
                if op.type == ARM_OP_REG and op.shift.type not in (ARM_SFT_INVALID,):
                    st, sv = op.shift.type, op.shift.value
                    if isinstance(val, int):
                        if st == ARM_SFT_LSL: return val << sv
                        if st == ARM_SFT_LSR: return val >> sv
                        return val
                    if is_v(val) and val.bits and st in (ARM_SFT_LSL, ARM_SFT_LSR):
                        left = st == ARM_SFT_LSL
                        return V(shift_bits(val.bits, sv, left),
                                 f'({val.expr}{"<<" if left else ">>"}{sv})')
                    if is_v(val): return V(None, f'({val.expr} {"<<" if st == ARM_SFT_LSL else ">>"} {sv})')
                return val

            while i < len(toks) and steps < 800:
                steps += 1
                ins = toks[i]
                while guards and ins.address >= guards[-1][0]:
                    guards.pop()
                raw_m = ins.mnemonic
                mn, suf = self.norm_mn(ins)
                ops = ins.operands
                if mn in ('push', 'pop'):
                    if mn == 'pop' and any(o.type == ARM_OP_REG and o.reg == ARM_REG_PC for o in ops):
                        if suf:
                            opp = {'hi': '<=', 'ls': '>', 'eq': '!=', 'ne': '==', 'ge': '<', 'lt': '>=',
                                   'gt': '<=', 'le': '>', 'cs': '<', 'cc': '>='}.get(suf, f'!{suf}')
                            n2 = notes + ([f'{last_cmp[0]} {opp} {last_cmp[1]}'] if last_cmp else [f'!{suf}'])
                            return [(i + 1, regs, stack, guards, n2, last_cmp)]
                        return []
                    i += 1; continue
                if mn in ('movw', 'movt'):
                    rd = ops[0].reg; imm = ops[1].imm
                    cur = getreg(rd)
                    if mn == 'movw': setreg(rd, imm & 0xffff)
                    else: setreg(rd, ((cur if isinstance(cur, int) else 0) & 0xffff) | (imm << 16))
                    i += 1; continue
                if mn in ('mov', 'mvn'):
                    v = shifted(opval(ops[1]), ops[1])
                    if mn == 'mvn' and isinstance(v, int): v = ~v & 0xffffffff
                    setreg(ops[0].reg, v); i += 1; continue
                if mn in ('ldr', 'ldrb', 'ldrh'):
                    rd = ops[0].reg; m = ops[1]
                    if (rd == ARM_REG_PC and m.type == ARM_OP_MEM and m.mem.base
                            and rk(m.mem.base) == 'pc' and m.mem.index):
                        maxk = last_cmp[1] if (last_cmp and isinstance(last_cmp[1], int)) else 15
                        base = ins.address + 8 + m.mem.disp
                        out = []
                        for k in range(maxk + 1):
                            tgt = self.word(base + 4 * k)
                            j = index.get(tgt)
                            if j is None: continue
                            regs2 = regs[:]
                            rk2 = rk(m.mem.index)
                            if rk2.startswith('r') and rk2[1:].isdigit():
                                regs2[int(rk2[1:])] = k
                            n2 = notes + ([f'{last_cmp[0]} == {k}'] if last_cmp else [f'idx == {k}'])
                            out.append((j, regs2, stack, guards, n2, last_cmp))
                        return out
                    if m.type == ARM_OP_MEM and m.mem.base and rk(m.mem.base) == 'pc':
                        addr = ins.address + 8 + m.mem.disp
                        setreg(rd, self.word(addr) if self.taddr <= addr < self.taddr + len(self.tb) else 0)
                        i += 1; continue
                    if m.type != ARM_OP_MEM:
                        setreg(rd, unknown(ins.op_str)); i += 1; continue
                    if m.mem.base and rk(m.mem.base) == 'sp' and not m.mem.index:
                        setreg(rd, stack.get(m.mem.disp, unknown(f'stack[{m.mem.disp}]')))
                        i += 1; continue
                    base = getreg(m.mem.base) if m.mem.base else 0
                    idx = getreg(m.mem.index) if m.mem.index else 0
                    if isinstance(base, int) and isinstance(idx, int):
                        addr = base + m.mem.disp + idx
                        if ']!' in ins.op_str and m.mem.base and not m.mem.index:
                            setreg(m.mem.base, addr)
                        fb = addr - (BASE + FRAME_OFF[frame_idx])
                        if 0 <= fb < 8 and mn == 'ldrb':
                            bits = [None] * 32
                            for b in range(8): bits[b] = ('b', fb, b)
                            setreg(rd, V(bits, f'b{fb}')); i += 1; continue
                        setreg(rd, V(None, f'mem[0x{addr:x}]')); i += 1; continue
                    setreg(rd, unknown(ins.op_str)); i += 1; continue
                if mn in ('str', 'strh', 'strb'):
                    v = shifted(opval(ops[0]), ops[0]); m = ops[1]
                    if m.type == ARM_OP_MEM and m.mem.base and rk(m.mem.base) == 'sp' and not m.mem.index:
                        stack[m.mem.disp] = v; i += 1; continue
                    if m.type == ARM_OP_MEM:
                        base = getreg(m.mem.base) if m.mem.base else 0
                        idx = getreg(m.mem.index) if m.mem.index else 0
                        if isinstance(base, int) and isinstance(idx, int):
                            addr = base + m.mem.disp + idx
                            if ']!' in ins.op_str and m.mem.base and not m.mem.index:
                                setreg(m.mem.base, addr)
                            width = {'strb': 1, 'strh': 2, 'str': 4}[mn]
                            exprv = (bitstr(v.bits[:width * 8]) or v.expr) if (is_v(v) and v.bits) else str(getattr(v, 'expr', v))
                            cond = (suf, last_cmp) if suf and last_cmp else None
                            guard = guards[-1][1] if guards else None
                            results.append(dict(off=addr - BASE, width=width, expr=exprv,
                                                cond=cond, guard=guard,
                                                note=' | '.join(notes) if notes else None))
                            i += 1; continue
                    i += 1; continue
                if mn == 'ubfx':
                    rn = opval(ops[1]); lsb, w = ops[2].imm, ops[3].imm
                    if isinstance(rn, int): setreg(ops[0].reg, (rn >> lsb) & ((1 << w) - 1))
                    elif is_v(rn) and rn.bits:
                        bits = [None] * 32
                        for k in range(w): bits[k] = rn.bits[lsb + k] if lsb + k < 32 else None
                        setreg(ops[0].reg, V(bits, bitstr(bits) or rn.expr))
                    else: setreg(ops[0].reg, V(None, f'ubfx({getattr(rn, "expr", rn)},{lsb},{w})'))
                    i += 1; continue
                if mn == 'and':
                    rn = opval(ops[1]); rm = shifted(opval(ops[2]), ops[2])
                    if isinstance(rn, int) and isinstance(rm, int): setreg(ops[0].reg, rn & rm)
                    else:
                        sym = rn if is_v(rn) else rm
                        mask = rm if isinstance(rm, int) else (rn if isinstance(rn, int) else None)
                        if mask is not None and is_v(sym) and sym.bits:
                            bits = [sym.bits[k] if (mask >> k) & 1 else None for k in range(32)]
                            setreg(ops[0].reg, V(bits, bitstr(bits) or sym.expr))
                        else:
                            setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)} & {getattr(rm, "expr", rm)})'))
                    i += 1; continue
                if mn in ('lsr', 'lsl'):
                    rn = opval(ops[1])
                    if len(ops) > 2 and ops[2].type == ARM_OP_IMM: amt = ops[2].imm
                    elif ops[1].shift.type in (ARM_SFT_LSL, ARM_SFT_LSR): amt = ops[1].shift.value
                    else: amt = 0
                    if isinstance(rn, int):
                        setreg(ops[0].reg, (rn >> amt) if mn == 'lsr' else ((rn << amt) & 0xffffffff))
                    elif is_v(rn) and rn.bits:
                        bits = shift_bits(rn.bits, amt, left=(mn == 'lsl'))
                        setreg(ops[0].reg, V(bits, f'({rn.expr}{"<<" if mn == "lsl" else ">>"}{amt})'))
                    else: setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)} {mn} {amt})'))
                    i += 1; continue
                if mn == 'add':
                    rn = opval(ops[1]); rm = shifted(opval(ops[2]), ops[2])
                    if isinstance(rn, int) and isinstance(rm, int):
                        setreg(ops[0].reg, (rn + rm) & 0xffffffff)
                    elif is_v(rn) and is_v(rm) and rn.bits and rm.bits:
                        bits = [None] * 32; ok = True
                        for k in range(32):
                            x, y = rn.bits[k], rm.bits[k]
                            if x and y: ok = False; break
                            bits[k] = x or y
                        setreg(ops[0].reg, V(bits, bitstr(bits) or f'({rn.expr}+{rm.expr})') if ok
                               else V(None, f'({rn.expr}+{rm.expr})'))
                    elif isinstance(rm, int) and rm == 0:
                        setreg(ops[0].reg, rn)
                    else:
                        setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}+{getattr(rm, "expr", rm)})'))
                    i += 1; continue
                if mn == 'sub':
                    rn = opval(ops[1]); rm = shifted(opval(ops[2]), ops[2])
                    if isinstance(rn, int) and isinstance(rm, int):
                        setreg(ops[0].reg, (rn - rm) & 0xffffffff)
                    else:
                        setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}-{getattr(rm, "expr", rm)})'))
                    i += 1; continue
                if mn == 'orr':
                    rn = opval(ops[1]); rm = shifted(opval(ops[2]), ops[2])
                    if isinstance(rn, int) and isinstance(rm, int):
                        setreg(ops[0].reg, rn | rm)
                    else:
                        setreg(ops[0].reg, V(None, f'({getattr(rn, "expr", rn)}|{getattr(rm, "expr", rm)})'))
                    i += 1; continue
                if mn == 'cmp':
                    rn = opval(ops[0]); rm = shifted(opval(ops[1]), ops[1])
                    last_cmp = (rn if isinstance(rn, int) else getattr(rn, 'expr', str(rn)),
                                rm if isinstance(rm, int) else getattr(rm, 'expr', str(rm)))
                    i += 1; continue
                if raw_m == 'b' or (raw_m.startswith('b') and raw_m in BRANCH_CC):
                    target = ops[0].imm if ops else None
                    if raw_m == 'b':
                        if target in index:
                            i = index[target]; continue
                        return []
                    out = []
                    taken_op = {'eq': '==', 'ne': '!=', 'hi': '>', 'ls': '<=', 'gt': '>', 'le': '<=',
                                'ge': '>=', 'lt': '<', 'cs': '<', 'cc': '>=', 'mi': '<0', 'pl': '>=0'}.get(suf, suf)
                    if target in index:
                        if last_cmp and (isinstance(last_cmp[1], int) or isinstance(last_cmp[0], int)):
                            ex = f'{last_cmp[0]} {taken_op} {last_cmp[1]}'
                            out.append((index[target], regs, stack, guards, notes + [ex], last_cmp))
                        else:
                            out.append((index[target], regs, stack, guards, notes, last_cmp))
                    opp = {'hi': '<=', 'ls': '>', 'eq': '!=', 'ne': '==', 'ge': '<', 'lt': '>=',
                           'gt': '<=', 'le': '>', 'cs': '<', 'cc': '>='}.get(suf, f'!{suf}')
                    if last_cmp:
                        lv, rv = last_cmp
                        gl = f'{lv} {opp} {rv}'
                    else:
                        gl = f'!{suf}'
                    out.append((i + 1, regs, stack, guards + [(target if target else 0, gl)], notes, last_cmp))
                    return out
                i += 1
            return []

        init_regs = [unknown(f'r{i}') for i in range(16)]
        work = [(0, init_regs, {}, [], [], None)]
        seen = set()
        count = 0
        while work and count < max_states:
            item = work.pop()
            i, regs, stack, guards, notes, last_cmp = item
            sig = (i, tuple(v.expr if is_v(v) else v for v in regs[:13]),
                   tuple(notes[-2:]), tuple(guards[-1:] if guards else ()))
            try:
                if sig in seen:
                    continue
                seen.add(sig)
            except TypeError:
                pass
            count += 1
            children = step(i, regs, stack, guards, notes, last_cmp)
            work.extend(children)
        return results


def suffix_is_uncond(suf):
    return suf in ('al',)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    m = Machine(sys.argv[1])
    for n in range(7):
        name = f'Instrument::ProcessData_0x{n:02x}()'
        if name not in m.funcs:
            continue
        a, sz = m.funcs[name]
        print(f'=== {name} @0x{a:x} ({sz} bytes)')
        if n == 5:
            res = m.explore(name, n)
            seen = set()
            for st in res:
                key = (st['off'], st['width'], st['expr'], st['note'])
                if key in seen:
                    continue
                seen.add(key)
                notes = st.get('note') or ''
                cond = ''
                if st.get('cond'):
                    su, cmpv = st['cond']
                    cond = f'if {cmpv[0]} {su} {cmpv[1]}' if cmpv else su
                if st.get('guard'):
                    cond = (cond + '; ' if cond else '') + f'only if {st["guard"]}'
                off = f'+0x{st["off"]:03x}' if isinstance(st['off'], int) else str(st['off'])
                print(f'  {off:6s} w={st["width"]} = {st["expr"]}  [{notes}]' + (f' {cond}' if cond else ''))
            continue
        for st in m.simulate(a, sz, n):
            cond = ''
            if st.get('cond'):
                su, cmpv = st['cond']
                cond = f'if {cmpv[0]} {su} {cmpv[1]}' if cmpv else su
            if st.get('guard'):
                cond = (cond + '; ' if cond else '') + f'only if {st["guard"]}'
            off = f'+0x{st["off"]:03x}' if isinstance(st['off'], int) else str(st['off'])
            print(f'  {off:6s} w={st["width"]} = {st["expr"]}' + (f'  [{cond}]' if cond else ''))


if __name__ == '__main__':
    main()
