#!/usr/bin/env bash
# Provider-neutral Linux AMD64 / ARM64 CUDA deployment with llama.cpp or vLLM. Service files: /workspace; existing local weights are read in place.
# INFERENCE_ENGINE=llama.cpp (single GGUF) or vllm (Transformers/safetensors directory).
# MODEL_SOURCE=huggingface (default) or local with an absolute LOCAL_MODEL_PATH on this Linux host.
# Older MODEL_SOURCE=vault deployments continue using VAULT_MODEL_PATH under /vault.
# Export HF_TOKEN separately for Hugging Face if needed. Do not paste real tokens into this script.
# No request rate limits.
set +x
set -Eeuo pipefail
umask 077
# token 只給模型下載步驟，不讓這支腳本啟動的其他程序繼承。
export -n HF_TOKEN HUGGING_FACE_HUB_TOKEN

# ---------- Common / advanced settings ----------
# Blank means: retain saved configuration; first deployment uses the stated default.
# The wizard fills model, context, parallel, gateway and optional vLLM memory settings.
GATEWAY_KIND="${GATEWAY_KIND:-}"             # caddy | nginx; first use: caddy
GATEWAY_BIND="${GATEWAY_BIND:-}"             # initial 0.0.0.0 for managed ingress; self-host: 127.0.0.1
OPENAI_BASE_URL="${OPENAI_BASE_URL:-}"       # optional public HTTPS API URL; blank falls back to legacy CLASS_LLM_BASE_URL / saved URL
EXPECTED_CPU_ARCH="${EXPECTED_CPU_ARCH:-}"   # optional amd64 | arm64; checked against uname
PUBLIC_PORT="${PUBLIC_PORT:-}"               # first use: 18081, forward only through your trusted HTTPS ingress
PRIVATE_PORT="${PRIVATE_PORT:-}"             # first use: 18080, bound to 127.0.0.1 only
CTX_SIZE="${CTX_SIZE:-}"                     # first use: 8192; tune for model / GPU memory
PARALLEL="${PARALLEL:-}"                     # first use: 2; scheduling slots, not rate limiting
VLLM_KV_CACHE_GIB="${VLLM_KV_CACHE_GIB:-}"   # integer GiB per GPU | auto; blank retains saved value
VLLM_GPU_MEMORY_UTILIZATION="${VLLM_GPU_MEMORY_UTILIZATION:-}"  # optional (0, 1]; image default when unset
N_GPU_LAYERS="${N_GPU_LAYERS:-}"             # first use: 999; GPU offload layers
BODY_LIMIT_BYTES="${BODY_LIMIT_BYTES:-}"     # first use: 4194304; request size, not request rate
CONNECT_TIMEOUT_SECONDS="${CONNECT_TIMEOUT_SECONDS:-}"   # first use: 20
RESPONSE_TIMEOUT_SECONDS="${RESPONSE_TIMEOUT_SECONDS:-}" # first use: 3600
SHUTDOWN_GRACE_SECONDS="${SHUTDOWN_GRACE_SECONDS:-}" # first use: 20; Caddy restart grace
CLASSROOM_TEST_MAX_TOKENS="${CLASSROOM_TEST_MAX_TOKENS:-}" # first use: 512
STUDENT_COUNT="${STUDENT_COUNT:-}"           # teacher first use: 40; existing keys retained
LLAMA_SERVER_BIN="${LLAMA_SERVER_BIN:-}"     # blank: discover compatible existing llama-server
CADDY_VERSION="${CADDY_VERSION:-}"           # first use: 2.11.9; saved version otherwise
# Review date 2026-11-20; official release asset SHA-256 (not a promise of zero vulnerabilities):
# https://github.com/caddyserver/caddy/releases/tag/v2.11.9
# AMD64: 5b8cb7faf8726a2028ad96a66e54e6e81e8f361bc6175e5d22bbd997cc5177fb
# ARM64: 5e377cff994fc9362a6fcf695c53f226cfca3a3ef85bd3a3687cf252d6310165
# When changing CADDY_VERSION, supply the corresponding official archive checksum below.
CADDY_SHA256_AMD64="${CADDY_SHA256_AMD64:-}"
CADDY_SHA256_ARM64="${CADDY_SHA256_ARM64:-}"
export OPENAI_BASE_URL
export GATEWAY_KIND GATEWAY_BIND EXPECTED_CPU_ARCH PUBLIC_PORT PRIVATE_PORT CTX_SIZE PARALLEL N_GPU_LAYERS
export VLLM_KV_CACHE_GIB VLLM_GPU_MEMORY_UTILIZATION
export BODY_LIMIT_BYTES CONNECT_TIMEOUT_SECONDS RESPONSE_TIMEOUT_SECONDS CLASSROOM_TEST_MAX_TOKENS
export SHUTDOWN_GRACE_SECONDS
export STUDENT_COUNT LLAMA_SERVER_BIN CADDY_VERSION CADDY_SHA256_AMD64 CADDY_SHA256_ARM64
# -----------------------------------------------
ACTION="${1:-deploy}"
VALUE="${2:-}"
APP=/workspace/student-llm
case "$ACTION" in
  deploy|switch|restart|status|stop|verify|limits) [[ $# -le 1 ]] || { echo '此動作不接受額外參數。' >&2; exit 2; } ;;
  key|rotate-key|add-students) [[ $# -eq 2 ]] || { echo 'key/rotate-key 需代號；add-students 需人數（教師版）。' >&2; exit 2; } ;;
  *) echo '用法：[deploy|switch|restart|status|stop|verify]；教師另有 key/rotate-key ID、add-students N。' >&2; exit 2 ;;
esac
# 可由 RISU_*_SECONDS 指定的時間限制（秒）只有這一份定義：limits 動作直接執行它，manager.py 匯入它
# （service.sh 啟動 manager.py 時不經過本腳本的開頭）。
# 用單引號字串：TMPDIR 指定之前不用需要暫存檔的寫法。Python 的部分只用雙引號。
LIMITS_PY='import os
import re

DEFAULTS = {
    "RISU_LOAD_LIMIT_SECONDS": 900,
    "RISU_REPLY_LIMIT_SECONDS": 300,
    "RISU_ENGINE_GRACE_SECONDS": 45,
    "RISU_GATEWAY_GRACE_SECONDS": 45,
    "RISU_VLLM_WORKER_GRACE_SECONDS": 20,
}


def given(name):
    """環境變數裡可用的值；只接受 1 到 999999，其他（含空字串）是 None。"""
    value = os.environ.get(name, "")
    return int(value) if re.fullmatch(r"[1-9][0-9]{0,5}", value) else None


def limit(name):
    # 不可用的值一律用預設值，不另外拒絕。
    return given(name) or DEFAULTS[name]


if __name__ == "__main__":
    for name in DEFAULTS:
        print(f"{name}={limit(name)}")'
# limits 只讀環境變數並印出結果：不需要 Deployment，也不寫任何檔案。
if [[ "$ACTION" == limits ]]; then
  python3 -IB -c "$LIMITS_PY"
  exit
fi
[[ "$EUID" -eq 0 ]] || { echo '請在 Linux 伺服器的 root Bash 執行，不是在 Windows PowerShell。' >&2; exit 1; }
[[ "$(uname -s)" == Linux ]] || { echo '僅支援 Linux AMD64／ARM64 與 NVIDIA CUDA；Apple Silicon 請用 deploy_mlx.sh。' >&2; exit 1; }
case "$(uname -m)" in x86_64) ACTUAL_CPU_ARCH=amd64 ;; aarch64) ACTUAL_CPU_ARCH=arm64 ;; *) echo '僅支援 Linux AMD64 / ARM64。' >&2; exit 1 ;; esac
[[ -z "$EXPECTED_CPU_ARCH" || "$EXPECTED_CPU_ARCH" == "$ACTUAL_CPU_ARCH" ]] || { echo '所選 CPU 架構與這台機器不符；請重新選擇相容範本。' >&2; exit 1; }
command -v python3 >/dev/null || { echo '請先準備 Python 3、CUDA 與所選推論引擎。' >&2; exit 1; }
if [[ "$ACTION" != deploy && ! -s "$APP/config.json" ]]; then
  echo '尚未完成首次部署。請先執行對應 deploy 腳本；其他部署目錄不會被接管。' >&2
  exit 1
fi
mkdir -p "$APP"/{secrets,logs,scripts,nginx,caddy,bin,data,run,tmp,cache/pip,cache/huggingface} /workspace/models
chmod 755 "$APP" "$APP/logs" "$APP/tmp"
chmod 700 "$APP/secrets" "$APP/run" "$APP/caddy" "$APP/nginx" "$APP/bin" "$APP/data"
command -v flock >/dev/null || { echo '缺少 flock，請先安裝 util-linux。' >&2; exit 1; }
exec 9> "$APP/run/setup.lock"
flock -n 9 || { echo '另一份安裝程式正在執行。' >&2; exit 1; }
export HF_HOME="$APP/cache/huggingface"
export HF_HUB_CACHE="$HF_HOME/hub"
export XDG_CACHE_HOME="$APP/cache"
export XDG_DATA_HOME="$APP/data"
export XDG_CONFIG_HOME="$APP/caddy"
export PIP_CACHE_DIR="$APP/cache/pip"
export TMPDIR="$APP/tmp"
export HF_HUB_DISABLE_TELEMETRY=1
cat > "$APP/scripts/nginx-audit.py.tmp" <<'CANTUS_NGINX_AUDIT_PY'
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

# MAINTAINER SETTINGS: change only after checking the linked vendor advisories.
# This is a dated offline baseline, NOT a live vulnerability scanner.
REVIEWED_ON = "2026-11-20"
SOURCE_URLS = [
    "https://nginx.org/en/security_advisories.html",
    "https://nginx.org/2026.html",
    "https://ubuntu.com/security/notices/USN-9182-1",
    "https://ubuntu.com/security/notices/USN-9159-1",
    "https://lists.debian.org/debian-security-announce/2026/msg00564.html",
]
# OS ID + VERSION_ID -> codename, full vendor fixed version, accepted lineage.
# Deliberately excludes unreviewed versions, derivatives, PPAs and custom builds.
VENDOR_BASELINES = {
    ("ubuntu", "22.04"): ("jammy", "1.18.0-6ubuntu14.24", r"1\.18\.0-6ubuntu14(?:\.[0-9]+)?"),
    ("ubuntu", "24.04"): ("noble", "1.24.0-2ubuntu7.21", r"1\.24\.0-2ubuntu7(?:\.[0-9]+)?"),
    ("ubuntu", "26.04"): ("resolute", "1.28.3-2ubuntu1.14", r"1\.28\.3-2ubuntu1(?:\.[0-9]+)?"),
    ("ubuntu", "26.10"): ("stonking", "1.30.4-7ubuntu1.3", r"1\.30\.4-7ubuntu1(?:\.[0-9]+)?"),
    ("debian", "13"): ("trixie", "1.26.3-3+deb13u11", r"1\.26\.3-3(?:\+deb13u[0-9]+)?"),
}
SUPPORTED_BINARY_PACKAGES = {"nginx", "nginx-core", "nginx-full", "nginx-light", "nginx-extras"}


def run(argv):
    try:
        return subprocess.run(argv, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=20,
                              env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None


def os_release():
    result = {}
    try:
        # Parse data, never source an executable shell file.
        for line in Path("/etc/os-release").read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and key in {"ID", "VERSION_ID", "VERSION_CODENAME"}:
                result[key] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return result


def file_digest(path, algorithm="sha256"):
    digest = hashlib.new(algorithm)
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_package(binary):
    # Test the canonical path and usrmerge spelling; require an actual file match.
    candidates = {str(binary)}
    if str(binary).startswith("/usr/"):
        candidates.add(str(binary)[4:])
    for path in sorted(candidates):
        lookup = run(["dpkg-query", "-S", path])
        if not lookup or lookup.returncode:
            continue
        for line in lookup.stdout.splitlines():
            owner, sep, owned_path = line.rpartition(": ")
            if not sep or owner.split(":")[0] not in SUPPORTED_BINARY_PACKAGES:
                continue
            try:
                if Path(owned_path).resolve() != binary:
                    continue
            except OSError:
                continue
            detail = run(["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${source:Package}\t${Status}\n", owner])
            if not detail or detail.returncode:
                continue
            fields = detail.stdout.rstrip("\n").split("\t")
            if len(fields) == 4 and fields[3] == "install ok installed" and fields[2] == "nginx":
                return {"name": fields[0], "version": fields[1], "source": fields[2],
                        "owned_path": owned_path}
    return None


def package_file_matches(package, binary):
    control = run(["dpkg-query", "--control-show", package["name"], "md5sums"])
    if not control or control.returncode:
        return None
    for line in control.stdout.splitlines():
        match = re.fullmatch(r"([0-9a-f]{32})\s+(.+)", line)
        if not match:
            continue
        path = Path("/") / match.group(2)
        if path.resolve() == binary:
            try:
                return file_digest(binary, "md5") == match.group(1)
            except OSError:
                return None
    return None


def release_indexes(policy_text):
    indexes = {}
    current = None
    for line in policy_text.splitlines():
        match = re.match(r"^\s+[0-9]+\s+(.+?)\s*$", line)
        if match:
            current = match.group(1)
        elif current and line.strip().startswith("release "):
            fields = dict(part.split("=", 1) for part in line.strip()[8:].split(",") if "=" in part)
            indexes[current] = fields
    return indexes


def package_indexes(policy_text, installed_version):
    indexes = []
    active = False
    for line in policy_text.splitlines():
        match = re.match(r"^\s+(?:\*\*\*\s+)?(\S+)\s+[0-9]+\s*$", line)
        if match:
            active = match.group(1) == installed_version
            continue
        if active:
            match = re.match(r"^\s+[0-9]+\s+(.+?)\s*$", line)
            if match:
                indexes.append(match.group(1))
    return indexes


def package_origin_matches(package, os_id, codename):
    # apt-cache is read-only and makes no network requests. Missing apt indexes
    # produce UNKNOWN instead of trusting a package's version string alone.
    global_policy = run(["apt-cache", "policy"])
    local_policy = run(["apt-cache", "policy", package["name"]])
    if not global_policy or not local_policy or global_policy.returncode or local_policy.returncode:
        return None
    records = release_indexes(global_policy.stdout)
    indexes = package_indexes(local_policy.stdout, package["version"])
    vendor = "Ubuntu" if os_id == "ubuntu" else "Debian"
    acceptable_codenames = {codename, codename + "-security", codename + "-updates"}
    for index in indexes:
        release = records.get(index, {})
        if release.get("o") == vendor and release.get("n") in acceptable_codenames:
            return True
    return None


def nginx_source_packages():
    result = run(["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${source:Package}\t${Status}\n"])
    if not result or result.returncode:
        return None
    rows = []
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) == 4 and fields[2] == "nginx" and fields[3] == "install ok installed":
            rows.append({"name": fields[0], "version": fields[1]})
    return rows


