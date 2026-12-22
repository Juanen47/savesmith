# Editor de KCD2: qué se puede editar y siguientes pasos

[English](DESIGN.md) · **Español**

Kingdom Come: Deliverance II (`PPSA21704`/`PPSA21705`). Estado a 21/12/2026. El formato del fichero está en
[FORMAT.es.md](FORMAT.es.md); la transferencia con la PS5, en [core/TRANSFER.es.md](../../core/TRANSFER.es.md).

## Objetivo

Poder cambiar cualquier aspecto de la partida a gusto del jugador, como hace Save Garage con GTA VI: de las ediciones
seguras y probadas a un editor de todos los datos para usuarios avanzados.

## Prácticas, tomadas de Save Garage

- Cada edición lleva una etiqueta: **Probado en PS5**, **Experimental** o **Puede romper la partida**.
- Copia de los originales antes de tocar nada; la partida se cifra **antes** de pedir que borres la de la consola.
- Límites como los escribe el juego, salvo en las ediciones marcadas como «más allá del juego».
- El editor de todos los datos, marcado como peligroso.

## Estado

| Función | Estado | Cómo |
|---|---|---|
| Dinero | ✅ Probado en PS5 | u32 en décimas de groschen del registro del jugador |
| Habilidades | ✅ Probado hasta 30 | Experiencia en `5005`; el juego calcula el nivel al cargar |
| Atributos | 🟡 Probado hasta 28 | Experiencia en `4997`. La fuerza sube la carga (unos +9 por nivel), la vitalidad la vida |
| Añadir objetos | 🟡 Sin probar en PS5 | Insertar un registro en el inventario y recalcular las longitudes de los padres |
| Puntos de ventaja | ✅ Probado en PS5 | Puntos sin gastar por habilidad en `4990 > 987 > 124`, localizados con el par A/B (396 → 399) |
| Puntos de ventaja de atributos | 🟡 En el editor, sin probar en PS5 | `4990 > 987 > 123`, por id de atributo; a cero en todas las partidas vistas |
| Recetas | ✅ Probado en PS5 | Forja: registros en `4990` (grupos forja + misión). Alquimia: como objetos «Recipe for…» que se leen en el juego; escritas en `4990` no se muestran y una de sigilo/hair o' dog/demencia/vitalidad cierra el juego |
| Entradas del códice | 🔴 Descartado | Categoría `46ce11b0…`; las 198 que faltaban cierran el juego, y también los tercios 1 y 2 (el 3 carga). Sin uso en la interfaz |
| Vitales (modo dios) | 🟡 En el editor, sin probar en PS5 | `5003`, 6 × f32. Salud, aguante, saciedad y energía son una suposición por comprobar |
| Desbloquear ventajas | 🔴 Pendiente | Añadir registros `984` a la lista `4990`. Riesgo: ventajas incompatibles entre sí |
| Trofeos | 🟡 Parcial | La PS5 no deja escribirlos. Los de contador saltan al cargar la partida (8 probados) |

## Hoja de ruta

1. **Puntos de ventaja a voluntad.** Hecho en el editor (pestaña Puntos de ventaja); falta la prueba en la PS5.
2. **Modo dios.** Identificar las vitales de `5003` (salud, aguante, saciedad, energía…) con una partida de valores
   conocidos, y probar valores por encima del máximo, etiquetados como experimentales.
3. **Catálogo de objetos por categorías.** Leer los nombres y las categorías (armas, armaduras, pociones, comida,
   libros…) de las tablas del juego, y mostrar el catálogo por categorías. Las tablas son del juego: Savesmith no las
   publica; el jugador las genera en local.
4. **Ventajas.** Desbloquearlas desde una lista, con su nombre y avisos de incompatibilidad. Limitar los puntos de
   cada habilidad a las ventajas que le quedan: hace falta la tabla ventaja → habilidad, que está en las tablas del
   juego (`perk__kcd2.xml`), no en la partida.
4b. **Recetas.** Desbloquear todas las recetas de forja y de alquimia: están en la misma lista de desbloqueos
   (categorías `88e427d9…` y `cfae6881…`). Los materiales gratis no se pueden hacer desde la partida (lo que pide cada
   receta está en las tablas del juego); lo más parecido es añadir materiales al inventario.
4c. **Daño del arma.** No está en la partida: un objeto guarda su clase, su estado y sus marcas, y el daño sale de las
   tablas del juego. Matar de un golpe pasa por la fuerza, las habilidades de armas y las ventajas.
5. **Editor de todos los datos.** El árbol TLV completo de la partida, con nombres para los campos conocidos y edición
   de valores en bruto. Marcado como «Puede romper la partida».
6. **Trofeos.** Mapear cada trofeo con las condiciones que la partida puede preparar.
7. **Códice y hazañas.** Las entradas del códice (general, personajes, sociedad, artesanía, eventos, ubicaciones) van en
   la misma lista de desbloqueos que recetas y combos (p. ej. «Camping», «Hunting», «Locks»). Investigar cómo se
   guardan las hazañas de cada categoría y si se pueden completar.

## Próxima prueba en la PS5

**Recetas, kits y códice (21/12/2026).** «Al salir 38» con las 49 recetas de forja, los dos kits y 26 recetas de
alquimia en papel: todo bien, y los papeles leídos pasan al libro. Códice: ver la tabla de arriba.

