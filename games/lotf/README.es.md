# Lords of the Fallen (2023, PS5)

[English](README.md) · **Español**

Funciona, probado con un personaje. **Juega sin conexión con una partida editada**: conectarte con ella puede acabar en una sanción a la cuenta.

| Puedes | Probado en una PS5 |
|---|---|
| Descargar, descifrar y devolver la partida (versión europea de PS5) | Sí |
| Ver cada personaje: nivel, vigor y tiempo jugado | Sí |
| Cambiar el vigor que llevas | Sí, con 10.000 |
| Guía de trofeos: lo que falta, lo que se puede perder y las piezas conseguidas | Sí, con un trofeo terminado |
| Añadir armas y armaduras, de una en una o por categorías | Sí, 576 piezas a la vez; saltaron los dos trofeos de colección |
| Cambiar los atributos | Sí, todos a 99 (nivel 541) |
| Añadir los 20 fragmentos que mejoran el Sanguinarix | Sí |
| Ponerte en un clic la build con más daño | En parte: sus armas, armadura y atributos cargan; equipar se ha probado con los dos anillos |
| Hacer que el juego dé los trofeos sin conexión | Sí, todos menos los de modificadores, que la página no ofrece. Lee antes [los riesgos](#trofeos) |
| Anillos, colgantes y consumibles, de uno en uno | No están en la página |

Probado el 23/12/2026 con un personaje, primero de nivel 14 y luego de 541, y la versión 2.5.669 del juego, enviado desde la línea de comandos. La
página (arranca Savesmith con `python core/webserver.py` y elige Lords of the Fallen) usa el mismo código:

```powershell
python games/lotf/tools/lotf.py download
python games/lotf/tools/lotf.py edit 00 vigor=10000
python games/lotf/tools/lotf.py send <zip editado>
```

## La partida

Cada personaje se guarda por turnos en tres imágenes, `sdimg_Save00`, `sdimg_Save00b1` y `sdimg_Save00b2`; la más reciente
no siempre es la primera. Savesmith edita las tres, y cada una conserva su propio estado. `sdimg_GeneralSave` y sus dos
copias guardan los ajustes y vuelven tal como se descargaron. Hay que borrarlas todas en la PS5 antes de enviar.

Dentro de cada imagen, `ue4savegame.dpx.sav` es una partida de Unreal Engine 5.1 sin cifrado propio, igual que en PC:

- Una cabecera GVAS sin comprimir, el tamaño de los datos comprimidos, bloques zlib de 128 KB y el CRC32 de todo lo anterior.
- Descomprimida, una longitud y una lista de propiedades con nombre. `PlayerStatsData` tiene el nivel, los atributos y el
  vigor; `PlayerInventoryData`, los objetos. El juego omite los valores 0, así que Savesmith añade el vigor cuando falta.
- El zlib de Python no da los mismos bytes comprimidos que el juego. Los bloques que no cambian conservan los del juego, así
  que una partida sin cambios sale idéntica; los que cambian cargan bien.

`tools/lotf_save.py` describe la estructura y rechaza todo lo que no encaje con ella.

## Armas y armaduras

`tools/items.json` tiene 218 armas, escudos y catalizadores y 366 piezas de armadura. Una pieza nueva es una fila al final
de `PlayerInventoryData.Content`, porque lo equipado apunta a las filas por su posición. Al cargar la partida, el juego
apunta cada pieza para Coleccionista de armas y Acorazado, y un arma a su nivel máximo da Perfección refinada al momento.
Ocho identificadores están corregidos a partir de la clase y el icono de LOTFCalc, que los tomaba de otra tabla del juego.

## Trofeos

**Riesgos de conseguir trofeos así.** Un trofeo que salta no se puede quitar. Los que saltan juntos quedan casi con la misma
hora, a la vista de cualquiera que mire el perfil. Puede ir contra las normas de PlayStation, y Sony podría sancionar la
cuenta; las webs de trofeos pueden quitarla de sus clasificaciones. Quien lo haga asume esos riesgos: Savesmith no se hace
responsable. Los trofeos online no se ofrecen. La página pide aceptar los riesgos antes de mostrar la opción.

Escribe como cumplido el único paso de la misión del trofeo (`Step.0.Completed`), y el juego cierra la misión y da el trofeo
al cargar la partida. Los de jefes, Caído y Plena percepción van juntos, porque no se sabe cuál es cuál.

Los tres online (Camaradas, Triunfo compartido y Sin piedad) no tienen marca en la partida. Los santuarios de las ofrendas sí
(`Quest.Shrine`), pero marcar sus pasos no dio ningún trofeo: hay que entregar las monedas.

Los trofeos los guarda la PS5; la partida tiene las marcas de misiones del juego, un texto JSON dentro de
`WorldState` (`WorldStateSavedData`), donde el `Status` de una misión es 2 cuando se completa. Las misiones de las
colecciones dejan una marca por cada pieza conseguida. `tools/lotf_trophies.py` usa solo las que por su nombre o contenido
no dejan dudas. El resto se marca a mano en la página, y el navegador lo recuerda. Los lugares cuyo nombre en español no
está comprobado aparecen en inglés.

## Fuentes

Los identificadores y nombres de armas y armaduras salen de [LOTFCalc](https://github.com/Slushie7/LOTFCalc) (MIT, véase
[NOTICE](../../NOTICE)).

Los requisitos de los trofeos siguen la [guía de PowerPyx](https://www.powerpyx.com/lords-of-the-fallen-2023-trophy-guide-roadmap/),
con palabras de Savesmith. Los totales de las colecciones son suyos, de octubre de 2023. Los nombres de los trofeos son los
del juego.

La estructura se aprendió del [editor de partidas de PC de KhanMarshaI](https://github.com/KhanMarshaI/Lords-of-the-Fallen---Save-Editor)
y se comprobó con una partida de PS5. No tiene licencia, así que aquí no hay código suyo ni su lista de objetos; solo sirvió para contrastar los identificadores. El código es
propio de Savesmith. Sin relación con CI Games ni Hexworks.
