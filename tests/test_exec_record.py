"""exec 紀錄工具本身：每一次 exec 都記得到，被跟著的程序行為不變。"""

from exec_record import recording_execs
from risu.transport import SshTransport

# 依序是：極短的程序、從非主執行緒 exec 的 Python、同一個程序連續 exec、帶環境變數、
# 以 7 結束的程序、被 SIGTERM 結束的背景程序。
_SCRIPT = """
/bin/true very-short
python3 -c 'import os, threading
thread = threading.Thread(target=os.execv, args=("/bin/true", ["/bin/true", "from-a-thread"]))
thread.start()
thread.join()'
bash -c 'exec env sh -c "exec /bin/true end-of-chain"'
RISU_PROBE=noted /bin/true with-environment
sh -c 'exit 7'
echo "exit=$?"
sleep 30 &
sleep 0.5
kill -TERM $!
wait $!
echo "term=$?"
"""


def test_every_exec_is_noted_and_the_followed_programs_behave_as_before(new_host, client_key):
    machine = new_host("--cap-add", "SYS_PTRACE")
    transport = SshTransport(
        "127.0.0.1", port=machine.port, username="root",
        identity=client_key, known_hosts=machine.known_hosts,
    )

    with recording_execs(machine, client_key) as recording:
        result = transport.run_script(_SCRIPT)
        execs = recording.finish()

    assert result.stdout == "exit=7\nterm=143\n", result.stderr
    noted = [e.args for e in execs]
    for args in (("/bin/true", "very-short"), ("/bin/true", "from-a-thread"), ("sleep", "30")):
        assert args in noted, noted
    (end,) = [e for e in execs if e.args == ("/bin/true", "end-of-chain")]
    chain = [e.args[0] for e in execs if e.pid == end.pid]
    assert chain[-3:] == ["env", "sh", "/bin/true"] and "bash" in chain, chain
    (probe,) = [e for e in execs if e.args == ("/bin/true", "with-environment")]
    assert probe.environment["RISU_PROBE"] == "noted"
