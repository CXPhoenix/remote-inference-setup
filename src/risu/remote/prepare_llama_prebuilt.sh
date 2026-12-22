#!/usr/bin/env bash
# RISU：在 Remote Host 上安裝 llama.cpp 官方預先編譯的 CUDA 12.8 版（x86_64），不需要編譯器。
# 官方版本是在 Ubuntu 24.04 上建的。主機的 glibc 低於 2.38（例如 Ubuntu 22.04）時，把 Ubuntu 24.04 的
# glibc 與 libstdc++ 解到私有目錄，再用 patchelf 讓 llama.cpp 的執行檔改用它們；不動系統的函式庫。
# 不安裝也不更動 NVIDIA 驅動；CUDA 12 的執行期函式庫主機沒有時，使用官方 release 附的那一份。
# 完成後把位置寫進 /workspace/llama-cpp-env.sh，RISU 的 preflight 與 deploy 會讀它。
set +x
set -Eeuo pipefail
umask 077

# 與參考網站的 prepare_linux_server.sh 釘住同一個版本；雜湊取自該 release（2026-12-22）。
LLAMA_TAG=b12864
LLAMA_FILE=llama-b12864-bin-ubuntu-cuda-12.8-x64.tar.gz
LLAMA_SHA256=44a8a31f0e29647e4599656d27f1b50b39c3c32e294574edcc4e52d185e82f6e
CUDART_FILE=cudart-llama-b12864-bin-ubuntu-cuda-12.8-x64.tar.gz
CUDART_SHA256=24f4f75dccece3b3cdb77250ead9875c545c853a08b12b5368f42bce7a8a5e66
SYSROOT_URL=https://archive.ubuntu.com/ubuntu/pool/main/g
LIBC_DEB=glibc/libc6_2.39-0ubuntu8.13_amd64.deb
LIBC_SHA256=e6fe66bfd5bbb40043020611458689937464965f928832128bb952deb6c4e37f
LIBGCC_DEB=gcc-14/libgcc-s1_14.2.0-4ubuntu2~24.04.2_amd64.deb
LIBGCC_SHA256=7f73898296df2842701361260233d9938c7d3b4a8bbdf358db315ad7f156f193
LIBSTDCPP_DEB=gcc-14/libstdc++6_14.2.0-4ubuntu2~24.04.2_amd64.deb
LIBSTDCPP_SHA256=6bbdae98df0b6ecaa52f552a6c09669f9b36421fa7f1062b364b08eef4caf82d
PATCHELF_WHEEL=b3/d8/b261671a4064a145ae8129c5585ac79d121d852055043d03b66ee0aa4653/patchelf-0.19.3.0-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.musllinux_1_1_x86_64.whl
PATCHELF_SHA256=1668a30fcc414debbb1604cd0a361b2f28a33a0ff6e74a74bc71766ee746e21f

APP=/workspace/risu-llama
say() { printf '%s\n' "$*" >&2; }
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

[[ "$EUID" -eq 0 ]] || fail '請以 root 執行。'
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || fail 'RISU v0.1.0 僅支援 Linux x86_64。'
for tool in curl tar sha256sum; do command -v "$tool" >/dev/null || fail "找不到 $tool。"; done
command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1 || fail 'NVIDIA 驅動或 GPU 掛載未就緒；RISU 不會變更驅動。'
mkdir -p "$APP"/{cache,tools}

fetch() {
  if ! printf '%s  %s\n' "$2" "$3" | sha256sum -c --status 2>/dev/null; then
    curl -q --proto '=https' --proto-redir '=https' -fsSL --retry 3 -o "$3.part" "$1"
    printf '%s  %s\n' "$2" "$3.part" | sha256sum -c --status || { rm -f "$3.part"; fail "SHA-256 不符：$1"; }
    mv -f "$3.part" "$3"
  fi
}

say "下載 llama.cpp $LLAMA_TAG（CUDA 12.8，x86_64）並比對 SHA-256…"
fetch "https://github.com/ggml-org/llama.cpp/releases/download/$LLAMA_TAG/$LLAMA_FILE" "$LLAMA_SHA256" "$APP/cache/$LLAMA_FILE"
rm -rf "$APP/llama-$LLAMA_TAG"
tar -xzf "$APP/cache/$LLAMA_FILE" -C "$APP"
BIN_DIR="$APP/llama-$LLAMA_TAG"
BIN="$BIN_DIR/llama-server"
[[ -x "$BIN" ]] || fail "解壓後找不到 $BIN。"
rm -f "$APP/cache/$LLAMA_FILE"

