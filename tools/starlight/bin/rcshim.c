/* shim rc.exe: traduce args estilo rc a windres de msys2.
   Maneja el script rc UTF-16 que genera link.exe transcodificandolo a UTF-8.
   Documentado en tools/starlight/tutorial.md */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <windows.h>

/* devuelve path de una copia utf-8 del input si era utf-16, o el input original */
static char* maybe_transcode(const char* in) {
    FILE* f = fopen(in, "rb");
    if (!f) return (char*)in;
    static char buf[65536];
    size_t n = fread(buf, 1, sizeof buf - 4, f);
    fclose(f);
    if (n < 4) return (char*)in;
    /* utf-16le sin bom: bytes impares nulos para ascii; con bom FF FE */
    int is16 = 0; size_t off = 0;
    if ((unsigned char)buf[0] == 0xFF && (unsigned char)buf[1] == 0xFE) { is16 = 1; off = 2; }
    else if (buf[1] == 0 && buf[3] == 0 && buf[0] != 0) is16 = 1;
    if (!is16) return (char*)in;

    static char outp[MAX_PATH + 32];
    strcpy(outp, in);
    strcat(outp, ".u8.rc");
    FILE* o = fopen(outp, "wb");
    if (!o) return (char*)in;
    for (size_t i = off; i + 1 < n; i += 2) {
        unsigned wc = (unsigned char)buf[i] | ((unsigned char)buf[i+1] << 8);
        if (wc < 0x80) fputc((char)wc, o);
        else if (wc < 0x800) { fputc(0xC0 | (wc >> 6), o); fputc(0x80 | (wc & 63), o); }
        else { fputc(0xE0 | (wc >> 12), o); fputc(0x80 | ((wc >> 6) & 63), o); fputc(0x80 | (wc & 63), o); }
    }
    fclose(o);
    return outp;
}

int main(int argc, char** argv) {
    const char* out = NULL; const char* in = NULL;
    for (int i = 1; i < argc; i++) {
        if (_strnicmp(argv[i], "/fo", 3) == 0 || _strnicmp(argv[i], "-fo", 3) == 0) {
            const char* v = argv[i] + 3;
            if (*v) out = v;
            else if (i + 1 < argc) out = argv[++i];
        }
        else if (argv[i][0] != '/' && argv[i][0] != '-') in = argv[i];
    }
    if (!out || !in) return 1;

    in = maybe_transcode(in);

    char cmdline[4096];
    snprintf(cmdline, sizeof cmdline,
        "\"C:/msys64/ucrt64/bin/windres.exe\" -J rc -O res \"%s\" -o \"%s\"", in, out);

    STARTUPINFOA si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    ZeroMemory(&pi, sizeof pi);
    BOOL ok = CreateProcessA(
        "C:/msys64/ucrt64/bin/windres.exe", cmdline,
        NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi);
    if (!ok) return 2;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD rc = 1;
    GetExitCodeProcess(pi.hProcess, &rc);
    CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
    if (rc != 0) {
        FILE* f = fopen("rcshim_dbg.txt", "w");
        if (f) { fprintf(f, "windres rc=%lu cmd=[%s]\n", rc, cmdline); fclose(f); }
    }
    return rc == 0 ? 0 : 1;
}
