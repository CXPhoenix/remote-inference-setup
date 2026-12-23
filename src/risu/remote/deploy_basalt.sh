#!/usr/bin/env bash
# RISU：在 Remote Host 上部署 Basalt（https://github.com/jesdga95/basalt）。
# 用法：deploy_basalt.sh [deploy|switch|status|verify|restart|stop]
# 設定一律由環境變數傳入；留白代表沿用已保存的設定。
#   MODEL_SOURCE=local        LOCAL_MODEL_PATH=/abs/model.basalt
#   MODEL_SOURCE=huggingface  MODEL_REPO=owner/repo  MODEL_FILE=name.basalt  [HF_REVISION=main]
#   MODEL_NAME（API 的模型名稱） CTX_SIZE（max-context）
#   PUBLIC_PORT（Gateway，預設 18081） PRIVATE_PORT（Basalt，只綁 loopback，預設 18080）
#   BASALT_HOME（已安裝的 Basalt 資料夾；留白則尋找，找不到就下載釘住版本的官方 release）
#   RISU_*_SECONDS（時間限制，見下方）；診斷用的 limits 動作只印出這些秒數
# Gateway 是 Caddy：它完整比對 Bearer Key、限制方法與路徑，再轉給只綁 loopback 的 Basalt。
# v0.1.0 只支援 x86_64。
set +x
set -Eeuo pipefail
umask 077
# 持有 API Key、Key 檔內容或遮蔽前文字的變數不匯出，腳本啟動的程式拿不到它們的值；
# 主機的環境可能匯出同名的變數，或以 SHELLOPTS 開啟 allexport。
set +a
export -n API_KEY HIDDEN content line key out before reply BASH_REMATCH

ACTION="${1:-deploy}"
APP=/workspace/basalt-llm
CONFIG="$APP/basalt_config.json"
SAVED="$APP/risu.env"
KEY="$APP/secrets/api-key.txt"
ENGINE_KEY="$APP/secrets/engine-api-key.txt"   # Basalt 讀的副本：去掉頭尾空白的 Key，每次啟動重寫，stop 移除
PIDFILE="$APP/run/basalt.pid"
LOG="$APP/logs/basalt.log"
CADDYFILE="$APP/caddy/Caddyfile"
CADDY_PIDFILE="$APP/run/caddy.pid"
CADDY_LOG="$APP/logs/caddy.log"

# ---------- 含有外部值的訊息 ----------
# 逐一列出字元，不用範圍：範圍的意思隨主機的 locale 改變。
KEY_CHARS='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-'
HIDDEN=()   # 不可出現在輸出裡的值，由 load_key 填入

# 移除跳脫序列、控制字元（換行、CR、tab 除外）、看不見的格式字元，以及 RISU 產生的 Key 格式。
clean_text() {
  tr -d '\000' | LC_ALL=C sed -E '
    s/[\x01-\x06\x08\x0b\x0c\x0e-\x1a\x1c-\x1f\x7f]//g
    s/\xc2\x9b/\x1b[/g; s/\xc2\x9d/\x1b]/g; s/\xc2\x9c/\x1b\\/g; s/\xc2[\x90\x98\x9e\x9f]/\x1bP/g
    s/\x1b\[[0-?]*[ -\/]*[@-~]?//g
    s/\x1b\][^\x07\x1b]*(\x07|\x1b\\)?//g
    s/\x1b[PX^_][^\x1b]*(\x1b\\)?//g
    s/\x1b[ -\/]*[0-~]?//g
    s/\x07|\x1b|\xc2[\x80-\x9f\xad]//g
    s/\xd8\x9c|\xe2\x80[\x8b-\x8f\xaa-\xae]|\xe2\x81[\xa0-\xaf]|\xef\xbb\xbf|\xf3\xa0[\x80\x81][\x80-\xbf]//g
    s/sk-[A-Za-z0-9_-]{32,}/[REDACTED]/g'
}

