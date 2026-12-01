"""同じ刷りの字を2通りに読んだ R番号の手がかりを1種類に数え、確かめ待ちにする試験（2026-10-26。match/page_race.py の _kinds・_holds、match/race_cands.py の _keep_box）。
2026-10-26 tests/test_header_band.py が375行で350行の決まりを超えたので、同じ字の組の試験をこのファイルへ分けた（中身は前のまま。身代わりの作りは test_header_band から読む）。
・松阪 10/03 17:33 の p11・p12 の形：「Rの左(形確認)」「Rの左(下の端)」と「見出し縮小読み」が同じ「11R」「12R」を読んだ物
・数の多い組（nR＋Rの左(形確認)・数字+R＋Rの左(形確認)・数字+R＋大きな数字）でも、箱が重なれば1種類、離れていれば2種類のまま"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from test_header_band import AH, band_pc, box  # noqa: E402  ページの入れ物の身代わりと箱の作り（同じ物を使う）


def shrunk_pair_pc(how: str, no: str, rx0: float) -> 'Any':
    """「Rの左」の読み（how）と、見出しを縮小して読んだ「nR」（左端 rx0）を持つページの入れ物の身代わり。「Rの左」の数字の箱は band_pc と同じ場所（1500〜1650, 800〜1056）"""
    import types

    pc = band_pc(no)
    pc.J['race_no'][0]['how'] = how
    small = [box(rx0 + 700 + 60 * k, 900, rx0 + 740 + 60 * k, 940, 'S') for k in range(5)]  # 見出しの小さい字（高さの中央値を作る）
    pc.reader = types.SimpleNamespace(reocr=lambda *_a: [dict(box(rx0, 790, rx0 + 420, 1060, f'{no}R'), n=f'{no}R', score=1.0)] + [dict(s, n='S', score=1.0) for s in small])
    pc.A = [(box(1500, 1400, 1800, 1400 + AH, '14113 90'), '14113', '90')]
    pc.top = 1060.0
    return pc


def test_same_glyph_pair_waits_for_check() -> None:
    """松阪 10/03 17:33 の p11・p12 の形：「Rの左(形確認)」「Rの左(下の端)」と「見出し縮小読み」が同じ刷りの「11R」「12R」を読んだ物（縮小読みの箱が「Rの左」の数字の箱の真ん中を含む）。
    2種類にそろったとしてその場で決めず、1種類に数えて「手がかり1つ」の確かめ待ちにする（2026-10-26）。1・2 なら「1か2」の確かめ待ち"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head, _cands_shrunk

    for how, kind in (('Rの左', 'Rの左(形確認)'), ('Rの左(見出しの下の端で拾った)', 'Rの左(下の端)')):
        for no, flag in (('11', 'one1'), ('12', 'one1'), ('2', 'one12')):
            pc = shrunk_pair_pc(how, no, 1480)
            cbox = _cands_head(pc)
            _cands_shrunk(pc, cbox)
            assert sorted(pc.cand) == sorted([(kind, no), ('見出し縮小読み', no)])
            _decide_race(pc, cbox)
            assert pc.R == no and getattr(pc, flag) and pc.rbox_ is not None


