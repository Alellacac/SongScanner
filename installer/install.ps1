# SongScanner - instalador de Windows (64 bits).
#   Uso interactivo:  install.bat            (o: powershell -ExecutionPolicy Bypass -File install.ps1)
#   Desde el .exe:    install.ps1 -Carpeta <carpeta> -Desatendido   (nsExec lo ejecuta SIN ventana y muestra
#                     cada línea de este script en la lista de detalles del instalador)
#
# Crea <carpeta>\SongScanner con su propio Python 3.11, las dependencias (PyTorch solo CPU), FFmpeg LGPL y las
# licencias. No toca nada fuera de esa carpeta. Registro completo: SongScanner\logs\install.log
#
# Novedades respecto a la versión anterior:
#  * Todas las versiones están fijadas (VERSIONES.md): uv, Python, cada paquete (requirements.lock) y FFmpeg,
#    que va DENTRO del instalador en vez de descargarse.
#  * Cada 10 s como máximo se escribe el % total, lo que falta, lo que está haciendo y si parece parado.
#  * Comprobaciones de compatibilidad al empezar y prueba de arranque (torch/Qt) al terminar; los avisos
#    se repiten en un resumen final.
param(
    [string]$Carpeta,
    [switch]$Desatendido
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

# Versiones FIJAS (nada de «latest»): dos instalaciones hechas en días distintos quedan idénticas.
# Lista completa y cómo actualizarlas: VERSIONES.md
$UvVersion   = '0.13.8'
$UvUrl       = "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip"
$PyVersion   = '3.11.18'   # la que trae uv 0.13.8; los paquetes de requirements.lock están resueltos para 3.11
# FFmpeg NO se descarga: va dentro del instalador (SongScanner\installer\ffmpeg\windows), en la versión fijada en
# installer\ffmpeg.lock.json. BtbN borra sus compilaciones antiguas y una URL fija acaba dando 404.
$Tick        = 10      # segundos entre informes (máximo)

# Pasos y su peso en el porcentaje total (suman 100)
$StageNames  = @('', 'Comprobaciones', 'Descargas iniciales', 'Python 3.11', 'Dependencias de Python', 'FFmpeg', 'Preparación final', 'Verificación')
$StageWeight = @(0, 3, 4, 9, 50, 4, 26, 4)

$script:T0 = Get-Date
$script:LogFile = $null
$script:Pct = 0
$script:Stage = 0
$script:StageBase = 0
$script:Warnings = New-Object System.Collections.ArrayList
$script:Bg = @{}
$script:Child = $null
$script:LastExit = 0
$script:ChildLines = New-Object System.Collections.ArrayList
$script:LastChange = Get-Date
$script:ProbeText = ''
$script:ProbeSignal = 0
$script:NetBase = 0
$script:NetPrev = 0
$script:NetPrevT = [DateTime]::UtcNow
$script:DepTotal = 0
$script:DistBase = 0
$script:Dest = $null
$script:Tmp = $null

# --------------------------------------------------------------------------------------------- salida
function ConvertTo-Ascii([string]$Text) {
    # nsExec muestra la salida en la página de instalación con la página de códigos OEM: sin acentos no hay
    # caracteres rotos. (El registro en disco conserva los acentos.)
    $n = $Text.Normalize([Text.NormalizationForm]::FormD)
    $sb = New-Object System.Text.StringBuilder
    foreach ($c in $n.ToCharArray()) {
        if ([Globalization.CharUnicodeInfo]::GetUnicodeCategory($c) -ne [Globalization.UnicodeCategory]::NonSpacingMark) {
            [void]$sb.Append($c)
        }
    }
    $r = $sb.ToString().Replace([string][char]0xBF, '?').Replace([string][char]0xA1, '!')
    return ($r -replace '[^\x00-\x7F]', '-')
}

function Write-FileLog([string]$Text) {
    if ($script:LogFile) {
        try {
            [IO.File]::AppendAllText($script:LogFile, $Text + "`r`n", (New-Object System.Text.UTF8Encoding($true)))
        } catch { }
    }
}

function Write-Console([string]$Text, [string]$Level = 'INFO') {
    if ($Desatendido) {
        [Console]::Out.WriteLine((ConvertTo-Ascii $Text))
        [Console]::Out.Flush()
    } elseif ($Level -eq 'ERROR') {
        Write-Host $Text -ForegroundColor Red
    } elseif ($Level -eq 'WARN') {
        Write-Host $Text -ForegroundColor Yellow
    } else {
        Write-Host $Text
    }
}

function Write-Log([string]$Message, [string]$Level = 'INFO') {
    $tag = ''
    if ($Level -eq 'WARN') { $tag = 'AVISO: ' } elseif ($Level -eq 'ERROR') { $tag = 'ERROR: ' }
    $el = (Get-Date) - $script:T0
    $line = ('[{0,3}%] [{1:hh\:mm\:ss}] {2}{3}' -f $script:Pct, $el, $tag, $Message)
    Write-FileLog ('[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] ' + $line)
    Write-Console $line $Level
}

function Write-Warn([string]$Message) {
    [void]$script:Warnings.Add($Message)
    Write-Log $Message 'WARN'
}

function Write-Raw([string]$Text) {          # líneas de los programas hijo (uv, python...)
    Write-Console $Text 'INFO'
}

function Set-Pct([double]$P) {
    if ($P -gt 100) { $P = 100 }
    $v = [int][math]::Floor($P)
    if ($v -gt $script:Pct) { $script:Pct = $v }
}

function Start-Stage([int]$N) {
    $script:Stage = $N
    $base = 0
    for ($i = 1; $i -lt $N; $i++) { $base += $StageWeight[$i] }
    $script:StageBase = $base
    Set-Pct $base
    $missing = 100 - $script:Pct
    Write-Log ('PASO {0}/7 - {1} (faltan {2}%)' -f $N, $StageNames[$N], $missing)
}

function Set-StageFrac([double]$F) {         # F entre 0 y 1: avance dentro del paso actual
    if ($F -gt 1) { $F = 1 }
    Set-Pct ($script:StageBase + $StageWeight[$script:Stage] * $F)
}

# --------------------------------------------------------------------------------------------- medidas
function Get-NetBytes {
    try {
        $sum = [long]0
        foreach ($nic in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
            if ($nic.OperationalStatus -eq 'Up' -and $nic.NetworkInterfaceType -ne 'Loopback') {
                $sum += $nic.GetIPv4Statistics().BytesReceived
            }
        }
        return $sum
    } catch { return [long]0 }
}

function Reset-Net {
    $script:NetBase = Get-NetBytes
    $script:NetPrev = $script:NetBase
    $script:NetPrevT = [DateTime]::UtcNow
}

function Get-FileLength([string]$Path) {
    try { if (Test-Path -LiteralPath $Path) { return [long](Get-Item -LiteralPath $Path).Length } } catch { }
    return [long]0
}

function Get-BgBytes {
    $t = [long]0
    foreach ($k in @($script:Bg.Keys)) { $t += Get-FileLength $script:Bg[$k].File }
    return $t
}

function Get-BgText {
    $parts = @()
    foreach ($k in @($script:Bg.Keys)) {
        $d = $script:Bg[$k]
        if ($d.Done) { continue }
        $size = Get-FileLength $d.File
        if ($d.Total -gt 0) {
            $parts += ('{0}: {1:N0}/{2:N0} MB ({3:N0}%)' -f $k, ($size / 1MB), ($d.Total / 1MB), (100 * $size / $d.Total))
        } else {
            $parts += ('{0}: {1:N0} MB' -f $k, ($size / 1MB))
        }
    }
    return ($parts -join ' | ')
}

function Get-DistCount {
    try {
        $sp = Join-Path $script:Dest 'python\Lib\site-packages'
        if (Test-Path -LiteralPath $sp) { return [IO.Directory]::GetDirectories($sp, '*.dist-info').Length }
    } catch { }
    return 0
}

function Get-CacheArchives {
    try {
        $cache = $env:UV_CACHE_DIR
        if (-not $cache -or -not (Test-Path -LiteralPath $cache)) { return 0 }
        $n = 0
        foreach ($d in [IO.Directory]::GetDirectories($cache, 'archive-v*')) {
            $n += [IO.Directory]::GetDirectories($d).Length
        }
        return $n
    } catch { return 0 }
}

function Set-Probe([string]$Extra = '', [long]$Signal = 0) {
    $net = Get-NetBytes
    $now = [DateTime]::UtcNow
    $dt = ($now - $script:NetPrevT).TotalSeconds
    $speed = 0.0
    if ($dt -gt 0 -and $net -ge $script:NetPrev) { $speed = (($net - $script:NetPrev) / 1MB) / $dt }
    $mb = ($net - $script:NetBase) / 1MB
    if ($mb -lt 0) { $mb = 0 }
    $script:NetPrev = $net
    $script:NetPrevT = $now
    $parts = @()
    if ($Extra) { $parts += $Extra }
    $parts += ('red recibida: {0:N0} MB ({1:N1} MB/s)' -f $mb, $speed)
    $bg = Get-BgText
    if ($bg) { $parts += $bg }
    $script:ProbeText = ($parts -join ' | ')
    $script:ProbeSignal = $Signal + [long]$mb + [long]((Get-BgBytes) / 1MB)
}

# --------------------------------------------------------------------------------------------- procesos
function Quote-Arg([string]$A) {
    if ($A -eq '') { return '""' }
    if ($A -notmatch '[\s"]') { return $A }
    $s = $A -replace '(\\*)"', '$1$1\"'
    $s = $s -replace '(\\+)$', '$1$1'
    return '"' + $s + '"'
}

function Start-Child([string]$File, [string[]]$Arguments, [string]$WorkDir) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $File
    $psi.Arguments = (($Arguments | ForEach-Object { Quote-Arg ([string]$_) }) -join ' ')
    if ($WorkDir) { $psi.WorkingDirectory = $WorkDir }
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
    } catch {
        $m = $_.Exception.Message
        throw ("Windows no ha dejado ejecutar '{0}': {1}. Causas habituales: antivirus, SmartScreen, Smart App Control, AppLocker o una directiva de empresa que bloquea programas sin firmar en esa carpeta. Prueba a elegir otra carpeta o a añadir una excepción." -f $File, $m)
    }
    try { $p.StandardInput.Close() } catch { }
    $script:Child = $p
}

