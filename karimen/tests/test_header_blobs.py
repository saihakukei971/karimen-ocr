"""見出しの R番号を、字のかたまりから読む道（ocr/header_race.py の read_blobs・is_r）の試験（2026-10-17）。
大垣9R・武雄4R・別府5R/6R/12R：見出しの大きな数字も「R」も字として拾われず、R番号の読めないまま人に回った。
・大きな数字＋右下の小さな「R」なら、その番号を読む
・右下の小さな字が「R」でない（「A級」の「級」）なら読まない
・1・2 の左に同じくらいの高さの字があれば読まない（10〜12R の頭の「1」が離れた形）"""

import os
import sys

import cv2
import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from ocr import header_race  # noqa: E402

AH = 40.0  # 選手の行の字の高さ（身代わり）
TOP = 400  # 見出しの範囲の下の端（身代わり）


@pytest.fixture(scope='module')
def reader() -> header_race.HeaderReader:
    """見出しの読み直しの部品（立ち上げは重いので1回だけ）"""
    return header_race.HeaderReader()


def page(big: str, small: str, left: str = '') -> np.ndarray:
    """白い紙に、大きな字 big と、その右下に小さな字 small を書く。left があれば、big の左に big と同じ高さで書く"""
    g = np.full((TOP + 100, 1200), 255, np.uint8)
    x = 300
    if left:
        cv2.putText(g, left, (x - 130, 340), cv2.FONT_HERSHEY_SIMPLEX, 6.0, 0, 22)
    cv2.putText(g, big, (x, 340), cv2.FONT_HERSHEY_SIMPLEX, 6.0, 0, 22)
    cv2.putText(g, small, (x + 115, 340), cv2.FONT_HERSHEY_SIMPLEX, 1.8, 0, 7)
    return g


def test_reads_big_digit_with_small_r(reader: header_race.HeaderReader) -> None:
    """大きな「9」の右下に小さな「R」：9 と読み、読み方の名前は字のかたまりから"""
    got = reader.read_blobs(page('9', 'R'), TOP, AH)
    assert [x['no'] for x in got] == ['9'] and got[0]['how'] == 'Rの左(字のかたまりから)'


def test_not_when_small_mark_is_not_r(reader: header_race.HeaderReader) -> None:
    """右下の小さな字が「R」でない（「A級」の「級」の形）：読まない"""
    assert reader.read_blobs(page('9', 'K'), TOP, AH) == []


def test_not_one_two_with_left_stroke(reader: header_race.HeaderReader) -> None:
    """「2」の左に同じ高さの字（離れた「1」）がある：2 とは読まない"""
    got = reader.read_blobs(page('2', 'R', left='1'), TOP, AH)
    assert '2' not in [x['no'] for x in got]


def nr_page(word: str, line: bool = False) -> tuple[np.ndarray, list[dict[str, object]]]:
    """白い紙に、数字と R が同じ大きさの見出しの語 word を書き、最初の読みの箱（身代わり）を1つ付ける。line なら語の左を上下に貫く縦線を引く"""
    g = np.full((TOP + 100, 1200), 255, np.uint8)
    cv2.putText(g, word, (300, 300), cv2.FONT_HERSHEY_SIMPLEX, 4.0, 0, 12)
    if line:
        cv2.line(g, (290, 0), (290, TOP + 99), 0, 6)
    box = [[290.0, 200.0], [560.0, 200.0], [560.0, 310.0], [290.0, 310.0]]
    return g, [dict(txt=word, box=box, score=0.99)]


def test_confirm_nr_same_size(reader: header_race.HeaderReader) -> None:
    """数字と R が同じ大きさの見出し「7R」：2通りの読み直しが同じなら 7"""
    g, its = nr_page('7R')
    assert reader.confirm_nr(g, its, 60.0, 460.0) == ['7']


def test_confirm_nr_not_with_crossing_line(reader: header_race.HeaderReader) -> None:
    """語の左を上下に貫く縦線（罫線・汚れ）があれば使わない"""
    g, its = nr_page('7R', line=True)
    assert reader.confirm_nr(g, its, 60.0, 460.0) == []
