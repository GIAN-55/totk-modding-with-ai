# tkvsc-aicli-bridge: acceso de la IA a los archivos de mods de TOTK

## Qué es

Una extensión de VS Code (código propio) que expone la API de la extensión
TKVSC como servidor HTTP RPC local, más un proxy MCP por stdio. A través
de ella, un agente de IA lee y escribe archivos de proyectos de mods de
TOTK con operaciones estructuradas, en vez de ediciones binarias frágiles.

## Para qué sirve

Los datos de TOTK viven dentro de archivos comprimidos (`.pack.zs`) en
formatos binarios (byml, aamp, msbt, bfres). Editar esos bytes a mano
corrompe archivos. TKVSC sabe decodificarlos, editarlos y re-codificarlos
correctamente; este bridge pone esa capacidad al alcance de la IA:

- Navegar archivos como si fueran directorios.
- Leer/escribir cualquier archivo soportado como texto YAML.
- Ediciones semánticas de un valor vía keyPath (`GoodsList[4].PriceOffset`).
- Backups automáticos antes de la primera escritura a cada archivo.
- `exefs_patch.js` cubre lo que los schemes no alcanzan: parches pchtxt,
  cheats, binarios exefs sueltos.

## Obtención e instalación

El bridge está en este repositorio, no hay nada que descargar. Sus
dependencias:

1. **VS Code**, cualquier versión reciente, code.visualstudio.com.
2. **TKVSC** (TotK VS Code), instalado desde el marketplace de VS Code o
   tkvsc.dev. TKVSC debe estar activo en la ventana donde corre el bridge.
3. **Node.js** LTS, nodejs.org.
4. Ejecutar `npm ci` dentro de `tools/tkvsc-aicli-bridge/`, o ejecutar
   `python SETUP/setup_repo_env.py` desde la raíz del repositorio.

## Setup (por máquina, la IA puede hacerlo)

1. El usuario debe tener TKVSC configurado: carpeta de proyectos de mods
   y rutas del dumpeo del juego en los settings de VS Code
   (`TKVSC.romfsPath` etc.). Si falta, preguntar al usuario; no adivinar
   rutas.
2. Cargar el bridge como extensión de desarrollo. Copiar la carpeta al
   workspace NO basta. O se pulsa F5 con la configuración de lanzamiento
   `Run TKVSC Bridge` del workspace, o:

   ```bat
   code --new-window --extensionDevelopmentPath="<ruta-abs>\tools\tkvsc-aicli-bridge" "<raiz-del-workspace>"
   ```

3. Usar la ventana Extension Development Host que se abre. Cuando la API
   de TKVSC está lista, la extensión escribe `bridge-session.json`
   (puerto, token) junto a sí misma. Ese archivo es la señal de salud:
   si existe y el puerto responde, el bridge está arriba.
4. Apuntar el cliente MCP a `mcp-stdio.js`. Este repo ya trae
   `.devin/mcp_config.json` configurado para Devin CLI; otros clientes
   MCP necesitan la entrada equivalente
   (`node tools/tkvsc-aicli-bridge/mcp-stdio.js`).

## Uso, para la IA

Todo acceso a archivos va por las herramientas MCP `tkvsc_*`. Nunca
copiar, mover o editar archivos de mods con comandos de shell.

Schemes:

- `sarc` (default): proyectos de mods del usuario, lectura/escritura.
- `totk-dump`: el dumpeo del juego, SOLO LECTURA. Es la referencia de
  cómo hace las cosas el juego original; consultarlo antes de cambiar
  nada.
- `totk-disk`: archivos sueltos de proyecto en disco.

Las rutas usan `/`; los archivos comprimidos son segmentos de ruta:
`.../romfs/Pack/Actor/X.pack.zs/Component/ShopParam/Y.bgyml`

Operaciones:

- `tkvsc_list` / `tkvsc_stat`: navegar.
- `tkvsc_read`: lectura estructurada, decodificada a YAML. Si la salida
  empieza con `<Binary Data:`, usar `tkvsc_read_raw`.
- `tkvsc_get` / `tkvsc_set` / `tkvsc_delete` con `keyPath`: preferir
  sobre escrituras de archivo completo para cambios de un valor.
- `tkvsc_write` / `tkvsc_write_raw` / `tkvsc_rename`: escrituras
  completas/renombres.
- `tkvsc_backup_info` / `tkvsc_refresh_backup`: estado de backups;
  refresh sella el estado actual como último bueno conocido, solo tras
  confirmación del usuario de que el build no crashea en el juego.
- `tkvsc_import_projects`: registra carpetas de mods como project roots de
  TKVSC. Escanea `projects/` buscando payloads con `romfs/`, `exefs/`,
  `cheats/`, `subsdk/` o `.tkproj`. El root del payload normalmente es
  `projects/<nombre>/<nombre>/`; la carpeta exterior guarda notas y estado
  de investigación. Es idempotente.
- `tkvsc_remove_project` (`path`): desregistra un project root de la lista
  de TKVSC. No borra archivos.

Los archivos exefs (pchtxt, cheats, binarios subsdk) NO son alcanzables
por los schemes. Usar `exefs_patch.js` desde la raíz del repo:

```
node tools/tkvsc-aicli-bridge/exefs_patch.js write <archivo> <archivoContenido>
node tools/tkvsc-aicli-bridge/exefs_patch.js writeStr <archivo> "<contenido>"
node tools/tkvsc-aicli-bridge/exefs_patch.js status <archivo>
```

Después de cada escritura: releer el valor, verificar tipos contra campos
hermanos, verificar que los actores referenciados existen. Un valor que el
juego no espera crashea en runtime aunque el YAML sea válido.

## Uso, para el humano

Casi nada que operar: mantener abierta la ventana Extension Development
Host mientras se trabaja con la IA. Si la IA dice que el bridge está
caído, relanzarlo con F5 desde la ventana principal del workspace. Los
backups aparecen automáticamente en carpetas `<proyecto>_backup/`; no hace
falta gestionarlos, pero son el camino de vuelta si un cambio rompe un mod.

## Créditos

- **TKVSC** (TotK VS Code) por **BladesawStudios** (tkvsc.dev): el editor
  que hace toda la decodificación/codificación de formatos. Este bridge
  es un cliente de su API y no hace nada sin él.
- Extensión bridge, proxy MCP y helper exefs: desarrollados dentro de
  este proyecto.
