# Formato de partida KCD2 (PS5, `.whs`)

[English](FORMAT.md) · **Español**

Analizado sobre `Kingdom_Come_Deliverance_II_PPSA21704_dec.zip` (build `1.5.5p-15316-release_1_5`, 20/12/2026).

## Contenedor PS5 (ya descifrado por GarlicSaves)
- `sdimg_playline0/`: partidas (`autosaveNNN`, `permanentNNN`, `saveNNN`, `exit.whs`) + `sce_sys/` (param.sfo, keystone, icon0.png).
- `sdimg_sce_bu_playline0/`: copia de seguridad del sistema. Mismos ficheros, mismo tamaño.
- `sdimg_profiles/`: `profile.xml` (ajustes, sin datos de partida).
- `chives.json`: metadatos del descifrado (título, tamaño de imagen PFS, permisos). Hace falta para volver a cifrar.

## Fichero `.whs`
| Offset | Tamaño | Contenido |
|---|---|---|
| 0 | 4 | `FF FF FF FF` |
| 4 | 4 | `xml_len` (u32 LE) |
| 8 | xml_len | XML `<C_SaveGameDescription>` (tipo, id, fecha, build, DLCs, ubicación) |
| … | … | Bloques: `u32 comp`, `u32 raw`, datos zlib. `comp == 0xFFFFFFFF` = bloque sin comprimir de `raw` bytes |
| fin−48 | 48 | Pie: `0XBP` + 44 bytes (a cero en todas las muestras) |

- Bloques de 32 KiB (`0x8000`); el último, más corto.
- **Sin cifrado interno** ni hash visible en el pie.
- Datos descomprimidos: 4–14 MB. Serialización binaria propia de Warhorse con tablas de nombres
  (`strength`, `agility`, `vitality`, `speech`, `money`, `inventory`…) y bloques XML embebidos con el estado de misiones.

## Datos descomprimidos: árbol TLV
```
u32 versión (23)
nodo 501 (cabecera, 238 B) | nodo 500 (mundo, todo lo demás) | nodo 506 (vacío)
1 byte final (0x62)
```
- **Nodo** = `u16 id | u32 longitud | contenido`. El contenido es un **contenedor** (prefijo fijo opcional + hijos que lo
  llenan exactamente) o una **hoja** opaca. No hay marca que los distinga: `tools/whs_tree.py` lo deduce
  (prefijos probados: 0, 1, 2, 4, 8, 16, 17, 20, 24, 32, 33, 36 bytes).
- Al serializar se recalculan todas las longitudes, así que insertar o cambiar de tamaño un nodo corrige a todos sus padres.
- Round-trip **byte a byte idéntico** en las 96 partidas (`tools/selftest.py`).

### Ruta hasta el jugador (igual en todas las partidas)
```
500 → 504 → 29448 → 13609 → 4449 (lista de ~6.300 entidades) → 4446 (entidad)
```
- Entidad = prefijo de 32 bytes (su GUID dos veces) + campos. El campo `0x12F9` es el nombre interno.
- **Jugador**: GUID `4c2dcffb-dea1-6263-72d7-b39f4db2d8b5`, nombre `Dude` (como en KCD1). Hijos 4857, 4859, 4863, 4864?, 4865, 4867.
- Otra entidad `Dude`: `4666cffb-dea1-6263-72d7-b39f4db2d666`, con la misma estructura. Probablemente el alijo de Henry (sin confirmar).
- **Inventario**: jugador → 4865 → 7. Primer hijo `id 0` (cabecera con un GUID y un u32 que no es el número de objetos), luego un nodo `id 1` por objeto.
- **Objeto** (`id 1`): prefijo de 36 B = GUID instancia + u32 (tipo/categoría, sin confirmar) + GUID clase; campos `0` = cantidad, `2` = flags…
  Los GUID de instancia son UUID v1 cuyo nodo es el identificador de hardware de la consola (el mismo en todos los objetos de una partida).
- Inserción probada: clonar un objeto suma su tamaño a los 8 contenedores antecesores y la partida se vuelve a leer
  bien. **Sin probar en PS5**: puede que el juego guarde contadores o índices en otra parte.

## Alma del jugador (RPG): jugador → 4859 → 2343
Localizada buscando los GUID de perks de `refs/kcd2-cheat/docs/perks.csv` dentro de la entidad del jugador.