def test_separate_glyphs_still_two_kinds() -> None:
    """箱の離れた2つの字（「Rの左」の数字と、別の場所の「nR」）は、今までどおり2種類にそろったとしてその場で決まる。
    縦の数字+R と見出しの手がかりも別の字なので、2種類のまま決まる"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head, _cands_shrunk

    pc = shrunk_pair_pc('Rの左', '11', 300)
    cbox = _cands_head(pc)
    _cands_shrunk(pc, cbox)
    assert len(pc.cand) == 2
    _decide_race(pc, cbox)
    assert pc.R == '11' and not pc.one1 and not pc.one12
    pc = band_pc('7')
    pc.J['race_no'][0]['how'] = 'Rの左'
    cbox = _cands_head(pc)
    pc.cand.append(('縦の数字+R(読み直し一致)', '7'))
    _decide_race(pc, cbox)
    assert pc.R == '7' and not pc.one1 and not pc.one12


def head_pc(head: 'list[dict[str, Any]]', left_box: 'list[list[float]] | None') -> 'Any':
    """見出しの字の箱 head と、「Rの左(形確認)」の数字の箱 left_box（None なら無し）を持つページの入れ物の身代わり（字は「7」）"""
    pc = band_pc('7')
    if left_box is None:
        pc.J['race_no'] = []
    else:
        pc.J['race_no'][0].update(how='Rの左', box=left_box)
    pc.head = [dict(h, n=h['txt'], score=0.99) for h in head]
    return pc


def corners(x0: float, y0: float, x1: float, y1: float) -> 'list[list[float]]':
    """箱の4つの角"""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


@pytest.mark.parametrize(
    'head, left_box, kinds',
    [
        # nR ＋ Rの左(形確認)：「7R」の箱が「Rの左」の数字の箱の真ん中を含む／離れた所の「7」
        ([box(300, 760, 600, 1060, '7R')], corners(300, 760, 450, 1060), {'nR', 'Rの左(形確認)'}),
        # 数字+R ＋ Rの左(形確認)：数字の箱（高さ200）と「Rの左」の数字の箱が同じ所
        ([box(300, 860, 450, 1060, '7'), box(460, 940, 560, 1060, 'R')], corners(300, 860, 450, 1060), {'数字+R', 'Rの左(形確認)'}),
        # 数字+R ＋ 大きな数字：同じ字の箱（高さ300）が「R」の左にあり、大きな数字としても拾われる
        ([box(300, 760, 450, 1060, '7'), box(460, 940, 560, 1060, 'R')], None, {'数字+R', '大きな数字'}),
    ],
)
def test_same_glyph_pairs_of_other_kinds(head: 'list[dict[str, Any]]', left_box: 'list[list[float]] | None', kinds: 'set[str]') -> None:
    """数の多い組（nR＋Rの左(形確認)・数字+R＋Rの左(形確認)・数字+R＋大きな数字）でも、同じ字を2通りに読んだ物は1種類に数え、手がかり1つの確かめ待ちにする（2026-10-26）"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head

    pc = head_pc(head, left_box)
    cbox = _cands_head(pc)
    assert {h_ for h_, _ in pc.cand} == kinds
    _decide_race(pc, cbox)
    assert pc.R == '7' and pc.one1 and pc.rbox_ is not None


@pytest.mark.parametrize(
    'head, left_box, kinds',
    [
        ([box(300, 760, 600, 1060, '7R')], corners(800, 760, 950, 1060), {'nR', 'Rの左(形確認)'}),
        ([box(300, 860, 450, 1060, '7'), box(460, 940, 560, 1060, 'R')], corners(800, 860, 950, 1060), {'数字+R', 'Rの左(形確認)'}),
        # 数字+R の数字（高さ200）と、その左の離れた所の大きな数字（高さ300。「R」の右の字は大きな数字に拾わないので左に置く）
        ([box(500, 860, 650, 1060, '7'), box(660, 940, 760, 1060, 'R'), box(50, 760, 200, 1060, '7')], None, {'数字+R', '大きな数字'}),
    ],
)
def test_separate_glyphs_of_other_kinds_decide(head: 'list[dict[str, Any]]', left_box: 'list[list[float]] | None', kinds: 'set[str]') -> None:
    """同じ組でも、箱の離れた2つの字は今までどおり2種類にそろったとしてその場で決まる（確かめ待ちにしない）"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head

    pc = head_pc(head, left_box)
    cbox = _cands_head(pc)
    assert {h_ for h_, _ in pc.cand} == kinds
    _decide_race(pc, cbox)
    assert pc.R == '7' and not pc.one1 and not pc.one12
