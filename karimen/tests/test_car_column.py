"""車番を「車」の列だけで読む直しの試験（2026-10-17 高知10/16・10/17：左の余白の手書きの丸数字を車番と読み、ページの7人全員が人に回った）。
固定した試験のデータの実物の紙（佐世保 10/1 9:18 の7車立て・松阪 10/1 16:47 の9車立て）を、照合の1〜3段目で読む。
・枠が2行つながる7車立て（6枠＝6・7番車）：車番の列は枠の右の列に決まり、7人とも車番が並び順と合う
・枠の無い9車立て：車番の列は1列だけで、9人とも並び順と合う
・手書きが左の余白にある行：7番車の印刷の箱を消し、左の余白に手書きの「2」を置いても、手書きを車番と読まない（並びが紙と合う）。
  車の列に箱が無い行のマスは、使うページ（読み落とし・選手数の疑い）でだけ読み、「7」と読む
・表の左端より左の箱は、選手の行の読み（名前の帯・車番・整理番号）に使わない。見出し（表より上）は切らない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import copy
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402

testcfg.set_env()
os.environ['KARIMEN_TODAY'] = testcfg.load()['試験の今日']
from common.config import Settings  # noqa: E402
from common.job import PdfJob  # noqa: E402
from common.text import box_center_x, box_center_y, box_height, box_right  # noqa: E402
from judge import result  # noqa: E402
from match import page_loop, page_race, page_rows  # noqa: E402
from match.page_context import PageContext  # noqa: E402

CACHE = os.path.join(testcfg.load()['試験のデータの置き場'], 'cache')
SASEBO = os.path.join(CACHE, '_2026_10_01_09_18_12_212284', 'p01.json')  # 7車立て・枠の列あり（6枠が6・7番車の2行につながる）
MATSUSAKA = os.path.join(CACHE, '_2026_10_01_16_47_50_212315', 'p01.json')  # 9車立て・枠の列なし


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物）。立ち上げは重いので1回だけ"""
    if not (os.path.exists(SASEBO) and os.path.exists(MATSUSAKA)):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()  # ほかの試験が場所の環境変数を書き替えたあとでも、固定した試験の場所で作る（2026-10-17 続けて流すと開催場マスタが「/x/1」になった）
    return result.build(Settings.from_env())


def read_page(judge: 'Any', src: str, tmp: 'Path', edit: 'Any' = None) -> PageContext:
    """固定データのページを写し（画像は固定データの物を読む）、edit(items) で箱を書き替えてから、照合の1〜3段目で読んだページの入れ物を返す"""
    with open(src, encoding='utf-8') as f:
        J = json.load(f)
    J['img'] = testcfg.page_image(src, J['img'])
    if edit:
        edit(J['items'])
    jf = tmp / os.path.basename(src)
    jf.write_text(json.dumps(J, ensure_ascii=False), encoding='utf-8')
    m = judge.matcher
    pc = PageContext([], [], str(jf), 'p', 'p01', m.roster, m.venues, m.reader, PdfJob())
    assert not page_loop.anchors(pc)
    assert not page_race.run(pc)
    assert not page_rows.run(pc)
    return pc


def car_ok(pc: PageContext, unread: int = 0) -> None:
    """車番の読みが並び順と合わない行が無く、「車番の並びが紙と合わない」が無い。読めない行（空）は unread 行まで"""
    got = [r['_carread'] for r in pc.P]
    assert all(c in ('', str(k)) for k, c in enumerate(got, 1)), got
    assert got.count('') <= unread, got
    assert not any('車番' in r['理由'] for r in pc.P)


def test_7car_frame_column_is_left_of_car_column(judge: 'Any', tmp_path: 'Path') -> None:
    """枠の列がある7車立て：車番の列は枠の右。枠が2行つながる6・7番車も並び順と合う"""
    pc = read_page(judge, SASEBO, tmp_path)
    assert len(pc.P) == 7
    car_ok(pc)
    six = [i for i in pc.its if i['n'].strip() == '6' and box_height(i) > 2.2 * pc.ah]
    assert pc.carcol and len(six) >= 2  # 枠の6と車の6
    assert pc.carcol[0] <= box_center_x(max(six, key=box_right)) <= pc.carcol[1]  # 車の列は右の6
    assert not pc.carcol[0] <= box_center_x(min(six, key=box_right)) <= pc.carcol[1]  # 枠の6は車の列に入らない


