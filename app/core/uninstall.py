from __future__ import annotations

# Desinstalar SongScanner desde la propia aplicación (Opciones → Componentes):
#
#   1. (opcional) exportar las canciones guardadas: una carpeta por canción, «<título> - <id>», con sus pistas,
#      transcripciones y song.json, tal cual están en la biblioteca
#   2. al cerrar la aplicación, un proceso aparte (sin ventana de terminal) espera a que termine, enseña una
#      ventanita «Borrando SongScanner…», borra la carpeta (con reintentos: el antivirus o un proceso que tarda
#      en cerrarse pueden bloquear archivos un momento) y al final COMPRUEBA que ya no existe y lo confirma con
#      un aviso; si queda algo, lo dice y ofrece abrir la carpeta para borrarla a mano.
#      Windows: PowerShell oculto + WinForms (siempre está). Linux: sh + zenity/kdialog/notify-send/xmessage si
#      hay alguno (si no, solo borra). Mientras SongScanner está abierto, Windows no deja borrar sus archivos.
#      Registro del proceso: <temporal>/songscanner-uninstall.log
#
# Solo se puede desinstalar una copia INSTALADA: la que crea installer/install_finish.py (deja el archivo
# INSTALL_MARKER) o la compilada con PyInstaller. En desarrollo no, porque borraría el proyecto entero.

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from app.config.runtime import is_frozen
from app.config.settings import PROJECT_ROOT, settings
from app.core.storage.atomic import read_json_object
from app.core.utils.filenames import safe_filename

INSTALL_MARKER = ".songscanner-installed"
CONFIRM_WORD = "SongScanner"
_SONG_ID = re.compile(r"[A-Za-z0-9_\-]+")


def install_root() -> Optional[Path]:
    """Carpeta que se borra al desinstalar, o None si esta copia no se puede desinstalar desde la aplicación."""
    if is_frozen():
        root = Path(sys.executable).resolve().parent
    elif (PROJECT_ROOT / INSTALL_MARKER).is_file():
        root = PROJECT_ROOT
    else:
        return None
    if len(root.parts) < 3 or root == Path.home().resolve():     # nunca «C:\», «/home» ni la carpeta del usuario
        return None
    return root


def is_inside(path: Path, folder: Path) -> bool:
    try:
        Path(path).resolve().relative_to(Path(folder).resolve())
        return True
    except ValueError:
        return False


def export_name(title: str, song_id: str) -> str:
    """Nombre legible de la carpeta exportada: «Bohemian Rhapsody - 1a2b3c4d5e6f7a8b»."""
    clean = safe_filename(title, fallback="")
    return f"{clean} - {song_id}" if clean and clean != song_id else song_id


def export_library(destination: Path, library: Optional[Path] = None,
                   progress: Optional[Callable[[Optional[float], str], None]] = None) -> Path:
    """Copia cada canción de la biblioteca a <destination>/SongScanner - canciones/<título> - <id>/."""
    library = Path(library or settings.LIBRARY_DIR)
    target = Path(destination) / "SongScanner - canciones"
    songs = sorted(p for p in library.iterdir() if p.is_dir() and _SONG_ID.fullmatch(p.name)) \
        if library.is_dir() else []
    target.mkdir(parents=True, exist_ok=True)
    for index, folder in enumerate(songs):
        title = str((read_json_object(folder / "song.json") or {}).get("title") or folder.name)
        if progress:
            progress(index / max(1, len(songs)), title)
        shutil.copytree(folder, target / export_name(title, folder.name), dirs_exist_ok=True)
    if progress:
        progress(1.0, "")
    return target


SHORTCUTS_FILE = "shortcuts.txt"                   # accesos directos que creó SongScanner-Setup.exe (uno por línea)


