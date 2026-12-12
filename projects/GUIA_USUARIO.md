# Guía de usuario — modding de TOTK con IA

*English version: [USER_GUIDE.md](USER_GUIDE.md)*

Esta carpeta (`projects/`) es donde vivirán **tus** mods. Cada mod que
pidas tendrá su propia subcarpeta aquí. Esta guía te explica todo lo que
necesitas saber para usar el sistema — que en la práctica significa:
**cómo pedirle cosas a la IA**.

## Qué es esto

Un entorno donde una IA (trabajando en VS Code) hace el trabajo pesado de
modding de *Tears of the Kingdom* por ti: investigar los datos del juego,
editar archivos, compilar mods de código, probarlos en el emulador e iterar.
Tú pides en lenguaje normal; la IA ejecuta, verifica y te muestra evidencia.

## Qué necesitas (una sola vez)

1. **Windows x64.**
2. **Eden** (emulador de Switch, versión nightly reciente) instalado y capaz
   de correr TOTK normalmente.
3. **Tus propios archivos del juego** — keys, firmware y el juego, dumpeados
   de tu propia consola. Por razones legales no se pueden redistribuir: el
   repo no los incluye ni los descarga.
4. **Python 3.10+** en PATH.
5. **VS Code** con un agente de IA (este entorno está diseñado alrededor de
   esa forma de trabajo).

No necesitas configurar nada manualmente de antemano: la primera vez,
simplemente dile a la IA *"ayúdame a preparar el entorno"* y ella revisará
qué falta, te pedirá las rutas y dejará todo listo.

## Cómo se trabaja: tú pides, la IA ejecuta

No hay comandos que aprender. Ejemplos de cosas que puedes decir:

- *"Quiero un mod que haga que las armas no se rompan"*
- *"Hazme un mod que cambie la música del combate por esta otra pista,
  y quiero escucharlo para validarlo"*
- *"Investiga si es posible hacer X antes de implementarlo"*
- *"El mod anterior crashea al abrir el mapa, depúralo"*

La IA investiga, implementa en `projects/<tu-mod>/`, compila, lo prueba en
el emulador de forma autónoma y te muestra capturas o datos de que funciona
— o de qué falla y por qué.

## Los cuatro modos de trabajo

Cuando la IA prueba tu mod en el emulador, puede hacerlo de cuatro formas.
Se lo puedes pedir en cualquier momento — no hace falta decidirlo antes:

**1. Autónomo invisible** *(default)* — La IA trabaja sola. El emulador
corre en segundo plano: sin ventanas que interrumpan, sin sonido, sin
robar el foco de lo que estés haciendo. Puedes usar tu PC con normalidad
y ni notar que hay tests corriendo.

**2. Visible supervisado** — *"Quiero ver cómo lo pruebas"* — La ventana
del juego aparece en tu monitor (pequeña o grande, como prefieras) para
que observes el testing en vivo. La IA sigue controlando todo.

**3. Colaborativo** — *"Juguemos juntos"* — Tú y la IA comparten el control
del juego. Si la IA detecta que sus acciones no producen lo esperado
(porque tú estás interviniendo), te preguntará en vez de pelear el control.
Útil para escenarios que requieren criterio humano en vivo.

**4. Tú pruebas, la IA observa** — *"Quiero probarlo yo"* — La IA prepara
el escenario exacto (save, ubicación, condiciones) y te cede el control.
Tú juegas y validas; la IA observa el juego en tiempo casi real, analiza
qué pasa y te acompaña. Ideal para mods de audio que hay que escuchar,
efectos visuales que hay que juzgar, o mecánicas complejas.

Los modos 1 y 2 cubren la mayoría de los casos. Los modos 3 y 4 son para
mods complejos o validaciones que solo un humano puede hacer.

## Cómo es un ciclo típico

1. Pides el mod (o el cambio).
2. La IA investiga la factibilidad y te cuenta el plan.
3. Implementa, compila y despliega en el emulador de pruebas.
4. Testea autónomamente y/o contigo según el modo.
5. Te muestra evidencia: capturas del juego, datos, logs.
6. Iteras: *"cambia esto"*, *"prueba de nuevo"*, *"ahora haz que también…"*.

Puedes interrumpir en cualquier momento — a mitad de un test, a mitad del
desarrollo. El juego no se rompe por ello: la IA pausa, lee el estado actual
y se adapta a tu nueva instrucción.

## Buenas prácticas

- **Pide validación explícita cuando importe**: *"quiero verificarlo yo
  antes de darlo por bueno"* y la IA te preparará el punto exacto.
- **Si algo te interrumpe o molesta, dilo**: el entorno está diseñado para
  no molestar; si lo hace, es un bug del entorno y se corrige.
- **Los saves de tu perfil ya están clonados** en el entorno de pruebas:
  escenarios que dependen de tu partida funcionan sin pasos extra.

## Qué hay debajo (por si te interesa)

Cada herramienta del sistema tiene su propio manual técnico en `tools/`
(pensado para la IA, no para ti): edición de archivos del juego, toolchain
de mods C++, debugging en vivo, automatización del emulador. No necesitas
leerlos para usar el sistema — pero están ahí si la curiosidad te lleva.
