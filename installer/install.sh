#!/usr/bin/env bash
# Instalador de SongScanner para Linux (x86_64).   Uso: ./install.sh [carpeta]
# Crea <carpeta>/SongScanner con su propio Python 3.11, las dependencias (PyTorch solo CPU), FFmpeg LGPL
# y todas las licencias. No escribe nada fuera de esa carpeta (salvo los paquetes del sistema con apt).
#
# Todas las versiones están fijadas (VERSIONES.md); FFmpeg va DENTRO del instalador en vez de descargarse.
# Novedades: la descarga de uv y apt van EN PARALELO con la instalación de Python y las dependencias;
# cada 10 s como máximo se muestra el % total, lo que falta y si algo parece parado; y se avisa de los problemas
# de compatibilidad (glibc, disco, noexec, bibliotecas, red...). Registro completo en SongScanner/logs/install.log.
set -Eeuo pipefail

UV_VERSION="0.13.8"
UV_URL="https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz"
# Versiones FIJAS (nada de «latest»); lista completa y cómo actualizarlas: VERSIONES.md
PY_VERSION="3.11.18"    # la que trae uv 0.13.8; los paquetes de requirements.lock están resueltos para 3.11
# FFmpeg NO se descarga: va dentro del instalador (SongScanner/installer/ffmpeg/linux), en la versión fijada en
# installer/ffmpeg.lock.json. BtbN borra sus compilaciones antiguas y una URL fija acaba dando 404.
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/SongScanner"
TICK="${SONGSCANNER_TICK:-10}"          # segundos entre informes de avance
STALL="${SONGSCANNER_STALL:-120}"       # segundos sin actividad medible antes de avisar

# Pesos de cada paso en el % total (suman 100)
STAGE_NAMES=("" "Comprobaciones" "Descargas iniciales" "Python 3.11" "Dependencias de Python" "FFmpeg" "Preparación final" "Verificación")
STAGE_W=(0 3 4 9 50 4 26 4)
STAGE=0; PCT=0; BASE=0; T0=$SECONDS
LOG=""; LOG_DIR=""; TMP=""; DEST=""; STATE=""
WARNINGS=()
PROCESS_ID=0; LAST_RC=0
PROBE_TEXT=""; PROBE_SIG=0
declare -A BG_PID BG_FILE BG_TOTAL BG_LOG BG_DESC BG_RC

# ----------------------------------------------------------------------------------------------- mensajes
stamp() { local s=$((SECONDS - T0)); printf '%02d:%02d:%02d' $((s/3600)) $((s%3600/60)) $((s%60)); }
emit() {  # emit <etiqueta> <texto>
    local line; line="$(printf '[%3d%%] [%s] %s%s' "$PCT" "$(stamp)" "$1" "$2")"
    printf '%s\n' "$line"
    if [[ -n "$LOG" ]]; then printf '[%s] %s\n' "$(date '+%F %T')" "$line" >>"$LOG"; fi
}
log()  { emit "" "$*"; }
warn() { WARNINGS+=("$*"); emit "AVISO: " "$*"; }
err()  { emit "ERROR: " "$*"; }
fail() { err "$*"; err "La instalación NO se ha completado. Registro: ${LOG:-(sin crear)}"; exit 1; }
set_pct() { local p=$1; (( p > 100 )) && p=100; (( p > PCT )) && PCT=$p; return 0; }
begin_stage() {
    STAGE=$1; BASE=0
    local i; for ((i=1; i<STAGE; i++)); do BASE=$((BASE + STAGE_W[i])); done
    set_pct "$BASE"
    log "PASO ${STAGE}/7 - ${STAGE_NAMES[$STAGE]} (faltan $((100 - PCT))%)"
    [[ -n "${2:-}" ]] && log "$2" || true
}
stage_frac() { set_pct $((BASE + STAGE_W[STAGE] * $1 / 100)); }   # $1 = 0..100

on_error() {
    local code=$? line=$1 cmd=$2
    err "Fallo inesperado (código $code) en el paso ${STAGE}/7 «${STAGE_NAMES[$STAGE]}», línea $line: $cmd"
    err "Se conservan los temporales para diagnosticar: ${TMP:-?}   Registro: ${LOG:-?}"
    exit "$code"
}
trap 'on_error $LINENO "$BASH_COMMAND"' ERR

