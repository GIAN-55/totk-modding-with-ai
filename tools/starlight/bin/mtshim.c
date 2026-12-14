/* mt.exe shim: copy the input manifest to the output. Sufficient for the
   cmake pipeline (cosmetic embed). See the Starlight tutorial. */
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
            /* may be the same file or an unusual path; not fatal */
        }
    }
    return 0;
}
