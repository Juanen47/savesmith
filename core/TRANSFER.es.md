# Transferencia de datos con la PS5: comportamiento y casos conocidos

[English](TRANSFER.md) · **Español**

Cómo se comporta Savesmith al hablar con la PS5. Los casos salen de la documentación pública de Save Garage (su README,
`docs/transfer-network.md` y las notas de su copia de GarlicTransfer), que los encontró con muchos usuarios. El
comportamiento está reimplementado con código propio sobre GarlicTransfer: no hay código de Save Garage en Savesmith.

## Descarga (`flows.Flows.start_download`)

Una sola tarea y una sola sesión de Transferencia de datos:

1. Comprueba que hay unos 2 GB libres (`no_space`).
2. Conecta (`connecting`) y espera el botón de encendido (`power`). Hay que pulsar el botón de la consola un segundo
   y soltarlo: pita al soltarlo, y si se mantiene, la PS5 se apaga.
3. Lee la lista (`reading_list`). Si solo un usuario de la PS5 tiene partidas del juego, las descarga sin preguntar.
   Si hay varios, pregunta (`choose`) mientras la PS5 espera en Transferencia de datos.
4. Descarga (`downloading`), cierra la sesión (la PS5 se reinicia) y guarda los originales en `original/` de forma
   atómica: primero en `original.part` con sus hashes y luego renombra.
5. Descifra con GarlicSaves.

Reintento automático: uno solo, antes del aviso del botón y sin nada descargado.
- Si GarlicSaves tardó con las claves (`key_timeout`), a los 5 s.
- Si las limitó (`key_rate_limited`), cuando pasa su Retry-After (60 s si no lo da; si pide más de 75 s, no reintenta).

En el resto de casos la tarea termina con un código, y la interfaz explica qué pasó y los pasos:

| Código | Qué pasó |
|---|---|
| `power_closed` | La PS5 cerró la conexión en el paso del botón (`EOFError ... 0/24 bytes`): entró en reposo o se apagó. Hay que reiniciarla del todo; reintentar no sirve. |
| `power_timeout` | Nadie pulsó el botón a tiempo (también el resultado 0x12 de la PS5). El emparejamiento se conserva. |
| `console_rejected` | La PS5 rechazó la petición. |
| `pairing_rejected` | La PS5 ya no acepta el emparejamiento guardado; Savesmith lo aparta y hay que emparejar. |
| `console_timeout` | La PS5 no contestó. Puede que otra herramienta (GarlicTransfer, Save Garage) esté usando la Transferencia de datos. |
| `key_timeout`, `key_rate_limited`, `key_refused` | GarlicSaves tardó, limitó o rechazó la sesión. Lo decide el registro de peticiones de claves (`keyrelay.Derivation`). |
| `garlic_down` | Al enviar: la API de GarlicSaves no contesta. Se comprueba antes de pedir que se borre la partida. |
| `no_save`, `cancelled`, `download_failed` | Sin partidas del juego, cancelada por el usuario, o cualquier otro fallo. |

A los 90 s en el paso del botón, la interfaz explica qué comprobar.

## Envío: lo que ya hace y lo pendiente

Ya hace:
- Cifra antes de pedir nada en la PS5.
- Conserva los originales.
- Arranca `dt_source` con el host esperado, el botón automático, los puertos 1004/1005/1006, la salida al cerrar
  stdin y el registro de usuario (clave 0x8c0).

Probado el 21-12-2026 con una PS5 «hardware 3» con firmware 14.42 (14420001). El envío funciona en dos sesiones:
1. La PS5 busca (`SRCH`, `LAUNCH4`), abre el control por IPv4 y los datos por **IPv6 link-local**.
2. Lee el catálogo (`0xb2`), pide un Echo `0x92` de 4 MB y se reinicia (`0xa1`, `0xb0`).
3. Vuelve a conectar (`0x93`), descarga los 4 ficheros (`GFP5 file complete`, cabecera final) y confirma con `0xb3` y
   `0x94`.

Tras esa confirmación no llega ningún `[cmd] session ended`, así que el envío se da por hecho con `0xb3` y luego
`0x94`. El Echo de 4 MB, que en 14.40 bloqueaba (issue #126 de Save Garage), en 14.42 no impide el envío.
`dt_source` necesita la entrada estándar abierta: con `DT_EXIT_ON_EOF=1` y `DEVNULL` sale al arrancar.

Pendiente, a la vista de la primera prueba real de envío:
- **IPv6.** Las PS5 «hardware 3» (como la de las pruebas: firmware 14.42) piden los datos por IPv6. El adaptador del
  PC necesita IPv6. Si la PS5 no abre la conexión de datos por IPv6 en unos 20 s, Save Garage pasa a IPv4 y lo
  recuerda para esa consola. Con NW-102265-6 la PS5 solo acepta IPv6 global.
- **Firmware 14.40.** El envío en 14.40 se quedaba en el «Echo» `0x92` de 4 MB (issue #126 de Save Garage); conviene
  vigilarlo en 14.42.
- **CE-120064-3** («nada que transferir»): la partida sigue en la PS5. Hay que borrarla antes de enviar.
- **Durante el envío no se pulsa el botón de la PS5:** lo hace Savesmith (`DT_AUTO_POWER`). Pulsarlo la pone en reposo.
- **Watchdog:** si la PS5 deja de mandar datos, avisar en vez de esperar sin fin.
- **Comprobación del cortafuegos de Windows**, solo lectura: TCP 1004-1005 y UDP 1006 en el perfil Privado, y
  Detección de redes activada.

## Emparejamiento

- Hay que pulsar Emparejar antes y abrir Transferencia de datos en la PS5 dentro de 5 minutos.
- CE-112025-1 suele ser el cortafuegos, una red de invitados con aislamiento de clientes o una VPN.
- La red de Windows debe estar en perfil Privado.