# ----------------------------------------------------------------------------------------------- medidas
net_bytes() { awk -F'[: ]+' 'NR>2 && $2!="lo" {s+=$3} END{printf "%d", s}' /proc/net/dev 2>/dev/null || echo 0; }
NET_BASE=0; NET_PREV=0; NET_PREV_T=$SECONDS
reset_net() { NET_BASE=$(net_bytes); NET_PREV=$NET_BASE; NET_PREV_T=$SECONDS; }
file_size() { stat -c %s "$1" 2>/dev/null || echo 0; }
dist_count() { { find "$DEST/python/lib" -maxdepth 4 -type d -name '*.dist-info' -path '*site-packages*' 2>/dev/null || true; } | wc -l; }
cache_archives() { { find "$UV_CACHE_DIR"/archive-v* -mindepth 1 -maxdepth 1 -type d 2>/dev/null || true; } | wc -l; }
bg_bytes() { local k t=0; for k in "${!BG_PID[@]}"; do t=$((t + $(file_size "${BG_FILE[$k]}"))); done; echo "$t"; }

bg_text() {   # estado de lo que sigue descargándose/instalándose en segundo plano
    local k parts=() size
    for k in "${!BG_PID[@]}"; do
        [[ -n "${BG_RC[$k]:-}" ]] && continue
        if [[ -n "${BG_FILE[$k]}" ]]; then
            size=$(file_size "${BG_FILE[$k]}")
            if (( ${BG_TOTAL[$k]:-0} > 0 )); then
                parts+=("$(printf '%s: %d/%d MB (%d%%)' "$k" $((size>>20)) $((BG_TOTAL[$k]>>20)) $((size*100/BG_TOTAL[$k])))")
            else
                parts+=("$(printf '%s: %d MB' "$k" $((size>>20)))")
            fi
        else
            parts+=("${k}: en curso")
        fi
    done
    local IFS='|'; echo "${parts[*]}" | sed 's/|/ | /g'
}

# set_probe <texto extra> <señal numérica que cambia cuando hay progreso>
set_probe() {
    local net now dt speed=0 mb parts="$1"
    net=$(net_bytes); now=$SECONDS; dt=$((now - NET_PREV_T)); (( dt < 1 )) && dt=1
    (( net >= NET_PREV )) && speed=$(( (net - NET_PREV) / dt / 1048576 ))
    mb=$(( (net - NET_BASE) / 1048576 )); (( mb < 0 )) && mb=0
    NET_PREV=$net; NET_PREV_T=$now
    parts="${parts:+$parts | }red recibida: ${mb} MB (${speed} MB/s)"
    local bg; bg="$(bg_text)"; [[ -n "$bg" ]] && parts="$parts | $bg"
    PROBE_TEXT="$parts"
    PROBE_SIG=$(( ${2:-0} + mb + $(bg_bytes) / 1048576 ))
}
probe_none() { set_probe "" 0; }

# ----------------------------------------------------------------------------------------------- ejecución
# wait_loop <pid> <descripción> <función-sonda> <segundos-sin-actividad> : espera con informe cada TICK s.
wait_loop() {
    local pid=$1 desc=$2 probe=$3 stall=$4
    local start=$SECONDS next=$((SECONDS + TICK)) lastsig=-1 lastchange=$SECONDS lastwarn=0 sig idle
    while kill -0 "$pid" 2>/dev/null; do
        sleep 1
        if (( SECONDS >= next )); then
            next=$((SECONDS + TICK))
            "$probe"
            sig="$PROBE_SIG"
            [[ -f "$STATE/lastout" ]] && sig="$sig$(cat "$STATE/lastout" 2>/dev/null)"
            if [[ "$sig" != "$lastsig" ]]; then lastsig="$sig"; lastchange=$SECONDS; fi
            [[ -f "$STATE/final_pct" ]] && stage_frac "$(cat "$STATE/final_pct")"
            idle=$((SECONDS - lastchange))
            log "${desc}: en curso (faltan $((100 - PCT))%) | $((SECONDS - start))s | ${PROBE_TEXT}"
            if (( idle >= stall && idle - lastwarn >= 60 )); then
                lastwarn=$idle
                warn "${desc}: sin actividad medible desde hace ${idle}s (ni red, ni ficheros, ni salida). El proceso sigue vivo; puede ser la red, el disco o un bloqueo. No se cancela solo."
            fi
        fi
    done
}