def remove_shortcuts(root: Path) -> None:
    """Borra los accesos directos (escritorio, menú Inicio) que creó el instalador de Windows: así no queda nada
    fuera de la carpeta. Solo borra archivos .lnk que estén apuntados en shortcuts.txt."""
    listed = Path(root) / SHORTCUTS_FILE
    try:
        lines = listed.read_text(encoding="utf-16-le").splitlines()
    except (OSError, UnicodeError):
        return
    for line in lines:
        link = Path(line.strip().lstrip("\ufeff"))
        if link.suffix.lower() == ".lnk":
            try:
                link.unlink(missing_ok=True)
            except OSError:
                pass


@dataclass(frozen=True)
class RemovalTexts:
    """Textos del proceso que borra la carpeta (la interfaz pasa los traducidos). {0} = carpeta."""

    title: str = "Desinstalar SongScanner"
    removing: str = "Borrando SongScanner…\n\n{0}\n\nNo apagues el equipo hasta que termine."
    done: str = "SongScanner se ha desinstalado correctamente.\n\nSe ha borrado todo {0}."
    failed: str = ("No se ha podido borrar todo {0}.\n\nPuede que algún programa esté usando esa carpeta: "
                   "ciérralo y bórrala a mano.")
    open_folder: str = "¿Abrir la carpeta para borrarla a mano?"

    def formatted(self, root: Path) -> "RemovalTexts":
        return RemovalTexts(*(text.format(root) for text in
                              (self.title, self.removing, self.done, self.failed, self.open_folder)))


WAIT_SECONDS = 30                                  # si SongScanner no se ha cerrado en este tiempo, se cierra a la fuerza
LOG_NAME = "songscanner-uninstall.log"


def _ps(text: str) -> str:
    """Cadena literal de PowerShell (también trata como comillas las tipográficas ‘ ’ ‚ ‛, como hace PowerShell)."""
    for quote in "'\u2018\u2019\u201a\u201b":
        text = text.replace(quote, quote * 2)
    return f"'{text}'"


