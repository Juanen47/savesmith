# Kingdom Come: Deliverance II (PS5)

[English](README.md) · **Español**

Editor de Savesmith para KCD2: dinero, habilidades, atributos, puntos de ventaja, combos, vitales, el mapa y objetos. Requisitos, instalación y créditos generales en el
[README principal](../../README.es.md).

> Úsalo con tus propias partidas y en modo para un jugador. Savesmith guarda la copia original de la PS5 antes de enviar nada.

## Uso

Desde la raíz del repositorio:

```powershell
python games/kcd2/tools/webui.py
```

Se abre en el navegador y solo escucha en `127.0.0.1:8765`. El idioma se elige arriba a la derecha.

1. **Conectar.** Inicia sesión en GarlicSaves (escribes el código en su web; Savesmith nunca ve tu contraseña), busca la
   PS5 y emparéjala una vez: en la PS5, Ajustes › Sistema › Software del sistema › Transferencia de datos ›
   «GarlicTransfer Pairing». Si ya la emparejaste con GarlicTransfer, Savesmith puede reutilizar ese emparejamiento.
2. **Descargar.** Deja la PS5 en la pantalla de inicio con el juego cerrado y pulsa Descargar. Cuando Savesmith lo pida,
   pulsa un segundo el botón de encendido de la consola. Si varios usuarios de la PS5 tienen partidas, eliges el perfil.
   Savesmith descarga y descifra las partidas en `Documentos/Savesmith/downloads/kcd2/` y guarda los originales en `original/`.
3. **Editar.** Elige la partida y los cambios, y pulsa **Guardar cambios**. Se guarda como copia; la descarga no se toca.
4. **Enviar.** Savesmith cifra la partida editada. Después te pide borrar en la PS5 la partida de KCD2 (la consola no acepta
   la nueva mientras la vieja siga ahí), y por último abres Transferencia de datos en la PS5 y eliges «Savesmith».

También puedes abrir un zip ya descifrado (por ejemplo, de GarlicTransfer) desde **Abrir un zip descifrado a mano**: Savesmith
busca zips en esta carpeta y en `Documentos/Savesmith/edited/kcd2/`. Hay línea de comandos: `python games/kcd2/tools/kcd2edit.py --help`.

## Qué está probado en una PS5

Todo en una PS5 «hardware 3» con firmware 14.42, en diciembre de 2026.

| Función | Estado |
|---|---|
| Dinero | Probado |
| Habilidades hasta nivel 30 y atributos | Probado; Savesmith suma los puntos de ventaja de los niveles ganados |
| Puntos de ventaja por habilidad, por atributo y del nivel principal (campo 125) | Probado |
| Combos (los 30) | Probado |
| Vitales hasta su máximo (salud 100, saciedad 150) | Probado; por encima, el juego los devuelve al máximo |
| Viaje rápido a todos los lugares y niebla quitada | Probado |
| Añadir objetos, el equipo definitivo (cada pieza con su calidad máxima) y todas las llaves | Probado |
| Reparar y limpiar lo que llevas puesto | Sin probar |
| Recetas de forja (las 49, incluidas las de misión) | Probado |
| Recetas de alquimia en papel para leerlas en el juego (26) | Probado. Escritas directamente en la partida cargan pero no salen, y una de sigilo, hair o' dog, demencia o vitalidad cierra el juego |
| Kits de alquimista y de herrero | Probado |
| Capacidad de carga al máximo (600) | Probado |
| Pociones y materiales exactos de una receta | Probado |
| Trofeos que saltan al cargar: Presión máxima, Versatilidad ofensiva, Dedos ágiles, Reforjado a fuego, Solo ante el peligro, A cañonazos, Francotirador bohemio, Que corran los groschen | Probado |
| Entradas del códice | No se ofrece: todas de golpe cerraron el juego, y dos de los tres tercios también |
| Descarga, descifrado, cifrado y envío desde Savesmith | Probado |

## Tablas de objetos y ventajas

Savesmith no incluye nombres de objetos ni de ventajas. La primera vez te ofrece descargar dos tablas (`items.csv`,
`perks.csv`) de [kcd2-cheat](https://github.com/pryans/kcd2-cheat), en una versión fija, a `Documentos/Savesmith/tables/kcd2/`.
Sin ellas, los objetos se pueden añadir igualmente por su GUID.

## Contenido de la carpeta

| Ruta | Qué es |
|---|---|
| `tools/` | Formato `.whs` (`whs_*.py`, `kcd2.py`), niveles, editor (`kcd2edit.py`), servidor de la interfaz (`webui.py`) y perfil PS5 (`kcd2_ps5.py`) |
| `ui/` | Interfaz web; `ui/i18n/es.json` es la traducción al castellano |
| `tests/` | Prueba con un GarlicSaves simulado |
| `FORMAT.es.md` | Formato de las partidas y resultados de las pruebas en PS5 |
| `DESIGN.es.md` | Qué se puede editar, estado y siguientes pasos |
| `saves/`, `out/`, `work/` | Partidas y zips locales (no se publican) |

## Créditos

- Formato de las partidas: investigación propia sobre la del editor de KCD2 de Mizkii (MIT).

Savesmith no está afiliado a Warhorse Studios.
