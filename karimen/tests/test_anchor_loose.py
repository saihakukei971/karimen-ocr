"""目印の予備の道（数字＋期）と、期の末尾の1の試験（2026-10-20 松阪 10/20 3R・6R、取手 10/20 5R の箱の読みを元にした）。
・登録番号の数字を英字と読んだ「150B3 109期」は 15083・109期 の目印にする（英字は決まった組だけ数字に直す）
・1字落とした「161959期」は、同じ期の名簿で1人に決まる 11619・59期 の目印にする。1人に決まらなければ目印にしない
・「5桁＋期」の箱の期「931」は 93 にする。範囲の中の3桁の期（111・121）は直さない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_loop  # noqa: E402

H = 60  # 字の高さ（松阪の紙の登録番号の箱と同じくらい）


def box(n: str, y: float, x: float = 1000, w: float = 500) -> 'dict[str, Any]':
    """読んだ文字の箱の身代わり（左 x・幅 w・上 y・高さ H）"""
    return {'box': [[x, y], [x + w, y], [x + w, y + H], [x, y + H]], 'n': n, 'txt': n, 'score': 0.99}


def roster(*regs: 'tuple[int, int]') -> 'dict[int, dict[str, Any]]':
    """名簿の現役の身代わり。期の範囲の端（53・130）と、渡した (登録番号, 期) の選手を入れる"""
    act = {10000: dict(name='', age=30, cls='A1', ki=53), 10001: dict(name='', age=30, cls='A1', ki=130)}
    act.update({r: dict(name='', age=30, cls='A1', ki=k) for r, k in regs})
    return act


def page(target: str, act: 'dict[int, dict[str, Any]]') -> 'list[tuple[str, str]]':
    """ほかの選手の目印2つ（左端をそろえる）の下に target の箱を置き、目印の (登録番号, 期) を上から順に返す"""
    its = [box('13400 81期リンセイ', 1000), box('14400 94期エンメイ', 1400), box(target, 1800)]
    return [(a[1], a[2]) for a in page_loop.find_anchors(its, act)]


def test_letter_in_reg() -> None:
    """登録番号の8を英字のBと読んだ箱（松阪 10/20 3R 1番車）は、英字を数字に直して目印にする"""
    assert page('150B3 109期交キ', roster((15083, 109)))[-1] == ('15083', '109')
    assert page_loop.loose_anchor('150B3109期キ', roster(), (53, 130)) == ('15083', '109')


def test_dropped_digit_in_reg() -> None:
    """登録番号の1字を落とした箱（取手 10/20 5R 7番車「11619 59期」）は、同じ期の名簿で1人に決まれば目印にする"""
    assert page('161959期又キ', roster((11619, 59), (11620, 59)))[-1] == ('11619', '59')


def test_not_unique_not_anchor() -> None:
    """1字の抜けで同じ期の名簿の番号が2人以上になるときは目印にしない（取り違えない）"""
    assert page('161959期又キ', roster((11619, 59), (16119, 59))) == [('13400', '81'), ('14400', '94')]
    assert page_loop.loose_anchor('161959期', roster((11619, 59), (16119, 59)), (53, 130)) is None


def test_not_digit_like_not_anchor() -> None:
    """数字と読み違えやすい組に無い英字・英字2字以上は直さない。期が範囲の外なら目印にしない"""
    assert page_loop.loose_anchor('150X3 109期', roster(), (53, 130)) is None
    assert page_loop.loose_anchor('15BB3 109期', roster(), (53, 130)) is None
    assert page_loop.loose_anchor('150B3 999期', roster(), (53, 130)) is None


def test_ki_tail1() -> None:
    """「5桁＋期」の箱の期が範囲の外の3桁で末尾が1なら2桁にする（松阪 10/20 6R 3番車「14297 931期」）。範囲の中の3桁は直さない"""
    assert page('14297 931期/5', roster((14297, 93)))[-1] == ('14297', '93')
    assert page('15181 111期', roster())[-1] == ('15181', '111')
    assert page('15617 121期ケルビム', roster())[-1] == ('15617', '121')
    assert page_loop.ki_tail1('427', (53, 130)) == '427'
    assert page_loop.ki_tail1('931', None) == '931'


def test_ki_leading_zero_not_used() -> None:
    """期の頭が0の割り方は使わない（鬼テスト「11B280 56期」：期「056」・登録番号「11B28」→11828 と割っていた）"""
    act = roster((11328, 56))  # 紙の選手だけ。前は期「056」の割り方で、名簿に無い 11828 を目印にした
    assert page_loop.loose_anchor('11B280 56期', act, (53, 130)) is None
    assert page_loop.loose_anchor('11B2856期', act, (53, 130)) == ('11828', '56')  # 頭が0でない期の割り方は前のまま
