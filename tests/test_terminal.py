"""清理 Remote Host 文字的函式。CLI 的各條輸出路徑是否使用它們，由 test_remote_text.py 檢查。"""

import pytest

from risu.terminal import TextCleaner, clean_text, clean_value

# C0、DEL 與 C1；換行、CR 與 tab 不算。
_CONTROLS = [chr(code) for code in (*range(0x20), *range(0x7F, 0xA0)) if chr(code) not in "\n\r\t"]


@pytest.mark.parametrize("char", _CONTROLS, ids=lambda char: f"U+{ord(char):04X}")
def test_every_control_character_is_removed_and_chinese_text_stays(char):
    assert clean_text(f"模型已載入{char}") == "模型已載入"


def test_newline_carriage_return_and_tab_stay():
    assert clean_text("第一行\r\n\t第二行") == "第一行\r\n\t第二行"


@pytest.mark.parametrize(
    "sequence",
    [
        pytest.param("\x1b[31m", id="CSI"),
        pytest.param("\x1b[?25l", id="CSI-private"),
        pytest.param("\x1b[1 q", id="CSI-intermediate"),
        pytest.param("\x9b1;32m", id="CSI-8bit"),
        pytest.param("\x1b]0;title\x07", id="OSC-BEL"),
        pytest.param("\x1b]52;c;aGk=\x1b\\", id="OSC-ST"),
        pytest.param("\x9d0;title\x9c", id="OSC-8bit"),
        pytest.param("\x1bPq#0\x1b\\", id="DCS"),
        pytest.param("\x90q#0\x9c", id="DCS-8bit"),
        pytest.param("\x1b_data\x1b\\", id="APC"),
        pytest.param("\x9fdata\x9c", id="APC-8bit"),
        pytest.param("\x1b^data\x1b\\", id="PM"),
        pytest.param("\x9edata\x9c", id="PM-8bit"),
        pytest.param("\x1bXdata\x1b\\", id="SOS"),
        pytest.param("\x98data\x9c", id="SOS-8bit"),
        pytest.param("\x1bc", id="two-character"),
        pytest.param("\x1b7", id="two-character-digit"),
        pytest.param("\x1b(B", id="character-set"),
        pytest.param("\x1b)0", id="character-set-digit"),
        pytest.param("\x1b#8", id="intermediate-digit"),
    ],
)
def test_a_whole_escape_sequence_goes(sequence):
    assert clean_text(f"前{sequence}後") == "前後"


def test_a_sequence_split_at_any_position_between_two_chunks_goes():
    text = "前\x1b[31;1m紅\x1b]0;title\x1b\\中\x1b(B\x9b0m\x90q\x9c後"

    for cut in range(len(text) + 1):
        cleaner = TextCleaner()

        assert cleaner.clean(text[:cut]) + cleaner.clean(text[cut:]) == "前紅中後", cut


@pytest.mark.parametrize(
    "start",
    [
        pytest.param("\x1b[1;2", id="CSI"),
        pytest.param("\x1b]0;title", id="OSC"),
        pytest.param("\x9d0;title", id="OSC-8bit"),
        pytest.param("\x1bPdata", id="DCS"),
        pytest.param("\x90data", id="DCS-8bit"),
        pytest.param("\x1b_data\x1b", id="APC-half-terminator"),
        pytest.param("\x1b(", id="character-set"),
    ],
)
@pytest.mark.parametrize("line_end", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_a_sequence_that_never_ends_hides_at_most_the_rest_of_its_line(start, line_end):
    assert clean_text(f"前{start}{line_end}下一行") == f"前{line_end}下一行"


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        # 終端機執行序列中間的控制字元後，繼續讀同一個序列。
        pytest.param("\x1b\x00[31m紅", "紅", id="NUL-after-ESC"),
        pytest.param("\x1b[3\x7f1m紅", "紅", id="DEL-in-CSI"),
        pytest.param("\x1b[3\x081m紅", "紅", id="BS-in-CSI"),
        # tab、CAN、SUB、ESC 與 C1 字元讓序列到此為止。
        pytest.param("\x1b[31\t紅", "\t紅", id="tab"),
        pytest.param("\x1b[\x18m", "m", id="CAN"),
        pytest.param("\x1b[\x1am", "m", id="SUB"),
        pytest.param("\x1b[3\x1b[1m紅", "紅", id="new-ESC"),
        pytest.param("\x1b[3\x9b1m紅", "紅", id="new-C1"),
    ],
)
def test_a_control_character_inside_a_sequence_leaves_no_rest_of_it(text, shown):
    assert clean_text(text) == shown


def test_invisible_formatting_characters_go_and_joined_emoji_are_split():
    # U+200D 屬於 Cf，所以用它組合的 emoji 會拆開。
    assert clean_text("a\u00adb\u200bc\u202ed\u2066e\ufefff \U0001f468\u200d\U0001f469") == (
        "abcdef \U0001f468\U0001f469"
    )


def test_a_single_value_becomes_one_line():
    assert clean_value("a\nb\rc\td\x1b[31me\r\nf") == "a b c de  f"


def test_a_sequence_open_on_one_stream_does_not_affect_another():
    stdout, stderr = TextCleaner(), TextCleaner()

    assert stdout.clean("前\x1b[") == "前"
    assert stderr.clean("尚未部署") == "尚未部署"
    assert stdout.clean("31m後") == "後"