function Add-ChildLine([string]$Line, [bool]$Quiet) {
    $script:LastChange = Get-Date
    $t = $Line.TrimEnd()
    if ($t -eq '') { return }
    if ($script:ChildLines.Count -lt 20000) { [void]$script:ChildLines.Add($t) }
    Write-FileLog ('          ' + $t)
    if ($t -match '\[Paso final\s+(\d+)%') { Set-StageFrac ([double]$Matches[1] / 100) }
    if (-not $Quiet) {
        if ($t.Length -gt 220) { $t = $t.Substring(0, 220) + '...' }
        Write-Raw ('          ' + $t)
    }
}

function Show-Tick([string]$What, [datetime]$Started, [scriptblock]$Probe, [int]$StallSec) {
    $script:ProbeText = ''
    $script:ProbeSignal = 0
    if ($Probe) { try { & $Probe } catch { } }
    $el = [int]((Get-Date) - $Started).TotalSeconds
    $missing = 100 - $script:Pct
    Write-Log ('{0}: en curso (faltan {1}%) | {2}s | {3}' -f $What, $missing, $el, $script:ProbeText)
    if ($script:ProbeSignal -ne $script:LastSignal) {
        $script:LastSignal = $script:ProbeSignal
        $script:LastChange = Get-Date
    }
    $idle = [int]((Get-Date) - $script:LastChange).TotalSeconds
    if ($idle -ge $StallSec -and ([int]((Get-Date) - $script:LastWarn).TotalSeconds) -ge 60) {
        $script:LastWarn = Get-Date
        Write-Warn ("${What}: sin actividad medible desde hace ${idle}s (ni red, ni ficheros, ni salida). El proceso sigue vivo; puede ser la red, el disco o el antivirus analizando ficheros. No se cancela solo.")
    }
}
$script:LastSignal = -1
$script:LastWarn = [datetime]'2000-01-01'

