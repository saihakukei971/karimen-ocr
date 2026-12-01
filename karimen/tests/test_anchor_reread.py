"""1段目の読み直しの後の目印の探し直しの試験（2026-10-19 わざと壊す試験の向きの紙 AI停止_4_向き p02：期の読めない紙で、行のすき間を読み直した後に
「5桁＋期」だけで探し直して目印が0個になり、行の高さの中央値で例外になって「ページの処理で失敗」になった）。
・探し直しで目印が見つからなければ、読み直しの前の目印のまま進み、例外にならない
・探し直しも、初めと同じく「5桁＋期」が無ければ名簿にある5桁だけの箱（縦にそろって3つ以上）を目印にする"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import json
import os
import sys
import types

import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_loop  # noqa: E402
from match.page_context import PageContext  # noqa: E402

IDS = ('12345', '23456', '34567')


def box(txt: str, x: int, y: int, h: int = 40) -> 'dict[str, Any]':
    """読み取りの箱（左上 x・y、高さ h、幅は字の数に合わせる）"""
    w = 24 * len(txt)
    return dict(txt=txt, box=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], score=0.99)


def page(tmp: 'Path', items: 'list[dict[str, Any]]', reocr: 'Any') -> PageContext:
    """箱の一覧からページの入れ物を作る（画像は白紙、読み直しの部品は reocr を返す身代わり）"""
    jf = tmp / 'p01.json'
    jf.write_text(json.dumps(dict(items=items, page='p01', pdf='x.pdf', img='x.png'), ensure_ascii=False), encoding='utf-8')
    roster = types.SimpleNamespace(active={int(i) for i in IDS})
    reader = types.SimpleNamespace(reocr=lambda *a: reocr)
    job = types.SimpleNamespace(color=lambda p: np.full((1200, 900, 3), 255, np.uint8))
    return PageContext([], [], str(jf), 'p', 'p01', roster, None, reader, job)  # pyright: ignore[reportArgumentType]  部品の身代わりを渡す


def test_reread_keeps_anchors_when_none_found(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """行のすき間を読み直した後の探し直しで目印が見つからなくても、例外にならず、前の目印（3つ）のまま進む"""
    items = [box('12345', 100, 100), box('23456', 100, 200), box('34567', 100, 600)]  # 2つ目と3つ目の間が広い（すき間の読み直しが動く）
    calls = []

    def fake_find(its: 'list[dict[str, Any]]', active: 'set[int]') -> 'list[tuple[dict[str, Any], str, str]]':
        """1回目だけ目印3つを返し、読み直しの後の探し直しでは何も返さない"""
        calls.append(len(its))
        return [(i, i['n'], '') for i in its if i['n'] in IDS] if len(calls) == 1 else []

    monkeypatch.setattr(page_loop, 'find_anchors', fake_find)
    pc = page(tmp_path, items, [dict(box('99999', 0, 300), n='99999')])  # 読み直しで、名簿に無い5桁を読んだことにする（本物の読み直しの部品と同じく字をそろえた n を持つ）
    assert not page_loop.anchors(pc)
    assert len(calls) >= 2  # 読み直しの後の探し直しまで動いた
    assert [a[1] for a in pc.A] == list(IDS)
    assert pc.ah == 40


def test_reread_uses_ids_only_anchors(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """探し直しも初めと同じ：「5桁＋期」が無ければ、名簿にある5桁だけの箱（縦にそろって3つ以上）を目印にする"""
    items = [box('12345', 100, 100), box('23456', 100, 200), box('34567', 100, 600)]
    monkeypatch.setattr(page_loop, 'find_anchors', lambda its, active: [])
    pc = page(tmp_path, items, [])
    assert not page_loop.anchors(pc)
    assert [a[1] for a in pc.A] == list(IDS)


def test_no_anchor_page_is_unread(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """目印が1つも無いページは、今までどおり「読み取れなかった」を1行足して飛ばす"""
    monkeypatch.setattr(page_loop, 'find_anchors', lambda its, active: [])
    pc = page(tmp_path, [box('12345', 100, 100)], [])
    assert page_loop.anchors(pc)
    assert pc.unread == [dict(元ファイル='x.pdf', ページ='p01', 名簿の番号の数=1)]
