"""清理 Remote Host 的文字，讓它無法影響 Operator 的終端機。"""

import re
import unicodedata

_ESC = "\x1b"


class TextCleaner:
    """清理一條文字串流。跳脫序列可能分在兩段文字裡，所以每條串流各用一個。

    移除整段跳脫序列、Cf 類字元，以及換行、CR、tab 以外的控制字元。沒有結尾的序列最多隱藏到該行結束。
    """

    def __init__(self) -> None:
        self._state = "text"

    def clean(self, text: str) -> str:
        return "".join(char for char in text if self._visible(char))

    def _visible(self, char: str) -> bool:
        if self._state != "text" and self._consumed(char):
            return False
        if char == _ESC:
            self._state = "escape"
        elif char == "\x9b":
            self._state = "csi"
        elif char == "\x9d":
            self._state = "osc"
        elif char in "\x90\x98\x9e\x9f":
            self._state = "string"
        return char in "\n\r\t" or unicodedata.category(char) not in ("Cc", "Cf")

    def _consumed(self, char: str) -> bool:
        """char 是否屬於進行中的序列；不屬於時序列到此為止，char 當成一般文字處理。"""
        if self._state in ("osc", "string"):
            if char in "\r\n":
                self._state = "text"
                return False
            if char == _ESC:
                self._state = "string-escape"
            elif char == "\x9c" or (char == "\a" and self._state == "osc"):
                self._state = "text"
            return True
        if self._state == "string-escape":
            if char == "\\":
                self._state = "text"
                return True
            self._state = "escape"
        if char in "\r\n\t\x18\x1a\x1b" or "\x80" <= char <= "\x9f":
            self._state = "text"
            return False
        if char < " " or char == "\x7f":
            return True  # 終端機會執行它並繼續讀序列
        if self._state == "escape" and char in "[]PX^_":
            self._state = {"[": "csi", "]": "osc"}.get(char, "string")
            return True
        if char <= "/" or (self._state == "csi" and char <= "?"):
            if self._state == "escape":
                self._state = "intermediate"
            return True
        self._state = "text"
        return char <= "~"


def clean_text(text: str) -> str:
    """清理一段完整的文字，保留換行、CR 與 tab。"""
    return TextCleaner().clean(text)


def clean_value(text: str) -> str:
    """清理要放進 RISU 自己一行文字裡的單一值：換行、CR 與 tab 也換成空白。"""
    return clean_text(re.sub(r"[\t\r\n]", " ", text))