def version_meets(version, minimum):
    comparison = run(["dpkg", "--compare-versions", version, "ge", minimum])
    return comparison is not None and comparison.returncode == 0


def upstream_hint(text):
    match = re.search(r"nginx/(1\.(30|31)\.[0-9]+)", text)
    if not match:
        return "UNREVIEWED_UPSTREAM_BRANCH"
    major, minor, patch = [int(v) for v in match.group(1).split(".")]
    minimum = 7 if minor == 30 else 9
    return "VERSION_AT_REVIEWED_BASELINE_OR_NEWER_ORIGIN_UNVERIFIED" if patch >= minimum else "BELOW_UPSTREAM_BASELINE"


def running_processes(binary):
    results = []
    inspection_errors = 0
    expected = None
    if binary:
        try:
            expected = file_digest(binary)
        except OSError:
            pass
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if entry.joinpath("comm").read_text().strip() != "nginx":
                continue
        except FileNotFoundError:
            continue
        except PermissionError:
            inspection_errors += 1
            continue
        row = {"pid": int(entry.name), "status": "UNKNOWN"}
        try:
            target = os.readlink(entry / "exe")
            # Do not read command lines, environment, loaded configuration or keys.
            if target.endswith(" (deleted)"):
                row["status"] = "RESTART_REQUIRED_OLD_EXECUTABLE"
            elif expected and file_digest(entry / "exe") == expected:
                row["status"] = "MATCHES_AUDITED_BINARY"
            else:
                row["status"] = "DIFFERENT_EXECUTABLE_REQUIRES_SEPARATE_AUDIT"
            maps = (entry / "maps").read_text()
            if any(".so" in line and line.rstrip().endswith(" (deleted)") for line in maps.splitlines()):
                row["status"] = "RESTART_REQUIRED_DELETED_SHARED_LIBRARY"
        except FileNotFoundError:
            continue
        except (PermissionError, OSError):
            inspection_errors += 1
        results.append(row)
    if inspection_errors:
        status = "UNKNOWN_PROC_ACCESS"
    elif not results:
        status = "NOT_RUNNING"
    elif all(row["status"] == "MATCHES_AUDITED_BINARY" for row in results):
        status = "ALL_MATCH_AUDITED_BINARY"
    else:
        status = "RESTART_OR_SEPARATE_AUDIT_REQUIRED"
    return {"status": status, "processes": results, "inspection_errors": inspection_errors}


def audit(require_running=False, installed_only=False):
    result = {
        "reviewed_on": REVIEWED_ON,
        "audit_time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope": "Nginx core and installed packages built from the vendor nginx source package; not a live CVE scan or third-party-module audit",
        "sources": SOURCE_URLS,
        "os": os_release(),
        "installed": {"status": "UNKNOWN"},
        "overall": "UNKNOWN",
        "notes": [],
    }
    name = shutil.which("nginx")
    binary = Path(name).resolve() if name else None
    result["running"] = running_processes(binary)
    if not binary:
        result["installed"] = {"status": "NOT_INSTALLED_ON_PATH"}
        result["overall"] = "NOT_INSTALLED_ON_PATH" if result["running"]["status"] == "NOT_RUNNING" else "UNKNOWN"
        return result, 4 if result["overall"] == "NOT_INSTALLED_ON_PATH" else 3
    installed = result["installed"]
    installed["binary"] = str(binary)
    version_result = run([str(binary), "-v"])
    version_text = (version_result.stdout + version_result.stderr).strip() if version_result else ""
    # Keep only the known version token, never arbitrary program output.
    match = re.search(r"nginx/[0-9]+\.[0-9]+\.[0-9]+", version_text)
    installed["reported_upstream_version"] = match.group(0) if match else "UNKNOWN"
    installed["upstream_only_hint"] = upstream_hint(version_text)
    package = find_package(binary)
    installed["package"] = package
    key = (result["os"].get("ID"), result["os"].get("VERSION_ID"))
    baseline = VENDOR_BASELINES.get(key)
    if not package or not baseline:
        result["notes"].append("Custom builds, unreviewed OS releases and vendor derivatives require manual provenance and advisory review; a version string alone is insufficient.")
        return result, 3
    codename, minimum, lineage = baseline
    installed["minimum_vendor_version"] = minimum
    installed["vendor_advisory"] = "USN-9182-1 + USN-9159-1" if key[0] == "ubuntu" else "DSA-6642-1"
    if not re.fullmatch(lineage, package["version"]):
        result["notes"].append("Installed version belongs to an unreviewed packaging lineage (for example, a PPA or distribution upgrade).")
        return result, 3
    if not version_meets(package["version"], minimum):
        installed["status"] = "UPDATE_REQUIRED"
        result["overall"] = "UPDATE_REQUIRED"
        return result, 2
    installed["matches_package_file_record"] = package_file_matches(package, binary)
    installed["vendor_apt_origin_verified"] = package_origin_matches(package, key[0], codename)
    related = nginx_source_packages()
    installed["related_source_packages"] = related
    if related is None:
        result["notes"].append("Could not verify all installed packages built from the nginx source package.")
        return result, 3
    unreviewed = [p["name"] for p in related if not re.fullmatch(lineage, p["version"])]
    outdated = [p["name"] for p in related if re.fullmatch(lineage, p["version"]) and not version_meets(p["version"], minimum)]
    if outdated:
        installed["status"] = "UPDATE_REQUIRED"
        installed["outdated_related_packages"] = outdated
        result["overall"] = "UPDATE_REQUIRED"
        return result, 2
    if unreviewed or installed["matches_package_file_record"] is not True or installed["vendor_apt_origin_verified"] is not True:
        result["notes"].append("Full vendor version is sufficient, but package identity, file integrity or cached vendor-origin evidence is incomplete. Run apt-get update from the proper vendor repositories and repeat; this audit itself changes nothing.")
        installed["unreviewed_related_packages"] = unreviewed
        return result, 3
    installed["status"] = "MEETS_REVIEWED_BASELINE"
    if installed_only:
        result["overall"] = "INSTALLED_BASELINE_MET_RUNTIME_NOT_ENFORCED"
        result["notes"].append("Installation preflight only: the deployment manager must restart its owned service and run the full --require-running audit before declaring deployment success.")
        return result, 0
    runtime = result["running"]["status"]
    if runtime == "ALL_MATCH_AUDITED_BINARY":
        result["overall"] = "MEETS_REVIEWED_BASELINE"
        return result, 0
    if runtime == "NOT_RUNNING" and not require_running:
        result["overall"] = "INSTALLED_BASELINE_MET_NOT_RUNNING"
        return result, 0
    result["overall"] = "UNKNOWN_RUNTIME" if runtime.startswith("UNKNOWN") else "RESTART_OR_START_REQUIRED"
    return result, 3


def main():
    parser = argparse.ArgumentParser(description="Read-only Nginx baseline audit; never dumps nginx configuration or API keys.")
    parser.add_argument("--json", action="store_true", help="Machine-readable report")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--require-running", action="store_true", help="Also require active Nginx processes using the audited binary")
    mode.add_argument("--installed-only", action="store_true", help="Installation preflight; runtime is reported but not enforced. Follow with a full audit after a controlled service restart.")
    options = parser.parse_args()
    report, code = audit(options.require_running, options.installed_only)
    if options.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print("Nginx 安全基準檢查（唯讀）")
        print("基準日期：" + REVIEWED_ON)
        print("結論：" + report["overall"])
        print("已安裝：" + report["installed"]["status"])
        print("執行中：" + report["running"]["status"])
        if report["installed"].get("package"):
            package = report["installed"]["package"]
            print("完整套件版本：" + package["name"] + " " + package["version"])
        if report["installed"].get("minimum_vendor_version"):
            print("此發行版最低基準：" + report["installed"]["minimum_vendor_version"])
        for row in report["running"]["processes"]:
            print("程序 PID " + str(row["pid"]) + "：" + row["status"])
        for note in report["notes"]:
            print("說明：" + note)
        print("這是指定日期的已查核公告基準；不代表所有漏洞均已修復，也未檢查 雲端平台或自行管理的外層代理。")
        print("需確認最新公告：https://nginx.org/en/security_advisories.html")
        print("不輸出 nginx -T、API key 或含秘密的設定檔。")
    return code


if __name__ == "__main__":
    sys.exit(main())
CANTUS_NGINX_AUDIT_PY
chmod 700 "$APP/scripts/nginx-audit.py.tmp"
mv -f "$APP/scripts/nginx-audit.py.tmp" "$APP/scripts/nginx-audit.py"
printf '%s\n' "$LIMITS_PY" > "$APP/limits.py.tmp"
chmod 700 "$APP/limits.py.tmp"
mv -f "$APP/limits.py.tmp" "$APP/limits.py"
cat > "$APP/manager.py.tmp" <<'CANTUS_MANAGER_PY'
"""Local teacher classroom lifecycle manager; no request rate limiting."""
import argparse
import contextlib
import csv
import io
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

# 只給這個程序自己下載模型用；先從環境取出，之後啟動的程序都拿不到。
HUB_TOKEN = os.environ.pop('HF_TOKEN', '').replace('\r', '').replace('\n', '').strip()

# 主機設了 PYTHONSAFEPATH 時，直譯器不會自動加入腳本所在的資料夾。
sys.path.insert(0, str(Path(__file__).resolve().parent))
import limits  # 同一個資料夾的時間限制，由部署腳本寫出

CLASSROOM = False
APP = Path('/workspace/student-llm')
MODELS = Path('/workspace/models')
VAULT = Path('/vault')
KEY = APP / ('secrets/api-keys.txt' if CLASSROOM else 'secrets/api-key.txt')
ROSTER = APP / 'secrets/student-keys.csv'
KEYMAP = APP / 'secrets/nginx-key-map.conf'
ENGINE_KEY = APP / 'secrets/engine-api-key.txt'  # llama-server 讀的副本：去掉頭尾空白的 Key
# 可用的 Key 檔：一段英文字母、數字、- 或 _，前後只能有空白、tab、CR 或 LF。
USABLE_KEY = re.compile(rb'[ \t\r\n]*([A-Za-z0-9_-]+)[ \t\r\n]*')
HIDDEN = [HUB_TOKEN] if HUB_TOKEN else []  # 訊息裡遮蔽的值；啟動時加入現有的 API Key
CONFIG = APP / 'config.json'
HTTP = build_opener(ProxyHandler({}))  # localhost checks must not use a proxy
BACKEND, GATEWAY = 18080, 18081



GATEWAY_STOP_TIMEOUT = limits.limit('RISU_GATEWAY_GRACE_SECONDS')


def shown(message):
    """含有外部值的訊息：併成一行，遮蔽 API Key 與 token；控制字元由 CLI 清理。"""
    text = re.sub(r'[\t\r\n]', ' ', str(message))
    for secret in HIDDEN:
        text = text.replace(secret, '[REDACTED]')
    return re.sub(r'sk-[A-Za-z0-9_-]{32,}', '[REDACTED]', text)


def say(message):
    print(shown(message), flush=True)


