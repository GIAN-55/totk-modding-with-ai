# Guía de usuario: modding de TOTK con IA

*English version: [USER_GUIDE.md](USER_GUIDE.md)*

Esta carpeta (`projects/`) es donde vivirán **tus** espacios de trabajo de
mods. Cada mod que pidas tiene una subcarpeta exterior para notas,
investigación, backups y assets de prueba. El payload limpio del mod es
normalmente la carpeta interior `projects/<nombre-mod>/<nombre-mod>/`; solo
esa carpeta interior se importa en TKVSC o TKMM. No necesitas gestionar esta
distinción manualmente, pero explica por qué un proyecto puede contener más
cosas que el mod distribuible. Esta guía te dice lo necesario para usar el
sistema, que en la práctica significa: **cómo pedirle cosas a la IA**.

## Qué es esto

Un entorno donde una IA (trabajando en VS Code) hace el trabajo pesado
del modding de *Tears of the Kingdom* por ti: investigar datos del juego,
editar archivos, compilar mods de código, probarlos en el emulador e
iterar. Tú pides en lenguaje normal; la IA ejecuta, verifica y te muestra
evidencia.

Estado actual: el entorno sigue en desarrollo. La validación automática
extremo a extremo de un mod completo y los modos de trabajo colaborativo
no están terminados todavía, así que algunas capacidades descritas abajo
son parciales. Que un comando exista o que se capture una imagen no es
prueba del efecto de un mod: solo cuenta la verificación explícita en el
juego.

## Qué necesitas (una sola vez)

1. **Windows x64.**
2. **Eden** (emulador de Switch, nightly reciente) instalado y capaz de
   correr TOTK normalmente, con tus keys y firmware funcionando.
3. **Tus propios archivos del juego**: keys, firmware y el juego,
   dumpeados de tu propia consola. Por razones legales no se pueden
   redistribuir: el repo ni los incluye ni los descarga. También
   necesitarás el juego dumpeado a archivos en disco; ver la última
   sección de esta guía.
4. **TKMM** (Tears of the Kingdom Mod Manager) instalado: es lo que
   fusiona e instala los mods en el emulador.
5. **Python 3.10+** en el PATH. El entorno de Python se crea una vez con
   `python SETUP/setup_repo_env.py` ejecutado desde la raíz del repositorio;
   después, los comandos de Python usan el `.venv` de la raíz.
6. **Node.js con npm**: se usa para instalar las dependencias locales de
   JavaScript bloqueadas del bridge de edición de archivos.
7. **VS Code** con la extensión TKVSC instalada, más un agente de IA
   trabajando dentro (este entorno está diseñado en torno a esa forma de
   trabajar).
8. **Permisos para la IA**: cuando tu agente de IA lo pida, concédele
   permisos totales dentro de la carpeta del repositorio clonado. Fuera
   del repo solo debería escribir en carpetas locales de artefactos que
   te explique antes (por ejemplo `%LOCALAPPDATA%/totk-modding-ai` o el
   runtime aislado de Eden), nunca en tus perfiles reales de TKMM o Eden.

No necesitas configurar nada más manualmente por adelantado: la primera
vez, simplemente dile a la IA *"ayúdame a preparar el entorno"* y ella
revisará qué falta, te pedirá las rutas y lo dejará todo listo.

## Una cosa que solo tú puedes hacer: pulsar F5

El acceso de la IA a los archivos del juego pasa por una extensión de
VS Code que debe estar corriendo en una ventana especial. Cuando inicies
una sesión de trabajo (o cuando la IA te diga que el bridge está caído):

1. Abre la carpeta del repositorio en VS Code.
2. Pulsa **F5** (la configuración de lanzamiento `Run TKVSC Bridge`).
3. Se abre una segunda ventana de VS Code (Extension Development Host).
   **Déjala abierta** mientras trabajas con la IA. Puedes minimizarla,
   solo nunca cerrarla.

## Mientras la IA trabaja: qué no tocar

La IA prueba tus mods jugando de verdad en una ventana de emulador
controlada. Para que eso funcione, durante las sesiones de prueba:

- **NO muevas, redimensiones, minimices ni cierres la ventana de Eden**
  que la IA abrió. Parece una ventana de juego normal pero está posicionada
  y dimensionada deliberadamente.
- **NO cierres VS Code**, ni la ventana principal ni la de Extension
  Development Host.
- **NO cierres las terminales** que la IA tenga corriendo.
- **NO abras Eden tú mismo** mientras corre una prueba; dos instancias
  interfieren entre sí.

Todo lo demás está bien: sigue usando tu navegador, otras apps, incluso
otros juegos. El input de la IA nunca toca tu mouse ni tu teclado.

Si algo te interrumpe o molesta, dilo: el entorno está diseñado para no
molestar; si lo hace, es un bug del entorno y se corrige.

## Cómo se trabaja: tú pides, la IA ejecuta

No hay comandos que aprender. Ejemplos de cosas que puedes decir:

- *"Quiero un mod que haga las armas irrompibles"*
- *"Hazme un mod que cambie la música de combate por este otro track,
  quiero escucharlo para validarlo"*
