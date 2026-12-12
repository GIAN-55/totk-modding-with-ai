@echo off
rem Build completo de Starlight con SDK portable (xwin) + shims rc/mt.
rem Sin admin, sin Windows SDK instalado. Ver tutorial.md.
rem Requiere el drive virtual S: (subst): cl.exe no soporta rutas largas
rem (MAX_PATH 260) y el path real del bridge supera el limite.
rem Crear una vez por sesion de Windows con:
rem   subst S: "<ruta real a tools\starlight>"
rem (no requiere admin; subst es por-usuario y se pierde al reiniciar)
if not exist S:\src\CMakeLists.txt (
  echo ERROR: falta el drive S: - crear con subst S: "tools\starlight"
  exit /b 1
)
call "S:\build-env.bat"
cd /d S:\src\build
if not exist CMakeCache.txt (
  cmake -G Ninja -DCMAKE_MT=S:/bin/mt.exe -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL -DCMAKE_RC_COMPILER=S:/bin/rc.exe -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ..
)
if errorlevel 1 (echo CONFIGURE_FAIL & exit /b 1)
cmake --build . --parallel 8
if errorlevel 1 (echo BUILD_FAIL & exit /b 1)
echo DONE - ver tutorial.md para localizar Starlight.exe
