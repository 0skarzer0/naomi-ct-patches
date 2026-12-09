"""Prueba del parche de Initial D en el intérprete SH-4.
Uso: python3 test_patch.py ROM.bin[.gz] ../tools build_patch.py [moneda] [id2|id3]
(con 'moneda' prueba la variante freno + START = moneda; sin él, la de por defecto: freno + START = START;
 id2 / id3: Initial D Ver. 2 / Ver. 3, con su volcado original; por defecto, Initial D 1)

1) Equivalencia: los bucles originales alimentados con lo que mandaría un arnés con la lógica acordada
   (modelo en Python) dan las mismas estructuras que los bucles parcheados alimentados con lo que manda
   el mueble Crazy Taxi. Varía jugadores (0-3) y bytes por jugador (0-8).
2) Escenarios: palanca adelante/atrás; START solo, con acelerador (vista) y con freno (moneda).
"""
import sys, random, importlib.util, gzip
sys.path.insert(0, sys.argv[2]); from sh4mini import CPU
spec=importlib.util.spec_from_file_location('bp', sys.argv[3]); bp=importlib.util.module_from_spec(spec); spec.loader.exec_module(bp)
COINF='moneda' in sys.argv[4:]
GKEY=([a for a in sys.argv[4:] if a in bp.GAMES]+['id1'])[0]; bp.use(GKEY); G=bp.GAME
data=open(sys.argv[1],'rb').read()
rom=gzip.decompress(data) if data[:2]==b'\x1f\x8b' else data
B=bp.BASE; RO=bp.ROMOFF
RAW=G['raw']; ANA=RAW+0x121; COIN=bp.COIN or 0x0CFFF000; CNT=G['cnt']; SYSB=G['sysb']; SYS=G['sys']; PST=G['pl']
FILL=G['fill']
def mem(patched):
    m={a:rom[a-B+RO] for a in range(FILL-0x2C0,FILL+0x240)}
    if patched:
        for addr,d in bp.build(COINF):
            for i,b in enumerate(d): m[addr+i]=b
    return m
def put32(m,a,v):
    for i in range(4): m[a+i]=(v>>(8*i))&0xFF
def put16(m,a,v): m[a]=v&0xFF; m[a+1]=(v>>8)&0xFF
def run(m, sysb, raw, npl, bpp, acc=0, brk=0):
    put16(m,ANA+2,acc); put16(m,ANA+4,brk)
    put32(m,CNT,npl); put32(m,CNT+4,bpp); put32(m,CNT+8,0)
    m[SYSB]=sysb
    for p in range(4):
        for j in range(bpp): m[RAW+16*p+j]=raw[16*p+j]
    c=CPU(m,None); c.R[15]=0x0CFF0000; c.R[14]=0x0CFF0000; c.PR=0x0CABCDE0
    c.run_until(bp.START, bp.END)
    st=bytes(m.get(SYS+i,0) for i in range(64))+bytes(m.get(PST+i,0) for i in range(64*4))
    coin=sum(m.get(COIN+i,0)<<(8*i) for i in range(4))
    return st, c.R[10], c.R[11], coin

TH=bp.PEDAL<<8
class Model:
    def __init__(s): s.st=0; s.coins=0
    def frame(s, b1, b2, acc, brk):
        if b1&0x80:
            if s.st==0:
                if acc>=TH: s.st=0x10
                elif brk>=TH and COINF: s.st=1; s.coins+=1
                else: s.st=0x80
        else: s.st=0
        return ((b1&0x4F)|(s.st&0x90))&0xFF, (b2|(b1&0x30))&0xFF

