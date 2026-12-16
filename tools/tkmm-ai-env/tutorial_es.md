# tkmm-ai-env: mirror aislado de TKMM para tests de compatibilidad

## Qué es

`tkmm-ai-env` es una copia privada y aislada de la instalación y el perfil
TKMM del usuario. El repositorio solo contiene scripts, patches y
documentación; `Tkmm.exe`, el `.data2` portable y outputs de build viven en
un mirror machine-local fuera del repositorio.

No es un TKMM modificado ni una instalación de reemplazo. Es un mirror de
pruebas. La instalación real de TKMM siempre es de solo lectura para los
agentes.

## Para qué sirve

Úsalo cuando un mod deba evaluarse contra el loadout real del usuario:

1. Reproducir el perfil TKMM del usuario sin cambiarlo.
2. Añadir o preparar un mod candidato en el mirror.
3. Mergear o inspeccionar el despliegue resultante.
4. Usar esa salida mergeada como entrada del entorno aislado `eden-ai-env`.
5. Reportar problemas de compatibilidad con el loadout real en vez de probar
   solo una lista de mods vacía o artificial.

Esto es especialmente importante para mods visuales o sensibles a
compatibilidad. Un resultado obtenido sin el perfil real mergeado del usuario
no es validación decisiva.

## Obtención e instalación

Instala TKMM por separado y verifica primero que tu instalación normal ya
funciona. Este repositorio no redistribuye TKMM ni el perfil del usuario.

Después puebla el mirror desde la raíz del repositorio:

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/ruta/a/TKMM" --verify
```

`--source` puede ser el directorio que contiene `Tkmm.exe` o la ruta completa
a `Tkmm.exe`. También puedes definir `TKMM_AI_ENV_SOURCE` una vez y omitir
`--source` después.

El home por defecto del mirror es `%LOCALAPPDATA%/totk-modding-ai/tkmm-ai-env`
en Windows. Se puede sobreescribir con `TKMM_AI_ENV_HOME`, o todo el root de
artefactos locales con `TOTK_MODDING_LOCAL`.

Usa `--mirror` cuando necesites que `.data2` coincida exactamente con la
fuente:

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/ruta/a/TKMM" --mirror --verify
```

Cierra TKMM antes de sincronizar. La primera copia puede ocupar varios GiB.

## Reglas de seguridad de datos

- Nunca escribas en la instalación fuente de TKMM.
- Nunca mergees mods experimentales en el perfil real del usuario.
- Trata el contenido local generado como estado de prueba desechable. Está ignorado por git.
- El contenido versionado aquí se limita a scripts de SETUP/build/wrapper,
  patches y documentación. Binarios, `.data2`, caches, logs y outputs de merge
  son estado local ignorado.
- Si el mirror queda inconsistente, refresca o recrea con el script de setup.
  No borres scripts, patches ni documentación versionados.

## Uso para la IA

El agente mod-dev puede usar esta herramienta, pero no debe desarrollar ni
refactorizar TKMM.

Flujo recomendado:

1. Refrescar el mirror con el script de setup.
2. Registrar el estado usado: nombre de perfil si existe, lista de mods,
   orden y timestamp.
3. Preparar el mod candidato en el mirror, no en la instalación real.
4. Usar la salida merge/deploy de TKMM como entrada de tests para
   `eden-ai-env`.
5. Si un paso requiere la GUI de TKMM y no puede automatizarse con fiabilidad,
   pedir al usuario que lo haga. No afirmar que hubo merge salvo que la salida
   exista y pueda inspeccionarse.

Limitación importante: el `Tkmm.CLI` upstream no automatiza merge. Este
repositorio parchea y compila una CLI privada con `mods profiles` y
`mods merge`, expuesta mediante `tkmmcli.py`. Ese wrapper es el camino
experimental activo, pero la semántica de merge y el comportamiento BYML
siguen en validación. Inspecciona siempre el output y nunca simules un merge
exitoso.

## Uso para una persona

Puedes ejecutar el `Tkmm.exe` del mirror para inspeccionar el perfil copiado.
Cualquier cambio experimental debe hacerse ahí solo si aceptas que el mirror
es desechable. Tu instalación normal de TKMM permanece intacta.

## Problemas comunes

- Si setup dice que falta la fuente, pasa el directorio que realmente contiene
  `Tkmm.exe`, no el mirror externo.
- Si los archivos copiados parecen viejos, cierra TKMM y vuelve a ejecutar con
  `--mirror --verify`.
- Si Windows rechaza mover o copiar archivos, cierra TKMM y cualquier herramienta
  que use el mirror, y reintenta.
- Si el mirror ocupa demasiado disco, puede regenerarse desde la instalación
  real. No borres por error el `.data2` real.

## Créditos

TKMM es un gestor/merger de mods de TOTK de terceros. Este repositorio solo
proporciona una capa de aislamiento y testing sobre una instalación local.