# Espera a un proceso hijo leyendo su salida en directo; informa cada $Tick segundos.
function Wait-Child([string]$What, [scriptblock]$Probe, [int]$StallSec, [bool]$Quiet) {
    $proc = $script:Child
    $started = Get-Date
    $script:LastChange = $started
    $script:LastSignal = -1
    $script:ChildLines.Clear()
    $next = $started.AddSeconds($Tick)
    $out = $proc.StandardOutput.ReadLineAsync()
    $err = $proc.StandardError.ReadLineAsync()
    while ($out -or $err) {
        $list = New-Object 'System.Collections.Generic.List[System.Threading.Tasks.Task]'
        if ($out) { $list.Add($out) }
        if ($err) { $list.Add($err) }
        [void][System.Threading.Tasks.Task]::WaitAny($list.ToArray(), 1000)
        if ($out -and $out.IsCompleted) {
            $line = $out.Result
            if ($null -eq $line) { $out = $null } else { Add-ChildLine $line $Quiet; $out = $proc.StandardOutput.ReadLineAsync() }
        }
        if ($err -and $err.IsCompleted) {
            $line = $err.Result
            if ($null -eq $line) { $err = $null } else { Add-ChildLine $line $Quiet; $err = $proc.StandardError.ReadLineAsync() }
        }
        if ((Get-Date) -ge $next) {
            Show-Tick $What $started $Probe $StallSec
            $next = (Get-Date).AddSeconds($Tick)
        }
    }
    while (-not $proc.WaitForExit(1000)) {
        if ((Get-Date) -ge $next) {
            Show-Tick $What $started $Probe $StallSec
            $next = (Get-Date).AddSeconds($Tick)
        }
    }
    $proc.WaitForExit()
    $script:LastExit = $proc.ExitCode
}

