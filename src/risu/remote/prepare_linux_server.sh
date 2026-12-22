#!/usr/bin/env bash
# Prepare a provider-independent NVIDIA Linux host for the classroom scripts.
# This builds llama.cpp; it does NOT replace your NVIDIA driver or CUDA Toolkit.
set +x
set -Eeuo pipefail
umask 077

# ---------- Settings: change here or export before running ----------
WORKSPACE="${WORKSPACE:-/workspace}"
LLAMA_CPP_REF="${LLAMA_CPP_REF:-b12864}" # includes Inkling 2 DSpark support
CUDA_ARCHITECTURES="${CUDA_ARCHITECTURES:-auto}" # auto, 86, 120a-real, 121a-real...
BUILD_JOBS="${BUILD_JOBS:-4}" # lower this on hosts with little system RAM
INSTALL_BUILD_TOOLS="${INSTALL_BUILD_TOOLS:-1}" # apt tools + workspace CMake fallback; no GPU drivers
CMAKE_BIN="${CMAKE_BIN:-}" # optional absolute path; an invalid/old override fails
CMAKE_VERSION="${CMAKE_VERSION:-3.31.10}" # pinned workspace fallback; existing usable CMake is reused
NVCC_BIN="${NVCC_BIN:-}" # optional absolute path, e.g. /usr/local/cuda/bin/nvcc
EXPECTED_CPU_ARCH="${EXPECTED_CPU_ARCH:-}" # optional amd64 | arm64
# -----------------------------------------------------------------
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ $# -eq 0 ]] || fail '此準備腳本不接受位置參數，請用上方變數調整。'
[[ "$(uname -s)" == Linux ]] || fail '請在 Linux NVIDIA 伺服器執行。Mac 請使用 deploy_mlx.sh。'
[[ "$EUID" -eq 0 ]] || fail '後續教室腳本使用 /workspace；請在已授權的 root shell 執行。'
case "$(uname -m)" in
  x86_64) ARCH=amd64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) fail '只支援 x86_64 或 ARM64 NVIDIA Linux 主機。' ;;