def windows_script(root: Path, pid: int, texts: RemovalTexts = RemovalTexts()) -> str:
    """Script de PowerShell que espera a `pid`, borra `root` enseñando el progreso y confirma el resultado."""
    t = texts.formatted(root)
    return rf"""$ErrorActionPreference = 'SilentlyContinue'
$Root = {_ps(str(root))}
$AppPid = {int(pid)}
$Title = {_ps(t.title)}; $Removing = {_ps(t.removing)}; $Done = {_ps(t.done)}
$Failed = {_ps(t.failed)}; $OpenFolder = {_ps(t.open_folder)}
$Log = Join-Path $env:TEMP {_ps(LOG_NAME)}
function Log($m) {{ Add-Content -LiteralPath $Log -Value ("{{0:s}}  {{1}}" -f (Get-Date), $m) -Encoding UTF8 }}
Log "Desinstalando $Root (esperando a que se cierre el proceso $AppPid)"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$MB = [System.Windows.Forms.MessageBox]; $Top = [System.Windows.Forms.MessageBoxOptions]::DefaultDesktopOnly
$B1 = [System.Windows.Forms.MessageBoxDefaultButton]::Button1
[System.Windows.Forms.Application]::EnableVisualStyles()

# 1. esperar a que SongScanner se cierre (si se queda colgado, se cierra a la fuerza)
$p = Get-Process -Id $AppPid
if ($p -and -not $p.WaitForExit({WAIT_SECONDS * 1000})) {{ Log 'No se ha cerrado a tiempo: se fuerza'; Stop-Process -Id $AppPid -Force; Start-Sleep -Seconds 1 }}

# 2. ventanita de progreso (sin consola: este PowerShell se lanza oculto)
$form = New-Object System.Windows.Forms.Form
$form.Text = $Title; $form.FormBorderStyle = 'FixedDialog'; $form.ControlBox = $false
$form.StartPosition = 'CenterScreen'; $form.TopMost = $true; $form.ClientSize = New-Object System.Drawing.Size(480, 140)
$label = New-Object System.Windows.Forms.Label; $label.Text = $Removing; $label.SetBounds(16, 12, 448, 80)
$bar = New-Object System.Windows.Forms.ProgressBar; $bar.Style = 'Marquee'; $bar.MarqueeAnimationSpeed = 30
$bar.SetBounds(16, 100, 448, 22)
$form.Controls.Add($label); $form.Controls.Add($bar); $form.Show(); $form.Activate()
function Pump($ms) {{ $end = (Get-Date).AddMilliseconds($ms); do {{ [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }} while ((Get-Date) -lt $end) }}

# 3. otros procesos que usen archivos de la carpeta (ffmpeg, etc.): se esperan un poco y luego se cierran
$prefix = $Root.TrimEnd('\') + '\'
function Inside {{ Get-Process | Where-Object {{ $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) }} }}
for ($i = 0; $i -lt 20 -and (Inside); $i++) {{ Pump 500 }}
Inside | ForEach-Object {{ Log ("Cerrando " + $_.Path); Stop-Process -Id $_.Id -Force }}

# 4. borrar con reintentos; \\?\ admite rutas de más de 260 caracteres (site-packages)
if ($Root.StartsWith('\\')) {{ $long = '\\?\UNC\' + $Root.Substring(2) }} else {{ $long = '\\?\' + $Root }}
for ($try = 1; $try -le 6 -and (Test-Path -LiteralPath $Root); $try++) {{
    if ($try -gt 1) {{
        Pump 1500
        Get-ChildItem -LiteralPath $Root -Recurse -Force | Where-Object {{ $_.Attributes -band [IO.FileAttributes]::ReadOnly }} |
            ForEach-Object {{ $_.Attributes = 'Normal' }}
    }}
    Log "Intento $try"
    $rd = Start-Process -FilePath $env:ComSpec -ArgumentList ('/d /c rd /s /q "' + $long + '"') -NoNewWindow -PassThru
    while (-not $rd.HasExited) {{ Pump 100 }}
}}
$form.Close()

# 5. comprobar y confirmar
if (Test-Path -LiteralPath $Root) {{
    Log 'ERROR: la carpeta sigue existiendo'
    $answer = $MB::Show($Failed + "`n`n" + $OpenFolder, $Title, [System.Windows.Forms.MessageBoxButtons]::YesNo,
                        [System.Windows.Forms.MessageBoxIcon]::Warning, $B1, $Top)
    if ($answer -eq [System.Windows.Forms.DialogResult]::Yes) {{ Start-Process explorer.exe -ArgumentList ('"' + $Root + '"') }}
}} else {{
    Log 'Borrado completo'
    $MB::Show($Done, $Title, [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information,
              $B1, $Top) | Out-Null
}}
Remove-Item -LiteralPath $PSCommandPath -Force
"""


