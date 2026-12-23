#!/usr/bin/env bash
# RISU Preflight：唯讀檢查，不在 Remote Host 上建立、修改或刪除任何檔案。
# 由 RISU 經 stdin 送給 `bash -s` 執行，因此不使用 heredoc（bash 可能為它建立暫存檔）。
# 輸出格式：
#   RISU-PREFLIGHT 1
#   check<TAB><id><TAB><pass|fail><TAB><detail>

report() {
    printf 'check\t%s\t%s\t%s\n' "$1" "$2" "${3//[$'\t\r\n']/ }"
}

printf 'RISU-PREFLIGHT 1\n'

kernel=$(uname -s)
if [[ $kernel == Linux ]]; then
    report os pass "$kernel"
else
    report os fail "$kernel"
fi

machine=$(uname -m)
# v0.1.0 只支援 x86_64。
if [[ $machine == x86_64 ]]; then
    report arch pass "$machine"
else
    report arch fail "$machine"
fi

if ((EUID == 0)); then
    report root pass "uid=$EUID"
else
    report root fail "uid=$EUID"
fi

# 外部指令一律以 </dev/null 執行，避免它讀走經 stdin 傳入的腳本本身。
if ! command -v nvidia-smi >/dev/null 2>&1; then
    report gpu fail 'nvidia-smi not found'
elif gpus=$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader </dev/null 2>/dev/null) && [[ -n $gpus ]]; then
    first_gpu=${gpus%%$'\n'*}
    report gpu pass "$first_gpu"
else
    report gpu fail 'nvidia-smi lists no GPU'
fi

if command -v python3 >/dev/null 2>&1; then
    report python3 pass "$(python3 --version </dev/null 2>&1)"
else
    report python3 fail 'python3 not found'
fi

# 與部署腳本尋找 llama-server 的位置一致。
llama=''
for candidate in "${LLAMA_SERVER_BIN:-}" "$(command -v llama-server 2>/dev/null)" \
    /workspace/student-llm/llama.cpp/build/bin/llama-server \
    /opt/llama.cpp/build/bin/llama-server /workspace/llama.cpp/build/bin/llama-server \
    /app/llama-server /app/build/bin/llama-server /usr/local/bin/llama-server; do
    if [[ -n $candidate && -x $candidate ]]; then
        llama=$candidate
        break
    fi
done
if [[ -n $llama ]] && ! "$llama" --version </dev/null >/dev/null 2>&1; then
    report llama-server fail "$llama does not run (missing shared libraries?)"
elif [[ -n $llama ]]; then
    report llama-server pass "$llama"
else
    report llama-server fail 'llama-server not found'
fi

if [[ -n ${VLLM_BIN:-} && -x ${VLLM_BIN:-} ]]; then
    report vllm pass "$VLLM_BIN"
elif command -v vllm >/dev/null 2>&1; then
    report vllm pass "$(command -v vllm)"
else
    report vllm fail 'vllm not found'
fi

if command -v curl >/dev/null 2>&1; then
    report curl pass "$(command -v curl)"
else
    report curl fail 'curl not found'
fi

# Basalt 的預先編譯版需要 glibc 2.38 以上。
glibc=$(ldd --version </dev/null 2>/dev/null | head -n 1)
glibc=${glibc##* }
if [[ $glibc =~ ^([0-9]+)\.([0-9]+) ]] && ((BASH_REMATCH[1] > 2 || (BASH_REMATCH[1] == 2 && BASH_REMATCH[2] >= 38))); then
    report glibc pass "$glibc"
else
    report glibc fail "${glibc:-unknown} (need 2.38 or newer)"
fi

exit 0
