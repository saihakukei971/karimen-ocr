"""R番号の手がかりが2つの番号に割れて R が空のページの、ページの段と最後の文の試験（2026-10-22）。
四日市 10/21 20:53 の2枚目＝7R：Rの左(形確認)「7」・見出し縮小読み「1」に割れ、2枚の FAX で前後のページ・発走時刻から埋める相手が足りず、6人が人に回った。
・割れた候補2つと、番号の箱の2通りの読み直し（nr_two_reads。左の字まで含めた読み）が当たった候補・AIに見せる箱を控え、理由「R番号の確認待ち(割れ)」を付ける（match/page_race.py）
・頭の1の組（1か2と、10・11・12 に割れた6通り：12と2・11と1・10と1・12と1・11と2・10と2）・3つ以上に割れた・R が決まったページは今のまま
・最後まで決まらなかった紙の記録の文に、何と何に割れたかを書く（watch/check_text.py）
・AI に聞いて決める段の試験は test_race_split_ai.py（2026-10-24 1本が360行で350行の決まりを超えたので、段ごとに2本に分けた。試験の中身は前のまま）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import os
import sys
import types

import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目の入れ物の身代わり（同じ物を使う）
from test_race_before_ai import word, box_of  # noqa: E402  見出しの語の画像と箱（同じ物を使う）
from ocr.reread.rec import make_rec  # noqa: E402
from match import page_race  # noqa: E402
from watch import check_text  # noqa: E402

SPLIT = page_race.RACE_WAIT_SPLIT  # 確認待ち(割れ)の理由（match/page_race.py の名前を使う。2026-10-22 文字の写しをやめた）
SPLIT_FROM = page_race.SPLIT_FROM  # 割れたページに前から付く理由の頭（2026-10-24 試験の入力の文の写しをやめた）


@pytest.fixture(scope='module')
def rec() -> 'Any':
    """照合の段の読み直しの部品（立ち上げは重いので1回だけ）"""
    return make_rec()


def header(text: str) -> 'tuple[np.ndarray, dict[str, Any]]':
    """白い紙に、数字と R が同じ大きさの見出しの語 text を書いた画像と、その語の箱（ページの読みと同じ形の4つの角と文字）。
    画像と箱は test_race_before_ai.py の word・box_of と同じ物を使う（2026-10-22 同じ数行の写しをやめた。値は前のまま）"""
    x0, y0, x1, y1 = box_of(text, 400)
    return word(text), dict(box=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], n=text)


def page(rec: 'Any', cand: 'list[tuple[str, str]]', R: str = '') -> 'Any':
    """2段目の入れ物の身代わり（_split_cands が読む物だけ）"""
    return types.SimpleNamespace(R=R, weakR='', vonly=False, cand=cand, G=None, reader=types.SimpleNamespace(rec=rec), rbox_=None, J={'race_no': []}, pdf='試験.pdf', page='p01')


def test_split_keeps_two_and_hit(rec: 'Any') -> None:
    """数字と R が同じ大きさの「7R」の語の箱（nR の形）が1つある割れ：箱の2通りの読み直しが7に当たる → 候補[1, 7]・当たり7・AIに見せる箱を控える"""
    g, b7 = header('7R')
    pc = page(rec, [('Rの左(形確認)', '7'), ('見出し縮小読み', '1')])
    pc.G = g
    assert page_race._split_cands(pc, {'7': b7}) == (['1', '7'], '7')
    assert pc.rbox_ is not None and pc.rbox_[0] < 400 < pc.rbox_[2]


def test_yokkaichi_shape_has_no_hit_but_box(rec: 'Any') -> None:
    """四日市 10/21 20:53 の7R の形：「7」は箱を持たない Rの左(形確認)、「1」は縮小読みで数字だけの箱（数字と R が別の箱）。
    数字だけの箱は「nR」と読めないので2通りの読み直しは当たらない（(a) は無い）。AIに見せる箱は、縮小読みの数字の箱から作る（AI の答えは (b) の並びで決める）"""
    g, b1 = header('7')  # 縮小読みが「1」と読んだ箱（紙の字は大きな「7」）
    pc = page(rec, [('Rの左(形確認)', '7'), ('見出し縮小読み', '1')])
    pc.G = g
    assert page_race._split_cands(pc, {'1': b1}) == (['1', '7'], '')
    assert pc.rbox_ is not None and pc.rbox_[0] < 400 < pc.rbox_[2]


def test_split_without_box_has_no_hit(rec: 'Any') -> None:
    """箱の無い手がかり（Rの左）だけで割れたとき：候補は控えるが当たりは空、AIに見せる箱も作らない（AIに聞けず人に回る）"""
    pc = page(rec, [('Rの左(形確認)', '7'), ('Rの左を読み直し', '1')])
    pc.G = np.full((500, 1400), 255, np.uint8)
    assert page_race._split_cands(pc, {}) == (['1', '7'], '')
    assert pc.rbox_ is None


@pytest.mark.parametrize(
    'cand',
    [
        [('nR', '12'), ('大きな数字', '2')],
        [('nR', '11'), ('大きな数字', '1')],
        [('nR', '10'), ('大きな数字', '1')],
        [('nR', '12'), ('大きな数字', '1')],  # 2026-10-24 残りの3通り（12と1・11と2・10と2）も足した。外す動きは前からある
        [('nR', '11'), ('大きな数字', '2')],
        [('nR', '10'), ('大きな数字', '2')],
    ],
)
def test_head_one_pairs_stay(rec: 'Any', cand: 'list[tuple[str, str]]') -> None:
    """頭の1の組（1か2と、10・11・12 に割れた6通り）は、高い番号の形の確認が無ければ確認待ち(割れ)にしない（今のまま人に回す。頭の1は現場がペンで濃くする決め）"""
    assert page_race._split_cands(page(rec, cand), {}) == ([], '')


def test_three_values_or_decided_stay(rec: 'Any') -> None:
    """3つ以上の番号に割れた・R が決まったページは今のまま"""
    assert page_race._split_cands(page(rec, [('nR', '3'), ('大きな数字', '8'), ('見出し縮小読み', '5')]), {}) == ([], '')
    assert page_race._split_cands(page(rec, [('nR', '7')], R='7'), {}) == ([], '')


def test_flag_added_with_old_reason() -> None:
    """割れたページの理由は、前からの「手がかりが食い違う」に確認待ち(割れ)を足す（判定の決まりを変えないため、食い違うは消さない）"""
    pc = race_pc(cand=[('Rの左(形確認)', '7'), ('見出し縮小読み', '1')], split_=['1', '7'])
    page_race._date_and_flags(pc, '', [])
    assert pc.race_flags[:2] == ['R番号の手がかりが食い違う(7,1)', SPLIT]


def test_last_note_says_split() -> None:
    """最後まで決まらなかった割れの紙の文：確かめ待ちに数え、何と何に割れたかを紙面の言葉で書く"""
    r = dict(ページ='p02', 車番='1', 理由='R番号が機械とAIで食い違う(1か7/読めない)')
    assert check_text.waiting(r) and check_text.waiting(dict(r, 理由=f'{SPLIT_FROM}7,1,7);{SPLIT}'))
    assert check_text.split_what([r]) == '（見出しのレース番号を、機械が1Rと7Rの2通りに読んだ）'
    assert not check_text.waiting(dict(r, 理由=f'{SPLIT_FROM}7,1)'))  # 確認待ち(割れ)にしなかった割れは前のまま
