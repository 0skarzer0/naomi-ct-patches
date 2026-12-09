#!/usr/bin/env python3
"""Busca en otro Initial D (Ver. 2, Ver. 3...) los trozos de código que parchea el de Initial D 1.

Uso:
    python3 find_sigs.py ID1_ORIGINAL.bin[.gz] OTRO.bin[.gz]

Para cada sitio que tocan build_patch.py (controles, lector apagado) y card-reader/make_image.py (gancho del puerto
serie), toma el código de Initial D 1 y lo busca en la otra ROM. Los campos que cambian al moverse el código se
ignoran: el desplazamiento de mov.l/mov.w @(disp,PC), mova, bra/bsr y bt/bf. Si no aparece entero, prueba trozos
más cortos alrededor del sitio y dice cuántas instrucciones coinciden. Las direcciones salen en RAM de cada juego
(según la tabla de carga de su cabecera, 0x360 programa principal, 0x3C0 programa de test).

ID1_ORIGINAL tiene que ser la ROM sin parchear (las zonas de build_patch.py originales).
"""
import gzip
import re
import struct
import sys

# (nombre, programa, dirección en Initial D 1, bytes de código a comparar)
SITES = [
    ('gancho serie (make_image hook)', 'main', 0x0C13A9E0, 0x40),
    ('copia de la respuesta JVS',      'main', 0x0C157840, 0x40),
    ('rellena entradas',               'main', 0x0C1579C0, 0xBC),
    ('relleno libre para UPD',         'main', 0x0C157730, 0x40),
    ('monedas pendientes (librería)',  'main', 0x0C18D9C0, 0x40),
    ('lector OFF fábrica 1',           'main', 0x0C04EE40, 0x30),
    ('lector OFF fábrica 2',           'main', 0x0C04EE70, 0x30),
    ('lector OFF migración',           'main', 0x0C04EFE8, 0x30),
    ('lector OFF test 1',              'test', 0x0C0217A0, 0x30),
    ('lector OFF test 2',              'test', 0x0C0217D0, 0x30),
    ('lector OFF test migración',      'test', 0x0C0218AA, 0x30),
]


def read_rom(path):
    data = open(path, 'rb').read()
    return gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data


def tables(rom):
    out = {}
    for name, base in (('main', 0x360), ('test', 0x3C0)):
        ents = []
        for i in range(8):
            o, d, s = struct.unpack_from('<3I', rom, base + 12 * i)
            if o == 0xFFFFFFFF:
                break
            ents.append((o, d, s))
        out[name] = ents
    return out


def ram_to_off(tab, prog, addr):
    for o, d, s in tab[prog]:
        if d <= addr < d + s:
            return o + addr - d
    raise ValueError('dirección fuera de la tabla de carga: %08x' % addr)


def off_to_ram(tab, off):
    res = []
    for prog in ('main', 'test'):
        for o, d, s in tab[prog]:
            if o <= off < o + s:
                res.append('%s %08x' % (prog, d + off - o))
    return ', '.join(res) or 'fuera de la tabla'


def any_nibble(hi):
    return b'[' + b''.join(re.escape(bytes([hi | x])) for x in range(16)) + b']'


def pattern(code):
    """Regex de bytes que acepta el mismo código con otros desplazamientos relativos al PC."""
    out = b''
    for i in range(0, len(code) - 1, 2):
        lo, hi = code[i], code[i + 1]          # little endian: hi = byte alto de la instrucción
        top = hi >> 4
        if top in (0x9, 0xD):                  # mov.w/mov.l @(disp,PC),Rn: el registro sí cuenta
            out += b'.' + re.escape(bytes([hi]))
        elif top in (0xA, 0xB):                # bra/bsr: 12 bits de desplazamiento
            out += b'.' + any_nibble(hi & 0xF0)
        elif hi in (0x89, 0x8B, 0x8D, 0x8F, 0xC7):   # bt/bf/bt.s/bf.s, mova
            out += b'.' + re.escape(bytes([hi]))
        else:
            out += re.escape(bytes([lo, hi]))
    return re.compile(out, re.DOTALL)


def literals(rom, tab, prog, off, n):
    """Valores que carga el código con mov.l @(disp,PC) y destinos de bsr: {posición en el trozo: valor}."""
    ram = int(off_to_ram(tab, off).split(',')[0].split()[1], 16) if prog else 0
    out = {}
    for i in range(0, n - 1, 2):
        lo, hi = rom[off + i], rom[off + i + 1]
        pc = ram + i
        if hi >> 4 == 0xD:
            lit = ((pc & ~3) + 4 + lo * 4) - ram + off
            out[i] = ('mov.l', struct.unpack_from('<I', rom, lit)[0])
        elif hi >> 4 == 0xB:
            d = ((hi & 0xF) << 8) | lo
            d = d - 0x1000 if d & 0x800 else d
            out[i] = ('bsr', pc + 4 + 2 * d)
    return out


def show_map(a, ta, prog, offa, b, tb, offb, n, seen):
    la, lb = literals(a, ta, prog, offa, n), literals(b, tb, prog, offb, n)
    for i in sorted(la):
        if i in lb and la[i][0] == lb[i][0] and (la[i][1], lb[i][1]) not in seen:
            seen.add((la[i][1], lb[i][1]))
            mark = '' if la[i][1] == lb[i][1] else '   <- cambia'
            print('      %-5s %08x -> %08x%s' % (la[i][0], la[i][1], lb[i][1], mark))


def find(rom, code):
    return [m.start() for m in pattern(code).finditer(rom)]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = read_rom(sys.argv[1]), read_rom(sys.argv[2])
    ta, tb = tables(a), tables(b)
    seen = set()
    print('tabla de carga del otro juego:')
    for prog in ('main', 'test'):
        for o, d, s in tb[prog]:
            print('  %-4s rom %08x -> ram %08x, %08x bytes' % (prog, o, d, s))
    for name, prog, addr, n in SITES:
        off = ram_to_off(ta, prog, addr)
        code = a[off:off + n]
        hits = find(b, code)
        if len(hits) == 1:
            print('%-32s %08x -> %s  (exacto, %d bytes)' % (name, addr, off_to_ram(tb, hits[0]), n))
            show_map(a, ta, prog, off, b, tb, hits[0], n, seen)
            continue
        if len(hits) > 1:
            print('%-32s %08x -> %d sitios: %s' % (name, addr, len(hits), '; '.join(off_to_ram(tb, h) for h in hits[:4])))
            continue
        # trozos más cortos: el primero que salga una sola vez, ajustado al inicio del sitio
        best = None
        for size in (32, 24, 16, 12):
            for start in range(0, n - size + 1, 2):
                h = find(b, code[start:start + size])
                if len(h) == 1:
                    best = (size, start, h[0] - start)
                    break
            if best:
                break
        if not best:
            print('%-32s %08x -> no aparece' % (name, addr))
            continue
        size, start, cand = best
        same = sum(1 for i in range(0, n, 2) if pattern(code[i:i + 2]).fullmatch(b[cand + i:cand + i + 2]))
        print('%-32s %08x -> %s  (parecido: %d de %d instrucciones; ancla de %d bytes en +%d)' %
              (name, addr, off_to_ram(tb, cand), same, n // 2, size, start))
        show_map(a, ta, prog, off, b, tb, cand, n, seen)


if __name__ == '__main__':
    main()