function Invoke-Step([string]$What, [string]$File, [string[]]$Arguments, [scriptblock]$Probe, [int]$StallSec = 120, [bool]$Quiet = $false, [bool]$AllowFail = $false) {
    Write-Log "Iniciando: $What"
    Reset-Net
    Start-Child $File $Arguments $script:Dest
    Wait-Child $What $Probe $StallSec $Quiet
    if ($script:LastExit -eq 0) {
        Write-Log "Terminado: $What"
        return
    }
    $code = $script:LastExit
    Write-Log ("${What} terminó con código ${code}. Últimas líneas:") 'ERROR'
    $tail = @($script:ChildLines)
    $from = [math]::Max(0, $tail.Count - 25)
    for ($i = $from; $i -lt $tail.Count; $i++) { Write-Raw ('          ' + $tail[$i]) }
    if (-not $AllowFail) { throw "Ha fallado: $What (código $code). Revisa las líneas anteriores y el registro." }
}

function Remove-Tree([string]$Path) {
    # «rd» no sigue los enlaces simbólicos/uniones que crea uv y soporta rutas largas mejor que Remove-Item
    if (Test-Path -LiteralPath $Path) {
        & cmd.exe /d /c rd /s /q $Path 2>$null | Out-Null
        if (Test-Path -LiteralPath $Path) {
            Start-Sleep -Seconds 2
            & cmd.exe /d /c rd /s /q $Path 2>$null | Out-Null
        }
    }
}

# --------------------------------------------------------------------------------------------- descargas
$script:Curl = Join-Path $env:SystemRoot 'System32\curl.exe'

function Get-RemoteSize([string]$Url) {
    try {
        if (-not (Test-Path -LiteralPath $script:Curl)) { return [long]0 }
        $o = & $script:Curl -sIL --max-time 20 $Url 2>$null
        $n = [long]0
        foreach ($l in $o) { if ($l -imatch '^content-length:\s*(\d+)') { $n = [long]$Matches[1] } }
        return $n
    } catch { return [long]0 }
}

function Start-Download([string]$Name, [string]$Url, [string]$File, [bool]$NoRevoke = $false) {
    $total = Get-RemoteSize $Url
    $d = @{ Name = $Name; Url = $Url; File = $File; Total = $total; Done = $false; Proc = $null; Retried = $NoRevoke }
    $script:Bg[$Name] = $d
    if (Test-Path -LiteralPath $script:Curl) {
        $a = @('-fL', '--retry', '3', '--retry-delay', '2', '--connect-timeout', '30', '-sS', '-o', $File)
        if ($NoRevoke) { $a += '--ssl-no-revoke' }
        $a += $Url
        Start-Child $script:Curl $a $script:Tmp
        $d.Proc = $script:Child
        Write-Log ('En segundo plano: descarga de {0} ({1:N0} MB) desde {2}' -f $Name, ($total / 1MB), $Url)
    } else {
        Write-Warn "COMPATIBILIDAD: no existe curl.exe en este Windows; se descarga $Name sin indicador de avance y sin paralelismo."
        Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $File
        $d.Done = $true
    }
}