esac
[[ -z "$EXPECTED_CPU_ARCH" || "$EXPECTED_CPU_ARCH" == "$ARCH" ]] || fail 'CPU 架構與所選流程不符。'
[[ "$WORKSPACE" == /* && "$WORKSPACE" != / && "$WORKSPACE" != *$'\n'* ]] || fail 'WORKSPACE 需為非根目錄的絕對路徑。'
[[ "$BUILD_JOBS" =~ ^[1-9][0-9]*$ && "$BUILD_JOBS" -le 256 ]] || fail 'BUILD_JOBS 需為 1–256。'
[[ "$LLAMA_CPP_REF" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$ ]] || fail 'LLAMA_CPP_REF 只接受 tag 或 commit。'
[[ "$INSTALL_BUILD_TOOLS" == 0 || "$INSTALL_BUILD_TOOLS" == 1 ]] || fail 'INSTALL_BUILD_TOOLS 需為 0 或 1。'
[[ -z "$CMAKE_BIN" || ( "$CMAKE_BIN" == /* && "$CMAKE_BIN" != *$'\n'* && "$CMAKE_BIN" != *$'\r'* ) ]] || fail 'CMAKE_BIN 請填 CMake 執行檔的絕對路徑。'
[[ "$CMAKE_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail 'CMAKE_VERSION 請填完整版本，例如 3.31.10。'
command -v nvidia-smi >/dev/null || fail '找不到 nvidia-smi；先依主機製造商／NVIDIA 文件安裝相容驅動。'
nvidia-smi >/dev/null || fail 'NVIDIA 驅動或容器 GPU 掛載未就緒。請先修復，腳本不會變更驅動。'
if [[ -z "$NVCC_BIN" ]]; then
  NVCC_BIN="$(command -v nvcc || true)"
  [[ -n "$NVCC_BIN" ]] || { [[ ! -x /usr/local/cuda/bin/nvcc ]] || NVCC_BIN=/usr/local/cuda/bin/nvcc; }
fi
[[ -n "$NVCC_BIN" && -x "$NVCC_BIN" ]] || fail '缺少 CUDA Toolkit 的 nvcc；nvidia-smi 顯示的 CUDA 上限不代表已安裝 Toolkit。'
CUDA_VERSION="$("$NVCC_BIN" --version | sed -n 's/.*release \([0-9]*\.[0-9]*\).*/\1/p' | head -n 1)"
[[ "$CUDA_VERSION" =~ ^[0-9]+\.[0-9]+$ ]] || fail '無法判讀 nvcc 版本。'
CUDA_MAJOR="${CUDA_VERSION%%.*}"; CUDA_MINOR="${CUDA_VERSION#*.}"
if [[ "$CUDA_ARCHITECTURES" == auto ]]; then
  if [[ "$ARCH" == arm64 ]]; then
    GPU_NAMES="$(nvidia-smi --query-gpu=name --format=csv,noheader)"
    [[ "$GPU_NAMES" == *GB10* ]] || fail 'ARM64 快速流程限定 GB10／GX10；其他 ARM GPU 請自行指定 CUDA_ARCHITECTURES。'
    CUDA_ARCHITECTURES=121a-real
  else
    CUDA_ARCHITECTURES=native
  fi
fi
[[ "$CUDA_ARCHITECTURES" =~ ^(native|[0-9]+[a-z]?(-real|-virtual)?)(\;[0-9]+[a-z]?(-real|-virtual)?)*$ ]] || fail 'CUDA_ARCHITECTURES 格式無效。'
GPU_NAMES="$(nvidia-smi --query-gpu=name --format=csv,noheader)"
if [[ "$CUDA_ARCHITECTURES" == *121* || "$GPU_NAMES" == *GB10* ]]; then
  (( CUDA_MAJOR > 12 || (CUDA_MAJOR == 12 && CUDA_MINOR >= 9) )) || fail 'GB10 需要可編譯 sm_121 的 CUDA Toolkit（本流程要求 >=12.9）。'
elif [[ "$CUDA_ARCHITECTURES" == *120* || "$GPU_NAMES" == *5090* || "$GPU_NAMES" == *"RTX PRO 6000"* || "$GPU_NAMES" == *Blackwell* ]]; then
  (( CUDA_MAJOR > 12 || (CUDA_MAJOR == 12 && CUDA_MINOR >= 8) )) || fail 'RTX Blackwell 本流程要求 CUDA Toolkit >=12.8。'
fi

PREP="$WORKSPACE/linux-server-build"
mkdir -p "$PREP"/{cache/apt/archives/partial,logs,tmp,src} "$WORKSPACE/models"
export TMPDIR="$PREP/tmp" PIP_CACHE_DIR="$PREP/cache/pip"
if [[ "$INSTALL_BUILD_TOOLS" == 1 ]]; then
  command -v apt-get >/dev/null || fail '此自動依賴安裝僅支援 apt。請手動安裝工具後設 INSTALL_BUILD_TOOLS=0。'
  apt-get -o "Dir::Cache=$PREP/cache/apt" update
  DEBIAN_FRONTEND=noninteractive apt-get -o "Dir::Cache=$PREP/cache/apt" install -y --no-install-recommends \
    git build-essential cmake ca-certificates curl libcurl4-openssl-dev libssl-dev python3 python3-venv util-linux
fi
for tool in git c++ python3 flock curl; do
  command -v "$tool" >/dev/null || fail "缺少 $tool；請安裝 OS 的建置工具。"
done
exec 9> "$PREP/build.lock"
flock -n 9 || fail '另一個 llama.cpp 建置正在執行。'

# CUDA_ARCHITECTURES=native needs CMake >=3.24. Ubuntu 22.04 apt can still
# provide 3.22, so bootstrap only this build tool inside the workspace.
# The build lock also protects the shared virtual environment from concurrent pip installs.
python3 - "$CMAKE_VERSION" <<'PY_CMAKE_PIN'
import sys
if tuple(map(int, sys.argv[1].split('.'))) < (3, 24, 0):
    sys.exit('CMAKE_VERSION 必須至少為 3.24.0；不降低 native CUDA 建置要求。')
PY_CMAKE_PIN
cmake_version() {
  python3 - "$1" <<'PY_CMAKE_VERSION'
import re, subprocess, sys
try:
    result = subprocess.run([sys.argv[1], '--version'], capture_output=True, text=True, timeout=30)
except (OSError, subprocess.SubprocessError):
    sys.exit(1)
match = re.search(r'^cmake version (\d+)\.(\d+)\.(\d+)(?:\s|$)', result.stdout, re.MULTILINE)
if result.returncode or not match or tuple(map(int, match.groups())) < (3, 24, 0):
    sys.exit(1)
print('.'.join(str(int(part)) for part in match.groups()))
PY_CMAKE_VERSION
}
CMAKE_VENV="$PREP/tools-venv"
PATH_CMAKE="$(command -v cmake || true)"
if [[ -n "$CMAKE_BIN" ]]; then
  [[ -x "$CMAKE_BIN" ]] || fail '指定的 CMAKE_BIN 不存在或不可執行；請修正，不會忽略這個設定。'
  SELECTED_CMAKE_VERSION="$(cmake_version "$CMAKE_BIN")" || fail '指定的 CMAKE_BIN 需可執行且版本至少 3.24；請修正路徑或更新該工具。'
elif [[ -n "$PATH_CMAKE" ]] && SELECTED_CMAKE_VERSION="$(cmake_version "$PATH_CMAKE")"; then
  CMAKE_BIN="$PATH_CMAKE"
elif [[ -f "$CMAKE_VENV/.classroom-owned" && -x "$CMAKE_VENV/bin/cmake" ]] && \
     SELECTED_CMAKE_VERSION="$(cmake_version "$CMAKE_VENV/bin/cmake")" && \
     [[ "$SELECTED_CMAKE_VERSION" == "$CMAKE_VERSION" ]]; then
  CMAKE_BIN="$CMAKE_VENV/bin/cmake"
else
  [[ "$INSTALL_BUILD_TOOLS" == 1 ]] || fail "找不到可用的 CMake >=3.24。INSTALL_BUILD_TOOLS=0 不會安裝；請指定 CMAKE_BIN，或設 INSTALL_BUILD_TOOLS=1 以在 $CMAKE_VENV 準備 CMake。"
  if [[ -e "$CMAKE_VENV" ]]; then
    [[ -f "$CMAKE_VENV/.classroom-owned" && -f "$CMAKE_VENV/pyvenv.cfg" && -x "$CMAKE_VENV/bin/python" ]] || fail "既有 $CMAKE_VENV 不是完整的受管理工具環境；不覆寫。請指定其他 CMAKE_BIN，或由管理者檢查此目錄。"
  else
    python3 -m venv "$CMAKE_VENV" || fail "無法建立 $CMAKE_VENV；請確認 python3-venv 與可用空間。"
    touch "$CMAKE_VENV/.classroom-owned"
  fi
  printf '在 %s 安裝 CMake %s；保留系統 CMake。\n' "$CMAKE_VENV" "$CMAKE_VERSION"
  if ! "$CMAKE_VENV/bin/python" -m pip --disable-pip-version-check install --only-binary=:all: "cmake==$CMAKE_VERSION" > "$PREP/logs/cmake-install.log" 2>&1; then
    fail "CMake wheel 安裝失敗；詳見 $PREP/logs/cmake-install.log。可指定已準備好的 CMAKE_BIN。"
  fi
  CMAKE_BIN="$CMAKE_VENV/bin/cmake"
  SELECTED_CMAKE_VERSION="$(cmake_version "$CMAKE_BIN")" || fail '工作目錄中的 CMake 安裝後未通過 >=3.24 檢查。'
  [[ "$SELECTED_CMAKE_VERSION" == "$CMAKE_VERSION" ]] || fail '工作目錄中的 CMake 與指定版本不符，停止建置。'
fi
{
  printf 'CMAKE_BIN=%s\n' "$CMAKE_BIN"
  "$CMAKE_BIN" --version
} > "$PREP/logs/cmake-version.txt"
printf 'CMake: %s (%s)\n' "$SELECTED_CMAKE_VERSION" "$CMAKE_BIN"

SOURCE_DIR="$PREP/src/llama.cpp-$LLAMA_CPP_REF"
if [[ -e "$SOURCE_DIR" ]]; then
  [[ -f "$SOURCE_DIR/.classroom-owned" && -d "$SOURCE_DIR/.git" ]] || fail '目標來源目錄不是本腳本建立；不覆寫。'
  [[ -z "$(git -C "$SOURCE_DIR" status --porcelain --untracked-files=no)" ]] || fail '來源已有修改，請使用另一個 WORKSPACE／LLAMA_CPP_REF。'
else
  mkdir "$SOURCE_DIR"
  git -C "$SOURCE_DIR" init -q
  git -C "$SOURCE_DIR" remote add origin https://github.com/ggml-org/llama.cpp.git
  touch "$SOURCE_DIR/.classroom-owned"
fi
git -C "$SOURCE_DIR" fetch --depth 1 origin "$LLAMA_CPP_REF"
git -C "$SOURCE_DIR" checkout --detach FETCH_HEAD
printf 'CPU: %s; CUDA Toolkit: %s; CUDA architectures: %s\n' "$ARCH" "$CUDA_VERSION" "$CUDA_ARCHITECTURES"
"$CMAKE_BIN" -S "$SOURCE_DIR" -B "$SOURCE_DIR/build" \
  -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DGGML_NATIVE=ON \
  "-DCMAKE_CUDA_COMPILER=$NVCC_BIN" "-DCMAKE_CUDA_ARCHITECTURES=$CUDA_ARCHITECTURES"
"$CMAKE_BIN" --build "$SOURCE_DIR/build" --config Release --target llama-server --parallel "$BUILD_JOBS"
LLAMA_SERVER_BIN="$SOURCE_DIR/build/bin/llama-server"
"$LLAMA_SERVER_BIN" --list-devices > "$PREP/logs/devices.txt" 2>&1
grep -qi CUDA "$PREP/logs/devices.txt" || fail '建置完成但未偵測到 CUDA GPU；請檢查 devices.txt，不會退回 CPU 假裝成功。'
{
  printf '# Generated by prepare_linux_server.sh. Source this before deploying.\n'
  printf 'export LLAMA_SERVER_BIN=%q\n' "$LLAMA_SERVER_BIN"
  printf 'export EXPECTED_CPU_ARCH=%q\n' "$ARCH"
} > "$WORKSPACE/llama-cpp-env.sh"
git -C "$SOURCE_DIR" rev-parse HEAD > "$PREP/logs/llama-cpp-commit.txt"
printf '\n準備完成。模型、Key 與 API 尚未部署。\n'
printf '下一步：source %q\n' "$WORKSPACE/llama-cpp-env.sh"
printf '接著執行 deploy_student_llama.sh 或 deploy_classroom.sh。\n'
printf '既有教室腳本固定使用 /workspace；WORKSPACE 改動僅影響這個建置工具的位置。\n'
