# McSharp — experimento .mc en C# — NO USAR (estado: incierto/riesgoso)

Reimplementación C# del codec .mc con RepackTool. Estado: output nunca
validado en juego; en sesiones previas generaba archivos dudosos y un intento
dejó Eden colgado. Además: aunque funcionara, el formato de compresión real
del juego (MeshCodec proper) no tiene encoder público correcto — McSharp tampoco
lo resuelve de forma verificada.

**No usar para nada de producción.** Se conserva solo como referencia de
formato. Para LEER .mc: MeshCodec. Para ESCRIBIR: no existe solución —
diseñar los mods para no necesitarlo.
