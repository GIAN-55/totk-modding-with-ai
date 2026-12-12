@echo off
rem Entorno de compilacion Starlight: MSVC 14.51 + Windows SDK portable (xwin)
rem NO requiere admin ni Windows SDK instalado. Ver tutorial.md.
set MSVC=C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231
set SDK=%~dp0winsdk-portable\sdk
set PATH=%MSVC%\bin\Hostx64\x64;C:\msys64\ucrt64\bin;%PATH%
set INCLUDE=%MSVC%\include;%SDK%\include\ucrt;%SDK%\include\um;%SDK%\include\shared;%SDK%\include\cppwinrt
set LIB=%MSVC%\lib\x64;%SDK%\lib\ucrt\x64;%SDK%\lib\um\x64
set CC=cl
set CXX=cl
