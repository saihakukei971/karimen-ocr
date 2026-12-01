"""登録番号と期が別の箱に分かれたときの組み方の試験（2026-10-17 取手：5人の期が組にならず空になった）。
・期の箱の重なりは字の高さの0.7倍まで組にする（0.6倍は組にする・0.8倍は組にしない）
・登録番号の最後の数字が期の箱に入り込んだ形（「5 87期」「694期」「2125期」）は、その1字を外して範囲に入れば使う
・範囲の中の期（15181 の横の「111期」）は外さない。外しても範囲に入らない期（「427期」）は前と同じく読んだまま
・名簿の999期（外国人選手）は期の範囲に入れない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_loop  # noqa: E402

H = 60  # 字の高さ（取手の紙の登録番号の箱と同じくらい）


def box(n: str, x: float, w: float, y: float = 1000) -> 'dict[str, Any]':
    """読んだ文字の箱の身代わり（左 x・幅 w・上 y・高さ H）"""
    return {'box': [[x, y], [x + w, y], [x + w, y + H], [x, y + H]], 'n': n, 'txt': n, 'score': 0.99}


def roster(*kis: int) -> 'dict[int, dict[str, Any]]':
    """名簿の現役の身代わり。期の範囲の端（53・130）と、渡した期の選手を入れる"""
    act = {10000 + i: dict(name='', age=30, cls='A1', ki=k) for i, k in enumerate((53, 130) + kis)}
    return act


def pair(reg: str, ki_text: str, overlap: float, act: 'dict[int, dict[str, Any]] | None' = None) -> 'tuple[str, str] | None':
    """5桁の箱の右に期の箱を置き（重なりは字の高さの overlap 倍）、目印になれば (登録番号, 期)、ならなければ None"""
    left = box(reg, 1000, 300)
    right = box(ki_text, 1300 - overlap * H, 200)
    A = page_loop.find_anchors([left, right], act if act is not None else roster())
    return (A[0][1], A[0][2]) if A else None


def test_overlap_limit() -> None:
    """重なり0.6倍は組にする（前は0.5倍までで、取手の0.53〜0.59倍が漏れた）。0.8倍は組にしない"""
    assert pair('15912', '127期', 0.6) == ('15912', '127')
    assert pair('15890', '127期', 0.53) == ('15890', '127')
    assert pair('15912', '127期', 0.8) is None


def test_last_digit_in_ki_box() -> None:
    """登録番号の最後の数字が期の箱に入り込んだ形は、その1字を外す（取手6R6・10R6・9R6、ノートの過去の紙の2件）"""
    assert pair('13845', '5 87期', 0.56) == ('13845', '87')
    assert pair('12794', '4 73期', 0.56) == ('12794', '73')
    assert pair('14366', '694期', 0.56) == ('14366', '94')
    assert pair('15842', '2125期', 0.3) == ('15842', '125')
    assert pair('15006', '6105期', 0.3) == ('15006', '105')


def test_in_range_ki_kept() -> None:
    """範囲の中の期は外さない（15181 の横の「111期」を「11期」にしない）"""
    assert pair('15181', '111期', 0.3) == ('15181', '111')
    assert page_loop.ki_of('111期', '15181', (53, 130)) == '111'


def test_out_of_range_not_fixable_kept() -> None:
    """1字を外しても範囲に入らない・先頭が登録番号の最後の数字でない物は、前と同じく読んだまま（期の検算で人に回る）"""
    assert pair('15914', '427期', 0.3) == ('15914', '427')
    assert pair('14365', '694期', 0.3) == ('14365', '694')
    assert pair('13845', '5 87', 0.3) is None


def test_foreign_ki_not_in_range() -> None:
    """名簿の999期は期の範囲に入れない。数えられる選手がいなければ範囲は無く、外さない"""
    act = roster(999)
    act[130127] = dict(name='', age=29, cls='S2', ki=999)
    assert page_loop.ki_range(act) == (53, 130)
    assert pair('14366', '694期', 0.56, act) == ('14366', '94')
    only_foreign = {130127: dict(name='', age=29, cls='S2', ki=999), 130128: dict(name='', age=30, cls='S2', ki=None)}
    assert page_loop.ki_range(only_foreign) is None
    assert pair('14366', '694期', 0.56, only_foreign) == ('14366', '694')