# run_fg <descripción> <sonda> <stall> comando... : ejecuta, muestra su salida en directo y deja el código en LAST_RC.
run_fg() {
    local desc=$1 probe=$2 stall=$3; shift 3
    local out="$LOG_DIR/paso-$((++PROCESS_ID)).log" rc="$STATE/rc.$PROCESS_ID"
    : >"$out"; rm -f "$STATE/lastout" "$STATE/final_pct" "$rc"
    log "Iniciando: $desc"
    reset_net
    (
        set +e; trap - ERR
        "$@" 2>&1; echo $? >"$rc"
    ) | while IFS= read -r line; do
        printf '%s\n' "$line" >>"$out"
        date +%s >"$STATE/lastout"
        if [[ "$line" =~ \[Paso\ final\ +([0-9]+)% ]]; then echo "${BASH_REMATCH[1]}" >"$STATE/final_pct"; fi
        printf '          %s\n' "${line:0:220}"
        [[ -n "$LOG" ]] && printf '          %s\n' "$line" >>"$LOG"
    done &
    local reader=$!
    wait_loop "$reader" "$desc" "$probe" "$stall"
    wait "$reader" 2>/dev/null || true
    LAST_RC=$(cat "$rc" 2>/dev/null || echo 1)
    if (( LAST_RC == 0 )); then log "Terminado: $desc"; else err "$desc terminó con código $LAST_RC. Últimas líneas:"; tail -n 25 "$out" | sed 's/^/          /'; fi
    return 0
}
require() {   # require <explicación si falla>  (usa LAST_RC)
    (( LAST_RC == 0 )) || { [[ -n "${1:-}" ]] && explain "$1"; fail "Ha fallado un paso necesario. Revisa los mensajes anteriores."; }
}
explain() { err "Posible causa de compatibilidad / entorno: $1"; }

# Descargas en segundo plano
bg_download() {  # bg_download <nombre> <url> <fichero>
    local name=$1 url=$2 file=$3 total=0
    total=$(curl -sIL --max-time 20 "$url" 2>/dev/null | tr -d '\r' | awk 'tolower($1)=="content-length:"{n=$2} END{print n+0}') || total=0
    BG_FILE[$name]=$file; BG_TOTAL[$name]=$total; BG_DESC[$name]="descarga de $name";
    BG_LOG[$name]="$LOG_DIR/descarga-$name.log"
    ( set +e; trap - ERR
      curl -fL --retry 3 --retry-delay 2 --connect-timeout 30 -sS -o "$file" "$url" 2>"${BG_LOG[$name]}"
      echo $? >"$STATE/bg.$name.rc" ) &
    BG_PID[$name]=$!
    log "En segundo plano: descarga de $name ($((total>>20)) MB) desde $url"
}
bg_start_cmd() {  # bg_start_cmd <nombre> <descripción> comando...
    local name=$1 desc=$2; shift 2
    BG_FILE[$name]=""; BG_TOTAL[$name]=0; BG_DESC[$name]="$desc"; BG_LOG[$name]="$LOG_DIR/bg-$name.log"
    ( set +e; trap - ERR; "$@" >"${BG_LOG[$name]}" 2>&1; echo $? >"$STATE/bg.$name.rc" ) &
    BG_PID[$name]=$!
    log "En segundo plano: $desc"
}
bg_wait() {  # bg_wait <nombre> : espera con informe y comprueba el resultado
    local name=$1
    if [[ -z "${BG_PID[$name]:-}" ]]; then return 0; fi
    if [[ -z "${BG_RC[$name]:-}" ]]; then
        wait_loop "${BG_PID[$name]}" "Esperando: ${BG_DESC[$name]}" probe_none "$STALL"
        wait "${BG_PID[$name]}" 2>/dev/null || true
        BG_RC[$name]=$(cat "$STATE/bg.$name.rc" 2>/dev/null || echo 1)
    fi
    if [[ "${BG_RC[$name]}" != "0" ]]; then
        err "${BG_DESC[$name]} ha fallado (código ${BG_RC[$name]}). Últimas líneas:"
        tail -n 15 "${BG_LOG[$name]}" 2>/dev/null | sed 's/^/          /'
        case "${BG_RC[$name]}" in
            6)  explain "no se resuelve el nombre del servidor (DNS/sin Internet)." ;;
            7|28) explain "no se puede conectar con el servidor (cortafuegos, proxy o red caída)." ;;
            35|60) explain "fallo TLS/certificados (proxy corporativo, reloj del sistema desajustado o certificados antiguos)." ;;
            23) explain "no se puede escribir en disco (¿disco lleno o sin permisos?)." ;;
        esac
        fail "${BG_DESC[$name]} ha fallado."
    fi
    log "Terminado: ${BG_DESC[$name]}"
    return 0
}

