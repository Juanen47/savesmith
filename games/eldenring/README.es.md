# Elden Ring (PS5)

[English](README.md) · **Español**

En desarrollo. **Juega sin conexión con una partida editada**: conectarte
con ella puede acabar en la expulsión de la cuenta.

| Puedes | Probado en una PS5 |
|---|---|
| Descargar, descifrar y devolver la partida (versión europea de PS5) | Sí |
| Ver cada personaje: nivel, runas, atributos y tiempo jugado | Sí |
| Cambiar las runas que llevas | Sí |
| Subir Fuerza, con su nivel | Sí |
| Subir Destreza, Inteligencia, Fe o Arcano, con su nivel | Aún no (mismo código) |
| Añadir un material o consumible que no tienes | Sí |
| Consumibles, arrojadizos y grasas hasta el tope del juego | Sí |
| Añadir más de uno que ya tienes | Sí |
| Añadir armas mejoradas, armaduras, talismanes y hechicerías | Sí |
| Añadir una categoría entera de una vez (uno de cada, o hasta el límite) | Sí, todas juntas: 2.172 de los 2.688 huecos |
| Añadir runas doradas, lágrimas de cristal y los materiales, consumibles y grasas más nuevos de la expansión | Sí |
| Añadir escudos, cenizas de guerra, encantamientos, espíritus y flechas | Sí |
| Recibir las semillas doradas y lágrimas sagradas que faltan a los frascos (14 cargas, +12), y las bendiciones de la expansión | Sí |
| Abrir huecos de hechizo (piedras de memoria, hasta 10) y de talismán (bolsas, hasta 4) | Sí |
| Desbloquear el mapa, Tierras Intermedias y Tierra de las Sombras | Sí |
| Añadir con él los 24 fragmentos de mapa | Sí |
| Quitar la niebla de las zonas sin explorar | Sí |
| Desbloquear 362 gracias, por regiones | Sí |

Probado el 22/12/2026 con un personaje, del nivel 9 al 713, y la versión 262 de la partida.

La página lo hace todo: arranca Savesmith con `python core/webserver.py` y elige Elden Ring. El recorrido
completo desde la página (descargar, editar y enviar) está probado en una PS5. La línea de comandos usa el mismo código:

```powershell
python games/eldenring/tools/er.py download
python games/eldenring/tools/er.py edit 0 runes=5000 strength=20 goods=10100:10
python games/eldenring/tools/er.py send <zip editado>
```

Fuera a propósito: llaves y objetos de misión, campanas y recetarios (van ligados a banderas de evento), vasijas y
perfumes (dependen de los recipientes que lleves), recuerdos de jefes, objetos multijugador y contenido recortado.

## La partida

Un solo archivo, `memory.dat` (28.967.040 bytes), en `sdimg_sce_sdmemory`, y la copia de la propia PS5 en
`sdimg_sce_bu_sce_sdmemory`. Contiene las diez ranuras de personaje, así que borrarla en la PS5 borra todos los
personajes. `tools/er_save.py` describe la estructura. Visto en esta partida:

- El campo de orden de un objeto es `orden * 2`, más 1 en casi todas las filas (probablemente «nuevo»). El último contador
  es el siguiente orden.
- El otro contador es 384 más la posición de la última fila común en uso.
- Los registros de objetos que van antes del personaje tienen tamaños distintos, así que un arma nueva (+13 bytes) o una
  armadura (+8) desplaza el resto de los datos. La ranura tiene al final unos 430 KB de restos donde crecer. `layout`
  recorre todas las secciones hasta el final y las comprueba; una versión inesperada se rechaza.
- El juego apunta cada ID de objeto que se ha tenido alguna vez, también los consumibles; los nuevos se añaden en orden.
- El mapa y las gracias son banderas de evento. Fuera a propósito: Gatefront (allí Melina te da a Torrentera), la Mesa
  Redonda, las gracias de jefes y la Capital de Ceniza.
- Nivel = suma de los ocho atributos - 79. El nivel y las runas totales están también en la lista de personajes del menú.

Los nombres, ID y topes de los objetos están en `tools/items.json`. Los topes son los del juego, salvo los arrojadizos (10,
puesto por Savesmith) y el equipo (dos de cada arma y uno del resto). Las banderas están en `tools/world.json`.

## Fuentes

[ER-Save-Editor](https://github.com/ClayAmore/ER-Save-Editor) de ClayAmore (Apache-2.0) y las notas de
[PS5SaveGame-Toolkit](https://github.com/JKamsker/PS5SaveGame-Toolkit) de JKamsker (GPL-3.0), como referencia de la
estructura. Los ID y nombres en inglés de los objetos vienen de ER-Save-Editor, que los tomó de [la tabla de The Grand Archives](https://github.com/The-Grand-Archives/Elden-Ring-CT-TGA). El equipo, los topes, las
banderas y la forma en que el juego escribe los registros vienen de [EldenRing-SaveForge](https://github.com/oisis/EldenRing-SaveForge) de oisis (GPL-3.0). El código de aquí es propio de Savesmith. Sin relación con FromSoftware ni Bandai Namco.
