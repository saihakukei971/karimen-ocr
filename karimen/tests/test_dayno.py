"""見出しの何日目の試験（2026-10-25 防府 10/21 15:07：見出しに「1日目」と刷る紙で、「第N日」しか探さず日目の欄が空になった。4ページ目は「1日日」と読んだ）。
・見出しの箱1つが丸ごと「数字1字＋日目」なら日目にする（目を日・月・自と読み違えた箱も同じ）。「第N日」があれば今までどおりそちらが先
・違う数が2つ読めたら決めない（空のまま。詳しい記録に DEBUG で1行）。日付・場名・日数の箱は日目にしない
・AI で確定にした後の重なりの確かめ（judge/ai/rows.py の _undo_duplicates）は、日目を組に使わない（日目の読めたページと読めないページの重なりを見落とさない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any, Iterator

import os
import sys

import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_race  # noqa: E402
from judge.ai import rows as ai_rows  # noqa: E402
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（同じ物を使う）


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に loguru で出た表示を、細かさ DEBUG から全部集める（集めた物は loguru の記録の dict の一覧）"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def box(n: str, x: float = 600, y: float = 250) -> 'dict[str, Any]':
    """見出しの箱1つの身代わり（防府の「1日目」の箱と同じくらいの大きさ）"""
    return {'box': [[x, y], [x + 200, y], [x + 200, y + 100], [x, y + 100]], 'n': n, 'txt': n, 'score': 0.9}


def dayno(texts: 'list[str]', htxt: str = '') -> str:
    """見出しの箱の字 texts（と見出しをつないだ文字 htxt）で、照合の2段目の日付・日目の段を通した日目"""
    pc = race_pc(head=[box(t, y=100 + 120 * k) for k, t in enumerate(texts)])
    page_race._date_and_flags(pc, htxt or ' '.join(texts), [])
    return pc.dayno


def test_box_nichime_is_dayno() -> None:
    """防府の形：見出しの箱「1日目」で日目1。直す前は「第」が無いので空だった"""
    assert dayno(['青競 <- 防府競輪場 番組', 'チャレンジ', '1日目', '4R']) == '1'
    assert dayno(['2日目']) == '2'


def test_misread_me_is_dayno() -> None:
    """目を日・月・自と読み違えた箱（防府 p04 の「1日日」・過去の紙の「N日月」「N日自」）も日目にする"""
    assert [dayno([t]) for t in ('1日日', '3日月', '4日自')] == ['1', '3', '4']


def test_dai_n_nichi_comes_first() -> None:
    """「第N日」があれば今までどおりそちらを使う（「4日目」の箱があっても第2日の2）"""
    assert dayno(['第2日', '4日目']) == '2'


def test_two_numbers_stay_empty_and_logged(logs: 'list[Any]') -> None:
    """違う数の箱が2つあれば決めない（空）。詳しい記録に DEBUG で候補を1行出す"""
    assert dayno(['1日目', '2日目']) == ''
    said = [r['message'] for r in logs if r['level'].name == 'DEBUG' and '日目の候補が割れた' in r['message']]
    assert len(said) == 1 and "['1', '2']" in said[0]


def test_dates_places_and_days_are_not_dayno() -> None:
    """日付・場名・日数・二桁・数字が読めない箱は日目にしない"""
    for t in ('10月21日(水)', '四日市(48#)', '26日間', '26日日', '一日日', 'W日日一', '1日目 チャレンジ'):
        assert dayno([t]) == '', t


def row(page: str, day: str, car: str, seiri: str, how: str = '') -> 'dict[str, Any]':
    """AI の段の結果の行の身代わり（判定・整理番号・場・日目・R と、確定にした決め方）"""
    return {'ページ': page, '場': '防府', '日目': day, 'R': '4', '車番': car, '整理番号': seiri, '判定': '確定', '入力に使う番号': '整理番号', '整理番号の決め方': how, '理由': ''}


def test_overlap_found_across_read_and_unread_dayno() -> None:
    """日目が「1」のページと空のページに、同じ場・R・整理番号の確定行があり、片方を AI で確定したら、両方とも要確認に戻す
    （直す前は日目で組が分かれ、戻さなかった）"""
    rows = [row('p01', '1', '1', '26'), row('p02', '', '3', '26', '機械とAIが一致')]
    back, n = ai_rows._undo_duplicates(rows, [1])
    assert (back, n) == (2, 0)
    assert [r['判定'] for r in rows] == ['要確認', '要確認']
    assert all(r['理由'] == 'AI確定後に整理番号が重なった' and r['入力に使う番号'] == '' for r in rows)


def test_no_overlap_keeps_rows() -> None:
    """重なりが無ければ、行も返り値も前と同じ（AI で確定にした1行を数え、ほかは触らない）"""
    rows = [row('p01', '1', '1', '10'), row('p01', '1', '2', '26', '機械とAIが一致'), row('p02', '', '1', '33')]
    before = [dict(r) for r in rows]
    assert ai_rows._undo_duplicates(rows, [1]) == (0, 1)
    assert rows == before