def write_json(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    os.chmod(temp, 0o600)
    temp.replace(path)


def config():
    return json.loads(CONFIG.read_text()) if CONFIG.exists() else None


def ask(name, label, default=''):
    preserve_spaces = name == 'LOCAL_MODEL_PATH'
    value = os.environ.get(name, '')
    if not preserve_spaces:
        value = value.strip()
    if value:
        return value
    with open('/dev/tty', 'r+') as tty:
        tty.write(f'{label}' + (f' [{default}]' if default else '') + ': ')
        tty.flush()
        answer = tty.readline().rstrip('\n')
        return (answer if preserve_spaces else answer.strip()) or default


def positive(name, default, upper):
    value = os.environ.get(name) or str(default)
    if not value.isdecimal() or not 1 <= int(value) <= upper:
        raise ValueError(f'{name} 必須是 1–{upper} 的整數。')
    return int(value)


def input_base_url(previous):
    # Prefer the SDK name; keep the legacy server input compatible. Blank means retain.
    base = (os.getenv('OPENAI_BASE_URL', '').strip()
            or os.getenv('CLASS_LLM_BASE_URL', '').strip()
            or previous.get('base_url', '')).rstrip('/')
    if base:
        u = urlsplit(base)
        if u.scheme != 'https' or not u.netloc or u.username or u.password or u.query or u.fragment:
            raise ValueError('OPENAI_BASE_URL（舊名 CLASS_LLM_BASE_URL 亦可）請填控制台的 HTTPS 網址，不可含帳密、參數或 #。')
        if u.path not in ('', '/v1'):
            raise ValueError('Base URL 只接受根網址或 /v1，不要填 /chat/completions。')
        base = f'https://{u.netloc}/v1'
    return base


def requested_source(old):
    default = (old or {}).get('model_source', 'huggingface')
    if os.getenv('MODEL_REPO') or os.getenv('MODEL_FILE'):
        default = 'huggingface'  # Existing scripts supply these without MODEL_SOURCE.
    source = os.getenv('MODEL_SOURCE') or default
    if source not in ('huggingface', 'local', 'vault'):
        raise ValueError('MODEL_SOURCE 請使用 huggingface 或 local。舊版 vault 設定亦可沿用。')
    return source


def check_single_gguf(filename):
    if re.search(r'-\d{5}-of-\d{5}\.gguf$', filename, re.IGNORECASE):
        raise ValueError('這是分片 GGUF。此入門腳本只處理單一 GGUF，請改選單檔版本。')


def input_config(old, mode):
    previous = old or {}
    source = requested_source(old)
    engine = os.getenv('INFERENCE_ENGINE') or previous.get('engine', 'llama.cpp')
    if engine not in ('llama.cpp', 'vllm'):
        raise ValueError('INFERENCE_ENGINE 只接受 llama.cpp 或 vllm。')
    legacy_path = None
    if old and mode == 'deploy':
        if old.get('model_source') == 'vault' and source == 'local':
            # A refreshed wizard can redeploy the identical model. Keep the saved
            # Vault confinement until an explicit switch selects another source.
            entered = os.getenv('LOCAL_MODEL_PATH')
            if entered and Path(entered) == Path(old['vault_model_path']):
                legacy_path, source = old['vault_model_path'], 'vault'
        if engine != old.get('engine', 'llama.cpp'):
            raise ValueError('已有部署且引擎不同；請使用 switch 切換引擎。')
        if source != old.get('model_source', 'huggingface'):
            raise ValueError('已有部署且模型來源不同；請使用 switch 切換模型。')
        if not any(os.getenv(n) for n in ('MODEL_REPO', 'MODEL_FILE', 'LOCAL_MODEL_PATH', 'VAULT_MODEL_PATH', 'MODEL_NAME')):
            return old.copy()
    if source in ('local', 'vault'):
        path_var = 'LOCAL_MODEL_PATH' if source == 'local' else 'VAULT_MODEL_PATH'
        label = '伺服器上完整 Transformers 模型目錄的絕對路徑' if engine == 'vllm' else '伺服器上單檔 GGUF 的絕對路徑'
        model = {path_var.lower(): legacy_path or ask(path_var, label)}
    else:
        repo = ask('MODEL_REPO', 'Hugging Face 倉庫（owner/repo）')
        revision = os.environ.get('HF_REVISION', 'main').strip()
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*', repo):
            raise ValueError('MODEL_REPO 請填 owner/repo，不是完整網址。')
        if not revision or any(ord(c) < 32 for c in revision):
            raise ValueError('HF_REVISION 不可空白或含控制字元。')
        model = {'repo': repo, 'revision': revision}
        if engine == 'llama.cpp':
            filename = ask('MODEL_FILE', 'GGUF 完整檔名（含倉庫內子目錄）')
            path = PurePosixPath(filename)
            if not filename.endswith('.gguf') or path.is_absolute() or '..' in path.parts or '\\' in filename or any(ord(c) < 32 for c in filename):
                raise ValueError('MODEL_FILE 必須是倉庫內安全的相對 .gguf 路徑。')
            check_single_gguf(filename)
            model['file'] = filename
    name = ask('MODEL_NAME', 'API 模型名稱', 'class-llm')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', name):
        raise ValueError('MODEL_NAME 請用英數、點、底線、連字號，最多 80 字元。')
    return {**model, 'engine': engine, 'model_source': source, 'name': name,
            'context': positive('CTX_SIZE', previous.get('context', 8192), 1048576),
            'parallel': positive('PARALLEL', previous.get('parallel', 2), 64),
            'base_url': previous.get('base_url', ''),
            'test_tokens': positive('CLASSROOM_TEST_MAX_TOKENS', previous.get('test_tokens', 512), 4096)}


def requested_llama_options():
    mode = os.getenv('SPEC_MODE', 'off')
    if mode not in ('off', 'mtp', 'dspark'):
        raise ValueError('SPEC_MODE 必須是 off、mtp 或 dspark。')
    options = {'mode': mode}
    if mode == 'dspark':
        options['draft'] = os.getenv('DRAFT_MODEL_PATH', '')
        options['length'] = positive('DRAFT_LENGTH', 3, 2147483647)
    if os.getenv('MMPROJ_PATH'):
        options['mmproj'] = os.environ['MMPROJ_PATH']
    return options


def llama_option_args(options, help_text):
    args = []
    mode = options.get('mode', 'off')
    def require(flag):
        if flag not in help_text:
            raise RuntimeError(f'llama-server 缺少 {flag}；請確認使用支援所選功能的 CUDA 版本（例如 b12864）。')

    def addon_path(label, path):
        try:
            return existing_model_path(path, 'llama.cpp', 'local')
        except ValueError as exc:
            raise ValueError(f'{label}：{exc}') from exc

    if mode != 'off':
        spec_type = 'draft-' + mode
        require('--spec-type')
        require(spec_type)
        args.extend(['--spec-type', spec_type])
    if mode == 'dspark':
        require('--spec-draft-model')
        require('--spec-draft-n-max')
        args.extend(['--spec-draft-model', addon_path('草稿模型', options['draft']),
                     '--spec-draft-n-max', str(options['length'])])
    if options.get('mmproj'):
        require('--mmproj')
        args.extend(['--mmproj', addon_path('mmproj', options['mmproj'])])
    return args


def vllm_binary(old, conf):
    explicit = os.getenv('VLLM_BIN')
    candidates = [explicit] if explicit else [(old or {}).get('binary'), shutil.which('vllm')]
    binary = next((str(Path(p).resolve()) for p in candidates if p and Path(p).is_file() and os.access(p, os.X_OK)), None)
    if not binary:
        raise RuntimeError('找不到 vllm。請使用已安裝相容 CUDA vLLM 的映像，或設定 VLLM_BIN 為其完整路徑。')
    required = ['--host', '--port', '--served-model-name', '--max-model-len', '--max-num-seqs', '--load-format', '--api-key']
    required.extend(flag for flag, _ in vllm_memory_options(conf))
    for option in ('--help=all', '--help'):
        result = subprocess.run([binary, 'serve', option], capture_output=True, text=True, timeout=120, env=clean_env())
        if result.returncode == 0 and all(flag in result.stdout + result.stderr for flag in required):
            return binary
    raise RuntimeError('vllm serve 缺少必要參數或無法執行；請執行精靈的 preflight 並確認映像版本。')


def server_binary(old):
    explicit = os.getenv('LLAMA_SERVER_BIN')
    candidates = [explicit] if explicit else [
        (old or {}).get('binary'), shutil.which('llama-server'),
        str(APP / 'llama.cpp/build/bin/llama-server'),
        '/opt/llama.cpp/build/bin/llama-server', '/workspace/llama.cpp/build/bin/llama-server',
        '/app/llama-server', '/app/build/bin/llama-server', '/usr/local/bin/llama-server']
    binary = next((str(Path(p).resolve()) for p in candidates if p and os.access(p, os.X_OK)), None)
    if not binary:
        raise RuntimeError('找不到 llama-server。請先執行 prepare_linux_server.sh 並 source /workspace/llama-cpp-env.sh，或 export LLAMA_SERVER_BIN=/完整路徑。')
    help_result = subprocess.run([binary, '--help'], capture_output=True, text=True, timeout=45, env=clean_env())
    help_text = help_result.stdout + help_result.stderr
    if help_result.returncode:
        raise RuntimeError('llama-server --help 執行失敗；請檢查範本的 CUDA／共享程式庫是否相容。')
    required = ['--api-key-file', '--alias', '--parallel', '--model', '--host', '--port', '--ctx-size', '--n-gpu-layers', '--list-devices']
    missing = [flag for flag in required if flag not in help_text]
    if missing:
        raise RuntimeError(f'llama.cpp 缺少參數 {missing}，請更新相容版本；腳本不會自動改動 CUDA。')
    (APP / 'logs/llama-help.txt').write_text(help_text)
    if '--list-devices' in help_text:
        probe = subprocess.run([binary, '--list-devices'], capture_output=True, text=True, timeout=45, env=clean_env())
        devices = probe.stdout + probe.stderr
        (APP / 'logs/llama-devices.txt').write_text(devices)
        if probe.returncode or not re.search(r'CUDA\d+\s*:', devices):
            raise RuntimeError('llama.cpp 未列出 CUDA GPU，請檢查 GPU 驅動、CUDA build 與 logs/llama-devices.txt。')
    return binary, help_text


def write_private(path, text):
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    os.chmod(temp, 0o600)
    temp.replace(path)


def validate_rows(rows):
    if not rows or rows[0][0] != 'teacher':
        raise ValueError('金鑰清單的第一筆必須是 teacher；保留原檔，請檢查。')
    ids, keys = set(), set()
    for ident, key in rows:
        if not re.fullmatch(r'teacher|student-[0-9]{2,3}', ident):
            raise ValueError('student-keys.csv 學生代號格式錯誤；保留原檔。')
        if not re.fullmatch(r'sk-[A-Za-z0-9_-]{32,}' if CLASSROOM else r'[A-Za-z0-9_-]+', key):
            raise ValueError('student-keys.csv 金鑰格式錯誤；保留原檔。')
        if ident in ids or key in keys:
            raise ValueError('金鑰或學生代號重複；保留原檔。')
        ids.add(ident); keys.add(key)
    if len(rows) > 501:
        raise ValueError('本課腳本最多管理 500 個學生代號。')


def selected_key(rows, ident):
    for student, key in rows:
        if student == ident:
            return key
    raise ValueError('找不到該代號；使用 teacher 或已分配的 student-01 等代號。')


def proc_identity(pid):
    try:
        text = Path(f'/proc/{pid}/stat').read_text()
        stat = text[text.rfind(')') + 2:].split()
        if stat[0] == 'Z':
            return None
        cmd = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        if not any(cmd):  # Can exit between reading stat and cmdline.
            return None
        return {'start': stat[19], 'cmd': [c.decode(errors='replace') for c in cmd if c]}
    except (FileNotFoundError, ProcessLookupError):
        return None


def owned(kind):
    path = APP / f'run/{kind}.json'
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    current = proc_identity(data['pid'])
    if current is None:
        return None
    cmd_matches = current['cmd'] == data['identity']['cmd']
    if kind == 'nginx':
        cmd_matches = str(APP / 'nginx/nginx.conf') in ' '.join(current['cmd']) and 'nginx' in ' '.join(current['cmd'])
    if current['start'] != data['identity']['start'] or not cmd_matches:
        raise RuntimeError(f'{kind} 的 PID 已被其他程序使用，拒絕操作。')
    return data


def busy(port, host):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return True
    return False


def process_children(pid):
    children = set()
    for file in Path(f'/proc/{pid}/task').glob('*/children'):
        with contextlib.suppress(FileNotFoundError, ProcessLookupError):
            children.update(int(number) for number in file.read_text().split())
    return children


def supervise_vllm(cmd):
    # A stable, session-local parent owns vLLM even when workers change process
    # titles, or an engine crash reparents a GPU worker after its launcher exits.
    import ctypes
    if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError('無法建立 vLLM 工作程序監管。')
    stopping = False
    def terminate(signum, frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    server = subprocess.Popen(cmd)
    while not stopping and server.poll() is None:
        time.sleep(.1)
    # Reap all adopted children, including workers that started a new session.
    deadline = time.monotonic() + limits.limit('RISU_VLLM_WORKER_GRACE_SECONDS')
    signalled = set()
    while True:
        try:
            while os.waitpid(-1, os.WNOHANG)[0]:
                pass
        except ChildProcessError:
            return server.returncode or 0
        for child in process_children(os.getpid()):
            sig = signal.SIGKILL if time.monotonic() >= deadline else signal.SIGTERM
            if (child, sig) not in signalled:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(child, sig)
                signalled.add((child, sig))
        time.sleep(.1)


def spawn(kind, cmd, environment=None):
    with (APP / f'logs/{kind}.log').open('ab') as log, open(os.devnull, 'rb') as devnull:
        process = subprocess.Popen(cmd, stdin=devnull, stdout=log, stderr=log,
                                   start_new_session=True, close_fds=True, env=environment if environment is not None else clean_env())
    # A shebang launcher may exec once more after Popen's handshake. Wait for
    # its command line to settle before persisting an identity for later runs.
    identity = proc_identity(process.pid)
    for _ in range(20):
        time.sleep(.1)
        current = proc_identity(process.pid)
        if current == identity:
            break
        identity = current
    if not identity:
        raise RuntimeError(f'{kind} 立即退出，請查看 logs/{kind}.log。')
    write_json(APP / f'run/{kind}.json', {'pid': process.pid, 'identity': identity})


def is_engine(kind):
    return kind in ('llama', 'vllm')


def stop(kind):
    data = owned(kind)
    if not data:
        return
    os.kill(data['pid'], signal.SIGTERM)
    grace = limits.limit('RISU_ENGINE_GRACE_SECONDS') if is_engine(kind) else GATEWAY_STOP_TIMEOUT
    deadline = time.monotonic() + grace
    while owned(kind):
        if time.monotonic() > deadline:
            raise RuntimeError(f'{kind} 尚未結束；未強制 kill，請查看日誌。')
        time.sleep(.2)
    (APP / f'run/{kind}.json').unlink(missing_ok=True)


def request(port, route, key=None, payload=None, timeout=10):
    headers = {'Accept': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    req = Request(f'http://127.0.0.1:{port}{route}', headers=headers, data=data)
    try:
        with HTTP.open(req, timeout=timeout) as result:
            return result.status, result.read(1048576)
    except HTTPError as exc:
        return exc.code, exc.read(8192)


def wait_for(kind, port, route, wanted, key=None):
    started = time.monotonic()
    timeout_seconds = limits.limit('RISU_LOAD_LIMIT_SECONDS') if is_engine(kind) else 20
    deadline = started + timeout_seconds
    url = f'http://127.0.0.1:{port}{route}'
    report_path = APP / 'logs/startup-check.json'
    log_path = APP / ('logs/nginx-error.log' if kind == 'nginx' else f'logs/{kind}.log')
    last_status, last_error = None, None
    last_report = 0

    def save_failure(outcome):
        # Failure-only report: rollback readiness checks must not erase evidence.
        # Never record request headers, response bodies, exception text or keys.
        write_json(report_path, {
            'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'kind': kind, 'url': url, 'expected_status': wanted,
            'last_http_status': last_status, 'last_error_type': last_error,
            'outcome': outcome, 'elapsed_seconds': round(time.monotonic() - started, 1),
        })

    while time.monotonic() < deadline:
        if not owned(kind):
            save_failure('process_exited')
            raise RuntimeError(f'{kind} 已退出。請查看 {log_path}；本次檢查記錄：{report_path}。')
        try:
            last_status, _ = request(port, route, key, timeout=3)
            last_error = None
            if last_status == wanted:
                return
        except (URLError, TimeoutError, ConnectionError) as exc:
            last_status = None
            last_error = type(exc).__name__
            reason = getattr(exc, 'reason', None)
            if isinstance(reason, BaseException):
                last_error += ' (' + type(reason).__name__ + ')'
        if time.monotonic() - last_report > 30:
            say(f'等待 {kind} 就緒……')
            last_report = time.monotonic()
        time.sleep(2)
    save_failure('timeout')
    observed = f'HTTP {last_status}' if last_status is not None else (last_error or '尚無回應')
    if is_engine(kind):
        hint = f'請由 {kind} 日誌確認模型載入、context 與記憶體狀態。'
    else:
        hint = '請由代理日誌確認監聽介面、Port、站台 Host 比對與路由；此錯誤不是模型記憶體不足的判定。'
        if kind == 'caddy' and last_status == 200 and wanted == 401:
            hint += 'Caddy 的站台位址請省略 Host，另以 bind 指定監聽介面。'
    raise RuntimeError(f'{kind} 就緒檢查逾時（{timeout_seconds}s）：GET {url} 預期 HTTP {wanted}，最後 {observed}。'
                       f'{hint} 日誌：{log_path}；檢查記錄：{report_path}。')

def vllm_backend_key():
    path = APP / 'secrets/vllm-backend.key'
    if not path.exists():
        write_private(path, 'sk-' + secrets.token_urlsafe(32) + '\n')
    if path.stat().st_mode & 0o077:
        path.chmod(0o600)
    key = path.read_text().strip()
    if not re.fullmatch(r'sk-[A-Za-z0-9_-]{32,}', key):
        raise ValueError('vLLM 內部金鑰格式錯誤；請檢查私有 secrets/vllm-backend.key。')
    return key


def stop_backends():
    stop('llama')
    stop('vllm')
    ENGINE_KEY.unlink(missing_ok=True)


VLLM_MEMORY_SETTINGS = (
    ('vllm_kv_cache_bytes', '--kv-cache-memory-bytes'),
    ('vllm_memory_utilization', '--gpu-memory-utilization'),
)


def vllm_memory_options(conf):
    return [(flag, str(conf[field])) for field, flag in VLLM_MEMORY_SETTINGS if conf.get(field) is not None]


def start_backend(conf):
    if conf.get('engine') == 'vllm':
        if not owned('vllm'):
            if owned('llama'):
                raise RuntimeError('舊 llama.cpp 後端仍在執行。')
            env = clean_env()
            env['PATH'] = str(Path(conf['binary']).parent) + os.pathsep + env.get('PATH', os.defpath)
            env.update(VLLM_API_KEY=vllm_backend_key(), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
            cmd = [sys.executable, str(APP / 'manager.py'), 'supervise-vllm',
                   conf['binary'], 'serve', conf['path'], '--served-model-name', conf['name'],
                   '--host', '127.0.0.1', '--port', str(BACKEND), '--load-format', 'safetensors',
                   '--max-model-len', str(conf['context']), '--max-num-seqs', str(conf['parallel'])]
            for flag, value in vllm_memory_options(conf):
                cmd.extend((flag, value))
            spawn('vllm', cmd, environment=env)
        wait_for('vllm', BACKEND, '/health', 200)
        return
    if owned('vllm'):
        raise RuntimeError('舊 vLLM 後端仍在執行。')
    if owned('llama'):
        wait_for('llama', BACKEND, '/health', 200)
        return
    cmd = [conf['binary'], '--model', conf['path'], '--n-gpu-layers', str(conf.get('gpu_layers', 999)),
           '--ctx-size', str(conf['context']), '--parallel', str(conf['parallel']),
           '--host', '127.0.0.1', '--port', str(BACKEND), '--alias', conf['name'],
           '--api-key-file', str(KEY if CLASSROOM else ENGINE_KEY), *conf.get('extra', [])]
    spec = conf.get('llama_options', {}).get('mode', 'off')
    log_path = APP / 'logs/llama.log'
    log_start = log_path.stat().st_size if spec != 'off' and log_path.exists() else 0
    if not CLASSROOM:  # 教師版的 Key 檔一行一把，引擎直接讀它
        write_private(ENGINE_KEY, usable_key() + '\n')
    spawn('llama', cmd)
    wait_for('llama', BACKEND, '/health', 200)
    # b12864 can serve ordinary completions after rejecting a drafter.
    if spec != 'off':
        with log_path.open('a+b') as log:
            log.seek(log_start)
            for line in log:
                if (b'failed to initialize speculative decoding context' in line or
                        b'speculative decoding not supported by this context' in line):
                    raise RuntimeError(f'{spec} 推測解碼初始化失敗。請核對模型配對與 logs/llama.log。')


def verify(conf, rows, revoked=None):
    payload = {'model': conf['name'], 'messages': [{'role': 'user', 'content': 'Reply only: OK'}],
               'max_tokens': conf.get('test_tokens', 512), 'stream': False}
    bad_keys = [None, 'invalid-class-test-key'] + ([revoked] if revoked else [])
    if conf.get('engine') == 'vllm':
        status, raw = request(BACKEND, '/v1/models', vllm_backend_key())
        if status != 200 or conf['name'] not in [m.get('id') for m in json.loads(raw).get('data', [])]:
            raise RuntimeError('vLLM 內部金鑰或 API 模型名稱驗證失敗。')
    for port in [BACKEND, GATEWAY]:
        for bad in bad_keys:
            # /v1/models authentication varies by llama.cpp version. Test inference.
            status, _ = request(port, '/v1/chat/completions', bad, payload)
            if status not in (401, 403):
                raise RuntimeError(f'Port {port} 推論端點拒絕錯誤／缺少金鑰測試失敗，HTTP {status}。')
    for bad in [*bad_keys, rows[0][1] + 'x']:
        if request(GATEWAY, '/v1/models', bad)[0] != 401:
            raise RuntimeError('Gateway 模型清單未完整拒絕無效金鑰。')
    for ident, key in rows:
        status, raw = request(GATEWAY, '/v1/models', key)
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise RuntimeError('模型清單不是有效 JSON。') from None
        if status != 200 or conf['name'] not in [m.get('id') for m in data.get('data', [])]:
            raise RuntimeError(f'{ident} 的模型清單或 API 名稱驗證失敗，HTTP {status}。')
    teacher_key = selected_key(rows, 'teacher')
    for route in ['/', '/health', '/slots', '/props', '/metrics']:
        if request(GATEWAY, route, teacher_key)[0] != 404:
            raise RuntimeError(f'{route} 未依預期封鎖。')
    say(f'已驗證 {len(rows)} 把金鑰與公開路由，執行一次短推論……')
    status, raw = request(GATEWAY, '/v1/chat/completions', teacher_key, payload,
                          timeout=limits.limit('RISU_REPLY_LIMIT_SECONDS'))
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise RuntimeError('推論回應不是有效 JSON，請查看服務日誌。') from None
    write_json(APP / 'logs/inference-test.json', data)
    choices = data.get('choices') or []
    if status != 200 or not choices:
        raise RuntimeError(f'推論失敗 HTTP {status}，請查看 logs/inference-test.json。')
    message = choices[0].get('message') or {}
    content = message.get('content')
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError('未得到最終文字回覆。若模型只有 reasoning 內容，請提高 CLASSROOM_TEST_MAX_TOKENS 後重試，或改用合適的聊天模型。')
    say('Chat Completion 最終文字回覆驗證通過。')

    verify_stream(conf, teacher_key)


def download(conf):
    from huggingface_hub import HfApi, hf_hub_download

    # 函式庫把下載站的警告直接印到 stderr，不經過最後的錯誤處理，所以在這裡遮掉 token。
    def hide_token(record):
        record.msg, record.args = shown(record.getMessage()), ()
        return True
    for handler in logging.getLogger('huggingface_hub').handlers:
        handler.addFilter(hide_token)
    token = HUB_TOKEN or None
    if re.search(r'[\s\x00-\x1f\x7f-\x9f]', HUB_TOKEN):
        raise ValueError('Hugging Face token 含有空白或控制字元，請重新設定。')
    commit = HfApi(token=token).model_info(conf['repo'], revision=conf['revision']).sha
    conf['commit'] = commit
    revision_id = hashlib.sha256(commit.encode()).hexdigest()[:12]
    directory = MODELS / conf['repo'].replace('/', '--') / revision_id
    directory.mkdir(parents=True, exist_ok=True)
    if conf.get('engine') == 'vllm':
        from huggingface_hub import snapshot_download
        directory = directory / 'transformers'
        say(f"下載／檢查 Transformers 模型：{conf['repo']} @ {commit}")
        snapshot_download(repo_id=conf['repo'], revision=commit, local_dir=directory, token=token,
                          ignore_patterns=['*.gguf', '*.bin', '*.pt', '*.pth', '*.onnx', '*.h5', '*.msgpack'])
        conf['path'] = str(transformers_directory(directory))
        return
    say(f"下載／檢查：{conf['repo']} / {conf['file']}")
    path = Path(hf_hub_download(repo_id=conf['repo'], filename=conf['file'],
                               revision=commit, local_dir=directory, token=token))
    check_gguf_header(path)
    conf['path'] = str(path)


def check_gguf_header(path):
    with path.open('rb') as f:
        header = f.read(8)
    if len(header) != 8 or header[:4] != b'GGUF' or struct.unpack('<I', header[4:])[0] not in (2, 3):
        raise ValueError('模型檔不是支援的 GGUF v2/v3；請確認檔案已完整寫入。')


def transformers_directory(path, allowed_roots=()):
    path = Path(path).resolve(strict=True)
    if not path.is_dir():
        raise ValueError('vLLM 需要含有 config.json、tokenizer 與 safetensors 權重的模型目錄。')
    cfg_path = path / 'config.json'
    if not cfg_path.is_file():
        raise ValueError('模型目錄缺少 config.json。')
    if allowed_roots:
        # Validate linked tokenizers, templates and shards before starting a local model.
        for folder, dirs, files in os.walk(path):
            for name in dirs + files:
                item = Path(folder) / name
                if item.is_symlink():
                    dest = item.resolve(strict=True)
                    if not any(root in dest.parents for root in allowed_roots) or not dest.is_file():
                        raise ValueError('模型目錄的連結必須指向同一模型儲存區的檔案。')
    cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
    if not isinstance(cfg, dict) or not (cfg.get('model_type') or cfg.get('architectures')):
        raise ValueError('模型的 config.json 缺少 Transformers 架構。')
    tokenizers = ['tokenizer.json', 'tokenizer.model', 'spiece.model', 'tekken.json', 'vocab.txt']
    def nonempty(file):
        return file.is_file() and file.stat().st_size > 0
    if not (any(nonempty(path / name) for name in tokenizers) or any(nonempty(file) for file in path.glob('*.tiktoken'))
            or (nonempty(path / 'vocab.json') and nonempty(path / 'merges.txt'))):
        raise ValueError('模型目錄缺少 tokenizer 檔案。')
    weights = sorted(path.glob('*.safetensors'))
    if not weights:
        raise ValueError('模型目錄缺少 .safetensors 權重。')
    index = path / 'model.safetensors.index.json'
    if index.exists():
        if not index.is_file():
            raise ValueError('safetensors 索引必須是一般檔案。')
        mapping = json.loads(index.read_text(encoding='utf-8')).get('weight_map')
        if not isinstance(mapping, dict) or not mapping or not set(mapping.values()).issubset({p.name for p in weights}):
            raise ValueError('safetensors 索引不完整或缺少對應的權重分片。')
    # Sharded HF filenames include both the shard number and the total count.
    shard_sets = {}
    for weight in weights:
        m = re.fullmatch(r'(.+)-(\d{5})-of-(\d{5})\.safetensors', weight.name)
        if m:
            shard_sets.setdefault((m[1], int(m[3])), set()).add(int(m[2]))
        if not weight.is_file():
            raise ValueError('safetensors 權重必須是可讀的一般檔案。')
        with weight.open('rb') as handle:
            size = int.from_bytes(handle.read(8), 'little')
            payload_size = os.fstat(handle.fileno()).st_size - 8 - size
            if not 0 < size <= 100_000_000 or payload_size < 0:
                raise ValueError(f'safetensors 權重標頭或檔案長度不符：{weight.name}')
            metadata = json.loads(handle.read(size))
        if not isinstance(metadata, dict):
            raise ValueError(f'safetensors 權重標頭無效：{weight.name}')
        ranges = []
        for tensor, info in metadata.items():
            if tensor == '__metadata__':
                continue
            offsets = info.get('data_offsets') if isinstance(info, dict) else None
            if not isinstance(offsets, list) or len(offsets) != 2 or not all(type(n) is int for n in offsets) or not 0 <= offsets[0] <= offsets[1]:
                raise ValueError(f'safetensors 權重位移無效：{weight.name}')
            ranges.append(offsets)
        end = 0
        for begin, next_end in sorted(ranges):
            if begin != end:
                raise ValueError(f'safetensors 權重資料不連續：{weight.name}')
            end = next_end
        if not ranges or end != payload_size:
            raise ValueError(f'safetensors 權重尚未完整寫入：{weight.name}')
    if any(numbers != set(range(1, total + 1)) for (_, total), numbers in shard_sets.items()):
        raise ValueError('safetensors 權重缺少分片。')
    return path


def existing_model_path(value, engine, source):
    path = Path(value)
    legacy_vault = source == 'vault'
    path_var = 'VAULT_MODEL_PATH' if legacy_vault else 'LOCAL_MODEL_PATH'
    if not path.is_absolute() or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f'{path_var} 請填伺服器上模型的絕對路徑。')
    if legacy_vault and (VAULT not in path.parents or '..' in path.parts or '\\' in value):
        raise ValueError('舊版 VAULT_MODEL_PATH 必須在 /vault/ 內。')
    try:
        resolved = path.resolve(strict=True)
        if resolved == Path('/'):
            raise ValueError('請指定模型所在的目錄或檔案。')
        if legacy_vault and VAULT.resolve(strict=True) not in resolved.parents:
            raise ValueError('舊版 Vault 模型連結的目標必須在 /vault/ 內。')
        if engine == 'vllm':
            roots = [VAULT.resolve(strict=True)] if legacy_vault else [resolved]
            # Standard Hugging Face snapshots keep their immutable blobs beside snapshots/.
            if not legacy_vault and resolved.parent.name == 'snapshots':
                blobs = resolved.parent.parent / 'blobs'
                if blobs.is_dir() and not blobs.is_symlink():
                    roots.append(blobs)
            return str(transformers_directory(resolved, roots))
        if path.suffix.lower() != '.gguf' or (legacy_vault and resolved.suffix.lower() != '.gguf'):
            raise ValueError('llama.cpp 請選擇 .gguf 模型檔。')
        # An ordinary HF cache snapshot may point a named GGUF at an extensionless blob.
        check_single_gguf(path.name)
        check_single_gguf(resolved.name)
        if not resolved.is_file():
            raise ValueError('GGUF 路徑必須指向可讀的一般檔案。')
        check_gguf_header(resolved)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f'讀不到模型 {path}；請確認伺服器的路徑、掛載與檔案權限。') from exc
    return str(resolved)


def gateway_kind(conf):
    # Older managed deployments used Nginx and did not store this field.
    return conf.get('gateway_kind', 'nginx') if conf else 'caddy'


def runtime_config(conf, use_overrides=False):
    result = dict(conf or {})
    values = [('public_port', 'PUBLIC_PORT', 18081, 65535),
              ('private_port', 'PRIVATE_PORT', 18080, 65535),
              ('gpu_layers', 'N_GPU_LAYERS', 999, 999),
              ('body_limit', 'BODY_LIMIT_BYTES', 4194304, 1073741824),
              ('connect_timeout', 'CONNECT_TIMEOUT_SECONDS', 20, 600),
              ('response_timeout', 'RESPONSE_TIMEOUT_SECONDS', 3600, 86400),
              ('shutdown_grace', 'SHUTDOWN_GRACE_SECONDS', 20, 600)]
    for field, env, fallback, upper in values:
        raw = os.getenv(env, '') if use_overrides else ''
        raw = raw or str(result.get(field, fallback))
        if not raw.isdecimal() or not 1 <= int(raw) <= upper:
            raise ValueError(f'{env} 必須是 1–{upper} 的整數。')
        result[field] = int(raw)
    if min(result['public_port'], result['private_port']) < 1024:
        raise ValueError('PUBLIC_PORT 與 PRIVATE_PORT 請使用 1024–65535。')
    if result['public_port'] == result['private_port']:
        raise ValueError('公開 Port 與 Backend Port 不可相同。')
    result['gateway_bind'] = (os.getenv('GATEWAY_BIND', '') if use_overrides else '') or result.get('gateway_bind', '0.0.0.0')
    if result['gateway_bind'] not in ('127.0.0.1', '0.0.0.0'):
        raise ValueError('GATEWAY_BIND 只接受 127.0.0.1 或 0.0.0.0。')
    result['gateway_kind'] = (os.getenv('GATEWAY_KIND', '') if use_overrides else '') or gateway_kind(conf)
    if result['gateway_kind'] not in ('caddy', 'nginx'):
        raise ValueError('GATEWAY_KIND 只接受 caddy 或 nginx。')
    if result['gateway_kind'] == 'nginx':
        result.setdefault('gateway_binary', shutil.which('nginx') or '/usr/sbin/nginx')
    if result.get('engine') == 'vllm' and use_overrides:
        gib = os.getenv('VLLM_KV_CACHE_GIB', '')
        if gib == 'auto':
            result.pop('vllm_kv_cache_bytes', None)
        elif gib:
            if not re.fullmatch(r'[0-9]{1,4}', gib) or not 1 <= int(gib) <= 1024:
                raise ValueError('VLLM_KV_CACHE_GIB 請填 1–1024 的整數（GiB），或填 auto。')
            result['vllm_kv_cache_bytes'] = int(gib) * 1024**3
        utilization = os.getenv('VLLM_GPU_MEMORY_UTILIZATION', '')
        if utilization:
            if not re.fullmatch(r'[01](?:\.[0-9]+)?', utilization) or not 0 < float(utilization) <= 1:
                raise ValueError('VLLM_GPU_MEMORY_UTILIZATION 必須大於 0 且不超過 1，例如 0.80。')
            result['vllm_memory_utilization'] = float(utilization)
    return result


def activate_runtime(conf):
    global BACKEND, GATEWAY, GATEWAY_STOP_TIMEOUT
    BACKEND, GATEWAY = conf['private_port'], conf['public_port']
    # 指定的寬限時間照用；沒有指定時取預設值，且至少比 Gateway 自己的 shutdown_grace 多 15 秒。
    GATEWAY_STOP_TIMEOUT = limits.given('RISU_GATEWAY_GRACE_SECONDS') or max(
        limits.DEFAULTS['RISU_GATEWAY_GRACE_SECONDS'], conf['shutdown_grace'] + 15)


def live_gateways():
    return [kind for kind in ('nginx', 'caddy') if owned(kind)]


def listening_inodes(port):
    found = set()
    for network in ('tcp', 'tcp6'):
        for line in Path('/proc/net/' + network).read_text().splitlines()[1:]:
            fields = line.split()
            if fields[3] == '0A' and int(fields[1].rsplit(':', 1)[1], 16) == port:
                found.add(fields[9])
    return found


def process_socket_inodes(pid):
    sockets = set()
    for entry in Path(f'/proc/{pid}/fd').iterdir():
        try:
            target = os.readlink(entry)
        except FileNotFoundError:
            continue
        match = re.fullmatch(r'socket:\[([0-9]+)\]', target)
        if match:
            sockets.add(match.group(1))
    return sockets


def check_ownership(target=None, old=None):
    # Confirm actual listener socket ownership, not merely an unrelated live PID.
    permitted = set()
    for kind in ('llama', 'vllm', 'nginx', 'caddy'):
        process = owned(kind)
        if not process:
            continue
        pending = [process['pid']]
        seen = set()
        while pending:
            pid = pending.pop()
            if pid in seen:
                continue
            seen.add(pid)
            with contextlib.suppress(FileNotFoundError, ProcessLookupError):
                permitted.update(process_socket_inodes(pid))
                if kind == 'vllm':
                    pending.extend(process_children(pid))
    ports = set()
    for conf in (runtime_config(old), runtime_config(target or old)):
        ports.update((conf['private_port'], conf['public_port']))
    for port in ports:
        inodes = listening_inodes(port)
        if (inodes and not inodes.issubset(permitted)) or (busy(port, '0.0.0.0') and not inodes):
            raise RuntimeError(f'Port {port} 已由其他服務占用；未停止、接管或發送 API Key 給該服務。請確認範本預設服務或選用其他 Port。')


def audit_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location('cantus_nginx_audit', APP / 'scripts/nginx-audit.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def nginx_audit(installed_only=False, require_running=False):
    module = audit_module()
    report, code = module.audit(require_running=require_running, installed_only=installed_only)
    report_path = APP / 'logs/nginx-audit.json'
    write_json(report_path, report)
    if code:
        if report['overall'] == 'UNKNOWN_RUNTIME':
            installed = report.get('installed', {}).get('status', 'UNKNOWN')
            running = report.get('running', {})
            status = running.get('status', 'UNKNOWN')
            errors = running.get('inspection_errors', 'UNKNOWN')
            raise RuntimeError(f'Nginx 執行中程序稽核未完成：UNKNOWN_RUNTIME；已安裝套件={installed}，'
                               f'執行中程序={status}，/proc 檢查錯誤={errors}。詳見 {report_path}。'
                               '容器權限可能限制讀取 /proc；未把 UNKNOWN 視為通過。'
                               '可改用 Caddy，或請管理者確認程序檢查權限。')
        raise RuntimeError('Nginx 未通過已查核安全基準：' + report['overall'] + f'；詳見 {report_path}。可改用 Caddy，或先處理原廠套件來源／版本。')
    return report

def reject_unmanaged_nginx():
    master = owned('nginx')
    root_pid = master['pid'] if master else None
    for entry in Path('/proc').glob('[0-9]*'):
        try:
            if (entry / 'comm').read_text().strip() != 'nginx':
                continue
            pid = int(entry.name)
            cursor, visited = pid, set()
            while cursor > 1 and cursor not in visited and cursor != root_pid:
                visited.add(cursor)
                text = Path(f'/proc/{cursor}/stat').read_text()
                cursor = int(text[text.rfind(')') + 2:].split()[1])
            if cursor != root_pid:
                raise RuntimeError('發現非本腳本管理的 Nginx 程序；為避免套件升級影響其他服務，請先由原管理方式處理，或選 Caddy。')
        except (FileNotFoundError, ProcessLookupError):
            continue


def package_command(command):
    environment = clean_env()
    environment.update(DEBIAN_FRONTEND='noninteractive', NEEDRESTART_MODE='l', LC_ALL='C')
    with (APP / 'logs/package-install.log').open('ab') as log:
        result = subprocess.run(command, stdout=log, stderr=log, env=environment)
    if result.returncode:
        raise RuntimeError('原廠套件安裝／更新失敗；舊服務尚未停止，詳見 logs/package-install.log。')


@contextlib.contextmanager
def block_package_service_actions():
    # Package maintainer scripts must not restart either our old server or an
    # unrelated service. Restore an existing policy byte-for-byte afterward.
    policy = Path('/usr/sbin/policy-rc.d')
    package_lock = Path('/workspace/cantus-package-install.lock').open('a')
    try:
        fcntl.flock(package_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        package_lock.close()
        raise RuntimeError('另一份課堂部署正在更新系統套件；請稍後重試，舊服務未停止。') from None
    existed = policy.exists() or policy.is_symlink()
    link = os.readlink(policy) if policy.is_symlink() else None
    metadata = policy.lstat() if existed else None
    original = policy.read_bytes() if existed and link is None else None
    installed = f'#!/bin/sh\n# Temporary Cantus policy for {APP}\nexit 101\n'.encode()
    backup = APP / 'tmp/policy-rc.d.backup.json'
    if backup.exists():
        package_lock.close()
        raise RuntimeError(f'發現上次中斷的套件服務策略備份：{backup}。請管理者依備份恢復 /usr/sbin/policy-rc.d 後移除備份，再重跑。')
    import base64
    write_json(backup, {'existed': existed, 'symlink': link,
                       'content_base64': base64.b64encode(original).decode() if original is not None else None,
                       'mode': metadata.st_mode & 0o7777 if metadata else None,
                       'uid': metadata.st_uid if metadata else None,
                       'gid': metadata.st_gid if metadata else None})
    temp = policy.with_name('.cantus-policy-' + secrets.token_hex(8))
    temp.write_bytes(installed)
    temp.chmod(0o755)
    os.replace(temp, policy)
    try:
        yield
    finally:
        try:
            if policy.is_symlink() or policy.read_bytes() != installed:
                raise RuntimeError('套件安裝期間 policy-rc.d 被其他程序修改；未覆寫該檔，原策略備份保留在 tmp/policy-rc.d.backup.json。')
            if not existed:
                policy.unlink()
            elif link is not None:
                temp.symlink_to(link)
                os.replace(temp, policy)
            else:
                temp.write_bytes(original)
                os.chmod(temp, metadata.st_mode & 0o7777)
                os.chown(temp, metadata.st_uid, metadata.st_gid)
                os.replace(temp, policy)
            backup.unlink()
        finally:
            package_lock.close()


def install_venv_package():
    if not shutil.which('apt-get'):
        raise RuntimeError('範本缺少 python3-venv 且沒有 apt-get；請安裝對應 Python 的 venv／ensurepip，或使用支援 apt 的 Debian／Ubuntu 準備流程。')
    options = ['-o', 'Acquire::AllowInsecureRepositories=false',
               '-o', 'Acquire::AllowDowngradeToInsecureRepositories=false',
               '-o', 'APT::Get::AllowUnauthenticated=false']
    package_command(['apt-get', *options, 'update'])
    with block_package_service_actions():
        package_command(['apt-get', *options, 'install', '-y', '--no-install-recommends', 'python3-venv'])


def install_nginx():
    module = audit_module()
    release = module.os_release()
    baseline = module.VENDOR_BASELINES.get((release.get('ID'), release.get('VERSION_ID')))
    if not baseline or not shutil.which('apt-get'):
        raise RuntimeError('此 OS 不在已查核 Nginx 套件基準內。請使用 Caddy，或由管理者建立並驗證原廠安全基準。')
    reject_unmanaged_nginx()
    existing = shutil.which('nginx')
    if existing:
        package = module.find_package(Path(existing).resolve())
        if not package or not re.fullmatch(baseline[2], package['version']):
            raise RuntimeError('現有 Nginx 不是已查核的原廠套件系譜；不覆寫自訂／PPA binary，請使用 Caddy 或人工處理。')
    options = ['-o', 'Acquire::AllowInsecureRepositories=false',
               '-o', 'Acquire::AllowDowngradeToInsecureRepositories=false',
               '-o', 'APT::Get::AllowUnauthenticated=false']
    say('更新原廠 Nginx 套件索引與安全修補；舊服務保持執行……')
    package_command(['apt-get', *options, 'update'])
    global_policy = module.run(['apt-cache', 'policy'])
    if not global_policy or global_policy.returncode:
        raise RuntimeError('無法驗證 apt 原廠來源。')
    releases = module.release_indexes(global_policy.stdout)
    codename, minimum, lineage = baseline
    vendor = 'Ubuntu' if release['ID'] == 'ubuntu' else 'Debian'
    codenames = {codename, codename + '-security', codename + '-updates'}
    packages = {'nginx'}
    installed = module.nginx_source_packages()
    if installed is None:
        raise RuntimeError('無法讀取 Nginx 相依模組套件狀態。')
    packages.update(item['name'] for item in installed)
    specifications = []
    for package in sorted(packages):
        policy = module.run(['apt-cache', 'policy', package])
        if not policy or policy.returncode:
            raise RuntimeError('無法驗證 Nginx 套件候選版本。')
        versions = re.findall(r'^\s+(?:\*\*\*\s+)?(\S+)\s+[0-9]+\s*$', policy.stdout, re.MULTILINE)
        accepted = []
        for version in versions:
            if not re.fullmatch(lineage, version) or not module.version_meets(version, minimum):
                continue
            indexes = module.package_indexes(policy.stdout, version)
            if any(releases.get(index, {}).get('o') == vendor and releases.get(index, {}).get('n') in codenames for index in indexes):
                accepted.append(version)
        if not accepted:
            raise RuntimeError(f'{package} 找不到達安全基準的原廠版本；停止部署且保留舊服務。')
        selected = accepted[0]
        for version in accepted[1:]:
            if module.version_meets(version, selected):
                selected = version
        specifications.append(package + '=' + selected)
    with block_package_service_actions():
        package_command(['apt-get', *options, '-o', 'Dpkg::Options::=--force-confold',
                         'install', '-y', '--no-install-recommends', *specifications])
    nginx_audit(installed_only=True)
    import pwd
    user = pwd.getpwnam('www-data')
    for folder in (APP / 'tmp/client', APP / 'tmp/proxy'):
        folder.mkdir(parents=True, exist_ok=True)
        os.chown(folder, user.pw_uid, user.pw_gid)
        folder.chmod(0o700)
    return str(Path(shutil.which('nginx')).resolve())


def install_caddy(conf):
    import platform
    import tarfile
    version = os.getenv('CADDY_VERSION') or conf.get('caddy_version', '2.11.9')
    if not re.fullmatch(r'2\.[0-9]+\.[0-9]+', version):
        raise ValueError('CADDY_VERSION 必須是明確版本，例如 2.11.9。')
    if tuple(int(part) for part in version.split('.')) < (2, 11, 9):
        raise ValueError('Caddy 版本低於 2026-11-20 已查核基準 2.11.9；請選 2.11.9 或較新版本並同步官方 SHA-256。')
    architecture = {'x86_64': 'amd64', 'aarch64': 'arm64'}.get(platform.machine())
    if not architecture:
        raise RuntimeError('Caddy 快速部署只支援 Linux AMD64 / ARM64。')
    reviewed = {
        'amd64': '5b8cb7faf8726a2028ad96a66e54e6e81e8f361bc6175e5d22bbd997cc5177fb',
        'arm64': '5e377cff994fc9362a6fcf695c53f226cfca3a3ef85bd3a3687cf252d6310165',
    }
    digest = os.getenv('CADDY_SHA256_' + architecture.upper()) or (
        reviewed[architecture] if version == '2.11.9' else conf.get('caddy_archive_sha256', '') if version == conf.get('caddy_version') else '')
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('更換 Caddy 版本時，請同步填入該架構官方 CADDY_SHA256_AMD64 / ARM64。')
    asset = f'caddy_{version}_linux_{architecture}.tar.gz'
    archive = APP / 'cache' / asset
    url = f'https://github.com/caddyserver/caddy/releases/download/v{version}/{asset}'
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        say(f'下載 Caddy {version}（{architecture}）並比對已查核 SHA-256……')
        temporary = archive.with_suffix('.download')
        try:
            with build_opener().open(url, timeout=60) as response, temporary.open('wb') as output:
                shutil.copyfileobj(response, output)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != digest:
                raise RuntimeError('Caddy SHA-256 不符，拒絕執行下載內容。')
            temporary.replace(archive)
        finally:
            temporary.unlink(missing_ok=True)
    binary = APP / 'bin' / ('caddy-' + version)
    temporary = binary.with_suffix('.new')
    with tarfile.open(archive, 'r:gz') as bundle:
        member = bundle.getmember('caddy')
        if not member.isfile() or member.size > 268435456:
            raise RuntimeError('Caddy 官方 archive 結構異常。')
        with bundle.extractfile(member) as source, temporary.open('wb') as output:
            shutil.copyfileobj(source, output)
    temporary.chmod(0o700)
    result = subprocess.run([str(temporary), 'version'], capture_output=True, text=True, timeout=20, env=clean_env())
    if result.returncode or not result.stdout.startswith('v' + version + ' '):
        temporary.unlink(missing_ok=True)
        raise RuntimeError('Caddy binary 版本檢查失敗。')
    temporary.replace(binary)
    conf.update(caddy_version=version, caddy_archive_sha256=digest)
    write_json(APP / 'logs/caddy-install.json', {'version': version, 'architecture': architecture,
               'archive_sha256': digest, 'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
               'source': url, 'reviewed_on': '2026-11-20'})
    return str(binary)


def prepare_gateway(conf, install=False):
    if conf['gateway_kind'] == 'caddy':
        conf['gateway_binary'] = install_caddy(conf)
    elif install:
        conf['gateway_binary'] = install_nginx()
    else:
        nginx_audit(installed_only=True)
        conf['gateway_binary'] = str(Path(shutil.which('nginx')).resolve())


def gateway_path(conf):
    return APP / ('caddy/Caddyfile' if conf['gateway_kind'] == 'caddy' else 'nginx/nginx.conf')


def gateway_text(conf, rows):
    validate_rows(rows)
    public, private = conf['public_port'], conf['private_port']
    body, connect, response = conf['body_limit'], conf['connect_timeout'], conf['response_timeout']
    backend_key = vllm_backend_key() if conf.get('engine') == 'vllm' else None
    if conf['gateway_kind'] == 'caddy':
        upstream_auth = f'header_up Authorization "Bearer {backend_key}"' if backend_key else ''
        keys = '|'.join(key for _, key in rows)
        # Key alphabet excludes Caddyfile interpolation/control characters.
        return '''{
    admin off
    persist_config off
    auto_https off
    grace_period @@GRACE@@s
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
http://:@@PUBLIC@@ {
    bind @@BIND@@
    @unauthorized {
        # Caddy's header placeholder joins duplicate values with a comma.
        # Match that entire value: repeated Authorization fields cannot pass.
        not vars_regexp auth {http.request.header.Authorization} "^Bearer (?:@@KEYS@@)$"
    }
    @models {
        method GET
        path_regexp models ^/v1/models$
    }
    @inference {
        method POST
        path_regexp inference ^/v1/(chat/completions|completions)$
    }
    route {
        header Cache-Control no-store
        respond @unauthorized "Unauthorized" 401
        request_body {
            max_size @@BODY@@
        }
        reverse_proxy @models 127.0.0.1:@@PRIVATE@@ {
            @@UPSTREAM_AUTH@@
            transport http {
                dial_timeout @@CONNECT@@s
                response_header_timeout @@RESPONSE@@s
                read_timeout @@RESPONSE@@s
                write_timeout @@RESPONSE@@s
            }
        }
        reverse_proxy @inference 127.0.0.1:@@PRIVATE@@ {
            @@UPSTREAM_AUTH@@
            transport http {
                dial_timeout @@CONNECT@@s
                response_header_timeout @@RESPONSE@@s
                read_timeout @@RESPONSE@@s
                write_timeout @@RESPONSE@@s
            }
        }
        respond "Not Found" 404
    }
}
'''.replace('@@UPSTREAM_AUTH@@', upstream_auth).replace('@@BIND@@', conf.get('gateway_bind', '0.0.0.0')).replace('@@PUBLIC@@', str(public)).replace('@@PRIVATE@@', str(private)).replace('@@KEYS@@', keys).replace('@@BODY@@', str(body)).replace('@@CONNECT@@', str(connect)).replace('@@RESPONSE@@', str(response)).replace('@@GRACE@@', str(conf['shutdown_grace']))
    upstream_auth = f'"Bearer {backend_key}"' if backend_key else '$http_authorization'
    keys = '\n'.join(f'        "~^Bearer {key}$" "{ident}";' for ident, key in rows)
    return '''user www-data;
worker_processes auto;
daemon off;
pid /workspace/student-llm/run/nginx.pid;
error_log /workspace/student-llm/logs/nginx-error.log warn;
events { worker_connections 4096; }
http {
    default_type application/json;
    server_tokens off;
    map $http_authorization $classroom_id {
        default "";
@@KEYS@@
    }
    log_format classroom '$remote_addr $request_method $uri $status $request_time student=$classroom_id';
    access_log /workspace/student-llm/logs/nginx-access.log classroom;
    client_body_temp_path /workspace/student-llm/tmp/client;
    proxy_temp_path /workspace/student-llm/tmp/proxy;
    server {
        listen @@BIND@@:@@PUBLIC@@;
        server_name _;
        client_max_body_size @@BODY@@;
        proxy_http_version 1.1;
        proxy_connect_timeout @@CONNECT@@s;
        proxy_read_timeout @@RESPONSE@@s;
        proxy_send_timeout @@RESPONSE@@s;
        proxy_buffering off;
        proxy_request_buffering off;
        proxy_cache off;
        proxy_next_upstream off;
        proxy_set_header Authorization @@UPSTREAM_AUTH@@;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        add_header Cache-Control "no-store" always;
        location = /v1/models {
            if ($request_method != GET) { return 405; }
            if ($classroom_id = "") { return 401; }
            proxy_pass http://127.0.0.1:@@PRIVATE@@;
        }
        location ~ ^/v1/(chat/completions|completions)$ {
            if ($request_method != POST) { return 405; }
            if ($classroom_id = "") { return 401; }
            proxy_pass http://127.0.0.1:@@PRIVATE@@;
        }
        location / { return 404; }
    }
}
'''.replace('/workspace/student-llm', str(APP)).replace('@@UPSTREAM_AUTH@@', upstream_auth).replace('@@BIND@@', conf.get('gateway_bind', '0.0.0.0')).replace('@@PUBLIC@@', str(public)).replace('@@PRIVATE@@', str(private)).replace('@@KEYS@@', keys).replace('@@BODY@@', str(body)).replace('@@CONNECT@@', str(connect)).replace('@@RESPONSE@@', str(response))


def gateway_config(conf, rows, candidate=False):
    destination = gateway_path(conf)
    if candidate:
        destination = destination.with_name(destination.name + '.candidate')
    write_private(destination, gateway_text(conf, rows))
    if conf['gateway_kind'] == 'caddy':
        command = [conf['gateway_binary'], 'validate', '--config', str(destination), '--adapter', 'caddyfile']
    else:
        command = [conf['gateway_binary'], '-p', str(APP) + '/', '-c', str(destination), '-t']
    result = subprocess.run(command, capture_output=True, text=True, timeout=30, env=clean_env())
    write_private(APP / 'logs/gateway-config-test.log', result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError('Gateway 設定驗證失敗；舊服務尚未停止，詳見私有 logs/gateway-config-test.log。')
    return destination


def stop_gateways():
    for kind in ('nginx', 'caddy'):
        stop(kind)


def start_gateway(conf, audit=True):
    kind = conf['gateway_kind']
    if owned(kind):
        return
    if live_gateways():
        raise RuntimeError('另一個受管理 Gateway 仍在執行；拒絕同時啟動。')
    check_ownership(conf, conf)
    if kind == 'caddy':
        command = [conf['gateway_binary'], 'run', '--config', str(gateway_path(conf)), '--adapter', 'caddyfile']
    else:
        command = [conf['gateway_binary'], '-p', str(APP) + '/', '-c', str(gateway_path(conf))]
    spawn(kind, command)
    wait_for(kind, GATEWAY, '/v1/models', 401)
    if kind == 'nginx' and audit:
        nginx_audit(require_running=True)


def restore_state(old, rows, was_llama, was_gateway, snapshots):
    stop_gateways()
    stop_backends()
    for path, content in snapshots.items():
        if content is None:
            path.unlink(missing_ok=True)
        else:
            write_private(path, content)
    if not old:
        return
    old = runtime_config(old)
    activate_runtime(old)
    if was_llama:
        start_backend(old)
    if was_gateway:
        # Legacy binary/config paths remain available for an explicit rollback.
        start_gateway(old, audit=False)
    if was_llama and was_gateway:
        verify(old, rows)


def gateway_snapshots():
    paths = [APP / 'nginx/nginx.conf', APP / 'caddy/Caddyfile']
    return {path: path.read_text() if path.exists() else None for path in paths}


def store_keys(rows):
    validate_rows(rows)
    if not CLASSROOM:
        if len(rows) != 1:
            raise ValueError('學生版只管理一把 API Key。')
        write_private(KEY, rows[0][1] + '\n')
        return
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(['student_id', 'api_key'])
    writer.writerows(rows)
    write_private(ROSTER, output.getvalue())
    write_private(KEY, ''.join(key + '\n' for _, key in rows))


def usable_key():
    """單一 API Key 檔裡去掉前後空白的 Key。不能用或讀不到就丟出例外，檔案留在原處。"""
    try:
        # 不是一般檔案（資料夾、FIFO、指向不存在的 link）時不開啟它。
        found = USABLE_KEY.fullmatch(KEY.read_bytes()) if KEY.is_file() else None
    except OSError:
        raise RuntimeError(f'讀不到 API Key 檔：{KEY}。檔案與服務都沒有變動。') from None
    if not found:
        raise ValueError(f'API Key 檔的內容不能用：{KEY}。它必須是一行英文字母、數字、- 或 _。檔案與服務都沒有變動。')
    return found[1].decode('ascii')


def read_keys(create=False):
    if not CLASSROOM:
        if not KEY.exists():
            if not create:
                raise ValueError('找不到 API Key；請先完成部署。')
            store_keys([('teacher', 'sk-' + secrets.token_urlsafe(32))])
        rows = [('teacher', usable_key())]
        validate_rows(rows)
        KEY.chmod(0o600)
        return rows
    if KEY.exists() != ROSTER.exists():
        raise ValueError('api-keys.txt 與 student-keys.csv 只有一份存在；不覆寫既有金鑰，請檢查備份。')
    if not KEY.exists():
        if not create:
            raise ValueError('找不到班級金鑰；請先完成部署。')
        count = positive('STUDENT_COUNT', 40, 500)
        rows = [('teacher', 'sk-' + secrets.token_urlsafe(32))]
        rows += [(f'student-{i:02d}', 'sk-' + secrets.token_urlsafe(32)) for i in range(1, count + 1)]
        store_keys(rows)
        return rows
    with ROSTER.open(newline='', encoding='utf-8') as handle:
        reader = csv.reader(handle)
        if next(reader, None) != ['student_id', 'api_key']:
            raise ValueError('student-keys.csv 欄位不符；保留原檔。')
        rows = list(reader)
    if any(len(row) != 2 for row in rows):
        raise ValueError('student-keys.csv 資料格式錯誤。')
    rows = [(row[0], row[1]) for row in rows]
    validate_rows(rows)
    if KEY.read_bytes() != ''.join(key + '\n' for _, key in rows).encode():
        raise ValueError('兩份金鑰檔不一致（包含 CRLF 或空白差異）；保留原檔，不自動覆寫。')
    KEY.chmod(0o600)
    ROSTER.chmod(0o600)
    return rows


def clean_env():
    environment = {k: v for k, v in os.environ.items()
                   if k not in ('VLLM_API_KEY', 'HF_TOKEN', 'HUGGING_FACE_HUB_TOKEN', 'LLAMA_API_KEY', 'CLASS_LLM_API_KEY', 'OPENAI_API_KEY')
                   and not k.startswith('LLAMA_ARG_')}
    environment['XDG_DATA_HOME'] = str(APP / 'data')
    environment['XDG_CONFIG_HOME'] = str(APP / 'caddy')
    return environment


def announce(conf, rows):
    say('')
    say(f"部署完成；Model：{conf['name']}；引擎：{conf.get('engine', 'llama.cpp')}；Gateway：{conf['gateway_kind']}")
    say(f"本機 Base URL：http://127.0.0.1:{conf['public_port']}/v1")
    if conf.get('engine') == 'vllm':
        say(f'vLLM 後端日誌：{APP}/logs/vllm.log')
    if conf.get('base_url'):
        say('你提供的公開 Base URL（尚未外部驗證）：' + conf['base_url'])
    say(f"請將已驗證的 HTTPS 入口轉送至 Gateway HTTP {conf['public_port']}；後端不對外公開。若用雲端入口，取消互動式登入頁，複製實際 HTTPS 網址並加 /v1。")
    say(f"Backend {conf['private_port']} 保持不公開。沒有 RPS/RPM 限流；硬體與槽位仍有限。")
    say('Cantus 學生端 .env：OPENAI_BASE_URL 填已驗證的公開 HTTPS 網址；')
    say('  OPENAI_MODEL=' + conf['name'] + '；OPENAI_API_KEY 填各人自己的 Key。')
    say(f'服務管理：bash {APP}/service.sh status|restart|stop|verify')
    say('Gateway 設定：' + str(gateway_path(conf)) + '（含金鑰，不要分享）')
    if CLASSROOM:
        say(f'班級金鑰表：{ROSTER}（請勿整份分享給學生）')
        say(f'單人 Key：bash {APP}/service.sh key student-01')
        say('teacher 是分配標籤，沒有額外 API 管理權限。最後一行是老師的 API Key：')
        print(selected_key(rows, 'teacher'), flush=True)
    else:
        say(f'API Key 檔案：{KEY}（內容不顯示）')


def change_keys(action, value, old, rows):
    if not CLASSROOM:
        raise ValueError('此管理動作只適用教師版。')
    changed, previous = list(rows), None
    if action == 'rotate-key':
        previous = selected_key(rows, value)
        changed = [(ident, 'sk-' + secrets.token_urlsafe(32) if ident == value else key) for ident, key in rows]
    else:
        if not value or not value.isdecimal() or not 1 <= int(value) <= 500:
            raise ValueError('add-students 後方請填新增學生數量（1–500）。')
        numbers = [int(ident.split('-')[1]) for ident, _ in rows if ident.startswith('student-')]
        first = max(numbers, default=0) + 1
        last = first + int(value) - 1
        if last > 500 or len(rows) + int(value) > 501:
            raise ValueError('本課腳本最多管理 500 個學生代號。')
        changed += [(f'student-{i:02d}', 'sk-' + secrets.token_urlsafe(32)) for i in range(first, last + 1)]
    validate_rows(changed)
    was_llama, was_gateway = bool(owned('llama') or owned('vllm')), bool(live_gateways())
    if not (was_llama and was_gateway):
        raise RuntimeError('修改金鑰前，請先用 restart 啟動服務並確認 verify 通過。')
    prepare_gateway(old, install=False)
    candidate = gateway_config(old, changed, candidate=True)
    snapshots = gateway_snapshots()
    say('新 Gateway 設定已驗證；現在更新金鑰並重新載入，進行中的請求會中斷。')
    try:
        stop_gateways()
        stop_backends()
        store_keys(changed)
        candidate.replace(gateway_path(old))
        start_backend(old)
        start_gateway(old)
        verify(old, changed, revoked=previous)
        write_json(CONFIG, old)
    except BaseException:
        say('新金鑰設定未通過；嘗試恢復原金鑰與服務……')
        # Stop new readers before restoring the two private key files.
        with contextlib.suppress(Exception): stop_gateways()
        with contextlib.suppress(Exception): stop_backends()
        store_keys(rows)
        try:
            restore_state(old, rows, was_llama, was_gateway, snapshots)
            say('原金鑰與服務已恢復。')
        except Exception:
            say('原金鑰檔已恢復，但服務恢復失敗；請檢查私有日誌後執行 restart。')
        raise
    if action == 'rotate-key':
        say(f'{value} 的新金鑰已生效；舊金鑰的推論與 Gateway 均已拒絕。')
        print(selected_key(changed, value), flush=True)
    else:
        say(f'已新增 student-{first:02d} 到 student-{last:02d}；既有金鑰均保留。')
        say('以 key student-XX 逐人查看；完整表格仍保存在 secrets/student-keys.csv。')


def main(action, value=None):
    saved = config()
    old = runtime_config(saved) if saved else None
    activate_runtime(runtime_config(saved))
    if action == 'key':
        if not CLASSROOM:
            raise ValueError('學生版金鑰保存在 secrets/api-key.txt。')
        print(selected_key(read_keys(), value), flush=True)
        return
    if action == 'status':
        for kind in ('llama', 'vllm', 'nginx', 'caddy'):
            process = owned(kind)
            say(f"{kind}: " + (f"running PID {process['pid']}" if process else 'stopped'))
        say('模型：' + (old['name'] if old else '尚未部署'))
        if old:
            say('推論引擎：' + old.get('engine', 'llama.cpp'))
            say(f"Gateway：{old['gateway_kind']}；公開 Port：{GATEWAY}；Backend：{BACKEND}")
            if CLASSROOM:
                say(f'學生金鑰數：{len(read_keys())-1}；未顯示金鑰內容。')
        return
    check_ownership(old, old)
    if action == 'model-source':
        print(requested_source(saved))
        return
    if action == 'dependencies':
        install_venv_package()
        return
    if action == 'check':
        # Used before shell dependency installs; includes newly requested ports.
        check_ownership(runtime_config(saved, use_overrides=True), old)
        return
    if action == 'check-key':
        # 在安裝依賴與下載之前檢查：不能用的 Key 檔讓動作在這裡結束。首次部署沒有 Key 檔時留到之後建立。
        if old or KEY.exists():
            read_keys()
        return
    if action == 'stop':
        stop_gateways()
        stop_backends()
        say('本腳本管理的服務已停止；模型、設定與金鑰均保留。')
        return
    if action != 'deploy' and not old:
        raise RuntimeError('請先完成首次部署。')
    if action == 'verify':
        test_conf = old.copy()
        if os.getenv('CLASSROOM_TEST_MAX_TOKENS'):
            test_conf['test_tokens'] = positive('CLASSROOM_TEST_MAX_TOKENS', 512, 4096)
        verify(test_conf, read_keys())
        if old['gateway_kind'] == 'nginx':
            nginx_audit(require_running=True)
        say('本機驗證完成。公開 HTTPS 入口仍需從學生電腦驗證。')
        return
    if action in ('rotate-key', 'add-students'):
        change_keys(action, value, old, read_keys())
        return
    target = old.copy() if action == 'restart' else input_config(saved, action)
    target['base_url'] = input_base_url(target)
    # Keep runtime settings across a switch, but never inherit the other source's model.
    model_fields = ('repo', 'file', 'revision', 'commit', 'path', 'local_model_path', 'vault_model_path', 'llama_options')
    previous_runtime = {k: v for k, v in (old or {}).items() if k not in model_fields}
    target = runtime_config({**previous_runtime, **target}, use_overrides=True)
    target.setdefault('model_source', 'huggingface')
    # A new configuration has no legacy engine to inherit.
    if not saved and not os.getenv('GATEWAY_KIND'):
        target['gateway_kind'] = 'caddy'
    for field, env, fallback, upper in [('context', 'CTX_SIZE', 8192, 1048576),
                                         ('parallel', 'PARALLEL', 2, 64),
                                         ('test_tokens', 'CLASSROOM_TEST_MAX_TOKENS', 512, 4096)]:
        if os.getenv(env):
            target[field] = positive(env, fallback, upper)
        else:
            target.setdefault(field, fallback)
    if type(target['context']) is not int or not 1024 <= target['context'] <= 1048576:
        raise ValueError('CTX_SIZE 請填 1,024 至 1,048,576 之間的整數（tokens）。')
    check_ownership(target, old)
    engine = target.setdefault('engine', 'llama.cpp')
    saved_binary = old if old and old.get('engine', 'llama.cpp') == engine else None
    if engine == 'vllm':
        target.pop('llama_options', None)
        target['binary'] = vllm_binary(saved_binary, target)
        target['extra'] = []
    else:
        binary, help_text = server_binary(saved_binary)
        target['binary'] = binary
        target['extra'] = [flag for flag in ['--cont-batching', '--no-ui', '--no-slots'] if flag in help_text]
        # Restarts reuse the saved pair. A model switch starts with fresh options.
        if action == 'switch' or (action == 'deploy' and
                any(k in os.environ for k in ('SPEC_MODE', 'MMPROJ_PATH'))):
            target['llama_options'] = requested_llama_options()
        options = target.get('llama_options', {})
        target['extra'].extend(llama_option_args(options, help_text))
    if action == 'deploy' and old:
        identity = ('repo', 'file', 'revision', 'local_model_path', 'vault_model_path', 'name', 'context', 'parallel', 'gpu_layers', 'binary', 'extra')
        if target['model_source'] != old.get('model_source', 'huggingface') or any(target.get(k) != old.get(k) for k in identity):
            raise RuntimeError('已有部署且模型參數不同。請使用 switch 動作；Gateway 與 Port 可在 deploy / restart 明確調整。')
        target.update({field: old[field] for field in ('path', 'commit') if field in old})
    # Install/version audit and config validation all happen before stopping old services.
    prepare_gateway(target, install=action in ('deploy', 'switch'))
    source = target['model_source']
    if source in ('local', 'vault'):
        field = 'local_model_path' if source == 'local' else 'vault_model_path'
        target['path'] = existing_model_path(target[field], engine, source)
        if action == 'deploy' and old and target['path'] != old.get('path'):
            raise ValueError('已下載模型的路徑現在指向另一份權重。請使用 switch 載入並驗證新模型。')
        say(f"使用伺服器上已有的模型：{target['path']}")
    elif action == 'switch' or (action == 'deploy' and not old):
        download(target)
    elif engine == 'vllm':
        transformers_directory(target['path'])
    elif not Path(target['path']).is_file():
        raise RuntimeError('原模型檔不存在；請重新下載／部署。')
    rows = read_keys(create=not old)
    if CLASSROOM and old and os.getenv('STUDENT_COUNT') and os.getenv('STUDENT_COUNT') != str(len(rows)-1):
        say('既有金鑰數保持不變；新增學生請用 add-students。')
    candidate = gateway_config(target, rows, candidate=True)
    snapshots = gateway_snapshots()
    was_llama, was_gateway = bool(owned('llama') or owned('vllm')), bool(live_gateways())
    memory_changed = old and engine == 'vllm' and any(
        target.get(field) != old.get(field) for field, _ in VLLM_MEMORY_SETTINGS
    )
    # llama-server 啟動時才讀 Key：Key 檔改過就要重啟它。
    key_changed = ENGINE_KEY.exists() and ENGINE_KEY.read_text().strip() != rows[0][1]
    restart_backend = action in ('switch', 'restart') or bool(
        old and (target['private_port'] != old['private_port'] or memory_changed or key_changed)
    )
    try:
        if was_gateway or (restart_backend and was_llama):
            say('模型與 Gateway 預檢已完成；現在切換服務，進行中的請求會中斷。')
        stop_gateways()
        if restart_backend:
            stop_backends()
        candidate.replace(gateway_path(target))
        activate_runtime(target)
        start_backend(target)
        start_gateway(target)
        verify(target, rows)
        write_json(CONFIG, target)
    except BaseException:
        say('新設定未通過，嘗試恢復原設定與服務狀態……')
        try:
            restore_state(old, rows, was_llama, was_gateway, snapshots)
            say('原服務狀態已恢復。' if old else '首次部署未完成；已停止本次建立的服務。')
        except Exception:
            say('服務恢復失敗；原設定與金鑰仍保留，請檢查私有日誌。')
        raise
    announce(target, rows)


def verify_stream(conf, key):
    payload = {'model': conf['name'], 'messages': [{'role': 'user', 'content': 'Reply OK'}],
               'max_tokens': 32, 'stream': True}
    headers = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
               'Accept': 'text/event-stream'}
    req = Request(f'http://127.0.0.1:{GATEWAY}/v1/chat/completions',
                  data=json.dumps(payload).encode(), headers=headers)
    saw_data, saw_done = False, False
    reply_limit = limits.limit('RISU_REPLY_LIMIT_SECONDS')
    with HTTP.open(req, timeout=reply_limit) as response:
        if response.status != 200 or 'text/event-stream' not in response.headers.get('Content-Type', '').lower():
            raise RuntimeError('SSE 回應狀態或 Content-Type 不正確。')
        deadline = time.monotonic() + reply_limit
        for raw in response:
            if time.monotonic() > deadline:
                raise RuntimeError('SSE 測試超時。')
            if not raw.startswith(b'data:'):
                continue
            data = raw[5:].strip()
            if data == b'[DONE]':
                saw_done = True
                break
            if data:
                event = json.loads(data)
                for choice in event.get('choices', []):
                    delta = choice.get('delta') or {}
                    saw_data = saw_data or any(isinstance(delta.get(field), str) and delta[field]
                                               for field in ('content', 'reasoning_content', 'reasoning'))
    if not (saw_data and saw_done):
        raise RuntimeError('未收到 SSE 文字事件及 [DONE]；不視為完整串流成功。')
    say('SSE 串流事件與結束訊號驗證通過；公開入口仍需從學生端確認即時送達。')


if __name__ == '__main__':
    if sys.argv[1:2] == ['supervise-vllm']:
        sys.exit(supervise_vllm(sys.argv[2:]))
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['deploy', 'switch', 'restart', 'status', 'stop', 'check', 'check-key', 'dependencies', 'model-source', 'verify', 'key', 'rotate-key', 'add-students'])
    parser.add_argument('value', nargs='?')
    args = parser.parse_args()
    if args.action in ('key', 'rotate-key', 'add-students') and not args.value:
        parser.error(args.action + ' 需要學生代號或人數。')
    if args.action not in ('key', 'rotate-key', 'add-students') and args.value:
        parser.error('此動作不接受第二個參數。')
    os.umask(0o077)
    with (APP / 'run/manager.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('已有部署／切換／金鑰管理程序執行中。')
        try:
            with contextlib.suppress(Exception): HIDDEN.append(usable_key())
            main(args.action, args.value)
        except KeyboardInterrupt:
            print('\n已中止。', file=sys.stderr)
            sys.exit(130)
        except Exception as exc:
            detail = shown(exc)
            sensitive = [os.getenv('CLASS_LLM_API_KEY', ''), os.getenv('OPENAI_API_KEY', '')]
            for secret in sensitive:
                if secret:
                    detail = detail.replace(secret, '[REDACTED]')
            print('[ERROR] ' + detail, file=sys.stderr)
            sys.exit(1)
CANTUS_MANAGER_PY
chmod 700 "$APP/manager.py.tmp"
mv -f "$APP/manager.py.tmp" "$APP/manager.py"
# Refuse unknown listeners before dependency installation or service changes.
if [[ "$ACTION" != key && "$ACTION" != status ]]; then
  python3 "$APP/manager.py" check
fi
if [[ "$ACTION" == deploy || "$ACTION" == switch || "$ACTION" == restart ]]; then
  python3 "$APP/manager.py" check-key
fi
cat > "$APP/service.sh.tmp" <<'CANTUS_SERVICE_SH'
#!/usr/bin/env bash
set +x
set -Eeuo pipefail
umask 077
export -n HF_TOKEN HUGGING_FACE_HUB_TOKEN
export HF_HOME=/workspace/student-llm/cache/huggingface
export HF_HUB_CACHE="$HF_HOME/hub"
export XDG_CACHE_HOME=/workspace/student-llm/cache
export XDG_DATA_HOME=/workspace/student-llm/data
export XDG_CONFIG_HOME=/workspace/student-llm/caddy
export PIP_CACHE_DIR=/workspace/student-llm/cache/pip
export TMPDIR=/workspace/student-llm/tmp
export HF_HUB_DISABLE_TELEMETRY=1
if [[ $# -eq 0 ]]; then set -- status; fi
APP=/workspace/student-llm
manager_python=python3
if [[ "$1" == switch || ( "$1" == deploy && ! -s "$APP/config.json" ) ]]; then
  model_source="$(python3 "$APP/manager.py" model-source)"
  if [[ "$model_source" == huggingface ]]; then
    exec 8> "$APP/run/hf-setup.lock"
    flock 8
    manager_python="$APP/hf-venv/bin/python"
    if [[ ! -x "$manager_python" ]]; then
      if ! python3 -m venv "$APP/hf-venv"; then
        python3 "$APP/manager.py" dependencies
        python3 -m venv "$APP/hf-venv"
      fi
    fi
    if ! "$manager_python" -c 'import huggingface_hub' 2>/dev/null; then
      "$manager_python" -m pip install 'huggingface_hub>=0.34,<2'
    fi
    exec 8>&-
    # 只有真的要下載模型的 manager.py 拿得到 token，一律用 HF_TOKEN 這個名稱；沒有 token 就不設。
    [[ "${HF_TOKEN:-}" == *[![:space:]]* ]] || HF_TOKEN="${HUGGING_FACE_HUB_TOKEN:-}"
    [[ -z "$HF_TOKEN" ]] || export HF_TOKEN
  fi
fi
exec "$manager_python" "$APP/manager.py" "$@"
CANTUS_SERVICE_SH
chmod 700 "$APP/service.sh.tmp"
mv -f "$APP/service.sh.tmp" "$APP/service.sh"
# deploy 與 switch 可能下載模型，token 交給 service.sh；其他動作不交出去。
if [[ "$ACTION" == deploy || "$ACTION" == switch ]]; then export HF_TOKEN HUGGING_FACE_HUB_TOKEN; fi
# Nothing follows the manager: its exit status is the script's.
if [[ -n "$VALUE" ]]; then
  exec "$APP/service.sh" "$ACTION" "$VALUE"
else
  exec "$APP/service.sh" "$ACTION"
fi
