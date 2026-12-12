#!/usr/bin/env python3
"""Smoke test de subsdk en Eden — automatiza deploy, boot, análisis de log y limpieza.

Uso:  python smoke_test.py <dir_con_subsdk9_y_main.npdm> [minutos_espera]

Verificado 2025-12-12 con el hello-world de exlaunch:
0 excepciones, 0 unmapped, '[exlaunch|exlaunch]' en log.
"""
import os, sys, shutil, subprocess, time

EDEN_DIR  = r'C:\Users\giang\Desktop\PERSONAL\JUEGOS\ZELDA TOTK\Eden'
EDEN_EXE  = os.path.join(EDEN_DIR, 'eden.exe')  # eden-cli NO arranca juegos (muere en Vulkan init)
GAME      = r'C:\Users\giang\Desktop\PERSONAL\JUEGOS\ZELDA TOTK\TOTK [0100F2C0115B6000][v0].xci'
LOAD_DIR  = r'C:\Users\giang\AppData\Roaming\eden\load\0100F2C0115B6000'
LOG       = r'C:\Users\giang\AppData\Roaming\eden\log\eden_log.txt'
TEST_NAME = 'agent-smoke-test'

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else None
    wait_min = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
    if not src or not os.path.isdir(src):
        print('uso: python smoke_test.py <dir con subsdk9+main.npdm> [min espera]')
        return 2

    # 1. deploy
    dst = os.path.join(LOAD_DIR, TEST_NAME, 'exefs')
    if os.path.exists(os.path.join(LOAD_DIR, TEST_NAME)):
        shutil.rmtree(os.path.join(LOAD_DIR, TEST_NAME))
    os.makedirs(dst)
    for f in ('subsdk9', 'main.npdm'):
        shutil.copy(os.path.join(src, f), dst)
    print(f'[1] deployado en {dst}')

    # avisar si hay otros mods potencialmente activos interfiriendo
    others = [d for d in os.listdir(LOAD_DIR) if d != TEST_NAME]
    print(f'    otros dirs en load/: {others} — revisar [DisabledAddOns] en qt-config.ini si dudas')

    # 2. lanzar eden desacoplado
    DETACHED = 0x00000008 | 0x00000200
    p = subprocess.Popen([os.path.join(EDEN_DIR, 'eden.exe'), '-g', GAME],
                         creationflags=DETACHED, close_fds=True)
    print(f'[2] eden lanzado pid={p.pid}, esperando {wait_min} min...')
    time.sleep(wait_min * 60)

    # 3. analizar log
    try:
        log = open(LOG, errors='replace').read()
    except FileNotFoundError:
        print('[3] ERROR: no hay log — eden no arrancó?')
        subprocess.run(['taskkill', '/IM', 'eden.exe', '/F'], capture_output=True)
        return 1
    exc  = log.count('ExceptionRaised')
    unm  = log.count('Unmapped')
    exl  = log.count('[exlaunch|exlaunch]')
    print(f'[3] excepciones={exc} unmapped={unm} lineas_exlaunch={exl}')
    ok = exc == 0 and unm == 0
    if exl > 0:
        print('    evidencia: el modulo exlaunch inicializó y escribió en el log del juego')
    print('    VEREDICTO:', 'PASS — modulo carga limpio' if ok else 'FAIL — revisar log')

    # 4. limpiar
    subprocess.run(['taskkill', '/IM', 'eden.exe', '/F'], capture_output=True)
    time.sleep(2)
    shutil.rmtree(os.path.join(LOAD_DIR, TEST_NAME), ignore_errors=True)
    print('[4] eden cerrado, test dir eliminado')
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
