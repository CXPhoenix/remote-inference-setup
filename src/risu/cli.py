"""risu 指令列介面。"""

import argparse
import os
import shlex
import sys
from importlib.metadata import PackageNotFoundError, version

from risu import deploy
from risu.preflight import ProtocolError, run_preflight
from risu.terminal import TextCleaner, clean_text, clean_value
from risu.transport import (
    AuthError,
    ConnectError,
    HostKeyError,
    LocalSetupError,
    SshTransport,
    UploadError,
)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_UNAVAILABLE = 2

_LABELS = {
    "os": "作業系統",
    "arch": "CPU 架構",
    "root": "root 權限",
    "gpu": "NVIDIA GPU",
    "python3": "Python 3",
    "llama-server": "llama-server",
    "vllm": "vLLM",
    "curl": "curl",
    "glibc": "glibc 版本",
}
_COMMON_CHECKS = ("os", "arch", "root", "gpu")
# 各推論引擎在共同條件之外還需要的檢查。Basalt 本體與 Caddy 由 deploy 下載，不在此列；
# glibc 太舊時 deploy 會改用私有的 glibc，所以它不是必要條件。
_ENGINE_CHECKS = {
    "llama.cpp": ("python3", "llama-server"),
    "vllm": ("python3", "vllm"),
    "basalt": ("curl", "python3"),
}


def _version() -> str:
    try:
        return version("remote-inference-setup")
    except PackageNotFoundError:
        return "unknown"