def posix_script(root: Path, pid: int, texts: RemovalTexts = RemovalTexts()) -> str:
    """Script de sh (Linux) equivalente a windows_script."""
    import shlex
    t = texts.formatted(root)
    q = shlex.quote
    return f"""#!/bin/sh
ROOT={q(str(root))}
PID={int(pid)}
TITLE={q(t.title)}; REMOVING={q(t.removing)}; DONE={q(t.done)}; FAILED={q(t.failed)}; OPEN={q(t.open_folder)}
LOG="${{TMPDIR:-/tmp}}/{LOG_NAME}"
log() {{ printf '%s  %s\\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "$1" >>"$LOG"; }}
gui() {{ [ -n "$DISPLAY$WAYLAND_DISPLAY" ] && [ -z "$SONGSCANNER_NO_GUI" ]; }}
has() {{ command -v "$1" >/dev/null 2>&1; }}
alive() {{                                     # vivo y no zombi (un zombi ya ha soltado todos sus archivos)
    kill -0 "$PID" 2>/dev/null || return 1
    [ "$(sed 's/.*) //' "/proc/$PID/stat" 2>/dev/null | cut -c1)" != Z ]
}}
log "Desinstalando $ROOT (esperando a que se cierre el proceso $PID)"

# 1. esperar a que SongScanner se cierre (si se queda colgado, se cierra a la fuerza)
i=0
while alive; do
    i=$((i + 1))
    if [ "$i" -gt {WAIT_SECONDS} ]; then log "No se ha cerrado a tiempo: se fuerza"; kill -9 "$PID" 2>/dev/null; sleep 1; break; fi
    sleep 1
done

# 2. otros procesos que se ejecuten desde la carpeta (ffmpeg, etc.)
for proc in /proc/[0-9]*; do
    case "$(readlink "$proc/exe" 2>/dev/null)" in
        "$ROOT"/*) log "Cerrando ${{proc#/proc/}}"; kill "${{proc#/proc/}}" 2>/dev/null ;;
    esac
done

# 3. borrar con reintentos, enseñando el progreso si hay escritorio
remove() {{
    n=0
    while [ -e "$ROOT" ] && [ "$n" -lt 3 ]; do
        [ "$n" -gt 0 ] && {{ sleep 1; chmod -R u+rwX -- "$ROOT" 2>/dev/null; }}
        rm -rf -- "$ROOT" 2>>"$LOG"
        n=$((n + 1))
    done
}}
if gui && has zenity; then
    remove & RM=$!
    ( while kill -0 "$RM" 2>/dev/null; do sleep 1; done; echo 100 ) |
        zenity --progress --pulsate --no-cancel --auto-close --title="$TITLE" --text="$REMOVING" 2>/dev/null
    wait "$RM"
else
    if gui && has kdialog; then kdialog --title "$TITLE" --passivepopup "$REMOVING" 5 2>/dev/null &
    elif gui && has notify-send; then notify-send "$TITLE" "$REMOVING" 2>/dev/null; fi
    remove
fi

# 4. comprobar y confirmar
if [ -e "$ROOT" ]; then
    log "ERROR: la carpeta sigue existiendo"
    if gui && has zenity; then
        zenity --question --title="$TITLE" --text="$FAILED

$OPEN" 2>/dev/null && xdg-open "$ROOT" >/dev/null 2>&1 &
    elif gui && has kdialog; then
        kdialog --title "$TITLE" --warningyesno "$FAILED

$OPEN" 2>/dev/null && xdg-open "$ROOT" >/dev/null 2>&1 &
    elif gui && has notify-send; then notify-send -u critical "$TITLE" "$FAILED"
    elif gui && has xmessage; then xmessage -center "$FAILED" &
    fi
else
    log "Borrado completo"
    if gui && has zenity; then zenity --info --title="$TITLE" --text="$DONE" 2>/dev/null &
    elif gui && has kdialog; then kdialog --title "$TITLE" --msgbox "$DONE" 2>/dev/null &
    elif gui && has notify-send; then notify-send "$TITLE" "$DONE"
    elif gui && has xmessage; then xmessage -center "$DONE" &
    fi
fi
rm -f -- "$0"
"""


def _powershell() -> str:
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(exe) if exe.is_file() else "powershell"


def schedule_removal(root: Path, texts: RemovalTexts = RemovalTexts()) -> None:
    """Lanza un proceso independiente y SIN terminal que espera a que SongScanner se cierre, borra `root`
    y confirma con un aviso que se ha borrado todo (o que no, y por qué)."""
    remove_shortcuts(root)
    root = Path(root).resolve()
    pid = os.getpid()
    temp = Path(tempfile.gettempdir())
    if sys.platform.startswith("win"):
        script = temp / f"songscanner-uninstall-{pid}.ps1"
        script.write_text(windows_script(root, pid, texts), encoding="utf-8-sig")   # BOM: PowerShell 5.1 y acentos
        command = [_powershell(), "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                   "-WindowStyle", "Hidden", "-File", str(script)]
        # CREATE_NO_WINDOW (y NO DETACHED_PROCESS): PowerShell tiene una consola invisible que heredan sus hijos,
        # así no se abre ninguna terminal. Se intenta salir del job del proceso padre por si lo cierra al salir.
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(command, cwd=temp, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB,
                             close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:                            # el job no permite salir de él
            subprocess.Popen(command, cwd=temp, creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        script = temp / f"songscanner-uninstall-{pid}.sh"
        script.write_text(posix_script(root, pid, texts), encoding="utf-8")
        subprocess.Popen(["sh", str(script)], cwd="/", start_new_session=True, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
