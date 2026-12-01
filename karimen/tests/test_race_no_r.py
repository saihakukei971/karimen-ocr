"""見出しの小さい「R」の字が読めず、数字だけ読めたページの試験（2026-10-16 別府5R・6R：「5. S—般」「6. S一 般」と読み、14人が人に回った）。
・Rの付かない大きな数字を拾う条件（高さ・左半分・確からしさ・1〜12・番号が1つに決まる）と、拾わない物（距離・時刻・日付・右側・食い違い）
・ほかの手がかりがあるページには足さない（決まっていたRを空けない）
・手がかり1つの確かめ待ち「R番号の確認待ち(Rなし)」にし、前後のページの並びで決まる・並びが合わなければ決めない
・AIには、PDFの最後のページを読むまで聞かない。聞いたら機械とAIが一致したときだけ決める"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_race  # noqa: E402
from judge import file_race  # noqa: E402
from judge.ai import rows as ai_rows  # noqa: E402
from common.job import PdfJob  # noqa: E402
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（同じ物を使う）

W = 4000  # ページの幅（別府の紙の画像と同じ）


def item(n: str, x: float, y: float, h: float, score: float = 0.9, w: float = 400) -> 'dict[str, Any]':
    """縮小読みの1か所の身代わり（左上 x・y、高さ h、幅 w のページの座標の箱）"""
    return {'box': [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], 'n': n, 'txt': n, 'score': score}


def beppu_head(first: str) -> 'list[dict[str, Any]]':
    """別府の見出しを縮小して読んだときの並び（実際の読み：大きな字は約480、ほかは約150〜220）。first が数字＋S級＋一般のかたまり"""
    return [
        item('仮', 2374, 457, 217),
        item(first, 960, 696, 482, w=1000),
        item('2,025m', 2307, 718, 159),
        item('10月16日(金)', 348, 772, 159),
        item('17時25分', 2273, 859, 156),
        item('別府(86#)', 343, 898, 159),
        item('先固', 2353, 974, 158),
    ]


def test_digit_without_r_picks_big_left_digit() -> None:
    """「5. S—般」（Rを「.」と読んだ）から5を拾い、距離・日付・時刻（背が低い・右側）は拾わない"""
    got = page_race._digit_without_r(beppu_head('5. S—般'), W)
    assert got is not None and got[0] == '5'
    assert page_race._digit_without_r(beppu_head('6. Ss— 船'), W)[0] == '6'  # pyright: ignore[reportOptionalSubscript]  直前で None でないことを確かめる形と同じ
    assert page_race._digit_without_r(beppu_head('12S決勝'), W)[0] == '12'  # pyright: ignore[reportOptionalSubscript]  2桁


def test_digit_without_r_rejects() -> None:
    """拾わない物：Rが付いている（今までの「数字R」の道で拾う）・数字だけ（後ろに字が無い）・0や13・確からしさが低い・右半分・番号が2つ"""
    assert page_race._digit_without_r(beppu_head('5R S一般'), W) is None
    assert page_race._digit_without_r(beppu_head('7'), W) is None
    assert page_race._digit_without_r(beppu_head('0. S一般'), W) is None
    assert page_race._digit_without_r(beppu_head('13. S一般'), W) is None
    low = beppu_head('5. S—般')
    low[1]['score'] = 0.5
    assert page_race._digit_without_r(low, W) is None
    right = beppu_head('5. S—般')
    right[1]['box'] = [[2100, 696], [3100, 696], [3100, 1178], [2100, 1178]]
    assert page_race._digit_without_r(right, W) is None
    two = beppu_head('5. S—般') + [item('8. A級', 900, 1300, 482, w=900)]
    assert page_race._digit_without_r(two, W) is None
    assert page_race._digit_without_r([], W) is None


def test_add_only_when_no_other_hint() -> None:
    """ほかの手がかりが無いときだけ足す。倍率ごとの読みが食い違えば足さない。片方の倍率だけでも足す"""
    b = item('5. S—般', 960, 696, 482)
    pc = race_pc()
    cbox: dict[str, Any] = {}
    page_race._add_digit_without_r(pc, cbox, [None, ('5', b)])
    assert pc.cand == [(page_race.HINT_RNONE, '5')] and cbox['5'] is b
    pc = race_pc(cand=[('Rの左を読み直し', '7')])
    page_race._add_digit_without_r(pc, {}, [('5', b), ('5', b)])
    assert pc.cand == [('Rの左を読み直し', '7')]  # 手がかりのあるページはそのまま
    pc = race_pc()
    page_race._add_digit_without_r(pc, {}, [('5', b), ('6', b)])
    assert pc.cand == []
    pc = race_pc()
    page_race._add_digit_without_r(pc, {}, [None, None])
    assert pc.cand == []


class FakeReader:
    """縮小読み（reocr）の身代わり。倍率ごとに決めた読みを返し、呼ばれた倍率を覚える"""

    def __init__(self, by_scale: 'dict[float, list[dict[str, Any]]]') -> None:
        """by_scale：倍率 → 返す読み"""
        self.by_scale = by_scale
        self.called: list[float] = []

    def reocr(self, img: 'Any', xa: float, ya: float, xb: float, yb: float, scale: float) -> 'list[dict[str, Any]]':
        """倍率 scale の読みを返す（切り抜きの場所は使わない）"""
        self.called.append(scale)
        return self.by_scale.get(scale, [])


def shrunk_pc(reader: FakeReader, **kw: Any) -> 'Any':
    """縮小読みの段（_cands_shrunk）を通せるページの入れ物の身代わり"""
    return race_pc(reader=reader, job=types.SimpleNamespace(color=lambda p: np.zeros((1500, W, 3), np.uint8)), J={'img': 'x.png'}, top=1100.0, **kw)


def test_cands_shrunk_beppu_and_existing_path() -> None:
    """別府5R（両方の倍率でRが「.」）はRなしの手がかり5になる。「数字R」が読めた紙は今までどおり「見出し縮小読み」で、0.5倍は読まない"""
    rd = FakeReader({0.35: beppu_head('5. S—般'), 0.5: beppu_head('5. Se')})
    pc = shrunk_pc(rd)
    cbox: dict[str, Any] = {}
    page_race._cands_shrunk(pc, cbox)
    assert pc.cand == [(page_race.HINT_RNONE, '5')] and '5' in cbox and rd.called == [0.35, 0.5]
    rd = FakeReader({0.35: beppu_head('12R S決勝'), 0.5: beppu_head('12 S決勝')})
    pc = shrunk_pc(rd)
    page_race._cands_shrunk(pc, {})
    assert pc.cand == [('見出し縮小読み', '12')] and rd.called == [0.35]
    rd = FakeReader({0.35: beppu_head('5. S—般'), 0.5: beppu_head('6. S一般')})  # 倍率で食い違う
    pc = shrunk_pc(rd)
    page_race._cands_shrunk(pc, {})
    assert pc.cand == []


def test_decide_and_flag_rnone() -> None:
    """Rなしの手がかりは手がかり1つの確かめ待ち「R番号の確認待ち(Rなし)」になる（1か2のときも同じ印で、広げた読み直しをする）"""
    b = item('5. S—般', 960, 696, 482)
    pc = race_pc(cand=[(page_race.HINT_RNONE, '5')])
    page_race._decide_race(pc, {'5': b})
    assert pc.R == '5' and pc.one1 and pc.rbox_ is not None
    page_race._date_and_flags(pc, '', [])
    assert page_race.RACE_WAIT_RNONE in pc.race_flags and 'R番号の確認待ち(手がかり1つ)' not in pc.race_flags
    rd = FakeReader({2.0: [item('2. S一般', 900, 700, 480)]})  # 広げた読み直しでもRは読めない
    pc = race_pc(cand=[(page_race.HINT_RNONE, '2')], reader=rd, job=types.SimpleNamespace(color=lambda p: np.zeros((1500, W, 3), np.uint8)), J={'img': 'x.png'})
    page_race._decide_race(pc, {'2': item('2. S一般', 960, 696, 482)})
    assert pc.R == '2' and pc.one12 and pc.ralt_ == ''
    page_race._date_and_flags(pc, '', [])
    assert page_race.RACE_WAIT_RNONE in pc.race_flags and 'R番号の確認待ち(1か2)' not in pc.race_flags


def rows_for(pages: 'list[tuple[str, str, str]]', stimes: 'dict[str, int] | None' = None) -> 'list[dict[str, Any]]':
    """file_race に渡す選手の行の身代わり。pages は (ページ, R, 理由)。1ページ7人"""
    out = []
    for pg, R, why in pages:
        for car in range(1, 8):
            out.append(
                dict(
                    元ファイル='f.pdf',
                    ページ=pg,
                    場='別府',
                    送り元FAX='0977677240',
                    R=R,
                    理由=why,
                    車番=str(car),
                    _stime=(stimes or {}).get(pg),
                    _weakR='',
                    _rc=[R] if R else [],
                    **{'R番号の決め方': ''},
                )
            )
    return out


def test_file_race_confirms_beppu_by_order() -> None:
    """別府：5（Rなし）・6（Rなし）・7（読めた）は並びが合うので決まり、決め方に「Rの字が読めず、」を付ける"""
    W_ = page_race.RACE_WAIT_RNONE
    rows = rows_for([('p01', '5', W_), ('p02', '6', W_), ('p03', '7', '')])
    file_race.run(rows)
    p1 = [r for r in rows if r['ページ'] in ('p01', 'p02')]
    assert all(r['理由'] == '' and r['R番号の決め方'] == 'Rの字が読めず、前後のページと並びが合う' for r in p1)
    assert {r['R'] for r in rows if r['ページ'] == 'p01'} == {'5'}


def test_file_race_keeps_waiting_when_order_does_not_fit() -> None:
    """並びが合わない（Sを5と読んだ等で 8・6・7）・照らす相手が無い（1枚だけ）ときは決めない（Rなしの確かめ待ちのまま、AIか人へ）"""
    W_ = page_race.RACE_WAIT_RNONE
    rows = rows_for([('p01', '8', W_), ('p02', '6', ''), ('p03', '7', '')])
    file_race.run(rows)
    p1 = [r for r in rows if r['ページ'] == 'p01']
    assert all(r['R'] == '' or W_ in r['理由'] for r in p1)  # 前後と合わないので空けるか、確かめ待ちのまま。どちらでも確定の材料にならない
    assert not any(r['R番号の決め方'] for r in p1)
    rows = rows_for([('p01', '5', W_)])
    file_race.run(rows)
    assert all(W_ in r['理由'] and r['R番号の決め方'] == '' for r in rows)


def test_ai_waits_until_last_page() -> None:
    """Rなしの確かめ待ちは、状態が「完了」（PDFの最後のページを読んだ後）になるまでAIに聞かない。ほかの確かめ待ちは今までどおりすぐ聞く"""
    W_ = page_race.RACE_WAIT_RNONE
    box = {'rbox': [0, 0, 10, 10]}
    rows = [
        dict(元ファイル='f.pdf', ページ='p01', R='5', 理由=W_, 状態='読み取り中(1/3)'),
        dict(元ファイル='f.pdf', ページ='p02', R='3', 理由='R番号の確認待ち(手がかり1つ)', 状態='読み取り中(1/3)'),
    ]
    pend = ai_rows._race_pending(rows, {0: box, 1: box})
    assert list(pend) == [('f.pdf', 'p02', '3')]
    rows[0]['状態'] = '完了'
    pend = ai_rows._race_pending(rows, {0: box, 1: box})
    assert ('f.pdf', 'p01', '5') in pend


def test_ai_answer_must_match_machine() -> None:
    """AIの答えが機械の読み（5）と一致すれば決め、違えばRを空けて人に回す"""
    import hashlib

    W_ = page_race.RACE_WAIT_RNONE
    png = b'header'
    h = 'R:' + hashlib.sha1(png).hexdigest()
    for ans, want_R in (('5', '5'), ('6', '')):
        rows = [dict(元ファイル='f.pdf', ページ='p01', R='5', 理由=W_, 整理番号='43', 整理番号の注意='', 判定='要確認', 入力に使う番号='', **{'R番号の決め方': ''})]
        pend = {('f.pdf', 'p01', '5'): [{'rbox': [0, 0, 1, 1]}, [0], W_]}
        ai_rows._apply_race_numbers(rows, pend, {('f.pdf', 'p01', '5'): png}, {h: {'数字': ans}}, lambda m: None, PdfJob(), {})  # 2026-10-17：記録の入れ物と答えが無いときの言葉
        assert rows[0]['R'] == want_R
        if want_R:
            assert rows[0]['判定'] == '確定' and rows[0]['R番号の決め方'] == 'Rの字が読めず、レース番号を機械とAIが一致'
        else:
            assert '食い違う' in rows[0]['理由']