function Wait-Download([string]$Name) {
    $d = $script:Bg[$Name]
    if (-not $d -or $d.Done) { return }
    $script:Child = $d.Proc
    Wait-Child ("Esperando la descarga de $Name") { Set-Probe '' 0 } 120 $true
    $code = $script:LastExit
    $stderr = (@($script:ChildLines) | Select-Object -Last 5) -join ' '
    if ($code -ne 0 -and -not $d.Retried -and ($code -eq 35 -or $code -eq 60)) {
        Write-Warn "COMPATIBILIDAD: fallo TLS al descargar $Name (código $code; típico de proxies o antivirus que inspeccionan HTTPS, error de revocación de certificados). Se reintenta sin comprobar la revocación."
        Start-Download $Name $d.Url $d.File $true
        Wait-Download $Name
        return
    }
    if ($code -ne 0) {
        $why = switch ($code) {
            6  { 'no se resuelve el nombre del servidor (sin Internet o DNS bloqueado)' }
            7  { 'no se puede conectar con el servidor (cortafuegos, proxy o red caída)' }
            28 { 'tiempo de espera agotado (red muy lenta o cortada)' }
            35 { 'fallo TLS (proxy/antivirus que inspecciona HTTPS)' }
            60 { 'certificado no válido (proxy corporativo o reloj del sistema desajustado)' }
            23 { 'no se puede escribir en disco (¿disco lleno o sin permisos?)' }
            22 { 'el servidor responde que el archivo no existe (HTTP 404)' }
            default { 'error de red o de disco' }
        }
        Write-Log "La descarga de $Name ha fallado (código ${code}): $why. $stderr" 'ERROR'
        throw "No se ha podido descargar ${Name}: $why."
    }
    $size = Get-FileLength $d.File
    if ($d.Total -gt 0 -and $size -ne $d.Total) {
        throw ("La descarga de {0} está incompleta ({1} de {2} bytes)." -f $Name, $size, $d.Total)
    }
    $d.Done = $true
    Write-Log ('Terminado: descarga de {0} ({1:N0} MB)' -f $Name, ($size / 1MB))
}

# --------------------------------------------------------------------------------------------- compatibilidad
function Test-Compat {
    if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
        throw "COMPATIBILIDAD: PowerShell está en modo restringido ($($ExecutionContext.SessionState.LanguageMode)) por una directiva de empresa (AppLocker/WDAC). Este instalador no puede funcionar así; pide a TI que lo permita."
    }
    $build = [Environment]::OSVersion.Version.Build
    $caption = 'Windows'
    try { $caption = (Get-CimInstance Win32_OperatingSystem).Caption } catch { }
    Write-Log ("Sistema: {0} (compilación {1}) | PowerShell {2} | proceso de {3} bits" -f $caption, $build, $PSVersionTable.PSVersion, $(if ([Environment]::Is64BitProcess) { 64 } else { 32 }))
    if (-not [Environment]::Is64BitOperatingSystem) {
        throw 'COMPATIBILIDAD: SongScanner necesita Windows de 64 bits.'
    }
    if ($build -lt 17763) {
        throw "COMPATIBILIDAD: hace falta Windows 10 versión 1809 (compilación 17763) o posterior; este equipo tiene la compilación $build."
    }
    Write-Log 'Compatibilidad: versión de Windows y arquitectura correctas.'
    if ($PSVersionTable.PSVersion.Major -lt 5) { Write-Warn 'COMPATIBILIDAD: PowerShell anterior a 5.0; puede haber fallos.' }

    $sys = Join-Path $env:SystemRoot 'System32'
    $vc = @('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll') | Where-Object { -not (Test-Path -LiteralPath (Join-Path $sys $_)) }
    if ($vc) {
        Write-Warn ("COMPATIBILIDAD: falta el Visual C++ Redistributable 2015-2022 (x64) ({0}). PyTorch y Qt fallarán con «DLL load failed». Instálalo desde https://aka.ms/vs/17/release/vc_redist.x64.exe" -f ($vc -join ', '))
    } else {
        Write-Log 'Compatibilidad: Visual C++ Redistributable presente.'
    }

    $d = $script:Dest
    if ($d.StartsWith('\\')) { Write-Warn 'COMPATIBILIDAD: la carpeta de destino es una ruta de red; los enlaces de uv y el rendimiento pueden fallar. Es mejor un disco local.' }
    if ($d -match 'OneDrive') { Write-Warn 'COMPATIBILIDAD: la carpeta de destino está dentro de OneDrive; la sincronización bloquea ficheros y ralentiza mucho. Es mejor una carpeta fuera de OneDrive.' }
    $long = 0
    try { $long = [int](Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled -ErrorAction Stop).LongPathsEnabled } catch { }
    if ($d.Length -gt 90 -and $long -ne 1) {
        Write-Warn ("COMPATIBILIDAD: la ruta de destino es larga ({0} caracteres) y las rutas largas de Windows no están activadas; PyTorch tiene ficheros con rutas muy largas y podría fallar. Usa una ruta más corta (p. ej. C:\SongScanner)." -f $d.Length)
    } else {
        Write-Log 'Compatibilidad: longitud de ruta aceptable.'
    }
    try {
        $root = [IO.Path]::GetPathRoot($d)
        if ($root -and -not $root.StartsWith('\\')) {
            $free = (New-Object System.IO.DriveInfo($root)).AvailableFreeSpace
            if ($free -lt 4GB) { throw ("COMPATIBILIDAD: solo quedan {0:N1} GB libres en {1}; hacen falta unos 10 GB." -f ($free / 1GB), $root) }
            if ($free -lt 10GB) { Write-Warn ("COMPATIBILIDAD: quedan {0:N1} GB libres en {1}; se recomiendan 10 GB." -f ($free / 1GB), $root) }
            else { Write-Log ('Compatibilidad: espacio libre suficiente ({0:N0} GB en {1}).' -f ($free / 1GB), $root) }
        }
    } catch {
        if ($_.Exception.Message -like 'COMPATIBILIDAD*') { throw }
    }
    if (-not (Test-Path -LiteralPath $script:Curl)) {
        Write-Warn 'COMPATIBILIDAD: este Windows no trae curl.exe; las descargas serán más lentas y sin paralelismo.'
    }
}

