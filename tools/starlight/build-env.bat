@echo off
rem Starlight build environment: MSVC plus portable Windows SDK (xwin).
rem Does NOT require admin or an installed Windows SDK. See tutorial.md.
rem Heavy source/SDK content lives outside the repository in STARLIGHT_HOME.
if not defined STARLIGHT_HOME set "STARLIGHT_HOME=%LOCALAPPDATA%\totk-modding-ai\starlight"
if not defined MSVC set "MSVC=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231"
if not defined MSYS2_BIN set "MSYS2_BIN=C:\msys64\ucrt64\bin"
set "SDK=%STARLIGHT_HOME%\winsdk-portable\sdk"
set "PATH=%MSVC%\bin\Hostx64\x64;%MSYS2_BIN%;%PATH%"
set "INCLUDE=%MSVC%\include;%SDK%\include\ucrt;%SDK%\include\um;%SDK%\include\shared;%SDK%\include\cppwinrt"
set "LIB=%MSVC%\lib\x64;%SDK%\lib\ucrt\x64;%SDK%\lib\um\x64"
set CC=cl
set CXX=cl
