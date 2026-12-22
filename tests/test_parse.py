import pytest

from risu.preflight import Check, ProtocolError, parse_report


def test_all_pass_output_gives_a_passed_report():
    stdout = (
        "RISU-PREFLIGHT 1\n"
        "check\tos\tpass\tLinux\n"
        "check\tarch\tpass\tx86_64\n"
        "check\troot\tpass\tuid=0\n"
        "check\tgpu\tpass\tFake RTX 3090, 24576 MiB\n"
    )

    report = parse_report(stdout)

    assert report.passed is True
    assert list(report.checks) == [
        Check(id="os", passed=True, detail="Linux"),
        Check(id="arch", passed=True, detail="x86_64"),
        Check(id="root", passed=True, detail="uid=0"),
        Check(id="gpu", passed=True, detail="Fake RTX 3090, 24576 MiB"),
    ]


def test_one_failed_check_fails_the_report():
    stdout = (
        "RISU-PREFLIGHT 1\n"
        "check\tos\tpass\tLinux\n"
        "check\tarch\tpass\tx86_64\n"
        "check\troot\tpass\tuid=0\n"
        "check\tgpu\tfail\tnvidia-smi not found\n"
    )

    report = parse_report(stdout)

    assert report.passed is False
    assert [check.id for check in report.checks if not check.passed] == ["gpu"]


def test_empty_output_is_a_protocol_error():
    with pytest.raises(ProtocolError):
        parse_report("")


def test_output_without_header_is_a_protocol_error():
    stdout = (
        "check\tos\tpass\tLinux\n"
        "check\tarch\tpass\tx86_64\n"
    )

    with pytest.raises(ProtocolError):
        parse_report(stdout)


def test_unknown_status_value_is_a_protocol_error():
    stdout = (
        "RISU-PREFLIGHT 1\n"
        "check\tos\tpass\tLinux\n"
        "check\tarch\tskipped\tx86_64\n"
    )

    with pytest.raises(ProtocolError):
        parse_report(stdout)


def test_noise_before_header_and_between_checks_is_ignored():
    stdout = (
        "Welcome to GPU box!\n"
        "Last login: Mon Dec 21\n"
        "RISU-PREFLIGHT 1\n"
        "check\tos\tpass\tLinux\n"
        "bash: warning: setlocale: LC_ALL: cannot change locale\n"
        "\n"
        "check\tarch\tpass\tx86_64\n"
        "logout\n"
    )

    report = parse_report(stdout)

    assert [(check.id, check.passed) for check in report.checks] == [
        ("os", True),
        ("arch", True),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "check\tos\tpass\n",
        "check\tos\tpass\tLinux\textra\n",
    ],
)
def test_wrong_field_count_is_a_protocol_error(line):
    with pytest.raises(ProtocolError):
        parse_report("RISU-PREFLIGHT 1\n" + line)


def test_header_without_any_check_is_a_protocol_error():
    with pytest.raises(ProtocolError):
        parse_report("RISU-PREFLIGHT 1\n")
