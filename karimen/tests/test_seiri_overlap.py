"""整理番号の数字の箱が重なっていても同じ番号としてまとめる直しの試験（2026-11-06）。
固定した試験のデータの 混在テスト1 の3枚目（松阪 5R）の6番車 伊藤 成紀（14096）は、紙の整理番号が「54」。読みの「5」と「4」の箱が0.33字重なり、
前は別々のかたまりになって目印に近い「4」だけを整理番号にし、2回目の読みも「4」とそろって紙と違う値で確定していた"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os

import pytest
from test_car_column import CACHE, judge, read_page  # noqa: F401  照合の入口と、固定データのページを読む小道具を使い回す

MIX1_P03 = os.path.join(CACHE, '混在テスト1__c8474697', 'p03.json')
SHIZUOKA_P02 = [os.path.join(CACHE, d, 'p02.json') for d in (os.listdir(CACHE) if os.path.isdir(CACHE) else []) if d.startswith('静岡') and '2026_10_05_16_25_54' in d]


def test_overlapping_digit_boxes_make_one_number(judge: 'Any', tmp_path: 'Path') -> None:  # noqa: F811
    """「5」と「4」の箱が重なっても1つの番号「54」にまとめ、整理番号を「4」にしない（2回目の読みと食い違えば人に回る）"""
    if not os.path.exists(MIX1_P03):
        pytest.skip('固定した試験のデータが無い')
    pc = read_page(judge, MIX1_P03, tmp_path)
    r = next(r for r in pc.P if r['登録番号'] == '14096')
    assert r['整理番号'] == '54', (r['整理番号'], r['_swhy'])
    assert r['_seiri2'] == '54' or any('2回の読みが違う' in x for x in r['_swhy']), (r['_seiri2'], r['_swhy'])


def test_small_dot_not_joined(judge: 'Any', tmp_path: 'Path') -> None:  # noqa: F811
    """広げた重なりでも、字の高さの半分に満たない点の箱はまとめない（静岡 10/05 16:25 の2枚目・7番車 伊狩 知人：「57」に高さ0.3字の「1」が重なる）"""
    if not SHIZUOKA_P02 or not os.path.exists(SHIZUOKA_P02[0]):
        pytest.skip('固定した試験のデータが無い')
    pc = read_page(judge, SHIZUOKA_P02[0], tmp_path)
    r = next(r for r in pc.P if r['登録番号'] == '13728')
    assert r['整理番号'] == '57', (r['整理番号'], r['_swhy'])


def test_small_dot_above_not_joined(judge: 'Any', tmp_path: 'Path') -> None:  # noqa: F811
    """紙「2 3」の上の小さな点（27×25画素）を「1」と読んでも、まとめて「231」にしない（10/03 17:08 の3枚目・9R 1番車 佐々木 豪 15125）"""
    src = os.path.join(CACHE, '_2026_10_03_17_08_03_212315__3916233e', 'p03.json')
    if not os.path.exists(src):
        pytest.skip('固定した試験のデータが無い')
    pc = read_page(judge, src, tmp_path)
    r = next(r for r in pc.P if r['登録番号'] == '15125')
    assert '231' not in r['整理番号'], (r['整理番号'], r['_swhy'])
