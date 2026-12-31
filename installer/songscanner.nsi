; SongScanner-Setup.exe: instalador de Windows de doble clic. Lo compila scripts/make_installer.py con NSIS
; (makensis); no se compila a mano. Por dentro hace lo mismo que install.bat: extrae install.ps1 y SongScanner/ en
; una carpeta temporal y ejecuta install.ps1 con -ExecutionPolicy Bypass (solo para esa ejecución).
;
; El PowerShell se ejecuta SIN ventana (nsExec::ExecToLog): cada línea que imprime install.ps1 (% total, lo que
; falta, lo que está haciendo, avisos de compatibilidad y errores) aparece en la lista de detalles de esta página.
;
; Licencias: el programa que NSIS mete en el .exe es zlib/libpng (licenses/Zlib-NSIS.txt). Se comprime con zlib a
; propósito: el compresor LZMA de NSIS va con otra licencia (CPL-1.0) y así no hace falta.
;
; Lo define make_installer.py:  STAGE (carpeta con install.ps1 y SongScanner/), OUTFILE, VERSION, INSTALLED_KB (lo que
; ocupa instalado: el .exe solo lleva el código y el resto se descarga) e ICON (opcional).

Unicode true
SetCompressor zlib
RequestExecutionLevel user                ; sin administrador: instala solo para este usuario
ManifestDPIAware true
ShowInstDetails show                      ; la lista de detalles es donde se ve el avance: visible desde el principio

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"

Name "SongScanner"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs"
BrandingText "SongScanner ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=0 "ProductName" "SongScanner"
VIAddVersionKey /LANG=0 "FileDescription" "Instalador de SongScanner"
VIAddVersionKey /LANG=0 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=0 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=0 "LegalCopyright" "Àlex Llamas Cáceres · Apache License 2.0"

!ifdef ICON
  !define MUI_ICON "${ICON}"
!endif
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${STAGE}\SongScanner\LICENSE"
!define MUI_DIRECTORYPAGE_TEXT_TOP "$(DirText)"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "$(RunText)"
!define MUI_FINISHPAGE_RUN_FUNCTION RunApp
!define MUI_FINISHPAGE_SHOWREADME
!define MUI_FINISHPAGE_SHOWREADME_TEXT "$(DesktopText)"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION DesktopShortcut
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "Spanish"
!insertmacro MUI_LANGUAGE "English"

LangString DirText ${LANG_SPANISH} "Se creará la carpeta SongScanner dentro de la que elijas. Necesita conexión a Internet: descarga Python y las bibliotecas (por eso ocupa más que este instalador). Todo (Python, dependencias, modelos y canciones) queda dentro de ella: para desinstalar basta con borrarla, o hacerlo desde Opciones → Componentes."
LangString DirText ${LANG_ENGLISH} "A SongScanner folder will be created inside the one you choose. It needs an Internet connection: it downloads Python and the libraries (that is why it takes more space than this installer). Everything (Python, dependencies, models and songs) stays inside it: to uninstall, delete it or use Options → Components."
LangString RunText ${LANG_SPANISH} "Abrir SongScanner"
LangString RunText ${LANG_ENGLISH} "Open SongScanner"
LangString DesktopText ${LANG_SPANISH} "Crear un acceso directo en el escritorio"
LangString DesktopText ${LANG_ENGLISH} "Create a desktop shortcut"
LangString Working ${LANG_SPANISH} "Descargando e instalando Python y las dependencias (varios minutos). Debajo se va indicando el % total, lo que falta y lo que se está haciendo, al menos cada 10 segundos…"
LangString Working ${LANG_ENGLISH} "Downloading and installing Python and the dependencies (several minutes). The total %, what is left and what is being done is reported below at least every 10 seconds…"
LangString Failed ${LANG_SPANISH} "La instalación no se ha completado. El motivo aparece en la lista de detalles de esta ventana y en SongScanner\logs\install.log, dentro de la carpeta elegida."
LangString Failed ${LANG_ENGLISH} "The installation did not complete. The reason is shown in the details list of this window and in SongScanner\logs\install.log, inside the chosen folder."

Var App                                   ; <carpeta elegida>\SongScanner

Section "SongScanner"
  AddSize ${INSTALLED_KB}                 ; «Espacio requerido»: Python y las bibliotecas que se descargan
  InitPluginsDir
  DetailPrint "Preparando los archivos del instalador…"
  SetOutPath "$PLUGINSDIR\setup"          ; temporal: NSIS la borra al cerrar
  File /r "${STAGE}\*"

  DetailPrint "$(Working)"
  ${DisableX64FSRedirection}              ; el PowerShell de 64 bits aunque el instalador sea de 32
  ; nsExec::ExecToLog: sin ventana de consola; cada línea que imprime install.ps1 se añade a la lista de detalles
  ; en cuanto se escribe. -NonInteractive: si algo pidiera datos, fallaría en vez de quedarse esperando.
  nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$PLUGINSDIR\setup\install.ps1" -Carpeta "$INSTDIR\." -Desatendido'
  Pop $0                                  ; código de salida de install.ps1 ("error" si no pudo ni arrancar)
  ${EnableX64FSRedirection}
  DetailPrint "install.ps1 terminó con código: $0"
  StrCpy $App "$INSTDIR\SongScanner"
  ${IfNot} ${FileExists} "$App\python\pythonw.exe"   ; por si PowerShell ha acabado sin instalar nada
  ${OrIfNot} ${FileExists} "$App\.songscanner-installed"
    StrCpy $0 1
  ${EndIf}
  ${If} $0 != "0"
    DetailPrint "$(Failed)"
    MessageBox MB_ICONSTOP "$(Failed)" /SD IDOK
    Abort "$(Failed)"
  ${EndIf}

  SetOutPath "$App"                       ; directorio de trabajo de los accesos directos
!ifdef ICON
  File "/oname=SongScanner.ico" "${ICON}"
  !define LINK_ICON "$App\SongScanner.ico"
!else
  !define LINK_ICON "$App\python\pythonw.exe"
!endif
  CreateShortcut "$SMPROGRAMS\SongScanner.lnk" "$App\python\pythonw.exe" "-m app" "${LINK_ICON}"
  Push "$SMPROGRAMS\SongScanner.lnk"
  Call RememberShortcut
SectionEnd

; Los accesos directos que se crean se apuntan en shortcuts.txt: al desinstalar desde la aplicación se borran
; también (app/core/uninstall.py), para no dejar nada fuera de la carpeta.
Function RememberShortcut
  Exch $1
  FileOpen $2 "$App\shortcuts.txt" a
  FileSeek $2 0 END
  FileWriteUTF16LE $2 "$1$\r$\n"
  FileClose $2
  Pop $1
FunctionEnd

Function DesktopShortcut
  SetOutPath "$App"
  CreateShortcut "$DESKTOP\SongScanner.lnk" "$App\python\pythonw.exe" "-m app" "${LINK_ICON}"
  Push "$DESKTOP\SongScanner.lnk"
  Call RememberShortcut
FunctionEnd

Function RunApp
  SetOutPath "$App"
  Exec '"$App\python\pythonw.exe" -m app'
FunctionEnd
