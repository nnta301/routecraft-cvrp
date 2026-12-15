@echo off
rem Compile pa1.tex in this folder so that all outputs (pdf, aux, log, ...) stay next to the .tex.
rem Usage from anywhere, e.g. the repo root:  .\docs\research\slides\pa1\build.cmd
pushd "%~dp0"
xelatex -interaction=nonstopmode -synctex=1 pa1.tex >nul
xelatex -interaction=nonstopmode -synctex=1 pa1.tex >nul
if errorlevel 1 (echo xelatex reported errors, see "%~dp0pa1.log") else (echo OK: "%~dp0pa1.pdf")
popd