| Campo | Contenido |
|---|---|
| `4997` | **Atributos**: pares `(u32 id, u32 valor)` + `FF FF FF FF`. Ids 0 fuerza, 1 agilidad, 2 vitalidad, 3 labia, 8 desconocido |
| `5005` | **Habilidades**: pares `(u32 id, u32 valor)` + `FF FF FF FF`. Ids de `skills.csv` (0 sigilo, 1 equitación, 2 arte de la guerra, 16 espadas, 34 adiestramiento de perros…). Una habilidad sin experiencia no aparece |
| `5003` | 6 × f32 (82,6 / 156,0 / 66,5 / 57,5 / 0 / 6): vitales actuales. Suposición: salud, aguante, saciedad, energía, ?, ?. El aguante encaja: 156 → 184,1 tras subir la vitalidad en test02 (máximo 150 → 185) |
| `4990` | **Lista de desbloqueos**: registros `984` con `4984` = categoría (8 B), `4990/4985` = GUID, `4989`/`4987` = flags. Mezcla perks, entradas del códice (categoría `46ce11b01fda7a9a`) y recetas (`88e427d9…` forja, `cfae6881…` alquimia). Un registro de receta es solo `984 { 4984 = categoría, 4990 { 4985 = GUID, 4989 = 01 } }`; la categoría no dice la habilidad de la ventaja |
| `4990` → `987` | **Puntos de ventaja sin gastar**: `123` (u32 n = 10 + n × u16, por id de atributo, sin confirmar) y `124` (u32 n = 35 + n × u16, **por id de habilidad**: los puntos aún sin gastar en el árbol de esa habilidad). Localizado con las partidas de control 396 (1 punto de Artesanía) y 399 (el punto gastado en Seven-League Boots) |
| 4859 → `2344` | **Efectos activos** (no está si no hay ninguno): prefijo `u32 cantidad` y un `2055` por efecto. Su prefijo de 32 bytes = implementación (8 B; `3eb288393a09f53a` = efecto constante) + GUID del efecto + identificador de instancia (8 B acabados en 01). El límite de peso no está en la partida (60 + 10 por nivel de Fuerza + ventajas); el efecto `test_huge_inventory` del juego (`1a42e06f-…`, cap+1000) añadido aquí lo sube hasta el tope del juego, 600 (probado en PS5; un segundo no suma nada) |
| 4859 → `2342` | 11 × f64 (1861,6 / 25722,8 / …): sin identificar |

- Los valores de atributos y habilidades **crecen a lo largo de la partida** (fuerza: 90.377 en save038 → 569.681 en save396).
  Son experiencia, no niveles. Casi todos son múltiplos de 64 → probable coma fija. **Falta la tabla experiencia → nivel.**
- **Probado en PS5 (test02)**: el juego recalcula el nivel a partir de la experiencia al cargar. Datos medidos en
  `tools/levels.py`. Habilidades: 1,15 M → 24, 1,65 M → 28, **1,8 M → 30 (tope)**. Atributos: 0,9 M → 18,
  1,2 M → 22, 1,6 M → 26, 2,2 M → 28. El nivel principal subió solo de 17 a 26 (el id 8 de 4997 no cambió).
  Fuerza 15 → 18: carga 322 → 349 (unos +9 por nivel). Resistencia 150 → 185.
- **Subir la experiencia NO da puntos de ventaja**: siguió en 1 punto y 109/277 ventajas. Los perks hay que
  añadirlos a la lista 4990, o localizar el contador de puntos.
- Una habilidad sin entrada en 5005 se muestra a nivel 5 (arma de asta). Escudo y daga tienen entrada pero la interfaz no las muestra.
- Categorías de perks vistas (save396): `becbca9079a78ad4` (65, perks generales), `dea10eb16bbf6bfc` (17),
  `2abfa1777218d99d` (14, combate/maestría), `71030bfa19d631fe` (4, perro), `fe9c23bbfef0cdb0` (Magister Dimicator).
- Otras piezas del jugador: `4865/6` (equipamiento u outfits, sin analizar), `2344` (2 registros `2055`), `2348/4976` (pelo y barba: `m_hair_barber_02`, `m_beard_04`).

## Dinero (groschen)
El dinero es un objeto de inventario cuya clase es el GUID `5ef63059-322e-4e1b-abe8-926e100c770e` (el mismo que en KCD1),
guardado en binario little-endian (`bytes_le`). Cada pila de monedas es un registro:

```
01 00 | u32 len | GUID instancia (16) | u32 ? | GUID clase groschen (16) | 00 00 | 04 00 00 00 | u32 cantidad
```

- `len = 0x38`: **dinero del jugador** (candidato fuerte). Hay uno solo por partida y su valor sigue la progresión
  (104 en permanent025 → ~6.000 en save078 → 29.262 en exit.whs). El GUID de la instancia cambia a veces.
- `len = 0x2e`: otras pilas (botín, cofres, NPC). Aparecen y desaparecen.
- `tools/money_scan.py "ruta/*.whs"` lista las pilas de cada partida.
- **Probado en PS5 (test01, 20/12/2026)**: save396 con el u32 cambiado de 19908 a 77777 cargó, y el juego mostró unos
  7.777,8 groschen. El u32 está en **décimas de groschen** (el juego muestra valor / 10). Pendiente aclarar la
  diferencia de 0,1: el usuario lo vio en la propia save396 (77777 / 10 = 7.777,7, pero el juego mostró 7.777,8).
  `KCD2Save.groschen` trabaja en groschen con un decimal. El 21/12/2026, una partida editada a 8.888,8 y enviada por Savesmith
  cargó con 8.888,8.
- La carga confirma también que **el juego acepta un .whs re-comprimido** con otro zlib, sin checksum que lo impida.

## Herramientas
- `tools/whs_unpack.py partida.whs salida.bin`: descomprime.
- `tools/whs_pack.py original.whs editado.bin salida.whs`: vuelve a empaquetar con la cabecera y el pie originales.
- Round-trip verificado en las 96 partidas: los datos descomprimidos son idénticos. Los bytes comprimidos no
  (otra implementación de zlib), y la PS5 lo carga igual.

## Pendiente
1. Comprobar en la PS5 que los puntos de ventaja que escribe Savesmith aparecen y se pueden gastar.
2. Confirmar cuál de los 6 valores de `5003` es cada vital (salud, aguante, saciedad…).
3. Averiguar si hay que tocar también la copia `sce_bu_` o si basta con `playline0` (de momento Savesmith edita
   `playline0`, y la PS5 carga la partida).
