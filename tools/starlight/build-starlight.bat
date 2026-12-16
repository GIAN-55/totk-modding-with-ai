@echo off
rem Full Starlight build with portable SDK (xwin) plus rc/mt shims.
rem No administrator rights or installed Windows SDK required. See tutorial.md.
rem Heavy source, SDK and outputs live outside the repository in STARLIGHT_HOME.
if not defined STARLIGHT_HOME set "STARLIGHT_HOME=%LOCALAPPDATA%\totk-modding-ai\starlight"
if not defined STARLIGHT_DRIVE set "STARLIGHT_DRIVE=S:"

if not exist "%STARLIGHT_HOME%\src\CMakeLists.txt" (
  echo ERROR: Starlight source tree missing at %STARLIGHT_HOME%\src
  echo Restore or clone the local optional installation before building.
  exit /b 1
)

rem cl.exe does not support long paths, so expose STARLIGHT_HOME through a
rem short per-user virtual drive. subst does not require admin and is lost
rem after reboot.
if not exist "%STARLIGHT_DRIVE%\src\CMakeLists.txt" (
  subst %STARLIGHT_DRIVE% "%STARLIGHT_HOME%" >nul 2>&1
)
if not exist "%STARLIGHT_DRIVE%\src\CMakeLists.txt" (
  echo ERROR: virtual drive %STARLIGHT_DRIVE% is missing - create it with subst %STARLIGHT_DRIVE% "%STARLIGHT_HOME%"
  exit /b 1
)

call "%~dp0build-env.bat"

rem The rc/mt shims are compiled outputs and therefore not versioned.
rem Build them into the external STARLIGHT_HOME from tracked C sources.
if not exist "%STARLIGHT_HOME%\bin" mkdir "%STARLIGHT_HOME%\bin"
if not exist "%STARLIGHT_HOME%\bin\rc.exe" (
  echo Building rc.exe shim from source
  cl /nologo /O2 /Fe:"%STARLIGHT_HOME%\bin\rc.exe" "%~dp0bin\rcshim.c" || (echo RC_SHIM_BUILD_FAIL & exit /b 1)
)
if not exist "%STARLIGHT_HOME%\bin\mt.exe" (
  echo Building mt.exe shim from source
  cl /nologo /O2 /Fe:"%STARLIGHT_HOME%\bin\mt.exe" "%~dp0bin\mtshim.c" || (echo MT_SHIM_BUILD_FAIL & exit /b 1)
)

cd /d "%STARLIGHT_DRIVE%\src\build"
if not exist CMakeCache.txt (
  cmake -G Ninja -DCMAKE_MT=%STARLIGHT_DRIVE%/bin/mt.exe -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL -DCMAKE_RC_COMPILER=%STARLIGHT_DRIVE%/bin/rc.exe -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ..
)
if errorlevel 1 (echo CONFIGURE_FAIL & exit /b 1)
cmake --build . --parallel 8
if errorlevel 1 (echo BUILD_FAIL & exit /b 1)
echo DONE - Starlight.exe is under %STARLIGHT_HOME%\src\rootDir