def _add_host_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("host", help="[user@]host，或 ~/.ssh/config 裡的主機別名")
    parser.add_argument("-p", "--port", type=int, help="SSH 連接埠")
    parser.add_argument("-i", "--identity", help="SSH 私鑰檔（不可有密碼保護；有的話請用 ssh-agent）")
    parser.add_argument("--known-hosts", help="known_hosts 檔（預設 ~/.ssh/known_hosts）")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="risu",
        description="RISU：經 SSH 在遠端主機上建立與維運 inference service。",
    )
    parser.add_argument("--version", action="version", version=f"risu {_version()}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="<指令>")

    preflight = commands.add_parser("preflight", help="檢查遠端主機是否符合部署條件（唯讀）")
    _add_host_options(preflight)
    preflight.add_argument(
        "--engine", choices=deploy.ENGINES, default="llama.cpp", help="要部署的推論引擎（預設 llama.cpp）"
    )

    prepare = commands.add_parser(
        "prepare", help="在遠端主機上安裝 llama-server 或 vLLM（主機沒有它們時用）"
    )
    _add_host_options(prepare)
    prepare.add_argument(
        "--engine", choices=("llama.cpp", "vllm"), default="llama.cpp", help="要安裝哪一個（預設 llama.cpp）"
    )
    prepare.add_argument(
        "--from-source",
        action="store_true",
        help="改成從原始碼建置（需要主機已有 nvcc，約十幾分鐘）；預設下載官方預先編譯版",
    )

    for name, text in (("deploy", "部署模型並啟動服務"), ("switch", "更換已部署的模型")):
        sub = commands.add_parser(name, help=text)
        _add_host_options(sub)
        # 沒有給時維持 None：訊息裡的指令只在 Operator 給了 --engine 時才帶上它。
        sub.add_argument("--engine", choices=deploy.ENGINES, help="推論引擎（預設 llama.cpp）")
        sub.add_argument(
            "--model-path",
            help="遠端主機上已下載的模型絕對路徑：llama.cpp 為 .gguf 檔，basalt 為 .basalt 檔，vllm 為模型目錄",
        )
        sub.add_argument("--repo", help="Hugging Face 倉庫（owner/repo）")
        sub.add_argument("--file", help="倉庫內的檔名（llama.cpp 的 .gguf、basalt 的 .basalt；vllm 不用）")
        sub.add_argument("--revision", help="Hugging Face 的 branch、tag 或 commit（預設 main）")
        sub.add_argument("--name", help="API 的模型名稱（預設 class-llm）")
        sub.add_argument("--context", type=int, help="總 context tokens（首次部署預設 8192）")
        sub.add_argument("--parallel", type=int, help="平行推論槽位（首次部署預設 2）")

    for name, text in (
        ("status", "顯示服務狀態"),
        ("verify", "在遠端主機上以 API Key 實際送出一次請求"),
        ("restart", "重新啟動服務"),
        ("stop", "停止服務（保留模型、設定與金鑰）"),
        ("key", "顯示 API Key"),
    ):
        sub = commands.add_parser(name, help=text)
        _add_host_options(sub)
        sub.add_argument(
            "--engine", choices=deploy.ENGINES, help="要操作哪一種部署（預設自動判斷）"
        )

    tunnel = commands.add_parser("tunnel", help="開 SSH tunnel，讓本機能連到遠端的 API")
    _add_host_options(tunnel)
    tunnel.add_argument("--local-port", type=int, default=18081, help="本機連接埠（預設 18081）")
    tunnel.add_argument("--remote-port", type=int, default=18081, help="遠端 Gateway 連接埠（預設 18081）")
    return parser


def _transport(args: argparse.Namespace) -> SshTransport:
    username, _, host = args.host.rpartition("@")
    return SshTransport(
        host,
        port=args.port,
        username=username or None,
        identity=args.identity,
        known_hosts=args.known_hosts,
    )


def _host_words(args: argparse.Namespace) -> str:
    """把這次用的連線參數還原成可以直接貼上的文字。"""
    words = [args.host]
    for flag, value in (("-p", args.port), ("-i", args.identity), ("--known-hosts", args.known_hosts)):
        if value is not None:
            words += [flag, str(value)]
    return shlex.join(words)


def _command(args: argparse.Namespace, name: str) -> str:
    """可以直接貼上的 risu 指令：同一組連線參數，有給 --engine 才帶上。"""
    engine = f" --engine {args.engine}" if args.engine else ""
    return f"risu {name} {_host_words(args)}{engine}"


class _Stream:
    """即時轉印遠端輸出，並記住是否出現過腳本向終端機發問的錯誤。"""

    def __init__(self) -> None:
        self.asked_terminal = False
        self._cleaners = {"stdout": TextCleaner(), "stderr": TextCleaner()}

    def __call__(self, name: str, text: str) -> None:
        if "/dev/tty" in text:
            self.asked_terminal = True
        target = sys.stderr if name == "stderr" else sys.stdout
        target.write(self._cleaners[name].clean(text))
        target.flush()


def _preflight(args: argparse.Namespace) -> int:
    report = run_preflight(_transport(args))
    required = _COMMON_CHECKS + _ENGINE_CHECKS[args.engine]
    found = {check.id: check for check in report.checks}
    passed = True
    for check_id in required:
        check = found.get(check_id)
        label = _LABELS.get(check_id, check_id)
        if check is None:
            raise ProtocolError(f"遠端腳本沒有回報 {check_id}")
        passed = passed and check.passed
        marker = "通過" if check.passed else "未通過"
        print(f"[{marker}] {check.id}（{label}）：{clean_value(check.detail)}")
    if passed:
        print(f"這台主機符合以 {args.engine} 部署的條件。")
        return EXIT_OK
    print(f"這台主機還不符合以 {args.engine} 部署的條件，請先處理標示「未通過」的項目。")
    return EXIT_FAILED


def _deploy(args: argparse.Namespace) -> int:
    engine = args.engine or "llama.cpp"
    try:
        settings = deploy.model_settings(
            engine=engine,
            model_path=args.model_path,
            repo=args.repo,
            file=args.file,
            revision=args.revision,
            name=args.name,
            context=args.context,
            parallel=args.parallel,
            hf_token=os.environ.get("HF_TOKEN") or None,
        )
    except ValueError as error:
        print(f"參數錯誤：{error}", file=sys.stderr)
        return EXIT_UNAVAILABLE
    if args.command == "switch" and not (args.model_path or args.repo):
        print("參數錯誤：switch 需要 --model-path，或 --repo（llama.cpp 與 basalt 另加 --file）", file=sys.stderr)
        return EXIT_UNAVAILABLE
    stream = _Stream()
    result = deploy.run_action(_transport(args), args.command, settings, stream, engine)
    if result.exit_status != 0:
        print(f"\n{args.command} 沒有完成（遠端腳本以 {result.exit_status} 結束）。", file=sys.stderr)
        if stream.asked_terminal:
            print(
                "遠端腳本缺少模型設定。請加上 --model-path，或 --repo（llama.cpp 與 basalt 另加 --file）。",
                file=sys.stderr,
            )
        return EXIT_FAILED
    print(
        f"\n完成。要顯示 API Key：{_command(args, 'key')}"
        f"\n在自己的電腦使用：risu tunnel {_host_words(args)}"
        "\nBase URL 為 http://127.0.0.1:18081/v1"
    )
    return EXIT_OK


def _prepare(args: argparse.Namespace) -> int:
    result = deploy.run_prepare(_transport(args), _Stream(), args.from_source, args.engine)
    if result.exit_status != 0:
        print(f"\nprepare 沒有完成（遠端腳本以 {result.exit_status} 結束）。", file=sys.stderr)
        return EXIT_FAILED
    print(f"\n完成。接著執行：risu preflight {_host_words(args)} --engine {args.engine}")
    return EXIT_OK


def _action(args: argparse.Namespace) -> int:
    result = deploy.run_action(_transport(args), args.command, None, _Stream(), args.engine)
    if result.exit_status != 0:
        return EXIT_FAILED
    if args.command == "restart":
        print(f"\n要顯示 API Key：{_command(args, 'key')}")
    return EXIT_OK


def _key(args: argparse.Namespace) -> int:
    try:
        result = deploy.read_key(_transport(args), args.engine)
    except deploy.KeyFileError as error:
        path = clean_value(error.path)
        if error.unreadable:
            print(f"讀不到 API Key 檔：{path}", file=sys.stderr)
        else:
            print(f"API Key 檔不存在或內容不能用：{path}\n執行：{_command(args, 'restart')}", file=sys.stderr)
        return EXIT_FAILED
    sys.stderr.write(clean_text(result.stderr))
    if result.exit_status != 0:
        return EXIT_FAILED
    sys.stdout.write(clean_text(result.stdout))
    return EXIT_OK


def _tunnel(args: argparse.Namespace) -> int:
    def ready(port: int) -> None:
        print(f"Tunnel 已開啟：http://127.0.0.1:{port}/v1 → 遠端 127.0.0.1:{args.remote_port}")
        print("保持這個視窗開著；按 Ctrl+C 結束。", flush=True)

    try:
        _transport(args).forward_local_port(args.local_port, args.remote_port, ready)
    except KeyboardInterrupt:
        print("\nTunnel 已關閉。")
    return EXIT_OK


_HANDLERS = {
    "preflight": _preflight,
    "prepare": _prepare,
    "deploy": _deploy,
    "switch": _deploy,
    "status": _action,
    "verify": _action,
    "restart": _action,
    "stop": _action,
    "key": _key,
    "tunnel": _tunnel,
}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    try:
        return _HANDLERS[args.command](args)
    except HostKeyError as error:
        print(
            f"host key 無法驗證：{clean_text(str(error))}\n"
            "請先用 ssh 連線一次（有連接埠時是 ssh -p 連接埠 使用者@主機）並確認主機指紋，再重新執行。",
            file=sys.stderr,
        )
    except AuthError as error:
        print(
            f"認證失敗：遠端主機不接受這組登入憑證（{clean_text(str(error))}）\n"
            "RISU 只用 SSH 金鑰登入；有密碼保護的金鑰請先加入 ssh-agent。",
            file=sys.stderr,
        )
    except LocalSetupError as error:
        print(
            f"本機 SSH 設定無法使用：{clean_text(str(error))}\n"
            "若私鑰有密碼保護，請先用 ssh-add 加入 ssh-agent，並拿掉 --identity。",
            file=sys.stderr,
        )
    except UploadError as error:
        print(
            f"無法把部署腳本寫到遠端主機（{clean_text(str(error))}）\n"
            "請確認以 root 登入，而且 /workspace 可以寫入。",
            file=sys.stderr,
        )
    except ConnectError as error:
        print(f"連線失敗：無法連到遠端主機（{clean_text(str(error))}）", file=sys.stderr)
    except ProtocolError as error:
        print(f"輸出格式錯誤：遠端腳本的輸出無法解讀（{clean_text(str(error))}）", file=sys.stderr)
    except KeyboardInterrupt:
        print("\n已中斷。遠端的工作可能仍在進行；重新執行相同指令會接續。", file=sys.stderr)
    return EXIT_UNAVAILABLE


if __name__ == "__main__":
    sys.exit(main())
