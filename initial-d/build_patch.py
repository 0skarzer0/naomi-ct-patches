#!/usr/bin/env python3
"""Genera el parche de controles de Initial D Arcade Stage (Export) Rev A (NAOMI 2, GDS-0025A)
para el mueble Crazy Taxi.

Comportamiento:
  - palanca adelante (J1 ARRIBA) -> SUBIR marcha  (J2 ARRIBA)
  - palanca atrás    (J1 ABAJO)  -> BAJAR marcha  (J2 ABAJO)
  - la palanca ya no llega al J1 (antes la palanca atrás era el botón VISTA)
  - START: lo que hace se decide al pulsarlo, según los pedales, y dura mientras se mantiene:
      solo START           -> START
      acelerador + START   -> VISTA (J1 ABAJO), sin START
      freno + START        -> una MONEDA (ranura 1), sin START; solo con coin=True (initiald_ct_controles_moneda.ips):
                              con la BIOS multirregión antigua del usuario, cualquier moneda cuelga el juego
                              (la conversión a créditos la hace la BIOS), así que por defecto va sin moneda y
                              freno + START es START; las imágenes llevan free play
    (pedal pisado = byte alto del analógico >= PEDAL; si van los dos, gana el acelerador)
Volante, acelerador y freno siguen igual.

La función 0x0C1579C0 lee la respuesta JVS (llamando a 0x0C157840) y rellena, byte a byte, las
estructuras de sistema (0x0C7DDFF0) y de jugadores (0x0C7DE030 + 64·p): actual +0, anterior +16,
pulsado +32, soltado +48. Se reescriben sus dos bucles (0x0C1579D6-0x0C157A7B); en el espacio ganado va la
lógica, y la subrutina común va al relleno libre de 0x0C157744 (28 bytes de nop entre dos funciones).
Prólogo, epílogo y el resto de la función no cambian.
Estado: 1 byte libre del hueco JVS del J1 (0x0C8D8615 = crudo J1 + 8): 0 suelto, 0x80 START, 0x10 vista,
1 moneda.
Moneda: la librería JVS del juego guarda en 0x0C9022F0 (+4·ranura) las monedas pendientes y en cada vuelta
convierte una en crédito con los ajustes de monedas de la BIOS (0x0C18DAC0). El parche suma 1 a la ranura 1.
El literal 0x0C9022F0 va en el relleno de 0x0C157AFC (tras el pool de la función).

Ver. 2 y Ver. 3: la misma función, byte a byte, en otra dirección (initial-d/find_sigs.py); cambian solo las
direcciones (tabla GAMES). En ellas no se ha buscado el ajuste del lector ni la moneda: solo hay parche de controles.

Uso: python3 build_patch.py  -> initiald_ct.ips (controles + lector apagado), initiald_ct_controles.ips (solo
     controles) e initiald_ct_controles_moneda.ips; initiald2_ct_controles.ips e initiald3_ct_controles.ips
"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh4asm import Asm

BASE   = 0x0C020000   # dirección de carga
ROMOFF = 0x500        # offset de la ROM que se carga en BASE (cabecera: 0x500 -> 0x0C020000)

# Por juego: la función que rellena las entradas (FILL) y los datos que usa; el resto se deduce de FILL.
GAMES = {
    'id1': dict(name='Initial D Arcade Stage (Export) Rev A, GDS-0025A', prefix='initiald',
                fill=0x0C1579C0, cnt=0x0C8D85FC, sys=0x0C7DDFF0, pl=0x0C7DE030, sysb=0x0C8D860C, raw=0x0C8D860D,
                coin=0x0C9022F0, card_off=True),
    'id2': dict(name='Initial D Arcade Stage Ver. 2 (Export), GDS-0027', prefix='initiald2',
                fill=0x0C1B32C0, cnt=0x0CA06774, sys=0x0C9097E0, pl=0x0C909820, sysb=0x0CA06784, raw=0x0CA06785,
                coin=None, card_off=False),
    'id3': dict(name='Initial D Arcade Stage Ver. 3 (Export), GDS-0033', prefix='initiald3',
                fill=0x0C1CEE80, cnt=0x0CAE83D0, sys=0x0C92ECA0, pl=0x0C92ECE0, sysb=0x0CAE83E0, raw=0x0CAE83E1,
                coin=None, card_off=False),
}

def use(key):
    """Pone las direcciones del juego en las variables del módulo (las de abajo son las de Initial D 1)."""
    global GAME, START, END, L_CNT, L_R11, L_SYS, L_SYSB, L_P, L_RAW, L_COIN, COIN, UPD, UPD_END, FILLER
    GAME = GAMES[key]; f = GAME['fill']
    START, END = f + 0x16, f + 0xBC
    L_CNT, L_R11, L_SYS, L_SYSB, L_P, L_RAW = (f + 0x118 + 4 * i for i in range(6))
    L_COIN = f + 0x13C
    COIN = GAME['coin']
    UPD = f - 0x27C; UPD_END = UPD + 0x1C
    FILLER = [(UPD, UPD_END), (L_COIN, L_COIN + 4)]

GAME = GAMES['id1']
START, END = 0x0C1579D6, 0x0C157A7C
# literales del pool original de la función (no se tocan)
L_CNT  = 0x0C157AD8   # 0x0C8D85FC: [0] jugadores, [4] bytes por jugador, [8] analógicos
L_R11  = 0x0C157ADC   # 0x0C7DE450 (lo que el código siguiente espera en r11)
L_SYS  = 0x0C157AE0   # 0x0C7DDFF0 estructura del byte de sistema
L_SYSB = 0x0C157AE4   # 0x0C8D860C byte de sistema crudo
L_P    = 0x0C157AE8   # 0x0C7DE030 estructuras de jugador (64 bytes cada una)
L_RAW  = 0x0C157AEC   # 0x0C8D860D crudo del J1 (16 bytes por jugador)
L_COIN = 0x0C157AFC   # literal nuevo en el relleno: 0x0C9022F0 monedas pendientes (ranura 1)
COIN   = 0x0C9022F0
UPD    = 0x0C157744   # subrutina común, en el relleno libre 0x0C157744-0x0C15775F
UPD_END= 0x0C157760
ANA1_FROM_RAW = 0x0C8D8730 - 0x0C8D860D   # analógico 1 (acelerador); el 2 (freno) va justo detrás

# Lector de tarjetas (CARD R/W) apagado por defecto: bit 4 de la palabra +12 de los ajustes del juego.
# Inicialización de fábrica (programa principal y programa de test): (x & ~0x0F) | 0x14 -> (x & ~0x1F) | 0x04.
# Migración de ajustes antiguos, que forzaba el lector a ON: se anula.
TEST_ROMOFF = 0x300000   # el programa de test se carga desde aquí, también en BASE
CARD_OFF = [  # (programa, dirección, bytes originales, bytes nuevos)
    ('main', 0x0C04EE52, b'\xf0\xe3', b'\xe0\xe3'),   # mov #-16,r3 -> mov #-32,r3
    ('main', 0x0C04EE82, b'\x14\xcb', b'\x04\xcb'),   # or #20,r0  -> or #4,r0
    ('main', 0x0C04EFFA, b'\x10\xcb', b'\x09\x00'),   # or #16,r0  -> nop
    ('test', 0x0C0217B2, b'\xf0\xe3', b'\xe0\xe3'),
    ('test', 0x0C0217E2, b'\x14\xcb', b'\x04\xcb'),
    ('test', 0x0C0218BC, b'\x10\xcb', b'\x09\x00'),
]

PEDAL = 0x80          # umbral de pedal pisado (byte alto del analógico): la mitad del recorrido
UP, DOWN, START_B = 0x20, 0x10, 0x80

def build(coin=False):
    a = Asm(START)
    # --- byte de sistema (igual que el original) ---
    a.movl_pc(L_CNT, 10)
    a.movl_pc(L_SYS, 4); a.movl_pc(L_SYSB, 1); a.movb_ld(1, 2); a.movl_ld_d(4, 10, 9)
    a.cmppl(9); a.bf('sys_done')
    a.label('sys_loop'); a.bsr(UPD); a.nop(); a.dt(9); a.bfs('sys_loop'); a.addi(1, 4)
    a.label('sys_done')
    # --- START según los pedales, decidido al pulsar ---
    a.movl_pc(L_RAW, 7); a.movb_ld(7, 1)                 # r1 = byte0 crudo del J1
    a.movb_d_r0(8, 7); a.extub(0, 6)                     # r6 = estado
    a.mov(1, 0); a.tst_i(START_B); a.bf('s_on')
    a.bra('s_done'); a.movi(0, 6)                        # START suelto -> estado 0
    a.label('s_on')
    a.tst(6, 6); a.bf('s_done')                          # ya decidido: se mantiene
    a.mov(7, 3)
    d = ANA1_FROM_RAW
    while d > 0:
        k = min(d, 127); a.addi(k, 3); d -= k            # r3 = analógico 1 (acelerador)
    a.movi(PEDAL, 2); a.extub(2, 2); a.shll8(2)          # r2 = umbral
    a.movw_inc(3, 0); a.extuw(0, 0); a.cmphs(2, 0)
    a.bts('s_done'); a.movi(DOWN, 6)                     # acelerador -> vista
    if coin:
        a.movw_ld(3, 0); a.extuw(0, 0); a.cmphs(2, 0)
        a.bfs('s_done'); a.movi(-128, 6)                 # sin freno -> START
        a.movl_pc(L_COIN, 3); a.movl_ld(3, 0); a.addi(1, 0); a.movl_st(0, 3)   # freno -> moneda
        a.movi(1, 6)
    else:
        a.movi(-128, 6)                                  # sin acelerador -> START
    a.label('s_done')
    a.mov(6, 0); a.movb_r0_d(8, 7)
    a.and_i(START_B | DOWN); a.mov(0, 13)                # r13 = lo que se añade al byte0 del J1
    a.movi(0xFF & ~(UP | DOWN | START_B), 12)            # r12 = máscara del J1: sin palanca ni START
    # --- jugadores: el byte0 del J1 pierde la palanca y START y gana lo decidido; el J2 gana la palanca ---
    a.mov(1, 0); a.and_i(UP | DOWN); a.mov(0, 8)         # r8 = palanca del J1 (para el J2)
    a.movl_pc(L_P, 11); a.movl_ld(10, 6); a.cmppl(6); a.bf('p_done')
    a.label('p_loop')
    a.movl_ld_d(4, 10, 9); a.cmppl(9); a.bf('p_next')
    a.mov(11, 4); a.mov(7, 5)
    a.movb_inc(5, 2); a.and_(12, 2); a.or_(13, 2); a.bsr(UPD); a.nop()   # byte 0
    a.movi(-1, 12); a.mov(8, 13); a.movi(0, 8)          # siguiente jugador: J2 recibe la palanca
    a.dt(9); a.bt('p_next')
    a.label('b_loop'); a.addi(1, 4); a.movb_inc(5, 2); a.bsr(UPD); a.nop(); a.dt(9); a.bf('b_loop')
    a.label('p_next'); a.addi(16, 7); a.addi(64, 11); a.dt(6); a.bf('p_loop')
    a.label('p_done')
    a.movl_pc(L_R11, 11)                                 # sigue por el relleno (nop) hasta END
    assert a.pc <= END, f'no cabe: {hex(a.pc)} > {hex(END)}'
    while a.pc < END: a.nop()
    a.label('end')
    # --- subrutina en el relleno: r4 = &actual, r2 = nuevo byte (usa r0, r1, r3) ---
    a.org_(UPD)
    a.movb_ld(4, 1); a.movi(16, 0); a.movb_st_r0idx(1, 4)          # anterior = actual
    a.movb_st(2, 4)                                                 # actual = nuevo
    a.not_(1, 3); a.and_(2, 3); a.movi(32, 0); a.movb_st_r0idx(3, 4)   # pulsado = nuevo & ~anterior
    a.not_(2, 3); a.and_(1, 3); a.movi(48, 0); a.rts(); a.movb_st_r0idx(3, 4)  # soltado
    assert a.pc <= UPD_END, hex(a.pc)
    # --- literal de las monedas pendientes ---
    if coin:
        a.org_(L_COIN); a.w(COIN & 0xFFFF); a.w(COIN >> 16)
    return a.finish()

# Relleno que el parche pisa: debe ser nop en el original
FILLER = [(UPD, UPD_END), (L_COIN, L_COIN + 4)]

def rom_records(coin=False):
    """[(offset en ROM, bytes nuevos, bytes originales esperados o None)]"""
    assert not coin or COIN, 'este juego no tiene moneda'
    recs = [(addr - BASE + ROMOFF, data, None) for addr, data in build(coin)]
    for prog, addr, old, new in (CARD_OFF if GAME['card_off'] else []):
        recs.append((addr - BASE + (ROMOFF if prog == 'main' else TEST_ROMOFF), new, old))
    return recs

def ips(records):
    out = bytearray(b'PATCH')
    for off, data, _ in records:
        out += struct.pack('>I', off)[1:] + struct.pack('>H', len(data)) + data
    return bytes(out + b'EOF')

if __name__ == '__main__':
    use('id1')
    recs = rom_records()
    here = os.path.dirname(os.path.abspath(__file__))
    open(os.path.join(here, 'initiald_ct.ips'), 'wb').write(ips(recs))
    # Solo controles (sin apagar el lector): para usarlo con el lector virtual de card-reader/
    open(os.path.join(here, 'initiald_ct_controles.ips'), 'wb').write(ips(recs[:-len(CARD_OFF)]))
    # Con freno + START = moneda (para una BIOS con la que las monedas no cuelguen el juego; la imagen sin free play)
    open(os.path.join(here, 'initiald_ct_controles_moneda.ips'), 'wb').write(ips(rom_records(True)[:-len(CARD_OFF)]))
    for off, data, _ in recs:
        print(f'ROM 0x{off:06X}: {len(data)} bytes')
    for key in ('id2', 'id3'):
        use(key)
        out = GAME['prefix'] + '_ct_controles.ips'
        open(os.path.join(here, out), 'wb').write(ips(rom_records()))
        print(out, ', '.join(f'ROM 0x{off:06X} ({len(data)})' for off, data, _ in rom_records()))
