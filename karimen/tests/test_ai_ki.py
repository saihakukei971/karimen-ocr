"""期が近い選手と合わない要確認の行を、人より先にAIへ送るかと、AIで確定にした行の期の欄の試験（2026-10-24 奈良 10/23 21:11 11R 3番車：96期の9が下線にかかり06と読んだ）"""

import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from judge.ai.check import AiChecker  # noqa: E402
from judge.ai.parts import _eligible  # noqa: E402
from judge.ai.rows import _mark_confirmed  # noqa: E402

KI_WHY = '期6が登録番号の近い選手と合わない'


def _row(why: str) -> dict:
    """5桁の登録番号と整理番号が読めた要確認の行（期は読み違えた06）"""
    return {'判定': '要確認', '車番': '3', 'R': '11', '整理番号': '9', '登録番号': '14537', '期': '06', '理由': why}


ACTIVE = {14537: {'name': '西村 光太', 'ki': 96}}


def _match(answer: dict) -> 'tuple[list[int], dict]':
    """名簿に西村 光太（14537・96期）だけがいる身代わりで、AIの答え answer を照らし、確定にしてよい行を確定にする（check.py の run と同じ順）。(確定にしてよい行, 行) を返す"""
    me = types.SimpleNamespace(roster=types.SimpleNamespace(names={14537: '西村 光太'}, active=ACTIVE))
    r = _row(KI_WHY)
    hit = AiChecker._match_rows(me, [r], {0: ('h', b'')}, {'h': answer})  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す
    _mark_confirmed([r], hit, ACTIVE)
    return hit, r


def test_ki_mismatch_row_goes_to_ai() -> None:
    """期が近い選手と合わないだけの行はAIに送る（前は送らず人へ直行していた）"""
    assert _eligible(_row(KI_WHY))


def test_ki_unread_row_still_goes_to_ai() -> None:
    """期が読めないだけの行は前と同じくAIに送る"""
    assert _eligible(_row('期が読めない'))


def test_ki_mismatch_with_unchecked_reason_stays_human() -> None:
    """AIで確かめない理由（登録番号が名簿にない）が一緒に付いた行は、今までどおり送らない"""
    assert not _eligible(_row(KI_WHY + ';登録番号が名簿にない'))


def test_ai_agrees_takes_roster_ki() -> None:
    """AIの整理番号・登録番号が機械と同じで、AIの名前が名簿と同じなら確定にし、期の欄は名簿の値（96）で出す"""
    hit, r = _match({'整理番号': '9', '登録番号': '14537', '姓名': '西村 光太', '期': '96'})
    assert hit == [0]
    assert r['判定'] == '確定'
    assert r['期'] == '96'


def test_ai_other_name_stays_human() -> None:
    """AIの名前が名簿と違えば（登録番号の読み違いで別の選手の番号になっていた形）確定にせず、期の欄も読んだまま"""
    hit, r = _match({'整理番号': '9', '登録番号': '14537', '姓名': '西川 光太', '期': '96'})
    assert hit == []
    assert r['判定'] == '要確認'
    assert r['期'] == '06'


def test_ai_other_reg_stays_human() -> None:
    """AIの登録番号が機械と違えば確定にしない"""
    hit, _ = _match({'整理番号': '9', '登録番号': '14587', '姓名': '西村 光太', '期': '96'})
    assert hit == []