# CUDA 12 的執行期函式庫：主機有就用主機的。
CUDA_DIR=''
for dir in /usr/local/cuda/lib64 /usr/local/cuda-12*/lib64 "$APP/cuda/${CUDART_FILE%.tar.gz}"; do
  [[ -r "$dir/libcublas.so.12" && -r "$dir/libcudart.so.12" ]] && { CUDA_DIR="$dir"; break; }
done
if [[ -z "$CUDA_DIR" ]]; then
  say '主機沒有 CUDA 12 的執行期函式庫，下載官方 release 附的那一份（約 600 MB）…'
  mkdir -p "$APP/cuda"
  fetch "https://github.com/ggml-org/llama.cpp/releases/download/$LLAMA_TAG/$CUDART_FILE" "$CUDART_SHA256" "$APP/cache/$CUDART_FILE"
  tar -xzf "$APP/cache/$CUDART_FILE" -C "$APP/cuda"
  CUDA_DIR="$(dirname "$(find "$APP/cuda" -name 'libcublas.so.12' | head -n 1)")"
  [[ -r "$CUDA_DIR/libcublas.so.12" ]] || fail '解壓後找不到 libcublas.so.12。'
  rm -f "$APP/cache/$CUDART_FILE"
fi
say "CUDA 12 函式庫：$CUDA_DIR"

runs() { LD_LIBRARY_PATH="$BIN_DIR:$CUDA_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$BIN" --version >/dev/null 2>&1 </dev/null; }

if ! runs; then
  say '這台主機的 glibc 太舊，改讓 llama.cpp 使用私有的 Ubuntu 24.04 glibc 與 libstdc++…'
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
  # 執行檔改用私有的載入器；RPATH 依序是私有 glibc、llama.cpp 自己的資料夾、CUDA 函式庫。
  for file in "$BIN_DIR"/llama-*; do
    [[ -f "$file" && -x "$file" ]] || continue
    head -c 4 "$file" | grep -q ELF || continue
    "$APP/tools/patchelf" --set-interpreter "$LIBDIR/ld-linux-x86-64.so.2" \
      --force-rpath --set-rpath "$LIBDIR:$BIN_DIR:$CUDA_DIR" "$file" 2>/dev/null || true
  done
  # llama.cpp 自己的共享函式庫帶有 RUNPATH，會讓它們略過執行檔的 RPATH 而去找系統的舊 glibc；
  # 所以每一個都改成同一組 RPATH。
  for file in "$BIN_DIR"/*.so*; do
    [[ -f "$file" && ! -L "$file" ]] || continue
    "$APP/tools/patchelf" --force-rpath --set-rpath "$LIBDIR:$BIN_DIR:$CUDA_DIR" "$file" 2>/dev/null || true
  done
  if ! runs; then
    LD_LIBRARY_PATH="$BIN_DIR:$CUDA_DIR" "$BIN" --version >&2 </dev/null || true
    fail '套用私有 glibc 後 llama-server 仍無法執行；上面是它的錯誤訊息。可改用 risu prepare --from-source。'
  fi
fi

say 'llama-server 可以執行，列出它看得到的裝置：'
LD_LIBRARY_PATH="$BIN_DIR:$CUDA_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$BIN" --list-devices >&2 </dev/null \
  || fail 'llama-server --list-devices 失敗。'

{
  printf '# Generated by RISU prepare_llama_prebuilt.sh.\n'
  printf 'export LLAMA_SERVER_BIN=%q\n' "$BIN"
  printf 'export LD_LIBRARY_PATH=%q${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\n' "$BIN_DIR:$CUDA_DIR"
  printf 'export EXPECTED_CPU_ARCH=amd64\n'
} > /workspace/llama-cpp-env.sh.tmp
mv -f /workspace/llama-cpp-env.sh.tmp /workspace/llama-cpp-env.sh
say "準備完成：$BIN"
