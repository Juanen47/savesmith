# Elden Ring (PS5)

[English](README.md) · **Español**

En desarrollo: solo por línea de comandos, todavía sin página. **Juega sin conexión con una partida editada**: conectarte
con ella puede acabar en la expulsión de la cuenta.

| Puedes | Probado en una PS5 |
|---|---|
| Descargar, descifrar y devolver la partida (versión europea de PS5) | Sí |
| Ver cada personaje: nivel, runas, atributos y tiempo jugado | Sí |
| Cambiar las runas que llevas | Sí |
| Subir Fuerza, con su nivel | Sí |
| Subir Destreza, Inteligencia, Fe o Arcano, con su nivel | Aún no (mismo código) |
| Añadir un material o consumible que no tienes | Sí |
| Añadir más de uno que ya tienes | Aún no |

Probado el 22/12/2026 con un personaje de nivel 9 y la versión 262 de la partida.

```powershell
python games/eldenring/tools/er.py download
python games/eldenring/tools/er.py edit 0 runes=5000 strength=20 goods=10100:10
python games/eldenring/tools/er.py send <zip editado>
```

## La partida

Un solo archivo, `memory.dat` (28.967.040 bytes), en `sdimg_sce_sdmemory`, y la copia de la propia PS5 en
`sdimg_sce_bu_sce_sdmemory`. Contiene las diez ranuras de personaje, así que borrarla en la PS5 borra todos los
personajes. `tools/er_save.py` describe la estructura. Visto en esta partida:

- El campo de orden de un objeto es `orden * 2`, más 1 en casi todas las filas (probablemente «nuevo»). El último contador
  es el siguiente orden.
- El otro contador es 384 más la posición de la última fila común en uso.
- Nivel = suma de los ocho atributos - 79. El nivel y las runas totales están también en la lista de personajes del menú.

## Fuentes

[ER-Save-Editor](https://github.com/ClayAmore/ER-Save-Editor) de ClayAmore (Apache-2.0) y las notas de
[PS5SaveGame-Toolkit](https://github.com/JKamsker/PS5SaveGame-Toolkit) de JKamsker (GPL-3.0), como referencia de la
estructura. El código de aquí es propio de Savesmith. Sin relación con FromSoftware ni Bandai Namco.
