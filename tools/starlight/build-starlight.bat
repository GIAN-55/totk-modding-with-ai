@echo off
rem Full Starlight build with portable SDK (xwin) plus rc/mt shims.
rem No administrator rights or installed Windows SDK required. See tutorial.md.
rem Requires a virtual drive because cl.exe does not support long paths
rem (MAX_PATH 260) and the real bridge path exceeds the limit.
rem Configure once per Windows session, for example:
rem   set STARLIGHT_DRIVE=S:
rem   subst %STARLIGHT_DRIVE% "<real path to tools\starlight>"
rem (subst is per-user, does not require admin, and is lost after reboot)
if not defined STARLIGHT_DRIVE set "STARLIGHT_DRIVE=S:"
if not exist %STARLIGHT_DRIVE%\src\CMakeLists.txt (
  echo ERROR: virtual drive %STARLIGHT_DRIVE% is missing - create it with subst %STARLIGHT_DRIVE% "tools\starlight"
  exit /b 1
)
call "%STARLIGHT_DRIVE%\build-env.bat"
cd /d %STARLIGHT_DRIVE%\src\build
if not exist CMakeCache.txt (
  cmake -G Ninja -DCMAKE_MT=%STARLIGHT_DRIVE%/bin/mt.exe -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL -DCMAKE_RC_COMPILER=%STARLIGHT_DRIVE%/bin/rc.exe -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ..
)
if errorlevel 1 (echo CONFIGURE_FAIL & exit /b 1)
cmake --build . --parallel 8
if errorlevel 1 (echo BUILD_FAIL & exit /b 1)
echo DONE - see tutorial.md to locate Starlight.exe
