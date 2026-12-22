
# 經 SSH 進來的 shell 沒有容器啟動時設定的環境變數（PATH、LD_LIBRARY_PATH、CUDA 相關）。
# 從 PID 1 補回這幾類，llama-server、vllm 才找得到它們的共享程式庫。
if [[ -r /proc/1/environ ]]; then
    while IFS= read -r -d '' risu_entry; do
        risu_name=${risu_entry%%=*}; risu_value=${risu_entry#*=}
        case "$risu_name" in
            PATH) [[ ":$PATH:" == *":$risu_value:"* ]] || PATH="$PATH:$risu_value" ;;
            LD_LIBRARY_PATH|CUDA_*|NVIDIA_*|VIRTUAL_ENV)
                [[ -n "${!risu_name:-}" ]] || export "$risu_name=$risu_value" ;;
        esac
    done < /proc/1/environ
    export PATH
fi
unset risu_entry risu_name risu_value
# risu prepare 建置的 llama.cpp 把位置記在這個檔案裡。
for risu_env in /workspace/llama-cpp-env.sh /workspace/risu-vllm-env.sh; do
    if [[ -r $risu_env ]]; then
        # shellcheck disable=SC1090
        source "$risu_env"
    fi
done
unset risu_env