# --------------------------------------------------------------------------------------------- principal
try {
    if (-not $Desatendido) { try { $Host.UI.RawUI.WindowTitle = 'SongScanner - Instalador' } catch { } }
    $Src = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'SongScanner'
    foreach ($need in @('requirements.lock', 'installer\ffmpeg\windows\ffmpeg.exe', 'installer\ffmpeg\windows\LICENSE.txt')) {
        if (-not (Test-Path -LiteralPath (Join-Path $Src $need))) {
            throw "No se encuentra $Src\$need. Comprueba que la carpeta SongScanner acompaña al instalador (créalo con scripts\make_installer.py)."
        }
    }

    if (-not $Carpeta) {
        if ($Desatendido) { throw 'Falta el parámetro -Carpeta.' }
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Elige dónde crear la carpeta SongScanner'
        $dialog.ShowNewFolderButton = $true
        if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { Write-Host 'Instalación cancelada.'; exit 1 }
        $Carpeta = $dialog.SelectedPath
    }
    New-Item -ItemType Directory -Force -Path $Carpeta | Out-Null
    $parent = (Resolve-Path -LiteralPath $Carpeta).Path.TrimEnd('\')
    $script:Dest = Join-Path $parent 'SongScanner'
    $Dest = $script:Dest
    if ([IO.Path]::GetFullPath($Dest).TrimEnd('\') -eq [IO.Path]::GetFullPath($Src).TrimEnd('\')) {
        throw 'Elige otra carpeta: esa es la del propio instalador.'
    }
    $LogDir = Join-Path $Dest 'logs'
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    $script:LogFile = Join-Path $LogDir 'install.log'
    $Tmp = Join-Path $Dest '.instalador'
    $script:Tmp = $Tmp

    Write-Log '============================================================'
    Write-Log "Instalando SongScanner en: $Dest"
    Write-Log "Registro completo: $($script:LogFile)"

    # ---------------------------------------------------------------- PASO 1
    Start-Stage 1
    Remove-Tree $Tmp
    New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
    try {
        $probeFile = Join-Path $Tmp 'escritura.tmp'
        [IO.File]::WriteAllText($probeFile, 'x')
        Remove-Item -LiteralPath $probeFile -Force
    } catch {
        throw "COMPATIBILIDAD: no se puede escribir en $Dest (permisos, carpeta protegida o antivirus). Elige otra carpeta."
    }
    Test-Compat
    $env:UV_CACHE_DIR = Join-Path $Tmp 'cache'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $Tmp 'python'
    $env:UV_HTTP_TIMEOUT = '120'      # PyTorch pesa cientos de MB: el valor por defecto (30 s) falla con redes lentas
    $env:UV_NO_PROGRESS = '1'
    Set-Pct $StageWeight[1]

    # ---------------------------------------------------------------- PASO 2
    Start-Stage 2
    Write-Log "Descarga de uv $UvVersion (FFmpeg ya viene dentro del instalador)."
    Reset-Net
    Start-Download 'uv' $UvUrl (Join-Path $Tmp 'uv.zip')
    Wait-Download 'uv'
    Expand-Archive -LiteralPath (Join-Path $Tmp 'uv.zip') -DestinationPath $Tmp -Force
    $Uv = Join-Path $Tmp 'uv.exe'
    if (-not (Test-Path -LiteralPath $Uv)) { throw 'No se encuentra uv.exe después de extraer uv.zip.' }
    Write-Log 'uv listo.'

    # ---------------------------------------------------------------- PASO 3
    Start-Stage 3
    Write-Log "Python $PyVersion privado dentro de SongScanner; no modifica el Python del sistema."
    Invoke-Step "Instalación de Python $PyVersion" $Uv @('python', 'install', $PyVersion, '--no-bin', '--no-registry') { Set-Probe '' 0 } 150
    $real = Get-ChildItem -LiteralPath (Join-Path $Tmp 'python') -Directory -Filter "cpython-$PyVersion-*" |
        Where-Object { -not $_.LinkType } | Select-Object -First 1
    if (-not $real) { throw 'uv terminó, pero no se encontró la carpeta de Python 3.11.' }
    Remove-Tree (Join-Path $Dest 'python')
    Move-Item -LiteralPath $real.FullName -Destination (Join-Path $Dest 'python')
    $Py = Join-Path $Dest 'python\python.exe'
    $Pyw = Join-Path $Dest 'python\pythonw.exe'
    if (-not (Test-Path -LiteralPath $Py)) { throw "No se encuentra $Py" }
    Write-Log "Python $PyVersion instalado."

    # ---------------------------------------------------------------- PASO 4
    Start-Stage 4
    Write-Log 'PyTorch (CPU) y los paquetes de requirements.lock (versiones exactas): cientos de MB. uv descarga varios paquetes a la vez.'
    $Excludes = Join-Path $Src 'installer\install-excludes.txt'
    $Req = Join-Path $Src 'requirements.lock'
    $depArgs = @('pip', 'install', '--python', $Py, '--break-system-packages', '--torch-backend', 'cpu', '--excludes', $Excludes, '-r', $Req)
    Write-Log 'Calculando cuántos paquetes hay que instalar (para poder mostrar el % real)...'
    $script:DepTotal = 0
    Invoke-Step 'Cálculo de paquetes (simulación)' $Uv ($depArgs + '--dry-run') { Set-Probe '' 0 } 150 $true $true
    if ($script:LastExit -eq 0) {
        $script:DepTotal = @($script:ChildLines | Where-Object { $_ -match '^\s*\+\s+\S+' }).Count
        Write-Log "Se instalarán $($script:DepTotal) paquetes."
    } else {
        Write-Warn 'No se ha podido calcular la lista de paquetes (la instalación real dirá el motivo); no habrá % exacto en este paso.'
    }
    $script:DistBase = Get-DistCount
    $depProbe = {
        $arch = Get-CacheArchives
        $dist = (Get-DistCount) - $script:DistBase
        if ($dist -lt 0) { $dist = 0 }
        $total = $script:DepTotal
        if ($total -gt 0) {
            if ($arch -gt $total) { $arch = $total }
            if ($dist -gt $total) { $dist = $total }
            Set-StageFrac ([math]::Min(0.97, (0.85 * $arch + 0.15 * $dist) / $total))
            $extra = ('paquetes descargados {0}/{1} ({2:N0}%), instalados {3}/{1}' -f $arch, $total, (100 * $arch / $total), $dist)
        } else {
            $extra = "paquetes descargados $arch, instalados $dist"
        }
        Set-Probe $extra ([long]($arch + $dist))
    }
    Invoke-Step 'Dependencias de Python / PyTorch CPU' $Uv $depArgs $depProbe 180
    Set-StageFrac 1
    Invoke-Step 'Eliminación de pip (la app no podrá instalar nada más)' $Uv @('pip', 'uninstall', '--python', $Py, '--break-system-packages', 'pip') { Set-Probe '' 0 } 90

    # ---------------------------------------------------------------- PASO 5
    Start-Stage 5
    Write-Log 'FFmpeg LGPL (incluido en el instalador; versión fijada en installer\ffmpeg.lock.json).'
    $ffSrc = Join-Path $Src 'installer\ffmpeg\windows'
    $ffDest = Join-Path $Dest 'vendor\ffmpeg'
    Remove-Tree $ffDest
    New-Item -ItemType Directory -Force -Path $ffDest | Out-Null
    foreach ($f in @('ffmpeg.exe', 'LICENSE.txt')) {
        Copy-Item -LiteralPath (Join-Path $ffSrc $f) -Destination (Join-Path $ffDest $f) -Force
    }
    Write-Log 'FFmpeg instalado.'

    # ---------------------------------------------------------------- PASO 6
    Start-Stage 6
    Write-Log "Copia de la aplicación, optimización, licencias y lanzador (en paralelo; informa cada ${Tick}s)."
    Invoke-Step 'Preparación final de la aplicación' $Py @('-I', (Join-Path $Src 'installer\install_finish.py'), $Src, $Dest) { Set-Probe '' 0 } 180
    Set-StageFrac 1

    # ---------------------------------------------------------------- PASO 7
    Start-Stage 7
    Write-Log 'Comprobando que lo instalado arranca en ESTE equipo (importa PyTorch y Qt).'
    foreach ($required in @($Py, $Pyw, (Join-Path $Dest 'SongScanner.bat'), (Join-Path $Dest '.songscanner-installed'), (Join-Path $ffDest 'ffmpeg.exe'))) {
        if (-not (Test-Path -LiteralPath $required)) { throw "Falta un archivo final obligatorio: $required" }
    }
    $smoke = Join-Path $Tmp 'prueba.py'
    $smokeCode = @(
        'import importlib.util, sys',
        'bad = []',
        'for module in ("torch", "PySide6", "numpy"):',
        '    if importlib.util.find_spec(module) is None:',
        '        print(module + ": no instalado (se omite)")',
        '        continue',
        '    try:',
        '        __import__(module)',
        '        print(module + ": OK")',
        '    except BaseException as exc:',
        '        print("FALLO al importar " + module + ": " + type(exc).__name__ + ": " + str(exc))',
        '        bad.append(module)',
        'sys.exit(1 if bad else 0)'
    )
    [IO.File]::WriteAllLines($smoke, $smokeCode, (New-Object System.Text.UTF8Encoding($false)))
    $env:QT_QPA_PLATFORM = 'offscreen'
    Invoke-Step 'Prueba de arranque (import de torch, PySide6, numpy)' $Py @('-I', $smoke) { Set-Probe '' 0 } 180 $false $true
    Remove-Item Env:\QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    if ($script:LastExit -ne 0) {
        $code = $script:LastExit
        $text = ($script:ChildLines -join "`n")
        Write-Warn 'COMPATIBILIDAD: la instalación está completa, pero SongScanner puede NO arrancar en este equipo.'
        if ($text -match 'DLL load failed|WinError 126|WinError 127|c10\.dll|shm\.dll' -or $code -eq -1073741515 -or $code -eq -1073741701) {
            Write-Warn 'Falta el Visual C++ Redistributable 2015-2022 (x64) o hay una DLL incompatible. Instálalo desde https://aka.ms/vs/17/release/vc_redist.x64.exe y vuelve a probar.'
        }
        if ($code -eq -1073741795 -or $text -match 'illegal instruction') {
            Write-Warn '«Instrucción ilegal»: la CPU no soporta un juego de instrucciones que usa una biblioteca (p. ej. AVX2).'
        }
        if ($text -match 'paging file|MemoryError|memoria virtual') {
            Write-Warn 'Memoria virtual insuficiente: aumenta el archivo de paginación de Windows o libera memoria.'
        }
    }

    Write-Log 'Limpiando archivos temporales...'
    Remove-Tree $Tmp
    if (Test-Path -LiteralPath $Tmp) { Write-Warn "No se han podido borrar los temporales ($Tmp). La instalación es válida; puedes borrar esa carpeta a mano." }
    Set-Pct 100
    Write-Log '============================================================'
    Write-Log ("SongScanner instalado en {0} (duración total: {1:hh\:mm\:ss})" -f $Dest, ((Get-Date) - $script:T0))
    Write-Log 'Para abrirlo: SongScanner.bat  ·  Para desinstalarlo: Opciones > Componentes, o borra esa carpeta.'
    if ($script:Warnings.Count -gt 0) {
        Write-Log ("Avisos durante la instalación ({0}):" -f $script:Warnings.Count)
        foreach ($w in $script:Warnings) { Write-Log "  - $w" }
    }
    Write-Log "Registro completo: $($script:LogFile)"
    if (-not $Desatendido) { Read-Host 'Instalación terminada. Pulsa Enter para cerrar' }
    exit 0
}
catch {
    $msg = $_.Exception.Message
    Write-Log ("La instalación NO se ha completado en el paso {0}/7 ({1}): {2}" -f $script:Stage, $StageNames[$script:Stage], $msg) 'ERROR'
    try { Write-FileLog ($_.ScriptStackTrace) } catch { }
    foreach ($k in @($script:Bg.Keys)) {
        try { if ($script:Bg[$k].Proc -and -not $script:Bg[$k].Proc.HasExited) { $script:Bg[$k].Proc.Kill() } } catch { }
    }
    if ($script:LogFile) { Write-Log "Registro completo: $($script:LogFile). Los temporales se conservan en $($script:Tmp) para diagnosticar." 'ERROR' }
    if (-not $Desatendido) { Read-Host 'Pulsa Enter para cerrar' }
    exit 1
}
