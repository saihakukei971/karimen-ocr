"""「別の選手も名簿と合う」の要確認の行を、人より先にAIへ送るかの試験（2026-10-20）"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from data.names import RIVAL  # noqa: E402
from judge.ai.parts import _eligible  # noqa: E402


def _row(why: str) -> dict:
    """5桁の登録番号と整理番号が読めた要確認の行"""
    return {'判定': '要確認', '車番': '3', 'R': '5', '整理番号': '12', '登録番号': '14010', '理由': why}


def test_rival_row_goes_to_ai() -> None:
    """別の選手も合う行はAIに送る（確定はAIと機械の登録番号・名前の一致が要るので、紙が別の選手なら人に回る）"""
    assert _eligible(_row(f'{RIVAL}(14810)'))


def test_rival_with_unchecked_reason_stays_human() -> None:
    """AIで確かめない理由が一緒に付いた行は、今までどおり送らない"""
    assert not _eligible(_row(f'{RIVAL}(14810);登録番号が名簿にない'))


def test_rival_without_reg_stays_human() -> None:
    """登録番号が5桁で読めていない行は送らない"""
    r = _row(f'{RIVAL}(14810)')
    r['登録番号'] = '1401'
    assert not _eligible(r)
