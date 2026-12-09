# Initial D Arcade Stage (Export) Rev A (NAOMI 2, GDS-0025A): cambio secuencial y vista con el Crazy Taxi

## El problema

| Función en Initial D | Entrada que espera | Qué le llega desde el mueble Crazy Taxi |
|---|---|---|
| Subir marcha | J2 ARRIBA | nada |
| Bajar marcha | J2 ABAJO | nada |
| Cambio de vista | J1 ABAJO | **la palanca hacia atrás** |
| Volante / acelerador / freno / START | analógicos 0/1/2, J1 START | igual |

La palanca original de Initial D es secuencial y de retorno (MAME: *two state shift lever*), como la del
Crazy Taxi. Basta con llevarla al J2 sin cruzar, como hace el arnés 2 de la
[referencia de arneses](../docs/referencia-arneses.md), y quitarla del J1.

## Cómo queda con el parche

| Haces | Resultado |
|---|---|
| Palanca **adelante** | **Subir marcha** (una por toque) |
| Palanca **atrás** | **Bajar marcha** (una por toque) |
| **START** solo | **START** |
| **Acelerador + START** | **Cambio de vista** (sin START) |
| **Freno + START** | START (en la variante `_moneda`: **una moneda**, sin START) |
| Volante, acelerador, freno | Igual que siempre |

Lo que hace START se decide al pulsarlo, mirando los pedales (pisado = más de la mitad del recorrido), y se
mantiene hasta soltarlo: soltar el pedal antes que START no cambia nada. Si van los dos pedales, gana el
acelerador.

**Monedas:** `initiald_ct_controles_moneda.ips` añade freno + START = una moneda en la ranura 1, para jugar sin
free play. **Con la BIOS multirregión antigua del usuario, el juego se cuelga al meter la moneda** (probado en placa
dos veces, con y sin el vigilante de la tarjeta): la librería del juego solo detecta la moneda y la conversión a
créditos la hace la BIOS, así que lo más probable es que pase igual con una moneda real (sin confirmar). Por eso
los parches por defecto no llevan moneda y la imagen va con free play.

Para usar la palanca, elige **MT** (cambio manual) al empezar. Con **AT** no hace falta.

El **lector de tarjetas (CARD R/W) viene apagado por defecto**. Los ajustes del juego se guardan en la
placa y se reinician cada vez que se carga otro juego por netboot. Antes volvía a ON y había que apagarlo
a mano en el menú de test.

## Qué hace el parche (técnico)

En este juego el programa se carga desde el offset `0x500` de la ROM en `0x0C020000`.

| Dirección | Contenido |
|---|---|
| `0x0C157840` | copia la respuesta JVS: sistema `0x0C8D860C`, jugadores `0x0C8D860D + 16·p`, monedas `0x0C8D870E`, analógicos `0x0C8D872E` |
| `0x0C8D85FC` | jugadores, bytes por jugador y analógicos que informa la I/O |
| `0x0C1579C0` | rellena las estructuras **por bytes**: sistema `0x0C7DDFF0`, jugadores `0x0C7DE030 + 64·p` (actual `+0`, anterior `+16`, pulsado `+32`, soltado `+48`) |

Los dos bucles de `0x0C1579C0`, el del byte de sistema y el de jugadores (`0x0C1579D6`–`0x0C157A7B`),
se reescriben con una subrutina común. En el espacio ganado va la lógica:

- El byte 0 del J1 pierde ARRIBA/ABAJO (la palanca) y START, y gana lo decidido al pulsar START: START,
  ABAJO (vista) o nada (moneda).
- El byte 0 del J2 recibe ARRIBA/ABAJO de la palanca.
- Pedales: analógicos 1 (acelerador, `0x0C8D8730`) y 2 (freno, `0x0C8D8732`) del búfer crudo; pisado = valor
  `>= PEDAL << 8` (`PEDAL = 0x80`).
- Moneda: la librería JVS del juego calcula las monedas nuevas de cada ranura (diferencia con la lectura
  anterior, `0x0C18C440`) y las acumula en `0x0C9022F0 + 4·ranura`; en cada vuelta convierte una en crédito
  según los ajustes de la BIOS (`0x0C18DAC0`). El parche suma 1 a la ranura 1. El literal va en el relleno de
  `0x0C157AFC`.
- Estado: 1 byte libre del hueco JVS del J1 (`0x0C8D8615`): 0 suelto, `0x80` START, `0x10` vista, 1 moneda.
  Válido mientras la I/O mande menos de 9 bytes por jugador (la de Sega manda 2).
- La subrutina común va al relleno libre de `0x0C157744` (28 bytes de `nop` entre dos funciones).
- El prólogo, el epílogo y el resto de la función no cambian. El búfer crudo no se modifica.

### Lector de tarjetas apagado por defecto

Los ajustes de *GAME ASSIGNMENTS* están en una estructura que empieza por el identificador `BFFA`. La
palabra `+8` guarda la dificultad (bits 0–3), el asiento (bits 4–5) y la vista (bits 6–7); la palabra
`+12` guarda CARD R/W (bit 4). Si la placa no tiene ajustes de este juego, se inicializan con
`(x & ~0x0F) | 0x14`, que pone el lector a ON. Esa rutina está en el programa principal (`0x0C04EE40`)
y en el de test (`0x0C0217A0`, cargado desde el offset `0x300000` de la ROM). El parche la cambia a
`(x & ~0x1F) | 0x04`. También anula, en los dos programas, la migración de ajustes antiguos que forzaba
el lector a ON. Son 6 bytes, verificados en el intérprete: 500 inicializaciones aleatorias por programa,
iguales al original salvo CARD R/W = OFF.

## Cómo aplicarlo

```sh
python3 ../apply_patch.py TU_initial_d_export_rev.a.bin.gz initiald_ct.ips initiald_exp_reva_ct.bin.gz
```

La imagen debe ir con free play (`tools/system_defaults.py`). Con `initiald_ct_controles_moneda.ips` no: en ese caso
`tools/system_defaults.py --sound` (solo attract mudo). La BIOS solo aplica los ajustes de la cabecera al cargar el
juego después de otro distinto.

Volcado probado: `n2-initial_d_export_rev.a-[GDS-0025A].bin`, 201 129 984 bytes, MD5 `eb7d81c2a0792267d0733beea5956066`.

## Verificación

- `test_patch.py`: 8000 frames aleatorios (0–3 jugadores, 0–8 bytes por jugador). Los bucles parcheados
  dan **byte a byte** las mismas estructuras que los originales alimentados con un "arnés lógico".
  Además comprueba que las monedas sumadas coinciden con el modelo, y los escenarios: palanca adelante y atrás,
  START solo, con acelerador, con freno, con los dos pedales y con los pedales por debajo del umbral.
- Cambian 166 bytes en la función de entradas, 26 + 4 en dos rellenos de `nop` y 6 en los ajustes por defecto.
  Nadie salta al interior de la zona reescrita.

## Estado

| Paso | Estado |
|---|---|
| Localizar entradas y estructuras | ✅ |
| Parche + prueba en intérprete | ✅ |
| Prueba en placa | ⏳ |
| Ver. 2 y Ver. 3 | ⏳ (mismo método; necesitan su propio parche) |

## Solo controles

`initiald_ct_controles.ips` es el mismo parche sin la parte que apaga CARD R/W. Se usa junto con el lector de
tarjetas virtual de [card-reader/](../card-reader/README.md).
