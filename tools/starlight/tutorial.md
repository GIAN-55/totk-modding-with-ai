# Starlight — editor de mapas/terreno/colisiones (compilación local sin admin)

Source GPL3 en `src/`. Los binarios oficiales son Patreon de pago; la compilación
local es la vía gratuita acordada. **Toolchain propio montado 2025-12-12** —
no requiere admin ni Windows SDK instalado en el sistema.

## ESTADO: COMPILADO Y VERIFICADO (2025-12-12)

`rootDir/Starlight.exe` (7,1 MB) compilado del source GPL — smoke test GUI
pasado: ventana "Starlight" abre y se mantiene estable (150 MB en memoria).
Junto a el: `astcenc-native-shared.dll` (runtime) + `Assets/` + `WorkingDir/`.

Rebuild incremental futuro: editar source y `build-starlight.bat` (recrear
antes el drive S: si se reinicio el PC: `subst S: "<path a tools\starlight>"`).

## Piezas del toolchain (ya instaladas, no repetir)

1. **MSVC 14.51** — de Visual Studio 18 Community (ya estaba).
2. **Windows SDK portable** — `winsdk-portable/` (materializado con xwin,
   sin admin; la instalación normal del SDK se bloquea en UAC invisible).
   kernel32.lib/windows.h correctos. El error de symlink final de xwin
   (privilegio 1314) es cosmético — las rutas reales están completas.
3. **rc.exe shim** — `bin/rc.exe` (+ fuente `bin/rcshim.c`): traduce los flags
   `/fo` estilo rc.exe a windres de msys2 (ucrt64), porque xwin no incluye las
   bin tools del SDK y llvm-rc de msys2 está roto en esta máquina (0xc0000135).
   windres produce .res 100% compatibles con link.exe — verificado.
   OJO: el fuente usa forward slashes porque los heredocs de bash comen los
   backslashes — no "arreglarlo" a backslashes.
   Dos detalles criticos aprendidos a las malas:
   - DEBE generar formato .res real (`-O res`), no `-O coff`: cvtres.exe
     rechaza objetos coff como "dañado" (CVT1107) en el paso de manifiesto.
   - link.exe invoca rc con un script rc codificado en UTF-16 sin BOM
     (`1 24 "C:\...\lnk{...}.tmp"`): el shim lo detecta (bytes nulos
     impares) y lo transcodifica a UTF-8 antes de llamar a windres, que solo
     acepta input ASCII/UTF-8.
5b. **mt.exe shim** — `bin/mt.exe` (+ fuente `bin/mtshim.c`): no-op que copia
   el manifest input al output. llvm-mt de msys2 tambien esta roto aqui
   (0xc0000135, arranca solo bajo msys-bash). El embed del manifiesto es
   cosmetico para nuestro uso.
4. **ninja** — `C:\msys64\ucrt64\bin\ninja.exe`.
5. Dependencias de Starlight en `src/libs/` — auto-clonadas por cmake;
   TRAMPA longpaths de Windows: si un clone falla el checkout, entrar al repo
   y `git -c core.longpaths=true restore --source=HEAD :/`. Las 14 deps están
   íntegras ya — no repetir.


## Trampas resueltas (no repetir — ya aplicadas)

1. **MAX_PATH**: cl.exe falla con `C1083: cannot open compiler generated file
   ''` porque el path real del entorno supera 260 chars en los .obj de bullet3.
   Solución: drive virtual `subst S: "<...>\tools\starlight"` (sin admin,
   por-usuario, se pierde al reiniciar — recrear antes de compilar).
   build-starlight.bat lo exige. NO usar junction (mklink /J): cmake lo
   canonicaliza a la ruta real y no sirve.
2. **cmake y backslashes**: `-DCMAKE_RC_COMPILER=S:\bin\rc.exe` rompe cmake
   (`\r` = escape de retorno de carro en strings cmake). SIEMPRE forward
   slashes en los -D: `S:/bin/rc.exe`.
3. **imgui-node-editor**: el CMakeLists clona branch `develop` viva — la API
   de `ed::Config` cambió (oct-2026, commit 596c6eb eliminó `SettingsFile`/
   `SaveSettings` que Starlight usa). Pin aplicado: `git checkout 596c6eb~1`
   (=5a442ff) en `src/libs/imgui-node-editor`. El cmake no re-clona si el dir
   existe — el pin persiste.
4. **GIT_STATIC**: libgit2 se compila estática pero los consumidores asumían
   dllimport (`__imp_git_*` sin resolver). Ya añadido
   `add_compile_definitions(GIT_STATIC)` en CMakeLists.txt raíz.
5. **ucrtd.lib**: el try-compile de cmake usa CRT debug; la portable SDK se
   re-generó con `xwin --include-debug-libs`. Si se regenera el SDK sin esa
   flag, el configure falla en ucrtd.lib de nuevo.
6. **batch files**: cmd.exe exige CRLF para continuaciones `^` — los heredocs
   de bash escriben LF y rompen los .bat silenciosamente ("nombre de archivo
   no válido"). Escribir los .bat con python `newline='\r\n'` o en línea
   única.

## Build

```bat
tools\starlight\build-starlight.bat
```

que internamente: `build-env.bat` compone PATH/INCLUDE/LIB (MSVC + SDK
portable) y configura con `-G Ninja -DCMAKE_RC_COMPILER=<shim>`. El generador
Visual Studio NO se usa: cmake no encuentra el SDK portable por el registro —
Ninja + variables de entorno sí funciona.

## Uso humano (100% GUI — decisión aceptada)

- Ejecutable: `rootDir/Starlight.exe` — NO moverlo fuera de rootDir
  (necesita Assets/ y astcenc-native-shared.dll al lado).
- Primera ejecución: apuntar al dump del romfs
  (`C:\Users\<you>\AppData\Roaming\eden\dump\0100F2C0115B6000`) y reiniciar.
- Colocación batch por coordenadas NO necesita Starlight — scripting directo
  de .banc vía TKVSC es más fiable para eso.

## Verificación

`src/rootDir/Starlight.exe` existe, arranca y carga terreno de un mapa.
