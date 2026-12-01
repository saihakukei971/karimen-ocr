"""R番号の確かめ待ちのページを、AIに回す前に機械で決める道の試験（2026-10-17）。
いわき平10/04 17:36・10/05 17:23 の1R・2R、武雄の3R、高知10/05 15:10 の縦書き①〜⑦などが、AIの確かめ待ちのまま人に回った。
・番号の箱の2通りの読み直し（ocr/reread/race_box.py の nr_two_reads）：左に字があれば、その字まで含めた幅でも同じ番号かを読む（「12R」なら止まり、「平 1R」なら止まらない）
・前後のページの並び・発走時刻で決まらなかったページは、確かめ待ちのまま AI に回す（judge/file_race.py）。
  2026-10-26 2通りの読み直しの一致だけで決める道をやめた（2つの読みが同じ誤りにそろうと、AI を通らずに誤って確定した）
・縦書きの確かめ待ちも、3以上の番号を含む並びで決める。⑪⑫を1・2と読んだ2ページだけでは決めない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from collections.abc import Callable

import os
import sys

import cv2
import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from ocr.reread.race_box import nr_two_reads, rec_text  # noqa: E402
from ocr.reread.rec import make_rec  # noqa: E402
from judge import file_race  # noqa: E402

FONT = cv2.FONT_HERSHEY_SIMPLEX
Y = 300  # 字の下の端
ONE12 = 'R番号の確認待ち(1か2)'
ONE = 'R番号の確認待ち(手がかり1つ)'
VERT = 'R番号の確認待ち(縦書き)'


@pytest.fixture(scope='module')
def read() -> 'Callable[[np.ndarray], str]':
    """照合の段の読み直しの部品で読む関数（立ち上げは重いので1回だけ）"""
    return rec_text(make_rec())


def word(text: str, x: int = 400) -> np.ndarray:
    """白い紙に、数字と R が同じ大きさの見出しの語 text を、左下 (x, Y) から書く"""
    g = np.full((500, 1400), 255, np.uint8)
    cv2.putText(g, text, (x, Y), FONT, 4.0, 0, 12)
    return g


def box_of(text: str, x: int) -> tuple[float, float, float, float]:
    """(x, Y) から書いた text の箱（左, 上, 右, 下）"""
    (w, h), _ = cv2.getTextSize(text, FONT, 4.0, 12)
    return float(x), float(Y - h - 6), float(x + w), float(Y + 8)


def test_reads_one_r(read: 'Callable[[np.ndarray], str]') -> None:
    """「1R」：2通りとも 1"""
    x0, y0, x1, y1 = box_of('1R', 400)
    assert nr_two_reads(read, word('1R'), ('1', x0, y0, x1, y1), left_read=True)


def test_stops_when_thin_one_on_left(read: 'Callable[[np.ndarray], str]') -> None:
    """紙は「12R」で、最初の読みの箱が「2R」だけ（頭の1の読み落とし）：左の「1」まで含めると「12」と読めるので止める"""
    g = word('12R', 300)
    (w1, _), _ = cv2.getTextSize('1', FONT, 4.0, 12)
    x0, y0, x1, y1 = box_of('2R', 300 + w1)
    assert not nr_two_reads(read, g, ('2', x0, y0, x1, y1), left_read=True)


def test_wide_char_on_left_stops_only_header_way(read: 'Callable[[np.ndarray], str]') -> None:
    """「1R」の左に数字でない字（黒いかたまり）：照合の段（left_read）では止めず、見出しの読み直し（左の字があれば止める）では止める"""
    x0, y0, x1, y1 = box_of('1R', 400)
    hb = y1 - y0
    g = word('1R')
    cv2.rectangle(g, (int(x0 - 0.6 * hb - hb), int(y0 + 5)), (int(x0 - 0.6 * hb), int(y1 - 5)), 0, -1)
    assert nr_two_reads(read, g, ('1', x0, y0, x1, y1), left_read=True)
    assert not nr_two_reads(read, g, ('1', x0, y0, x1, y1))


def test_stops_when_reads_other_number(read: 'Callable[[np.ndarray], str]') -> None:
    """紙は「7R」なのに、最初の読みが 1：読み直しが 7 なので控えない"""
    x0, y0, x1, y1 = box_of('7R', 400)
    assert not nr_two_reads(read, word('7R'), ('1', x0, y0, x1, y1), left_read=True)


def rows_for(pages: 'list[tuple[str, str, str]]') -> 'list[dict[str, Any]]':
    """file_race に渡す選手の行の身代わり。pages は (ページ, R, 理由)。1ページ7人。
    _rsure（2026-10-17 から 2026-10-26 まで照合の段が付けていた「番号の箱を2通りに読み直して同じだった R」）も R と同じに付ける。
    前の決め方（2通りの読み直しの一致で決める）が残っていれば、この行で決まってしまうので、試験で見張れる"""
    out = []
    for pg, R, why in pages:
        for car in range(1, 8):
            out.append(dict(元ファイル='f.pdf', ページ=pg, 場='いわき平', 送り元FAX='0246224138', R=R, 理由=why, 車番=str(car), _stime=None, _weakR='', _rsure=R, _rc=[R], **{'R番号の決め方': ''}))
    return out


def test_alone_page_waits_for_ai() -> None:
    """並べる相手の無い1か2・手がかり1つのページ：機械だけでは決めず、確かめ待ちのまま AI に回す（2026-10-26 前は2通りの読み直しが一致すれば決めていた）"""
    for why in (ONE12, ONE):
        rows = rows_for([('p01', '2', why)])
        file_race.run(rows)
        assert all(why in r['理由'] and r['R'] == '2' and r['R番号の決め方'] == '' for r in rows)


def test_order_comes_first() -> None:
    """並びで決まるページは今までどおり「前後のページと並びが合う」。並びと合わないページはその番号では決めない"""
    rows = rows_for([('p01', '2', ONE12), ('p02', '3', ''), ('p03', '4', '')])
    file_race.run(rows)
    assert {r['R番号の決め方'] for r in rows if r['ページ'] == 'p01'} == {'前後のページと並びが合う'}
    rows = rows_for([('p01', '5', ''), ('p02', '2', ONE12), ('p03', '7', '')])
    file_race.run(rows)
    p2 = [r for r in rows if r['ページ'] == 'p02']
    assert all(r['R'] != '2' for r in p2)  # 今までどおり前後のページ（5・?・7）から6で埋まる


def test_vertical_pages_by_order() -> None:
    """縦書きだけの手がかりのページ：1〜4 の並びなら決める。⑪⑫を1・2と読んだ2ページだけでは決めない（AIへ）"""
    rows = rows_for([(f'p0{i}', str(i), VERT) for i in range(1, 5)])
    file_race.run(rows)
    assert all(r['理由'] == '' and r['R番号の決め方'] == '前後のページと並びが合う' for r in rows)
    rows = rows_for([('p01', '1', VERT), ('p02', '2', VERT)])
    file_race.run(rows)
    assert all(VERT in r['理由'] and r['R番号の決め方'] == '' for r in rows)
