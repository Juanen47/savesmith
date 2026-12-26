# Savesmith: editor de partidas de juegos de PS5

[English](README.md) · **Español**

> Hasta la versión 0.1.0 se llamaba **Forja**. Al actualizar no se pierde nada: `Documentos\Forja` pasa a ser
> `Documentos\Savesmith` la primera vez que se abre la versión nueva, y la sesión de GarlicSaves se mantiene.

Savesmith descarga las partidas de tu PS5 por Transferencia de datos, las descifra con GarlicSaves, te deja editarlas en el
navegador y las devuelve a la consola cifradas. Sin jailbreak ni consola modificada: solo la Transferencia de datos de
la propia PS5, un ordenador en la misma red y una cuenta gratuita de GarlicSaves. Nace inspirado en
[Save Garage](https://github.com/NotHGM/save-garage), con un editor propio para cada juego. La aplicación está en
inglés y en español.

> Úsalo con tus propias partidas y en modo un jugador. Savesmith guarda la copia original de la PS5 de cada descarga antes de
> devolver nada.

## Aviso: solo para jugar sin conexión

- **Usa las partidas editadas únicamente sin conexión y en modo un jugador.** En un juego con funciones en línea, como
  Elden Ring, conectarte con una partida editada puede acabar en una sanción o en la expulsión de tu cuenta, y perjudica a
  los demás jugadores. Savesmith no está pensado para sacar ventaja en línea ni para esquivar sistemas antitrampas.
- **Edita solo tus propias partidas** y guarda siempre una copia: una partida editada puede dejar de cargar.
- **Lo usas bajo tu responsabilidad.** Savesmith se ofrece tal cual, sin ninguna garantía. Hasta donde lo permita la ley, sus
  autores no se hacen responsables del mal uso de la herramienta ni de sus consecuencias: partidas perdidas o dañadas,
  sanciones, suspensiones de cuenta o cualquier otro daño (ver las secciones 15 y 16 de `LICENSE`).
- Cumplir las condiciones de uso de cada juego y de PlayStation Network es cosa de quien lo usa.

## Juegos

| Juego | Estado |
|---|---|
| Kingdom Come: Deliverance II | Listo: probado en una PS5 (firmware 14.42), función a función abajo |
| Elden Ring | Funciona, probado en una PS5 con un personaje: runas, atributos, objetos, equipo, mapa y gracias ([games/eldenring](games/eldenring/README.es.md)) |
| Lords of the Fallen (2023) | Funciona, probado en una PS5 con un personaje: vigor, atributos, fragmentos del Sanguinarix, armas, armaduras y trofeos sin conexión ([games/lotf](games/lotf/README.es.md)) |
| Más juegos | Previstos: el código de transferencia y cifrado es común, y cada juego nuevo solo necesita su editor |

### Kingdom Come: Deliverance II

| Puedes | Probado en una PS5 |
|---|---|
| Cambiar el dinero | Sí |
| Subir habilidades (hasta 30) y atributos, con los puntos de ventaja de los niveles ganados | Sí |
| Dar puntos de ventaja a cada habilidad, cada atributo y el nivel principal | Sí |
| Aprender todos los combos, de cada arma y sin armas | Sí |
| Poner salud, aguante, saciedad y energía al máximo | Sí |
| Descubrir todos los lugares de viaje rápido y quitar la niebla del mapa | Sí |
| Añadir cualquier objeto por categoría o nombre, el equipo definitivo de un clic (armadura, espada, arco, ballesta y munición) y todas las llaves | Sí |
| Reparar y limpiar el equipo que llevas puesto | Aún no |
| Aprender todas las recetas de forja, y conseguir todas las de alquimia en papel para leerlas en el juego | Sí |
| Añadir un kit de alquimista y uno de herrero (ingredientes y materiales, en la cantidad que elijas) | Sí |
| Añadir cualquier poción, con la calidad y la cantidad que quieras | Sí |
| Añadir los materiales exactos de una receta de alquimia o de forja | Sí |
| Ver qué es cada objeto antes de añadirlo (descripción, precio, peso y enlace a su imagen) | Sí |
| Subir la capacidad de carga al máximo del juego (600) | Sí |

Detalles, formato de las partidas y notas de las pruebas: [games/kcd2](games/kcd2/README.es.md).

## Instalación (Windows)

1. Descarga `Savesmith-Setup-<versión>.exe` de [Releases](../../releases) y ejecútalo. Se instala solo para tu usuario, en
   `%LOCALAPPDATA%\Programs\Savesmith`, sin permisos de administrador, y trae su propio Python: no hace falta instalar nada
   más.
2. Abre **Savesmith** desde el menú Inicio. Arranca en el navegador, en `http://127.0.0.1:8765/`; cerrar la pestaña no lo
   detiene, y volver a abrir Savesmith solo te devuelve a la página.
3. La primera vez que se conecte la PS5, Windows preguntará si Python puede usar la red: permítelo en redes **privadas**.
   Savesmith necesita abiertos hacia la PS5 los puertos TCP 1004 y 1005 y UDP 1006.

Tus descargas, emparejamientos y tablas quedan en `Documentos\Savesmith` y se conservan si desinstalas Savesmith.

## Instalación (Linux)

Para Debian, Ubuntu, Mint y otros sistemas basados en ellos (x86 de 64 bits).

1. Descarga `savesmith_<versión>_amd64.deb` de [Releases](../../releases) y ábrelo, o ejecuta
   `sudo apt install ./savesmith_<versión>_amd64.deb`. Pide tu contraseña una vez y trae su propio Python.
2. Abre **Savesmith** desde el menú de aplicaciones. Arranca en el navegador, en `http://127.0.0.1:8765/`; cerrar la
   pestaña no lo detiene, y volver a abrir Savesmith solo te devuelve a la página.
3. Si tienes el cortafuegos activado, deja pasar a tu PS5. Con `ufw`, y la IP de tu consola en lugar de `192.168.1.50`:

   ```bash
   sudo ufw allow from 192.168.1.50
   sudo ufw allow from fe80::/10 to any port 1005 proto tcp
   ```

   La primera también deja entrar su respuesta cuando Savesmith la busca; la segunda es para los modelos de PS5 que envían
   los datos por IPv6. Reserva esa dirección para la PS5 en tu router, para que no cambie.

Linux reserva al administrador los puertos menores de 1024, así que el paquete permite abrirlos a su propio Python
(`/opt/savesmith/python`). Savesmith se ejecuta siempre con tu usuario.

Tus descargas, emparejamientos y tablas quedan en `Savesmith`, dentro de tu carpeta de documentos, y se conservan si quitas
el paquete (`sudo apt remove savesmith`).

## Cómo funciona

1. **Conectar.** Inicia sesión en GarlicSaves: Savesmith te muestra un código que confirmas en su web, así que nunca ve tu
   contraseña. Busca tu PS5 en la red y emparéjala una vez (en la PS5: Ajustes › Sistema › Software del sistema ›
   Transferencia de datos). Un emparejamiento hecho con GarlicTransfer se puede reutilizar.
2. **Descargar.** Guarda en el juego, ciérralo y deja la PS5 en la pantalla de inicio. Pulsa **Descargar** y, cuando
   Savesmith lo pida, pulsa un segundo el botón de encendido de la consola. Savesmith copia las partidas por Transferencia de
   datos y las descifra con GarlicSaves.
3. **Editar.** Elige una partida y qué cambiar. **Guardar cambios** escribe una copia editada; la descarga no se toca.
4. **Enviar.** Savesmith cifra la partida editada con GarlicSaves. Borra la partida del juego en la PS5 (no acepta la nueva
   mientras esté la vieja), pulsa **Ya la he borrado** y abre Transferencia de datos en la PS5 eligiendo **Savesmith**.

Los nombres de los objetos, las categorías, el equipo definitivo, las llaves y los combos salen de dos tablas del
proyecto de la comunidad [kcd2-cheat](https://github.com/pryans/kcd2-cheat). Savesmith no puede incluirlas, así que la
primera vez te ofrece descargarlas de allí a tu ordenador (unos 2 MB).

## Si algo falla

| Ves | Qué es |
|---|---|
| NW-102254-4 en la PS5, o «GarlicSaves error 502» o un tiempo de espera agotado en el registro de Savesmith | El servicio de GarlicSaves está caído o lento. Tu partida está bien: espera unos minutos y repite |
| Savesmith no encuentra la PS5 | La consola está apagada, en reposo o en otra red. Enciéndela del todo y déjala en la pantalla de inicio |
| La PS5 no muestra «Savesmith» en Transferencia de datos | Savesmith aún no la está esperando: mira el paso que indica Savesmith (por ejemplo, **Ya la he borrado**) |
| La PS5 conecta pero no llega nada | El cortafuegos del ordenador bloquea TCP 1004/1005 o UDP 1006, o IPv6 está desactivado (algunos modelos de PS5 envían los datos por IPv6) |

El registro de Savesmith es `logs/savesmith.log`, en la carpeta `Savesmith` de tus documentos, y cada tarea muestra el suyo en **Ver detalles**.

## Ejecutarlo desde el código

Necesita Python 3.11 o posterior.

```powershell
python -m pip install -r requirements.txt
```

```powershell
python core/webserver.py
```

### Generar el instalador de Windows

Necesita un Python con pip e [Inno Setup 6](https://jrsoftware.org/isinfo.php). El script descarga el Python embebido
oficial (versión y suma de comprobación fijadas), le añade las dos librerías de Savesmith y genera
`dist\Savesmith-Setup-<versión>.exe`.

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

### Generar el paquete de Linux

En Linux, con git, curl, `dpkg-deb` y un Python con pip. El script descarga un Python que funciona desde cualquier carpeta
([python-build-standalone](https://github.com/astral-sh/python-build-standalone), versión y suma de comprobación fijadas),
le añade las dos librerías de Savesmith y genera `dist/savesmith_<versión>_amd64.deb`.

```bash
packaging/linux/build-deb.sh
```

`packaging/linux/test-deb.sh` lo instala en un contenedor limpio, lo usa, lo actualiza y lo quita.

Al publicar una etiqueta `v<versión>`, GitHub Actions genera los dos y los adjunta a una release.

## Estructura

```
savesmith.pyw        lanzador: arranca el servidor local y abre el navegador
core/            común a todos los juegos
  garlic_client.py   cliente de la API de GarlicSaves (sesión, subida, trabajos)
  keyrelay.py        las claves de cada transferencia de la PS5, pedidas a GarlicSaves
  paths.py           dónde está la carpeta de datos en cada sistema
  ps5link.py         buscar, emparejar, descargar y devolver (ejecuta vendor/poc)
  ps5crypt.py        descifrar y cifrar las imágenes de partida
  flows.py           tareas largas para la página (progreso, registro y códigos de error)
  games.py           PS5Game: lo que el código común necesita saber de un juego
  webserver.py       el servidor local: la página para elegir juego y la de cada uno
  gamepage.py        lo que la página de un juego da al servidor (sus zips y llamadas)
  ui/                estilos, conexión, descargas y traducciones comunes a todas las páginas
  TRANSFER.md        cómo se comporta Savesmith con la PS5 y casos conocidos
vendor/poc/      Transferencia de datos de la PS5, de GarlicTransfer (GPL-3.0, sin cambios)
games/<juego>/   formato de partida, editor, página, pruebas y documentación de cada juego
  ui/                el editor propio del juego; i18n/ tiene sus traducciones ({"texto en inglés": "traducción"})
packaging/       instalador de Windows: script de build, script de Inno Setup e icono
  linux/             paquete de Linux: script de build, su prueba, acceso del menú y scripts de instalación
```

### Añadir un juego

1. Crea `games/<id>/` con su lector y escritor de partidas.
2. Define su `PS5Game` (títulos `PPSA…`, imagen de partida `sdimg_…`, copia de seguridad e imágenes que se devuelven sin
   cambios), como en `games/kcd2/tools/kcd2_ps5.py`.
3. Escribe su página: `ui/index.html` y `ui/app.js` (mira el comentario inicial de `core/ui/shared.js`), y un módulo que
   defina `PAGE`, como `games/eldenring/tools/er_web.py`.
4. Añádelo a `GAMES` en `core/webserver.py` y a `core/ui/index.html`.

### Añadir un idioma

La página está escrita en inglés. Un idioma es un archivo para lo común, `core/ui/i18n/<código>.json`, y otro por juego,
`games/<juego>/ui/i18n/<código>.json`, que asocian cada texto en inglés con su traducción; `{0}`, `{1}`… son las partes
que cambian. Añade el código y el nombre a `LANGS` en `core/ui/i18n.js`.

## Datos privados

Las partidas y los zips llevan tu ID de cuenta de PSN (en `param.sfo`): no los subas a ningún sitio, tampoco a una
incidencia. La clave de GarlicSaves se guarda en `~/.savesmith/garlic.json`, protegida con DPAPI en Windows; en Linux va sin cifrar, en un archivo que solo puede leer tu usuario. `.gitignore`
deja fuera del repositorio partidas, zips y tablas.

## Créditos y licencia

GPL-3.0 (ver `LICENSE` y `NOTICE`).

- Inspirado en [Save Garage](https://github.com/NotHGM/save-garage) de NotHGM: su flujo de trabajo y los casos que
  encontraron sus usuarios guiaron Savesmith. Savesmith no usa nada de su código.
- Transferencia con la PS5: los módulos de [GarlicTransfer](https://github.com/earthonion/GarlicTransfer) de earthonion
  (GPL-3.0), sin cambios, en `vendor/poc`.
- Claves de cifrado, descifrado y transferencia: la API pública de [GarlicSaves](https://garlicsaves.com).
- Formato de las partidas de KCD2: investigación propia, a partir de la del
  [editor de partidas de KCD2 de Mizkii](https://github.com/Mizkii/KCD_2_SaveGAme_Editor) (MIT). Tablas de objetos y
  ventajas: [kcd2-cheat](https://github.com/pryans/kcd2-cheat), descargadas por cada usuario.

Savesmith no está afiliado a GarlicSaves, Save Garage, Sony ni a los estudios de los juegos.