# 把 HIDDEN 的值換成 [REDACTED]。16 個字元以上在任何位置都換；較短的只換獨立的詞，否則一個字母的 Key 會毀掉所有訊息。
hide_keys() {
  local line key out before
  while IFS= read -r line || [[ -n "$line" ]]; do
    for key in ${HIDDEN[@]+"${HIDDEN[@]}"}; do
      if (( ${#key} >= 16 )); then line="${line//"$key"/[REDACTED]}"; continue; fi
      out=''
      while [[ "$line" == *"$key"* ]]; do
        before="${line%%"$key"*}"; line="${line#*"$key"}"
        if [[ "$out$before" == *["$KEY_CHARS"] || "$line" == ["$KEY_CHARS"]* ]]; then out+="$before$key"; else out+="$before[REDACTED]"; fi
      done
      line="$out$line"
    done
    printf '%s\n' "$line"
  done
}

# shown <文字>…：併成一行，清理後遮蔽 Key。要縮短的話，在這之後。
shown() { printf '%s\n' "${*//[$'\t\r\n']/ }" | clean_text | hide_keys; }
say() { shown "$*" >&2; }
fail() { { printf '[ERROR] '; shown "$*"; } >&2; exit 1; }

# load_key：讀一次 Key 檔，結果放進 KEY_STATE（usable、absent、unusable、unreadable）與 API_KEY。
# 可用：一般檔案，內容是一段 KEY_CHARS，前後只能有空白、tab、CR 或 LF。absent 是不存在或空的檔案。
load_key() {
  local content line pattern=$'^[ \t\r\n]*(['"$KEY_CHARS"$']+)[ \t\r\n]*$'
  API_KEY=''; HIDDEN=()
  [[ -e "$KEY" ]] || { KEY_STATE=absent; return 0; }
  [[ -f "$KEY" ]] || { KEY_STATE=unusable; return 0; }
  # 變數放不下 NUL，先換成不合法的字元；結尾的 x 讓命令替換留住換行。
  content="$({ cat -- "$KEY" | tr '\000' '!'; } 2>/dev/null && printf x)" || { KEY_STATE=unreadable; return 0; }
  content="${content%x}"
  [[ -n "$content" ]] || { KEY_STATE=absent; return 0; }
  if [[ "$content" =~ $pattern ]]; then KEY_STATE=usable; API_KEY="${BASH_REMATCH[1]}"; HIDDEN=("$API_KEY"); return 0; fi
  KEY_STATE=unusable
  # 不能用的檔案裡每一行都當成 Key 來遮蔽（最多 100 行）。
  content="${content//$'\r'/$'\n'}"
  while [[ -n "$content" ]] && (( ${#HIDDEN[@]} < 100 )); do
    line="${content%%$'\n'*}"
    if [[ "$content" == *$'\n'* ]]; then content="${content#*$'\n'}"; else content=''; fi
    line="${line#"${line%%[! $'\t']*}"}"; line="${line%"${line##*[! $'\t']}"}"
    [[ -z "$line" ]] || HIDDEN+=("$line")
  done
}

# 不能用或讀不到的 Key 檔：在下載與更動服務之前就停下，檔案留在原處。
require_key() {
  case "$KEY_STATE" in
    unusable) fail "API Key 檔的內容不能用：$KEY。它必須是一行英文字母、數字、- 或 _。檔案與服務都沒有變動。" ;;
    unreadable) fail "讀不到 API Key 檔：$KEY。檔案與服務都沒有變動。" ;;
  esac
}

# 釘住的官方 release 與其 SHA-256（取自該 release 的 release.json，2026-12-22）。
BASALT_VERSION=0.10.0
BASALT_SHA256_AMD64=9770620da927d1cb6e6d3e0a5235f04f3cd12d49457ae837060ded0833251392
# Ubuntu 22.04 這類 glibc 低於 2.38 的主機：官方預先編譯版無法直接執行。做法是把 Ubuntu 24.04 的
# glibc 與 libstdc++ 解到私有目錄，再用 patchelf 讓 Basalt 的執行檔改用它們；不動系統的函式庫。
SYSROOT_URL=https://archive.ubuntu.com/ubuntu/pool/main/g
LIBC_DEB=glibc/libc6_2.39-0ubuntu8.13_amd64.deb
LIBC_SHA256=e6fe66bfd5bbb40043020611458689937464965f928832128bb952deb6c4e37f
LIBGCC_DEB=gcc-14/libgcc-s1_14.2.0-4ubuntu2~24.04.2_amd64.deb
LIBGCC_SHA256=7f73898296df2842701361260233d9938c7d3b4a8bbdf358db315ad7f156f193
LIBSTDCPP_DEB=gcc-14/libstdc++6_14.2.0-4ubuntu2~24.04.2_amd64.deb
LIBSTDCPP_SHA256=6bbdae98df0b6ecaa52f552a6c09669f9b36421fa7f1062b364b08eef4caf82d
PATCHELF_WHEEL=b3/d8/b261671a4064a145ae8129c5585ac79d121d852055043d03b66ee0aa4653/patchelf-0.19.3.0-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.musllinux_1_1_x86_64.whl
PATCHELF_SHA256=1668a30fcc414debbb1604cd0a361b2f28a33a0ff6e74a74bc71766ee746e21f
# 主機沒有 CUDA 13 的 cuBLAS 時，改用 llama.cpp 官方 release 附的 CUDA 13.5 執行期函式庫。
CUDART_TAG=b12864
CUDART_FILE=cudart-llama-b12864-bin-ubuntu-cuda-13.5-x64.tar.gz
CUDART_SHA256=c8bac87371713312b3eef65b616c87356c718bbb218e8287b220d942b5c91782

# Caddy 的版本與 SHA-256 與 deploy_student_llama.sh 查核的相同（2026-11-20）。
CADDY_VERSION=2.11.9
CADDY_SHA256_AMD64=5b8cb7faf8726a2028ad96a66e54e6e81e8f361bc6175e5d22bbd997cc5177fb

case "$ACTION" in
  deploy|switch|status|verify|restart|stop|limits) [[ $# -le 1 ]] || fail '此動作不接受額外參數。' ;;
  *) fail '用法：[deploy|switch|status|verify|restart|stop]' ;;
esac
# 時間限制（秒）。limit_or <值> <預設>：只接受 1 到 999999；其他（含空字串）一律用預設值，不另外拒絕。
limit_or() { if [[ "$1" =~ ^[1-9][0-9]{0,5}$ ]]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
LOAD_LIMIT="$(limit_or "${RISU_LOAD_LIMIT_SECONDS:-}" 1800)"
REPLY_LIMIT="$(limit_or "${RISU_REPLY_LIMIT_SECONDS:-}" 300)"
ENGINE_GRACE="$(limit_or "${RISU_ENGINE_GRACE_SECONDS:-}" 60)"
GATEWAY_GRACE="$(limit_or "${RISU_GATEWAY_GRACE_SECONDS:-}" 45)"
# limits 只讀環境變數並印出結果：不需要 Deployment，也不寫任何檔案。
if [[ "$ACTION" == limits ]]; then
  printf '%s\n' "RISU_LOAD_LIMIT_SECONDS=$LOAD_LIMIT" "RISU_REPLY_LIMIT_SECONDS=$REPLY_LIMIT" \
    "RISU_ENGINE_GRACE_SECONDS=$ENGINE_GRACE" "RISU_GATEWAY_GRACE_SECONDS=$GATEWAY_GRACE"
  exit 0
fi
[[ "$EUID" -eq 0 ]] || fail '請以 root 執行。'
[[ "$(uname -s)" == Linux ]] || fail '僅支援 Linux。'
[[ "$(uname -m)" == x86_64 ]] || fail 'RISU v0.1.0 僅支援 x86_64。'
PLATFORM=linux-x64; SHA="$BASALT_SHA256_AMD64"
command -v curl >/dev/null || fail '找不到 curl，請先安裝。'
load_key

if [[ "$ACTION" != deploy && ! -s "$SAVED" ]]; then
  fail '尚未完成首次部署。請先執行 deploy。'
fi
mkdir -p "$APP"/{secrets,logs,run,models,tools,bin,caddy,data,cache}
chmod 700 "$APP/secrets" "$APP/caddy"

# ---------- 已保存的設定 ----------
saved() { [[ -s "$SAVED" ]] && sed -n "s/^$1=//p" "$SAVED" | head -n 1 || true; }
S_HOME="$(saved BASALT_HOME)"; S_MODEL="$(saved MODEL)"; S_NAME="$(saved NAME)"
S_CTX="$(saved CTX)"; S_PORT="$(saved PORT)"; S_PRIVATE="$(saved PRIVATE)"

# 讀不到一個仍然存在的程序的狀態是錯誤，不等於它已經結束。
unreadable() { fail "讀不到程序 $1 的狀態；服務可能仍在執行，紀錄已保留。"; }

# recorded_pid <pidfile>：非空的一般檔案、內容是正整數時才有效，放進 RECORDED_PID；其他都當成沒有紀錄。
# $(cat) 去掉結尾的換行，所以紀錄後面的空行不影響。
recorded_pid() {
  RECORDED_PID=''
  [[ -f "$1" && -s "$1" ]] || return 1
  # 內容有 NUL 時，做命令替換的 shell 會印警告，所以導向包在指定式外面。
  { RECORDED_PID=$(cat "$1"); } 2>/dev/null
  [[ "$RECORDED_PID" =~ ^[1-9][0-9]*$ ]] || { RECORDED_PID=''; return 1; }
}

# running_pid <pidfile> <程式名稱>：只承認本腳本啟動、而且仍是該程式的 PID，放進 RUNNING_PID。
running_pid() {
  local rc=0
  RUNNING_PID=''
  recorded_pid "$1" || return 1
  RUNNING_PID=$RECORDED_PID
  kill -0 "$RUNNING_PID" 2>/dev/null || return 1
  # grep：0 是相符，1 是不符，2 以上是讀不到。
  grep -qa -- "$2" "/proc/$RUNNING_PID/cmdline" 2>/dev/null || rc=$?
  (( rc > 1 )) || return "$rc"
  kill -0 "$RUNNING_PID" 2>/dev/null && unreadable "$RUNNING_PID"
  return 1
}

# process_start <pid>：把程序的啟動時間放進 PROCESS_START；程序已經結束時回傳 1。
# Z、X 只表示主執行緒結束；還有其他執行緒時，port 與記憶體尚未釋放，不算結束。
process_start() {
  local -a lines fields
  local stat
  if ! mapfile -t lines 2>/dev/null < "/proc/$1/stat" || (( ${#lines[@]} == 0 )); then
    kill -0 "$1" 2>/dev/null && unreadable "$1"
    return 1
  fi
  # 程式名稱可能含空白、括號與換行：併成一行，取最後一個 ") " 之後的欄位（全是狀態字母與數字）。
  stat="${lines[*]}"
  fields=(${stat##*\) })
  # fields[0] 是狀態，fields[17] 是執行緒數，fields[19] 是啟動時間。
  [[ "${fields[0]}" == [ZXx] ]] && (( fields[17] <= 1 )) && return 1
  PROCESS_START="${fields[19]}"
}

# same_process <pid> <啟動時間>：PID 會被重複使用，兩者都相同才是同一個程序。
same_process() { process_start "$1" && [[ "$PROCESS_START" == "$2" ]]; }

# stop_one <pidfile> <程式名稱> <寬限秒數>：送 SIGTERM，寬限時間過後仍在就 SIGKILL。
stop_one() {
  local pid start left
  if running_pid "$1" "$2" && pid=$RUNNING_PID && process_start "$pid"; then
    start=$PROCESS_START
    kill "$pid" 2>/dev/null || true
    # 每輪至少 0.5 秒，所以寬限時間不會縮短。
    for (( left = $3 * 2; left > 0; left-- )); do same_process "$pid" "$start" || break; sleep 0.5; done
    if same_process "$pid" "$start"; then kill -KILL "$pid" 2>/dev/null || true; fi
  fi
  # pidfile 在這期間改記了別的 PID（有人寫了新的有效紀錄）就保留，否則刪除。
  recorded_pid "$1" && [[ "$RECORDED_PID" != "$RUNNING_PID" ]] || rm -f "$1"
}

stop_server() {
  stop_one "$CADDY_PIDFILE" caddy "$GATEWAY_GRACE"
  stop_one "$PIDFILE" basalt "$ENGINE_GRACE"
}

# 直接問 loopback 上的 Basalt，不經 Gateway（Gateway 不轉送 /health）。/health 不需要 Key。
health() { curl -q -fsS --max-time 5 "http://127.0.0.1:$1/health" 2>/dev/null; }

if [[ "$ACTION" == status ]]; then
  if running_pid "$PIDFILE" basalt; then say "basalt: running PID $RUNNING_PID"; else say 'basalt: stopped'; fi
  if running_pid "$CADDY_PIDFILE" caddy; then say "caddy: running PID $RUNNING_PID"; else say 'caddy: stopped'; fi
  say "模型：${S_NAME:-尚未部署}"
  say "推論引擎：basalt（$S_HOME）"
  say "Gateway：caddy；公開 Port：${S_PORT}；Backend：${S_PRIVATE}"
  exit 0
fi
if [[ "$ACTION" == stop ]]; then
  stop_server
  rm -f "$ENGINE_KEY" "$ENGINE_KEY.tmp"
  say '本腳本管理的服務已停止；模型、設定與金鑰均保留。'
  exit 0
fi

verify() {
  local port="$1" name="$2" body reply
  body="{\"model\":\"$name\",\"messages\":[{\"role\":\"user\",\"content\":\"Reply with the word ready.\"}],\"max_tokens\":32,\"reasoning_effort\":\"none\"}"
  reply="$(curl -fsS --max-time "$REPLY_LIMIT" "http://127.0.0.1:$port/v1/chat/completions" \
    -H 'Content-Type: application/json' -H "Authorization: Bearer $API_KEY" -d "$body")" \
    || fail '驗證失敗：/v1/chat/completions 沒有成功回應。請看 '"$LOG"
  if [[ "$reply" != *'"choices"'* ]]; then
    reply="$(shown "$reply")"; fail "驗證失敗：回應不含 choices：${reply:0:300}"
  fi
  code="$(curl -sS --max-time 30 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/v1/models" || true)"
  [[ "$code" == 401 ]] || fail "驗證失敗：未帶 API Key 的請求應得到 401，實際是 $code。"
  say '本機驗證完成：經 Gateway 帶 API Key 的請求成功，未帶 Key 的請求得到 401。'
}

if [[ "$ACTION" == verify ]]; then
  running_pid "$PIDFILE" basalt || fail 'basalt 沒有在執行。請先 deploy 或 restart。'
  running_pid "$CADDY_PIDFILE" caddy || fail 'Gateway（caddy）沒有在執行。請先 deploy 或 restart。'
  require_key
  [[ "$KEY_STATE" != absent ]] || fail "找不到 API Key 檔：$KEY"
  verify "$S_PORT" "$S_NAME"
  exit 0
fi

# ---------- deploy / switch / restart ----------
exec 9> "$APP/run/setup.lock"
command -v flock >/dev/null && { flock -n 9 || fail '另一份部署正在執行。'; }
require_key

# uv：Basalt 的伺服器環境與模型下載都需要它。
UV="$(command -v uv || true)"
[[ -n "$UV" || ! -x "$APP/tools/uv" ]] || UV="$APP/tools/uv"
if [[ -z "$UV" ]]; then
  say '找不到 uv，安裝到 '"$APP/tools"'（官方安裝腳本，不修改 shell 設定）…'
  curl -LsSf https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$APP/tools" sh >&2
  UV="$APP/tools/uv"
  [[ -x "$UV" ]] || fail 'uv 安裝失敗。'
fi

# Basalt 本體。
find_basalt() {
  local dir
  for dir in "${BASALT_HOME:-}" "$S_HOME" "$APP/basalt-v$BASALT_VERSION-$PLATFORM" /workspace/basalt /opt/basalt; do
    [[ -n "$dir" && -x "$dir/bin/basalt" && -f "$dir/pyproject.toml" ]] && { printf '%s' "$dir"; return 0; }
  done
  return 1
}
if ! HOME_DIR="$(find_basalt)"; then
  [[ -z "${BASALT_HOME:-}" ]] || fail "BASALT_HOME=$BASALT_HOME 裡找不到 bin/basalt 與 pyproject.toml。"
  archive="basalt-v$BASALT_VERSION-$PLATFORM.tar.gz"
  say "下載 Basalt v$BASALT_VERSION（$PLATFORM）…"
  curl -fL --retry 3 -o "$APP/tools/$archive" \
    "https://github.com/jesdga95/basalt/releases/download/v$BASALT_VERSION/$archive"
  printf '%s  %s\n' "$SHA" "$APP/tools/$archive" | sha256sum -c - >&2 \
    || { rm -f "$APP/tools/$archive"; fail 'Basalt 壓縮檔的 SHA-256 不符，已刪除。'; }
  tar -xzf "$APP/tools/$archive" -C "$APP"
  rm -f "$APP/tools/$archive"
  HOME_DIR="$(find_basalt)" || fail '解壓後找不到 bin/basalt。'
fi
say "Basalt：$HOME_DIR"

# fetch <網址> <sha256> <存放路徑>：已存在且雜湊相符就不重抓；雜湊不符一律拒絕。
fetch() {
  if ! printf '%s  %s\n' "$2" "$3" | sha256sum -c --status 2>/dev/null; then
    if [[ -e "$3" ]]; then say "快取檔的 SHA-256 不符，重新下載：$3"; fi
    curl -q --proto '=https' --proto-redir '=https' -fsSL --retry 3 -o "$3.part" "$1"
    printf '%s  %s\n' "$2" "$3.part" | sha256sum -c --status || { rm -f "$3.part"; fail "SHA-256 不符：$1"; }
    mv -f "$3.part" "$3"
  fi
}

if ! ( cd "$HOME_DIR" && ./bin/basalt --version >/dev/null 2>&1 ); then
  say '這台主機的 glibc 太舊，改讓 Basalt 使用私有的 Ubuntu 24.04 glibc 與 libstdc++…'
  for tool in dpkg-deb python3; do command -v "$tool" >/dev/null || fail "需要 $tool 才能處理舊版 glibc。"; done
  SYSROOT="$APP/sysroot-amd64"; LIBDIR="$SYSROOT/usr/lib/x86_64-linux-gnu"
  mkdir -p "$SYSROOT"
  for item in "$LIBC_DEB $LIBC_SHA256" "$LIBGCC_DEB $LIBGCC_SHA256" "$LIBSTDCPP_DEB $LIBSTDCPP_SHA256"; do
    set -- $item
    fetch "$SYSROOT_URL/$1" "$2" "$APP/cache/${1##*/}"
    dpkg-deb -x "$APP/cache/${1##*/}" "$SYSROOT"
  done
  set --
  fetch "https://files.pythonhosted.org/packages/$PATCHELF_WHEEL" "$PATCHELF_SHA256" "$APP/cache/patchelf.whl"
  python3 -c 'import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    (member,) = [n for n in z.namelist() if n.endswith("/scripts/patchelf")]
    open(sys.argv[2], "wb").write(z.read(member))' "$APP/cache/patchelf.whl" "$APP/tools/patchelf"
  chmod 700 "$APP/tools/patchelf"
  [[ -x "$LIBDIR/ld-linux-x86-64.so.2" ]] || fail '私有 glibc 解開後找不到動態載入器。'
  for file in "$HOME_DIR"/bin/basalt "$HOME_DIR"/bin/basalt-bench "$HOME_DIR"/bin/basalt-device "$HOME_DIR"/bin/basalt-vision; do
    [[ -f "$file" ]] || continue
    "$APP/tools/patchelf" --set-interpreter "$LIBDIR/ld-linux-x86-64.so.2" --force-rpath --set-rpath "$LIBDIR" "$file"
  done
  ( cd "$HOME_DIR" && ./bin/basalt --version >&2 ) || fail '套用私有 glibc 後 Basalt 仍無法執行。'
fi

# CUDA 13 的 cuBLAS：只加進 Basalt 自己的 LD_LIBRARY_PATH。
CUBLAS_DIR=''
for dir in /usr/local/cuda-13*/lib64 /usr/local/cuda/lib64 "$APP/cuda/${CUDART_FILE%.tar.gz}"; do
  [[ -r "$dir/libcublas.so.13" && -r "$dir/libcublasLt.so.13" ]] && { CUBLAS_DIR="$dir"; break; }
done
if [[ -z "$CUBLAS_DIR" ]]; then
  say '主機沒有 CUDA 13 的 cuBLAS，下載 llama.cpp 官方附的 CUDA 13.5 執行期函式庫（約 600 MB）…'
  mkdir -p "$APP/cuda"
  fetch "https://github.com/ggml-org/llama.cpp/releases/download/$CUDART_TAG/$CUDART_FILE" "$CUDART_SHA256" "$APP/cache/$CUDART_FILE"
  tar -xzf "$APP/cache/$CUDART_FILE" -C "$APP/cuda"
  CUBLAS_DIR="$(dirname "$(find "$APP/cuda" -name 'libcublas.so.13' | head -n 1)")"
  [[ -r "$CUBLAS_DIR/libcublas.so.13" ]] || fail '解壓後找不到 libcublas.so.13。'
  rm -f "$APP/cache/$CUDART_FILE"
fi
say "cuBLAS 13：$CUBLAS_DIR"
export LD_LIBRARY_PATH="$CUBLAS_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

( cd "$HOME_DIR" && "$UV" sync >&2 ) || fail 'uv sync 失敗。'
( cd "$HOME_DIR" && PATH="$(dirname "$UV"):$PATH" ./bin/basalt doctor >&2 ) \
  || fail 'basalt doctor 沒有通過；請依上面每一行的說明處理（驅動 R580+、Blackwell GPU、CUDA 13 cuBLAS）。'

# Gateway：Caddy，釘住版本並比對 SHA-256。
CADDY="$APP/bin/caddy-$CADDY_VERSION"
if [[ ! -x "$CADDY" ]]; then
  archive="caddy_${CADDY_VERSION}_linux_amd64.tar.gz"
  say "準備 Caddy $CADDY_VERSION 並比對已查核 SHA-256…"
  fetch "https://github.com/caddyserver/caddy/releases/download/v$CADDY_VERSION/$archive" \
    "$CADDY_SHA256_AMD64" "$APP/cache/$archive"
  tar -xzf "$APP/cache/$archive" -C "$APP/cache" caddy
  install -m 700 "$APP/cache/caddy" "$CADDY"
  rm -f "$APP/cache/caddy" "$APP/cache/$archive"
fi

# 模型與設定。
NAME="${MODEL_NAME:-$S_NAME}"; CTX="${CTX_SIZE:-${S_CTX:-8192}}"; PORT="${PUBLIC_PORT:-${S_PORT:-18081}}"
PRIVATE="${PRIVATE_PORT:-${S_PRIVATE:-18080}}"
MODEL="$S_MODEL"
if [[ "$ACTION" != restart ]]; then
  case "${MODEL_SOURCE:-}" in
    local)
      MODEL="${LOCAL_MODEL_PATH:-}"
      [[ "$MODEL" == /* ]] || fail 'LOCAL_MODEL_PATH 必須是絕對路徑。'
      ;;
    huggingface)
      [[ "${MODEL_REPO:-}" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || fail 'MODEL_REPO 請填 owner/repo。'
      [[ "${MODEL_FILE:-}" =~ ^[A-Za-z0-9][A-Za-z0-9_./-]*\.basalt$ && "$MODEL_FILE" != *..* ]] \
        || fail 'MODEL_FILE 必須是倉庫內的 .basalt 檔名。'
      target="$APP/models/${MODEL_REPO//\//--}"
      say "下載／檢查：$MODEL_REPO / $MODEL_FILE"
      "$UV" tool run --from huggingface-hub hf download "$MODEL_REPO" "$MODEL_FILE" \
        --revision "${HF_REVISION:-main}" --local-dir "$target" >&2 || fail '模型下載失敗。'
      MODEL="$target/$MODEL_FILE"
      ;;
    '') [[ -n "$MODEL" ]] || fail '首次部署需要指定模型（--model-path，或 --repo 加 --file）。' ;;
    *) fail 'MODEL_SOURCE 只接受 local 或 huggingface。' ;;
  esac
fi
[[ -f "$MODEL" && "$MODEL" == *.basalt ]] || fail "找不到 .basalt 模型檔：$MODEL"
[[ "$NAME" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$ ]] || fail 'MODEL_NAME 請用英數、點、底線、連字號，最多 80 字元。'
[[ "$CTX" =~ ^[1-9][0-9]*$ ]] || fail 'CTX_SIZE 必須是正整數。'
[[ "$PORT" =~ ^[1-9][0-9]*$ && "$PORT" -le 65535 ]] || fail 'PUBLIC_PORT 必須是 1–65535。'
[[ "$PRIVATE" =~ ^[1-9][0-9]*$ && "$PRIVATE" -le 65535 && "$PRIVATE" != "$PORT" ]] \
  || fail 'PRIVATE_PORT 必須是 1–65535，且不同於 PUBLIC_PORT。'
[[ "$MODEL" != *'"'* && "$MODEL" != *\\* ]] || fail '模型路徑不可含引號或反斜線。'

if [[ "$KEY_STATE" == absent ]]; then
  ( set +o pipefail; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' | sed 's/^/sk-risu-/' > "$KEY.tmp" )
  mv -f "$KEY.tmp" "$KEY"
  load_key
  [[ "$KEY_STATE" == usable ]] || fail "建立不出可用的 API Key 檔：$KEY"
  [[ ! -s "$SAVED" ]] || say '原本的 API Key 檔不存在或是空的，已建立新的 Key：先前發出的 Key 全部失效。執行 risu key 查看新的 Key。'
fi
chmod 600 "$KEY"

# Basalt 只綁 loopback；Host 檢查交給 Gateway，所以這裡放行轉送進來的 Host。
printf '{\n  "version": 2,\n  "models": [{ "model": "%s", "alias": "%s", "gpu": 0, "max-context": %s }],\n  "server": { "host": "127.0.0.1", "port": %s, "allowed-host": ["*"] }\n}\n' \
  "$MODEL" "$NAME" "$CTX" "$PRIVATE" > "$CONFIG.tmp"
mv -f "$CONFIG.tmp" "$CONFIG"

# Caddyfile 與 deploy_student_llama.sh 產生的相同：完整比對 Key、只放行三條 API 路徑。
# 可用的 Key 只含英文字母、數字、- 與 _，不含 Caddyfile 的特殊字元。
# 含 Key 的那一行用 printf 寫：舊版 Bash 會把 here-document 存成暫存檔。
{ cat <<CADDYFILE_EOF
{
    admin off
    persist_config off
    auto_https off
    grace_period 20s
    servers {
        protocols h1
        timeouts {
            read_header 20s
            read_body 60s
            write 0s
            idle 120s
        }
    }
}
http://:$PORT {
    bind 0.0.0.0
    @unauthorized {
CADDYFILE_EOF
  printf '        not vars_regexp auth {http.request.header.Authorization} "^Bearer (?:%s)$"\n' "$API_KEY"
  cat <<CADDYFILE_EOF
    }
    @models {
        method GET
        path_regexp models ^/v1/models\$
    }
    @inference {
        method POST
        path_regexp inference ^/v1/(chat/completions|completions)\$
    }
    route {
        header Cache-Control no-store
        respond @unauthorized "Unauthorized" 401
        request_body {
            max_size 4194304
        }
        reverse_proxy @models 127.0.0.1:$PRIVATE {
            transport http {
                dial_timeout 20s
                response_header_timeout 3600s
                read_timeout 3600s
                write_timeout 3600s
            }
        }
        reverse_proxy @inference 127.0.0.1:$PRIVATE {
            transport http {
                dial_timeout 20s
                response_header_timeout 3600s
                read_timeout 3600s
                write_timeout 3600s
            }
        }
        respond "Not Found" 404
    }
}
CADDYFILE_EOF
} > "$CADDYFILE.tmp"
chmod 600 "$CADDYFILE.tmp"
mv -f "$CADDYFILE.tmp" "$CADDYFILE"
export XDG_DATA_HOME="$APP/data" XDG_CONFIG_HOME="$APP/caddy"
"$CADDY" validate --config "$CADDYFILE" --adapter caddyfile 2>&1 | clean_text | hide_keys >&2 || fail 'Caddyfile 驗證失敗。'

printf 'BASALT_HOME=%s\nMODEL=%s\nNAME=%s\nCTX=%s\nPORT=%s\nPRIVATE=%s\n' \
  "$HOME_DIR" "$MODEL" "$NAME" "$CTX" "$PORT" "$PRIVATE" > "$SAVED.tmp"
mv -f "$SAVED.tmp" "$SAVED"

# Basalt 讀這份副本。寫不出來就不停止現有的服務，也不啟動引擎。
rm -f "$ENGINE_KEY.tmp"
printf '%s\n' "$API_KEY" > "$ENGINE_KEY.tmp" && mv -fT "$ENGINE_KEY.tmp" "$ENGINE_KEY" \
  || fail "寫不出引擎要讀的 API Key 副本：$ENGINE_KEY。服務沒有停止。"

stop_server
log_size="$(stat -c %s "$LOG" 2>/dev/null || echo 0)"
say "啟動 basalt serve（loopback port $PRIVATE，模型 $NAME）…"
# 背景子 shell 以 exec 換成 basalt，$! 才是 basalt 自己的 PID；輸出全部導向記錄檔，
# 否則留著的子 shell 會握住 SSH 的輸出管線，讓 Operator 端永遠等不到結束。
(
  cd "$HOME_DIR" || exit 1
  export PATH="$(dirname "$UV"):$PATH"
  exec setsid nohup ./bin/basalt serve --config "$CONFIG" --api-key-file "$ENGINE_KEY"
) >> "$LOG" 2>&1 < /dev/null 9>&- &
echo $! > "$PIDFILE"

loaded=0
waited=0
reported=0
# waited 是自己數的秒數：每輪 sleep 1 秒；health 用滿它的 5 秒上限（curl 的 exit status 28）再加 5。
while (( waited <= LOAD_LIMIT )); do
  # 每次檢查前先等 1 秒。
  sleep 1
  waited=$((waited + 1))
  running_pid "$PIDFILE" basalt || { tail -c "+$((log_size + 1))" "$LOG" | tail -n 30 | clean_text | hide_keys >&2 || true; fail 'basalt 啟動後隨即結束；上面是記錄檔的最後幾行。'; }
  health_status=0
  reply="$(health "$PRIVATE")" || health_status=$?
  if (( health_status == 0 )) && [[ "$reply" =~ \"loaded\"[[:space:]]*:[[:space:]]*true ]]; then loaded=1; break; fi
  if (( health_status == 28 )); then waited=$((waited + 5)); fi
  if (( waited - reported >= 60 )); then say "仍在載入模型…（已等 $waited 秒）"; reported=$waited; fi
done
(( loaded )) || fail "等了 $LOAD_LIMIT 秒模型仍未載入完成。請看 $LOG"

say "啟動 Gateway（caddy，port $PORT）…"
caddy_log_size="$(stat -c %s "$CADDY_LOG" 2>/dev/null || echo 0)"
( exec setsid nohup "$CADDY" run --config "$CADDYFILE" --adapter caddyfile ) >> "$CADDY_LOG" 2>&1 < /dev/null 9>&- &
echo $! > "$CADDY_PIDFILE"
for i in $(seq 1 40); do
  # 每次檢查前先等 0.5 秒。
  sleep 0.5
  code="$(curl -sS --max-time 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/v1/models" 2>/dev/null || true)"
  [[ "$code" == 401 ]] && break
  running_pid "$CADDY_PIDFILE" caddy || { tail -c "+$((caddy_log_size + 1))" "$CADDY_LOG" | tail -n 20 | clean_text | hide_keys >&2 || true; fail 'caddy 啟動後隨即結束；上面是記錄檔的最後幾行。'; }
done
[[ "$code" == 401 ]] || fail "Gateway 沒有就緒（未帶 Key 的請求得到 $code，應為 401）。請看 $CADDY_LOG"
verify "$PORT" "$NAME"
say "Base URL（經 risu tunnel）：http://127.0.0.1:$PORT/v1　模型名稱：$NAME"
