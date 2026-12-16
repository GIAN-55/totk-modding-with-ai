# TOTK Modding con IA

*English version: [README.md](README.md)*

**Solo Windows x64.**

Crea mods para *The Legend of Zelda: Tears of the Kingdom* hablando con un
agente de IA en VS Code. Describes lo que quieres en lenguaje normal; el
agente investiga datos del juego, edita archivos, construye o empaqueta el
mod, lo prueba en un entorno aislado de emulador y reporta evidencia con
honestidad.

## Empieza aquí

No necesitas operar las herramientas técnicas tú mismo.

1. Lee `projects/GUIA_USUARIO.md` o `projects/USER_GUIDE.md`. Explica qué
   puedes pedir, qué puede pedirte el agente y cómo observar o compartir
   las pruebas.
2. Pide a la IA que prepare el entorno. Comprobará requisitos, te pedirá
   rutas locales y configurará copias de prueba sin usar tus perfiles reales
   de TKMM o Eden como estado mutable.
3. Pide mods, revisa evidencia e itera.

## Qué necesitas

- Windows x64.
- VS Code con la extensión TKVSC y un agente de IA compatible con MCP.
- Python 3.10+ y Node.js con npm.
- Un nightly reciente de Eden capaz de ejecutar TOTK en tu PC.
- TKMM instalado y funcionando con tu configuración normal de mods.
- Tus propias keys, firmware, imagen del juego y dump producidos desde tu
  propia consola. No se pueden redistribuir y no están incluidos.

## Estructura del repositorio

- `docs/`: notas de herramientas comunitarias, conocimiento operativo y
  datos de referencia del juego. `docs/knowledge-base/` contiene el bundle
  público de conocimiento e instrucciones de bootstrap.
- `projects/`: guía de usuario, contrato operativo de mod-dev, utilidades
  de proyecto y futuros espacios de mods. La carpeta exterior `projects/<nombre>/` es el espacio
  de trabajo; el payload limpio importado en TKVSC/TKMM normalmente es
  `projects/<nombre>/<nombre>/`.
- `tests/`: comprobaciones de integridad, casos reutilizables de harness y
  plantillas ejecutables para validación automatizada.
- `SETUP/`: scripts de bootstrap del repositorio.
- `tools/`: herramientas usadas por el agente. `tools/README.md` es el
  inventario, incluyendo herramientas diferidas, rotas o incompatibles.
- `AGENTS.md`: reglas operativas para el agente mod-dev.

## Preparación

Desde la raíz del repositorio:

```bash
python SETUP/setup_repo_env.py
```

Esto crea `.venv`, instala dependencias Python fijadas, instala las
dependencias bloqueadas del bridge con `npm ci` cuando Node.js está
disponible y materializa el bundle público de conocimiento en el primer uso.
Después, usa el `.venv` del repositorio para comandos Python.

Las herramientas principales tienen pasos de setup propios y tutoriales
bilingües:

- `tools/tkvsc-aicli-bridge/tutorial_es.md`
- `tools/tkmm-ai-env/tutorial_es.md`
- `tools/eden-ai-env/tutorial_es.md`

Las versiones inglesas están junto a ellos como `tutorial.md`.

## Estado actual

El repositorio es una base de toolkit utilizable, no una garantía de
validación automática extremo a extremo. Existen acceso estructurado a
archivos, conceptos de entorno aislado, automatización del mirror TKMM y
primitivas del harness Eden, pero muchos efectos de mods todavía requieren
diseño cuidadoso de escenarios o validación humana.

Un build, merge, boot o captura exitosa no prueba que un mod tenga su efecto
esperado. El agente debe reportar la evidencia como probada, fallida,
inconclusa, bloqueada, dependiente de humano o no testeable.

## Límite legal y de seguridad

Este repositorio no incluye el juego, keys, firmware, un dump completo ni
binarios copyrighted del juego. No los commitees ni los distribuyas. Las
copias de prueba del estado de TKMM y Eden son locales y aisladas; los
perfiles normales del usuario se tratan como solo lectura.