# ----------------------------------------------------------------------------------------------- arranque
if [[ "$(uname -m)" != "x86_64" ]]; then
    echo "ERROR: SongScanner solo está disponible para Linux x86_64 (este equipo es $(uname -m))." >&2; exit 1
fi
for need in requirements.lock installer/ffmpeg/linux/ffmpeg installer/ffmpeg/linux/LICENSE.txt; do
    if [[ ! -f "$SRC/$need" ]]; then
        echo "ERROR: no se encuentra $SRC/$need. Comprueba que SongScanner/ acompaña al instalador (créalo con scripts/make_installer.py)." >&2; exit 1
    fi
done

parent="${1:-}"
if [[ -z "$parent" ]]; then
    read -r -p "¿Dónde creo la carpeta SongScanner? [$HOME]: " parent
    parent="${parent:-$HOME}"
fi
mkdir -p -- "$parent" 2>/dev/null || { echo "ERROR: no se puede crear $parent (¿permisos?)." >&2; exit 1; }
DEST="$(cd "$parent" && pwd)/SongScanner"
[[ "$DEST" != "$SRC" ]] || { echo "Elige otra carpeta: esa es la del propio instalador."; exit 1; }
LOG_DIR="$DEST/logs"; mkdir -p "$LOG_DIR" || { echo "ERROR: no se puede escribir en $DEST." >&2; exit 1; }
LOG="$LOG_DIR/install.log"
TMP="$DEST/.instalador"
STATE="$(mktemp -d "${TMPDIR:-/tmp}/songscanner-state.XXXXXX")"
trap 'rm -rf "$STATE"' EXIT
log "============================================================"
log "Instalando SongScanner en: $DEST"
log "Registro completo: $LOG"

# ============================================================================================ PASO 1
begin_stage 1
log "Sistema: $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}") | kernel $(uname -r) | $(uname -m)"
glibc="$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}')"
if [[ -n "$glibc" ]]; then
    if [[ "$(printf '%s\n2.28\n' "$glibc" | sort -V | head -n1)" != "2.28" ]]; then
        warn "COMPATIBILIDAD: glibc $glibc es anterior a 2.28; las ruedas de PyTorch/PySide6 pueden no instalarse o no arrancar. Usa una distribución más reciente (Ubuntu 20.04+, Debian 10+)."
    else
        log "Compatibilidad: glibc $glibc correcta (>= 2.28)."
    fi
else
    warn "COMPATIBILIDAD: no se ha podido comprobar la versión de glibc (¿distribución con musl, p. ej. Alpine?). SongScanner necesita glibc."
fi
avail_kb="$(df -Pk "$DEST" 2>/dev/null | awk 'NR==2{print $4}')"
if [[ -n "$avail_kb" ]]; then
    if (( avail_kb < 4*1024*1024 )); then fail "COMPATIBILIDAD: solo quedan $((avail_kb/1024)) MB libres en el disco de destino; hacen falta unos 10 GB."
    elif (( avail_kb < 10*1024*1024 )); then warn "COMPATIBILIDAD: quedan $((avail_kb/1024)) MB libres en el disco de destino; se recomiendan 10 GB."
    else log "Compatibilidad: espacio libre suficiente ($((avail_kb/1048576)) GB)."; fi
fi
rm -rf -- "$TMP"; mkdir -p "$TMP"
printf '#!/bin/sh\nexit 0\n' >"$TMP/prueba-exec.sh"; chmod +x "$TMP/prueba-exec.sh"
"$TMP/prueba-exec.sh" 2>/dev/null || fail "COMPATIBILIDAD: no se pueden ejecutar programas desde $DEST (¿partición montada con «noexec»?). Elige otra carpeta."
rm -f "$TMP/prueba-exec.sh"
log "Compatibilidad: se pueden ejecutar programas desde la carpeta de destino."

