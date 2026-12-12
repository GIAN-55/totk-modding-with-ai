/* shim mt.exe: copia el manifest de entrada al output. suficiente para el
   pipeline de cmake (embed cosmetic). ver tutorial starlight */
#include <stdio.h>
#include <string.h>
#include <windows.h>

int main(int argc, char** argv) {
    const char* out = NULL; const char* manifest = NULL;
    for (int i = 1; i < argc; i++) {
        if (_strnicmp(argv[i], "/out:", 5) == 0) out = argv[i] + 5;
        else if (_strnicmp(argv[i], "-out:", 5) == 0) out = argv[i] + 5;
        else if (_strnicmp(argv[i], "/manifest", 9) == 0) {
            if (i + 1 < argc) manifest = argv[++i];
        }
        else if (_strnicmp(argv[i], "-manifest", 9) == 0) {
            if (i + 1 < argc) manifest = argv[++i];
        }
    }
    if (out && manifest) {
        if (!CopyFileA(manifest, out, FALSE)) {
            /* puede ser el mismo archivo o rutas raras - no fatal */
        }
    }
    return 0;
}