**Trofeos (21/12/2026).** El juego comprueba los contadores de estadísticas (500/504/29448/13614, un nodo 6009 cada
uno) al cargar una partida. La partida de salida 39 con los contadores en el objetivo dio al cargar Presión máxima,
Versatilidad ofensiva, Dedos ágiles, Reforjado a fuego, Solo ante el peligro y A cañonazos. Combate elegante
(EnemiesKilledWithCombo) y Sin protección (EnemyShieldsDestroyed) ya estaban conseguidos en esa cuenta, así que
siguen sin probar. Pistolero original y Brillante necesitan la acción en el juego. Segunda prueba: Francotirador bohemio saltó al
cargar; Aprendiz de todo no (el concurso de tiro no tiene contador). Que corran los groschen no saltó con 16.293 ni al pasar de 9.990 a más de 10.000
porque MoneySpentInShops cuenta décimas de groschen: con 100.000 saltó al cargar. El resto los dan scripts de los archivos del
juego en el momento de la acción; la partida no guarda lista ni progreso de trofeos, así que no se pueden forzar.
Been There, Done That (QuestsCompleted a 200) y Lights Out (contadores de muertes en sigilo) no saltaron. Preparados y sin
probar: Lent (contadores de carne y animales a 0) y Hic-Hic-Boom (los objetos que pide).

**Combos y llaves (21/12/2026): funcionan en una PS5.** Los 30 combos (categoría dea10eb16bbf6bfc, la entrada «meta»
cuando existe) y las 76 llaves que faltaban, en una misma partida.

**Equipo definitivo (21/12/2026): carga en una PS5.** Funcionan los objetos creados desde cero, sin copia de la que
partir. Cada pieza salió con su calidad máxima (armadura y arco de oro, espada y ballesta de plata). **Nivel principal:**
15 puntos en 123[8] no se vieron; **el campo 125 funciona** (salieron los 15 puntos en la rama del nivel principal).

**Mapa (21/12/2026): funciona en una PS5.** Salen todos los lugares para el viaje rápido y no queda niebla. Siguiente:
las ventajas del propio nivel principal (nivel 29 con una sola ventaja en esa rama): localizar dónde se guardan sus puntos.

**Resultado de la prueba por separado (21/12/2026):** la autosave393 (todas las recetas) hace que el juego se cierre;
modo dios, puntos de fuerza y vitales a 100 cargan. El juego recorta las vitales a su máximo al cargar (100; la saciedad
hasta 150), así que se quita el modo dios y las vitales quedan limitadas. Los registros de receta insertados son
idénticos a los del juego y la lista de desbloqueos no lleva contador, así que la causa es o algún GUID de receta (DLC o
de misión) o que la partida crece de tamaño: ningún cambio probado hasta ahora cambiaba el tamaño. Siguiente prueba: una
partida con una sola receta del juego base y otra con un objeto común añadido (cambio de tamaño en otra parte).

**Atributos derivados** (peso máximo, carisma, notoriedad, ruido, visibilidad, velocidad): no se guardan en la partida;
el juego los calcula a partir de atributos, ventajas, equipo y efectos activos. El editor de PC de Mizkii los muestra,
pero con valores fijos que ni lee ni escribe; los mods de peso de PC cambian las tablas del juego (Tables.pak), a las
que una partida de PS5 no llega. Desde la partida solo se pueden subir de forma indirecta: fuerza (peso máximo, y +1 de
carisma cada 5 puntos) y ventajas como Mula, que necesitan insertar registros igual que las recetas.

**21/12/2026: el juego se cerró** con la partida de abajo (modo dios + recetas + puntos de fuerza juntos). Siguiente:
el zip `edited-bisect-20261221-103707_dec.zip` lleva un cambio por partida: save399 modo dios, autosave393 todas las
recetas, autosave391 5 puntos de ventaja de fuerza, autosave390 saciedad y energía a 100 (dentro de los límites).


Partida: `edited-save399-20261221-010534_dec.zip` (descarga `20261221-003641`). Sobre la 399 lleva el modo dios (salud,
aguante y energía a 1000, saciedad a 100), todas las recetas de forja y alquimia, y 5 puntos de ventaja de fuerza.
1. Carga. 2. Salud, aguante, saciedad y energía: cuál muestra 1000, y si se mantiene al rato o al dormir.
3. El recetario (forja y alquimia) lista todas las recetas. 4. La fuerza muestra 5 puntos de ventaja por gastar.
5. Guarda, vuelve a cargar y comprueba que todo sigue.

## Fuentes

| Fuente | Qué aporta | Límites |
|---|---|---|
| [Mizkii/KCD_2_SaveGAme_Editor](https://github.com/Mizkii/KCD_2_SaveGAme_Editor) (MIT) | Especificación del contenedor (en PS5 no hay MD5; en PC sí). Alijo = entidad `playerMasterChest_`. Estadísticas de por vida | Busca patrones de bytes; atributos, habilidades, carga y ventajas no se escriben de verdad |
| [pryans/kcd2-cheat](https://github.com/pryans/kcd2-cheat) (sin licencia) | Tablas de objetos, ventajas, habilidades y efectos con sus GUID | Sin licencia: solo uso local para análisis, no se redistribuyen |