def test_9car_without_frame(judge: 'Any', tmp_path: 'Path') -> None:
    """枠の列の無い9車立て（松阪）：車番の列は1列で、9人とも並び順と合う"""
    pc = read_page(judge, MATSUSAKA, tmp_path)
    assert len(pc.P) == 9
    assert pc.carcol is not None
    car_ok(pc, unread=1)  # 9番車のマスは読み直しで読めない（空は並びの食い違いに数えない。前の作りは9人とも空）


def handwritten_at_row7(judge: 'Any', tmp: 'Path') -> 'tuple[Any, float, tuple[float, float]]':
    """佐世保の7番車の行の高さと車番の列を、書き替える前の読みで調べる"""
    pc = read_page(judge, SASEBO, tmp)
    assert pc.carcol is not None
    return pc, box_center_y(pc.A[6][0]), pc.carcol


def test_handwritten_left_margin_reads_cell(judge: 'Any', tmp_path: 'Path') -> None:
    """7番車の印刷の箱を消し、左の余白（枠の列より左）に手書きの「2」の大きな箱を置く（高知の紙と同じ形）。
    前の作りは手書きの「2」を車番と読み、ページの7人全員が「車番の並びが紙と合わない」で人に回った。車の列のマスを読み直して「7」と読む"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    pc0, y7, col = handwritten_at_row7(judge, tmp_path / 'a')
    h = 3.0 * pc0.ah

    def edit(items: 'list[dict[str, Any]]') -> None:
        items[:] = [i for i in items if not (col[0] <= box_center_x(i) <= col[1] and abs(box_center_y(i) - y7) < 0.5 * pc0.pitch and i['txt'].strip().endswith('7'))]
        items.append({'box': [[100, y7 - h / 2], [350, y7 - h / 2], [350, y7 + h / 2], [100, y7 + h / 2]], 'txt': '2', 'score': 0.95})

    pc = read_page(judge, SASEBO, tmp_path / 'b', edit)
    car_ok(pc, unread=1)
    assert pc.P[6]['_carread'] == '' and pc.P[6]['_carlater']  # 読み落としの無いページでは読まない（後回しの印だけ）
    page_rows.read_cells_later(pc, True)
    assert pc.P[6]['_carread'] == '7' and pc.P[6]['_carok'] and '_carlater' not in pc.P[6]
    car_ok(pc)


def test_cells_not_read_when_not_needed(judge: 'Any', tmp_path: 'Path') -> None:
    """読み落とし・選手数の疑いの無いページでは、後回しの行のマスを読まず、印だけ外す（読みは前の作りと同じ「読めない」）"""
    pc = read_page(judge, MATSUSAKA, tmp_path)
    later = [r for r in pc.P if r.get('_carlater')]
    page_rows.read_cells_later(pc, False)
    assert all('_carlater' not in r and r['_carread'] == '' for r in later)


def test_left_margin_boxes_not_used(judge: 'Any', tmp_path: 'Path') -> None:
    """表の左端より左の箱は、名前の帯（読取文字）にも残りの段にも使わない。表より上（見出し）の左の箱は残す"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    pc0, y7, col = handwritten_at_row7(judge, tmp_path / 'a')
    y3 = box_center_y(pc0.A[2][0])
    junk = {'box': [[100, y3 - 40], [350, y3 - 40], [350, y3 + 40], [100, y3 + 40]], 'txt': 'ゴミ書込', 'score': 0.95}
    head = copy.deepcopy(junk)
    head['box'] = [[100, 300], [350, 300], [350, 380], [100, 380]]
    pc = read_page(judge, SASEBO, tmp_path / 'b', lambda items: items.extend([junk, head]))
    assert not any('ゴミ書込' in r['読取文字'] for r in pc.P)
    assert [i for i in pc.its if i['n'] == 'ゴミ書込'] and all(box_center_y(i) < pc.top for i in pc.its if i['n'] == 'ゴミ書込')
    car_ok(pc)
