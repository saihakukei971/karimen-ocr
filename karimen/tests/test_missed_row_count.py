"""車番の決まらなかった読み落としの行を「人が確かめる」に数える試験（2026-10-20 取手 10/20 14:34 着の1ページ目・5R：紙は7人で、7番車の行を
読み落とした。照合は車番が空の「選手の行を読み取れなかった（人が紙を見て打つ）」の行を足したのに、記録のページの行は「6人 → 確定6人・人が確かめる0人」、
読み取り終了の行は「人が確かめる0人」「読み取れないページ（人が打つ）: p01」と出た）。
・ページの行：その行も人数と「人が確かめる」に数え、区分は注意
・ページの行の直後に、読み落とした行が紙の表の上から何番目か・紙の何を見るかの「注意」を1行
・読み取り終了（PDF1本の結果・台帳）：行数と要確認に数え、そのページを「読み取れないページ」に入れない
・ページ全体が読めない行（「このページの選手を読み取れない」）は今までどおり
部品は記録の身代わりと、本物のページの記録（watch/page_log.py）・PDF1本の処理（watch/process_pdf.py。照合と AI は身代わり）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from test_watch_checks import Said  # noqa: E402
from test_process_fixes import _Judge, _pdf, _proc  # noqa: E402  PDF1本の処理を身代わりの部品で組む小道具（同じ物を使う）
from watch import check_text, page_log  # noqa: E402

F = '_2026_10_20_14_34_52_212315.pdf'
MISSED = '選手の行を読み取れなかった（人が紙を見て打つ）'  # judge/verdict.py が車番を決められなかったときに付ける理由


def toride(missed_y: 'list[int]', tmp: 'Path') -> 'list[dict[str, Any]]':
    """取手5Rのページ：読めた6人（確定）と、車番の空の読み落としの行。行の場所の控え（result.csv.rows.json）も tmp に書く。
    読めた行は縦100〜600、読み落としの行は missed_y の高さ"""
    rows: list[dict[str, Any]] = [
        dict(元ファイル=F, ページ='p01', 場='取手', R='5', 車番=str(k), 整理番号=str(k), 登録番号='15000', 選手名='山崎 航', 判定='確定', 理由='', R番号の決め方='') for k in range(1, 7)
    ]
    rows += [dict(元ファイル=F, ページ='p01', 場='取手', R='5', 車番='', 判定='要確認', 理由=MISSED) for _ in missed_y]
    boxes = [dict(行=i, img='p01.png', box=[0, k * 100 - 20, 900, k * 100 + 20], page='p01', car=k) for i, k in enumerate(range(1, 7))]
    boxes += [dict(行=6 + i, img='p01.png', box=[0, y - 20, 900, y + 20], page='p01', car='') for i, y in enumerate(missed_y)]
    json.dump(boxes, open(tmp / 'result.csv.rows.json', 'w'))
    return rows


def test_page_line_counts_missed_row(tmp_path: 'Path') -> None:
    """ページの行：「取手 5R 7人 → 確定6人・人が確かめる1人」・区分は注意。直す前（7ca1118）は「6人 → 確定6人・人が確かめる0人」の正常だった"""
    rec = Said()
    page_log.page_report(rec, 1, 2, 'p01', toride([700], tmp_path), str(tmp_path), 1.0)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('page')
    assert msg.startswith('取手 5R 7人 → 確定6人・人が確かめる1人／'), msg
    assert kubun == '注意' and kw['rows'] == 7 and kw['ok'] == 6 and kw['check'] == 1 and kw['missed'] == 1


def test_missed_line_right_after_page_line(tmp_path: 'Path') -> None:
    """ページの行の直後に「注意」の1行：何時着の何ページ目・何R・何人のうち何人・紙の表の上から何番目の行か・紙の何を見るか"""
    rec = Said()
    page_log.page_report(rec, 1, 2, 'p01', toride([700], tmp_path), str(tmp_path), 1.0)  # type: ignore[arg-type]
    evs = rec.evs()
    assert evs[evs.index('page') + 1] == 'page_missed'
    msg, kubun, _, kw = rec.one('page_missed')
    assert kubun == '注意' and kw['missed'] == 1 and kw['ページ'] == '1/2'
    assert msg == (
        '14:34着の1ページ目・5R の7人のうち1人は、選手の行を読み取れなかった（どの車番か決められない）→ 人へ：上から7番目の行（表のいちばん下）。紙のその行の車番・整理番号・選手名を見て、人が打つ'
    )


def test_missed_line_places() -> None:
    """読み落としの行の場所：表の途中・いちばん上・2行の読み落とし・控えが無い（場所は書かず、紙で探すと書く）"""
    real = [dict(元ファイル=F, ページ='p01', R='5', 車番=str(k)) for k in range(1, 7)]
    got = [dict(page='p01', car=k, box=[0, k * 100 - 20, 900, k * 100 + 20]) for k in range(1, 7)]
    one = [dict(車番='', 理由=MISSED)]
    mid = check_text.missed_line(real, one, got + [dict(page='p01', car='', box=[0, 330, 900, 370])], 1)
    assert '上から4番目の行（読めた行の3行目と4行目の間）' in mid
    top = check_text.missed_line(real, one, got + [dict(page='p01', car='', box=[0, 30, 900, 70])], 1)
    assert '上から1番目の行（表のいちばん上）' in top
    two = check_text.missed_line(real, one * 2, got + [dict(page='p01', car='', box=[0, 680, 900, 720]), dict(page='p01', car='', box=[0, 780, 900, 820])], 1)
    assert 'の8人のうち2人は' in two and '上から7番目の行（表のいちばん下）・上から8番目の行（表のいちばん下）' in two
    none_ = check_text.missed_line(real, one, [], 1)
    assert '紙の何番目の行かは分からない（結果に無い選手を紙で探す）' in none_
    other_page = check_text.missed_line(real, one, got + [dict(page='p02', car='', box=[0, 680, 900, 720])], 1)
    assert '紙の何番目の行かは分からない' in other_page  # ほかのページの読み落としの場所は使わない


def test_missed_is_only_unnumbered_missed_row() -> None:
    """数えるのは車番の空の「選手の行を読み取れなかった」行だけ。車番の決まった読み落とし（今までも人が確かめるに入る）・ページ全体が読めない行は入らない"""
    assert check_text.missed(dict(車番='', 理由=MISSED))
    assert not check_text.missed(dict(車番='7', 理由='選手の行を読み取れなかった（7番車・人が紙を見て打つ）'))
    assert not check_text.missed(dict(車番='', 理由='このページの選手を読み取れない（人が紙を見て打つ）'))
    assert not check_text.missed(dict(車番='', 理由=''))


def test_no_missed_row_keeps_page_line(tmp_path: 'Path') -> None:
    """読み落としの行が無いページは前と同じ（「6人 → 確定6人・人が確かめる0人」の正常で、読み落としの行は出さない）"""
    rec = Said()
    page_log.page_report(rec, 1, 1, 'p01', toride([], tmp_path), str(tmp_path), 1.0)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('page')
    assert msg.startswith('取手 5R 6人 → 確定6人・人が確かめる0人／') and kubun == '正常' and kw['missed'] == 0
    assert 'page_missed' not in rec.evs()


def test_read_end_counts_missed_row(tmp_path: 'Path') -> None:
    """PDF1本の結果（読み取り終了の行・台帳に入る値）：行数7・確定6・要確認1で、p01 を「読み取れないページ」に入れない。
    直す前は 行数6・要確認0・「読み取れないページ（人が打つ）: p01」だった"""
    pdf, h = _pdf(tmp_path)
    rows = toride([700], tmp_path)
    cols = sorted({c for r in rows for c in r})
    proc, rec, _ = _proc(tmp_path, _Judge([{c: r.get(c, '') for c in cols} for r in rows]), type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))())
    res = proc.process(pdf, h)
    assert res['状態'] == '読取済' and res['行数'] == 7 and res['確定'] == 6 and res['要確認'] == 1
    assert res['_memo2'] == '' and '読み取れないページ' not in res['メモ']
    assert '7人 → 確定6人・人が確かめる1人' in rec.one('page')[0]


def test_read_end_page_unread_row_is_as_before(tmp_path: 'Path') -> None:
    """ページ全体が読めない行（「このページの選手を読み取れない」）は今までどおり「読み取れないページ」に入り、人数には数えない"""
    pdf, h = _pdf(tmp_path)
    rows = toride([], tmp_path) + [dict(元ファイル=F, ページ='p02', 判定='要確認', 理由='このページの選手を読み取れない（人が紙を見て打つ）')]
    cols = sorted({c for r in rows for c in r})
    proc, _, _ = _proc(tmp_path, _Judge([{c: r.get(c, '') for c in cols} for r in rows]), type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))())
    res = proc.process(pdf, h)
    assert res['行数'] == 6 and res['要確認'] == 0 and res['_memo2'] == '読み取れないページ（人が打つ）: p02'