- *"Investiga si X es posible antes de implementarlo"*
- *"El mod anterior crashea al abrir el mapa, depúralo"*

La IA investiga, implementa el payload limpio en
`projects/<tu-mod>/<tu-mod>/`, compila, lo prueba
en el emulador autónomamente y te muestra capturas o datos que prueban
que funciona, o qué falla y por qué.

## Los cuatro modos de trabajo

Cuando la IA prueba tu mod en el emulador, puede hacerlo de cuatro
maneras. Puedes pedir cualquiera en cualquier momento, no necesitas
decidir por adelantado:

**1. Autónomo invisible** *(default)*. La IA trabaja sola. El emulador
corre en segundo plano: sin ventanas que interrumpan, sin sonido, sin
robar el foco. Puedes usar tu PC normalmente y apenas notar que hay
pruebas corriendo.

**2. Visible supervisado**: *"quiero ver cómo lo pruebas"*. La ventana
del juego aparece en tu monitor para que veas la prueba en vivo. La IA
mantiene el control de todo.

**3. Colaborativo**: *"juguemos juntos"*. Tú y la IA comparten el
control del juego. Si la IA detecta que sus acciones no producen lo que
espera (porque estás interviniendo), te lo preguntará en vez de pelear
por el control. Útil para escenarios que requieren juicio humano en vivo.

**4. Tú pruebas, la IA observa**: *"quiero probarlo yo mismo"*. La IA
prepara el escenario exacto (save, ubicación, condiciones) y te cede el
control. Tú juegas y validas; la IA observa el juego casi en tiempo real,
analiza lo que pasa y te acompaña. Ideal para mods de audio que hay que
escuchar, efectos visuales que hay que juzgar, o mecánicas complejas.

Los modos 1 y 2 cubren la mayoría de los casos. Los modos 3 y 4 son para
mods complejos o validaciones que solo un humano puede hacer.

## Cómo es un ciclo típico

1. Pides el mod (o el cambio).
2. La IA investiga la viabilidad y te cuenta el plan.
3. Implementa, compila y despliega al emulador de pruebas.
4. Prueba autónomamente y/o contigo según el modo.
5. Te muestra evidencia: capturas dentro del juego, datos, logs.
6. Iteras: *"cambia esto"*, *"prueba de nuevo"*, *"ahora también haz que…"*.

Puedes interrumpir en cualquier momento, a mitad de prueba, a mitad de
desarrollo. El juego no se rompe por eso: la IA pausa, lee el estado
actual y se adapta a tu nueva instrucción.

## Buenas prácticas

- **Pide validación explícita cuando importe**: *"quiero verificarlo yo
  antes de aceptarlo"* y la IA preparará el lugar exacto.
- **Los saves de tu perfil ya están clonados** en el entorno de pruebas:
  los escenarios que dependen de tu partida funcionan sin pasos extra.
- Los mods terminan en TKMM como cualquier otro mod: ahí los
  activas/desactivas cuando juegas en serio.

## El dumpeo del juego y los proyectos TKVSC (orientación)

Todo lo anterior depende de dos cosas que solo tú puedes proveer, porque
vienen de tu propia consola. Esto es una orientación para que sepas qué
pedir, no un tutorial detallado. Para los detalles, investiga por tu
cuenta o pregúntale a un asistente de IA (ChatGPT, Gemini, o la misma IA
de tu VS Code); es un tema bien documentado en la comunidad.

**1. El dumpeo del juego.** TKVSC y las herramientas necesitan los
archivos del juego extraídos en disco (el "romfs" y el "exefs"). A grandes
rasgos:

- Necesitas tu `.nsp`/`.xci` del juego base, las keys de tu consola, y
  Eden.
- El propio Eden puede dumpear los archivos del juego instalado (busca
  las opciones de dump en sus menús de juego o archivo).
- Para los archivos de la **actualización** (el juego debe estar en
  versión 1.2.1), el camino típico es extraer el `.nsp` de la update con
  una herramienta llamada `nstool.exe`.
- El resultado final que necesitas: una carpeta con el romfs completo del
  juego actualizado.

**2. Importar proyectos en TKVSC.** TKVSC es la extensión de VS Code que
entiende los formatos del juego. A grandes rasgos:

- Necesita saber dónde está tu dumpeo: el setting `TKVSC.romfsPath` en
  VS Code apunta a la carpeta romfs.
- Los proyectos de mods son carpetas con la estructura interna del juego
  (`romfs/...`, opcionalmente `exefs/...`). Mods existentes que descargues
  se pueden abrir como proyectos para que la IA los lea, los compare
  contra vanilla y los use de referencia.
- Tus propios mods, los que pidas aquí, se crean en ese mismo formato
  dentro de `projects/`.

Cuando tengas el dumpeo listo, dile a la IA dónde está; ella verificará
que todo esté correctamente conectado y seguirá desde ahí.

## Qué hay debajo (por si tienes curiosidad)

Cada herramienta del sistema tiene su propio manual técnico en `tools/`
(pensado para la IA, no para ti): edición de archivos del juego, la
toolchain de mods C++, depuración en vivo, automatización del emulador.
No necesitas leerlos para usar el sistema, pero están ahí si te da
curiosidad.