LIBS="$(ldconfig -p 2>/dev/null || /sbin/ldconfig -p 2>/dev/null || true)"
missing=()
command -v curl >/dev/null 2>&1 || missing+=(curl)
command -v xz   >/dev/null 2>&1 || missing+=(xz-utils)
command -v tar  >/dev/null 2>&1 || missing+=(tar)
for pair in libxcb-cursor.so.0:libxcb-cursor0 libxkbcommon-x11.so.0:libxkbcommon-x11-0 \
            libxcb-icccm.so.4:libxcb-icccm4 libxcb-image.so.0:libxcb-image0 libxcb-keysyms.so.1:libxcb-keysyms1 \
            libxcb-randr.so.0:libxcb-randr0 libxcb-render-util.so.0:libxcb-render-util0 \
            libxcb-shape.so.0:libxcb-shape0 libEGL.so.1:libegl1 libGL.so.1:libgl1 \
            libfontconfig.so.1:libfontconfig1 libdbus-1.so.3:libdbus-1-3 libpulse.so.0:libpulse0; do
    grep -q "${pair%%:*}" <<<"$LIBS" || missing+=("${pair##*:}")
done
if ! grep -q 'libfluidsynth.so.' <<<"$LIBS"; then
    if command -v apt-cache >/dev/null 2>&1 && apt-cache policy libfluidsynth3 2>/dev/null | grep -q 'Candidate: [0-9]'; then
        missing+=(libfluidsynth3)
    else
        missing+=(libfluidsynth2)
    fi