mo=mem(False); mp=mem(True); model=Model(); rnd=random.Random(3)
lever=0; st=0; last0=0; last16=0; acc=0; brk=0   # lo que queda en el búfer crudo (con bpp=0 la I/O no escribe)
for f in range(8000):
    if rnd.random()<0.06: lever=rnd.choice([0,0,0x20,0x10])
    if rnd.random()<0.08: st=rnd.choice([0,0x80])
    if rnd.random()<0.05: acc=rnd.choice([0,0x1000,0x7FFF,0x8000,0xFFFF,rnd.randrange(65536)])
    if rnd.random()<0.05: brk=rnd.choice([0,0x1000,0x7FFF,0x8000,0xFFFF,rnd.randrange(65536)])
    npl=rnd.choice([2,2,2,2,1,0,3]); bpp=rnd.choice([2,2,2,3,1,0,8])
    raw=[rnd.randrange(256) for _ in range(64)]; raw[0]=(raw[0]&0x4F)|lever|st
    sysb=rnd.randrange(256)
    if bpp>0: last0=raw[0]
    if bpp>0 and npl>=2: last16=raw[16]
    p1,p2=model.frame(last0,last16,acc,brk)
    rawo=list(raw)
    if bpp>0: rawo[0]=p1
    if bpp>0 and npl>=2: rawo[16]=p2
    if bpp>=9: raise SystemExit('bpp>=9 no soportado')
    so=run(mo,sysb,rawo,npl,bpp,acc,brk); sp=run(mp,sysb,raw,npl,bpp,acc,brk)
    assert so[:3]==sp[:3], (f,npl,bpp,[i for i in range(len(so[0])) if so[0][i]!=sp[0][i]][:8], so[1:], sp[1:])
    assert sp[3]==model.coins, (f, sp[3], model.coins)
print(f'Equivalencia: 8000 frames idénticos al original con el arnés lógico simulado ({model.coins} monedas)')

m=mem(True); log=[]
def fr(lever=0,start=0,acc=0,brk=0):
    raw=[0]*64; raw[0]=lever|start
    s,_,_,coin=run(m,0,raw,2,2,acc,brk)
    j1=s[64]; j2=s[64+64]; j1p=s[64+32]; j2p=s[64+64+32]
    return j1,j2,j1p,j2p,coin
P=0xC000
fr(); j1,j2,_,j2p,_=fr(lever=0x20); assert j2&0x20 and j2p&0x20 and not j1&0x30; log.append(('palanca adelante','SUBIR marcha (J2 ARRIBA), J1 sin palanca'))
j1,j2,_,j2p,_=fr(lever=0x20); assert j2&0x20 and not j2p&0x20; log.append(('mantenida','sin nueva pulsación'))
fr(); j1,j2,j1p,j2p,_=fr(lever=0x10); assert j2&0x10 and j2p&0x10 and not j1&0x10; log.append(('palanca atrás','BAJAR marcha (J2 ABAJO), sin vista'))
_,_,_,_,c0=fr()
j1,_,j1p,_,c=fr(start=0x80); assert j1&0x80 and j1p&0x80 and not j1&0x10 and c==c0
for _ in range(40): j1,_,_,_,c=fr(start=0x80); assert j1&0x80 and not j1&0x10 and c==c0
j1,_,_,_,_=fr(); assert not j1&0x90; log.append(('START solo (40 frames)','START mientras se mantiene'))
j1,_,j1p,_,c=fr(start=0x80,acc=P); assert j1&0x10 and j1p&0x10 and not j1&0x80 and c==c0
j1,_,_,_,c=fr(start=0x80); assert j1&0x10 and not j1&0x80        # soltar el acelerador no cambia lo decidido
j1,_,_,_,_=fr(); assert not j1&0x90; log.append(('acelerador + START','VISTA (J1 ABAJO), sin START'))
if COINF:
    j1,_,_,_,c=fr(start=0x80,brk=P); assert not j1&0x90 and c==c0+1
    for _ in range(20): j1,_,_,_,c=fr(start=0x80,brk=P); assert not j1&0x90 and c==c0+1
    j1,_,_,_,c=fr(); assert c==c0+1; log.append(('freno + START (mantenido)','1 moneda, sin START'))
    j1,_,_,_,c=fr(start=0x80,brk=P); assert c==c0+2; fr(); log.append(('otra vez','otra moneda'))
    c0+=2
else:
    j1,_,_,_,c=fr(start=0x80,brk=P); assert j1&0x80 and not j1&0x10 and c==c0
    fr(); log.append(('freno + START','START (sin moneda)'))
j1,_,_,_,c=fr(start=0x80,acc=P,brk=P); assert j1&0x10 and c==c0; fr(); log.append(('los dos pedales + START','VISTA (gana el acelerador)'))
j1,_,_,_,c=fr(start=0x80,acc=0x7F00,brk=0x7F00); assert j1&0x80 and c==c0; fr(); log.append(('pedales por debajo del umbral','START'))
for k,v in log: print(f'  {k:32s} -> {v}')
print('Escenarios OK', '(variante con moneda)' if COINF else '(sin moneda)', G['name'])
