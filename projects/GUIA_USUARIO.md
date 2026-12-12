# Guía de usuario: modding de TOTK con IA

*English version: [USER_GUIDE.md](USER_GUIDE.md)*

Esta carpeta (`projects/`) es donde vivirán tus mods. Cada mod que pidas
tendrá su propia subcarpeta aquí.

Esta guía te dice lo único que realmente necesitas saber: cómo pedirle
cosas a la IA.

## Qué es esto

Un entorno donde una IA (trabajando en VS Code) hace el trabajo de modding
por ti: investigar los datos del juego, editar archivos, compilar mods de
código, probarlos en el emulador e iterar. Tú pides en lenguaje normal;
la IA ejecuta, verifica y te muestra evidencia.

## Primera vez

No necesitas configurar nada tú mismo. Simplemente abre esta carpeta en
VS Code y dile a la IA: **"ayúdame a preparar el entorno"**. Ella revisará
qué falta, te pedirá las rutas (dónde está Eden, dónde está tu juego),
instalará lo necesario y verificará que todo funcione.

Lo que necesitas tener instalado o disponible:

- Windows x64.
- Eden (emulador de Switch, nightly reciente) capaz de correr TOTK.
- Tus propios archivos del juego (keys, firmware, juego) dumpeados de tu
  propia consola.
- Python 3.10+.

## Cómo pedir cosas

No hay comandos. Ejemplos de lo que puedes decir:

- "Quiero un mod que haga que las armas no se rompan"
- "Haz un mod que cambie la música del combate, y quiero escucharlo yo
  para validarlo"
- "Investiga si es posible hacer X antes de implementarlo"
- "El mod crashea al abrir el mapa, depúralo"
- "Muéstrame cómo lo estás probando"

La IA investiga, implementa en `projects/<tu-mod>/`, prueba en el emulador
y te muestra capturas o datos de que funciona (o qué falla y por qué).

## Las cuatro formas de probar

Puedes pedir cualquiera en cualquier momento, incluso a mitad de un test:

**1. Autónomo (default).** La IA trabaja sola. El emulador corre en
segundo plano: sin ventanas que interrumpan, sin sonido, sin robar el
foco. Usas tu PC con normalidad y ni notas que hay tests corriendo.

**2. Verlo en vivo.** "Quiero ver cómo lo pruebas." La ventana del juego
aparece en tu monitor (pequeña o grande, como prefieras) para seguir el
testing. La IA sigue controlando todo.

**3. Jugar juntos.** Tú y la IA comparten el control del juego. Si la IA
nota que sus acciones no producen lo esperado (porque tú estás
interviniendo), te preguntará en vez de pelear el control.

**4. Tú pruebas, la IA observa.** La IA prepara el escenario exacto (save,
ubicación, condiciones) y te cede el control. Tú juegas y validas; la IA
observa y analiza en casi tiempo real. Ideal para cosas que solo tú
puedes juzgar, como si un mod de música suena bien.

La mayoría de los mods usa los modos 1 y 2. Los modos 3 y 4 son para mods
complejos o validaciones que solo un humano puede hacer.

## Cómo es un ciclo típico

1. Pides el mod (o un cambio).
2. La IA investiga la factibilidad y te cuenta el plan.
3. Implementa, compila y prueba, contigo o sin ti según el modo.
4. Te muestra evidencia: capturas del juego, datos, logs.
5. Iteras: "cambia esto", "prueba de nuevo", "ahora haz que también...".

Puedes interrumpir en cualquier momento. El juego no se rompe: la IA
pausa, lee el estado actual y se adapta a tu nueva instrucción.

## Buenas prácticas

- Si la validación te importa, dilo: "quiero verificarlo yo antes de
  darlo por bueno" y la IA te preparará el punto exacto.
- Si algo te interrumpe o molesta mientras corren los tests, dilo. El
  entorno está diseñado para no molestar; si lo hace, es un bug y se
  corrige.
- Tus saves ya están clonados en el entorno de pruebas, así que los
  escenarios que dependen de tu partida funcionan sin pasos extra.