fi
SUDO=""
APT_NEEDED=0
if (( ${#missing[@]} > 0 )); then
    warn "Faltan paquetes del sistema: ${missing[*]}"
    if command -v apt-get >/dev/null 2>&1; then
        APT_NEEDED=1
        if (( EUID != 0 )); then
            command -v sudo >/dev/null 2>&1 || fail "COMPATIBILIDAD: hacen falta permisos de administrador para instalar ${missing[*]} y no hay «sudo». Ejecútalo como root o instálalos a mano."
            log "Se necesita sudo para instalar los paquetes del sistema (puede pedirte la contraseña ahora)."
            sudo -v || fail "No se han podido obtener permisos de administrador (sudo)."
            SUDO="sudo"
        fi
    else
        warn "COMPATIBILIDAD: este sistema no usa apt. Instala con tu gestor de paquetes: ${missing[*]}. Sin ellos la aplicación no arrancará."
        for m in "${missing[@]}"; do
            case "$m" in curl|xz-utils|tar) fail "Falta «$m», imprescindible para instalar. Instálalo y vuelve a ejecutar.";; esac
        done
    fi
else
    log "Compatibilidad: todas las bibliotecas del sistema (Qt, FluidSynth...) están presentes."
fi
export DEBIAN_FRONTEND=noninteractive
# curl/tar/xz son necesarios ya: si faltan, apt va primero y en primer plano
if (( APT_NEEDED )); then
    for m in "${missing[@]}"; do
        if [[ "$m" == curl || "$m" == tar || "$m" == xz-utils ]]; then
            log "Faltan herramientas básicas: se instalan antes de seguir."
            $SUDO apt-get update >>"$LOG_DIR/apt.log" 2>&1 || warn "apt-get update ha fallado (se intenta instalar igualmente)."
            $SUDO apt-get install -y "${missing[@]}" >>"$LOG_DIR/apt.log" 2>&1 || fail "No se han podido instalar ${missing[*]} con apt. Mira $LOG_DIR/apt.log"
            APT_NEEDED=0; break
        fi
    done
fi
if curl -sI --max-time 15 -o /dev/null https://github.com 2>/dev/null; then
    log "Compatibilidad: hay conexión con github.com."
else
    warn "COMPATIBILIDAD: no hay respuesta de github.com (sin Internet, cortafuegos o proxy). Si usas proxy exporta https_proxy antes de ejecutar. Las descargas probablemente fallarán."
fi
export UV_CACHE_DIR="$TMP/cache" UV_PYTHON_INSTALL_DIR="$TMP/python"
export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-120}"      # PyTorch pesa cientos de MB: el valor por defecto (30 s) falla con redes lentas
export UV_NO_PROGRESS=1
set_pct $((STAGE_W[1]))

# ============================================================================================ PASO 2
begin_stage 2 "Se descarga uv (FFmpeg ya viene dentro del instalador); además se instalan en segundo plano los paquetes del sistema que falten."
bg_download uv     "$UV_URL"     "$TMP/uv.tar.gz"
if (( APT_NEEDED )); then
    bg_start_cmd apt "instalación de paquetes del sistema (${missing[*]})" \
        bash -c "$SUDO apt-get update || echo 'AVISO: apt-get update ha fallado'; $SUDO apt-get install -y ${missing[*]}"
fi
reset_net
bg_wait uv
tar -xzf "$TMP/uv.tar.gz" -C "$TMP" --strip-components=1 || { explain "uv.tar.gz corrupto o incompleto."; fail "No se ha podido extraer uv."; }
UV="$TMP/uv"
[[ -x "$UV" ]] || fail "No se encuentra el ejecutable uv después de extraerlo."
"$UV" --version >/dev/null 2>&1 || { explain "el ejecutable uv no arranca en este sistema (arquitectura o glibc incompatibles)."; fail "uv no se puede ejecutar."; }
log "uv listo ($("$UV" --version))."

# ============================================================================================ PASO 3
begin_stage 3 "Python 3.11 privado dentro de SongScanner; no modifica el Python del sistema."
run_fg "Instalación de Python $PY_VERSION" probe_none "$STALL" "$UV" python install "$PY_VERSION" --no-bin
require "no se pudo descargar/instalar Python 3.11 (red o disco)."
PYTHON_DIR="$(find "$TMP/python" -mindepth 1 -maxdepth 1 -type d -name "cpython-$PY_VERSION-*" -print -quit 2>/dev/null || true)"
[[ -n "$PYTHON_DIR" && -d "$PYTHON_DIR" ]] || fail "uv terminó, pero no se encontró la carpeta de Python 3.11."
rm -rf "$DEST/python"
mv "$PYTHON_DIR" "$DEST/python"
PY="$DEST/python/bin/python3"
[[ -x "$PY" ]] || fail "No se encuentra $PY"
"$PY" -c 'import sys; print("Python", sys.version.split()[0])' >/dev/null 2>&1 || { explain "el intérprete descargado no arranca (glibc o arquitectura incompatibles)."; fail "El Python instalado no se puede ejecutar."; }
log "Python listo: $("$PY" -c 'import sys; print(sys.version.split()[0])')"

# ============================================================================================ PASO 4
begin_stage 4 "PyTorch (CPU) y los paquetes de requirements.lock (versiones exactas): cientos de MB. uv descarga varios paquetes a la vez."
DEP_ARGS=(--python "$PY" --break-system-packages --torch-backend cpu --excludes "$SRC/installer/install-excludes.txt" -r "$SRC/requirements.lock")
log "Calculando cuántos paquetes hay que instalar (para poder mostrar el % real)..."
DEP_TOTAL=0
dry="$LOG_DIR/dependencias-dryrun.log"
if "$UV" pip install --dry-run "${DEP_ARGS[@]}" >"$dry" 2>&1; then
    DEP_TOTAL=$(grep -cE '^ \+ ' "$dry" || true)
    log "Se instalarán $DEP_TOTAL paquetes."
else
    warn "No se ha podido calcular la lista de paquetes (la instalación real dirá el motivo); no habrá % exacto en este paso."
    tail -n 5 "$dry" | sed 's/^/          /'
fi
DIST_BASE=$(dist_count)
probe_deps() {
    local arch dist f=0 extra
    arch=$(cache_archives); dist=$(( $(dist_count) - DIST_BASE )); (( dist < 0 )) && dist=0
    if (( DEP_TOTAL > 0 )); then
        (( arch > DEP_TOTAL )) && arch=$DEP_TOTAL; (( dist > DEP_TOTAL )) && dist=$DEP_TOTAL
        f=$(( (85 * arch + 15 * dist) / DEP_TOTAL )); (( f > 97 )) && f=97
        stage_frac "$f"
        extra="paquetes descargados ${arch}/${DEP_TOTAL} ($((arch * 100 / DEP_TOTAL))%), instalados ${dist}/${DEP_TOTAL}"
    else
        extra="paquetes descargados ${arch}, instalados ${dist}"
    fi
    set_probe "$extra" $((arch + dist))
}
run_fg "Dependencias de Python / PyTorch CPU" probe_deps 180 "$UV" pip install "${DEP_ARGS[@]}"
if (( LAST_RC != 0 )); then
    explain "fallo de red/disco, o un paquete sin versión compatible con este sistema (mira las últimas líneas de arriba y $LOG_DIR/paso-$PROCESS_ID.log)."
    fail "No se han podido instalar las dependencias."
fi
stage_frac 100
run_fg "Eliminación de pip (la app no podrá instalar nada más)" probe_none 90 "$UV" pip uninstall --python "$PY" --break-system-packages pip
require ""

# ============================================================================================ PASO 5
begin_stage 5 "FFmpeg LGPL (incluido en el instalador; versión fijada en installer/ffmpeg.lock.json) y paquetes del sistema."
if [[ -n "${BG_PID[apt]:-}" ]]; then bg_wait apt || true; fi
rm -rf "$DEST/vendor/ffmpeg"
mkdir -p "$DEST/vendor/ffmpeg"
cp "$SRC/installer/ffmpeg/linux/ffmpeg" "$SRC/installer/ffmpeg/linux/LICENSE.txt" "$DEST/vendor/ffmpeg/" \
    || fail "No se ha podido copiar FFmpeg (¿disco lleno o sin permisos?)."
chmod +x "$DEST/vendor/ffmpeg/ffmpeg"
"$DEST/vendor/ffmpeg/ffmpeg" -version >/dev/null 2>&1 || warn "COMPATIBILIDAD: ffmpeg no se puede ejecutar en este sistema (¿falta alguna biblioteca o glibc antigua?)."
log "FFmpeg instalado."

# ============================================================================================ PASO 6
begin_stage 6 "Copia de la aplicación, optimización, licencias y lanzador (en paralelo; informa cada ${TICK}s)."
run_fg "Preparación final de la aplicación" probe_none 180 "$PY" -I "$SRC/installer/install_finish.py" "$SRC" "$DEST"
require "falló la preparación final (licencias, FFmpeg no permitido, ficheros del instalador incompletos...)."
stage_frac 100

# ============================================================================================ PASO 7
begin_stage 7 "Comprobando que lo instalado arranca en ESTE sistema (importa PyTorch y Qt)."
for required in "$DEST/python/bin/python3" "$DEST/SongScanner.sh" "$DEST/.songscanner-installed" "$DEST/vendor/ffmpeg/ffmpeg"; do
    [[ -e "$required" ]] || fail "Falta un archivo final obligatorio: $required"
done
cat >"$TMP/prueba.py" <<'PYEOF'
import importlib.util, sys
bad = []
for module in ("torch", "PySide6", "numpy"):
    if importlib.util.find_spec(module) is None:
        print(f"{module}: no instalado (se omite)")
        continue
    try:
        __import__(module)
        print(f"{module}: OK")
    except BaseException as exc:
        print(f"FALLO al importar {module}: {type(exc).__name__}: {exc}")
        bad.append(module)
sys.exit(1 if bad else 0)
PYEOF
QT_QPA_PLATFORM=offscreen run_fg "Prueba de arranque (import de torch, PySide6, numpy)" probe_none 180 "$PY" -I "$TMP/prueba.py"
if (( LAST_RC != 0 )); then
    out="$LOG_DIR/paso-$PROCESS_ID.log"
    warn "COMPATIBILIDAD: la instalación está completa, pero SongScanner puede NO arrancar en este equipo."
    if grep -qiE 'libxcb|libGL|libEGL|libfontconfig|libdbus|libxkbcommon|libpulse|Qt.*platform plugin' "$out" 2>/dev/null; then
        warn "Falta alguna biblioteca gráfica del sistema (Qt). Instala: sudo apt-get install -y libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1 libfontconfig1 libdbus-1-3"
    fi
    if (( LAST_RC == 132 )) || grep -qiE 'illegal instruction' "$out" 2>/dev/null; then
        warn "«Instrucción ilegal»: la CPU no soporta algún juego de instrucciones que usa una biblioteca (p. ej. AVX)."
    fi
    if grep -qiE 'GLIBC_|version .GLIBC' "$out" 2>/dev/null; then
        warn "Una biblioteca necesita una glibc más nueva que la de este sistema."
    fi
fi
rm -rf -- "$TMP"
set_pct 100
log "============================================================"
log "SongScanner instalado en $DEST (duración total: $(stamp))"
log "Para abrirlo: $DEST/SongScanner.sh   ·   Para desinstalarlo: borra esa carpeta."
if (( ${#WARNINGS[@]} > 0 )); then
    log "Avisos durante la instalación (${#WARNINGS[@]}):"
    for w in "${WARNINGS[@]}"; do log "  - $w"; done
fi
log "Registro completo: $LOG"
