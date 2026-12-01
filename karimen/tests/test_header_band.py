"""見出しの R を拾う下の端と、出走表でないページ（先頭誘導選手通報書）の試験（2026-10-26）。
・和歌山 10/26 11:00 着の7R：見出しと表の間が狭く、目印の箱の高さが大きい紙で、見出しの「R」が見出しの範囲（top）の外に落ち、R が空のまま7人が人に回った。
  1人目の目印の中心から目印の高さ2つ分上まで（sel）の「R」も拾い、数字の形の確かめと2通りの読みの一致がそろえば使う（ocr/header_race.py の run_dir）
・1人目の目印に近い「R」（表の中の「R」の欄の高さ）は、今までどおり拾わない
・見出しの範囲の中の道（大きな数字の右下の R を画像から探す等）で読めるページは、下の端に形の合わない「R」があっても結果が変わらない
・ページに「先頭誘導」「誘導選手」「通報書」の字があれば、行に印を付け、同じ送りの場名の補いに使ってから、結果を書く前に外す（match/page_loop.py の mark_nonrace・judge/result.py の drop_nonrace）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import json
import os
import sys

import cv2
import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from common.job import PdfJob  # noqa: E402
from ocr.header_race import HeaderReader  # noqa: E402

FONT = cv2.FONT_HERSHEY_SIMPLEX
AH = 118  # 目印（登録番号＋期）の箱の高さ（和歌山 10/26 11:00 着の2ページ目と同じ）
RX, RBOT = 1700, 1056  # 見出しの「R」の左端と下端


@pytest.fixture(scope='module')
def reader() -> HeaderReader:
    """見出しの読み直しの部品（立ち上げは重いので1回だけ）"""
    return HeaderReader()


def box(x0: float, y0: float, x1: float, y1: float, txt: str) -> 'dict[str, Any]':
    """OCR の箱1つ（4つの角と字）"""
    return dict(box=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], txt=txt, score=0.99)


def page(tmp: 'Path', a0: float, r_item: bool = True, extra: 'list[dict[str, Any]] | None' = None) -> str:
    """白い紙に、見出しの大きな「7」と小さな「R」を書き、1人目の目印の中心が a0 の7行の目印を置いたページの JSON を書く。JSON の場所を返す。
    r_item=False のときは、「R」を字の箱に入れず、大きな「7」の箱を入れる（R が字として拾われなかった紙）。extra はそのほかに足す字の箱"""
    g = np.full((2600, 2400), 255, np.uint8)
    (rw, rh), _ = cv2.getTextSize('R', FONT, 4.5, 12)
    cv2.putText(g, 'R', (RX, RBOT), FONT, 4.5, 0, 12)
    (sw, sh), _ = cv2.getTextSize('7', FONT, 13.0, 40)
    cv2.putText(g, '7', (RX - 20 - sw, RBOT), FONT, 13.0, 0, 40)
    img = str(tmp / 'p01_rot.png')
    cv2.imwrite(img, cv2.cvtColor(g, cv2.COLOR_GRAY2BGR))
    its = [box(RX, RBOT - rh, RX + rw, RBOT, 'R')] if r_item else [box(RX - 20 - sw, RBOT - sh, RX - 20, RBOT, '7')]
    its += extra or []
    its += [box(1000, a0 + k * 190 - AH / 2, 1500, a0 + k * 190 + AH / 2, f'1585{k}126期') for k in range(7)]
    jf = str(tmp / 'p01.json')
    json.dump(dict(pdf='x.pdf', page='p01', img=img, rot=0, shape=[2600, 2400, 3], items=its), open(jf, 'w'), ensure_ascii=False)
    return jf


def race_no(reader: HeaderReader, tmp: 'Path', a0: float, r_item: bool = True, extra: 'list[dict[str, Any]] | None' = None) -> 'list[dict[str, Any]]':
    """見出しの読み直しを流し、書き足された race_no を返す"""
    jf = page(tmp, a0, r_item, extra)
    reader.run_dir(PdfJob(), str(tmp), only='p01', quiet=True)
    return json.load(open(jf))['race_no']


def test_reads_r_just_below_top(reader: HeaderReader, tmp_path: 'Path') -> None:
    """見出しの「R」が、前の上端（1人目の目印の中心 − 目印の高さ×3.6）より下・新しい下の端より上にある紙：7と読む"""
    (_, rh), _ = cv2.getTextSize('R', FONT, 4.5, 12)
    rc = RBOT - rh / 2
    a0 = rc + 3.0 * AH  # R の中心が top（a0 − 3.6×AH）より下、sel（a0 − 2×AH）より上
    assert a0 - 3.6 * AH < rc < a0 - 2 * AH
    got = race_no(reader, tmp_path, a0)
    assert [x['no'] for x in got] == ['7'] and all(x['shape'] and x['agree'] for x in got)


def test_skips_r_near_first_row(reader: HeaderReader, tmp_path: 'Path') -> None:
    """1人目の目印のすぐ上（目印の高さ2つ分より近い）の「R」は、表の中の欄の高さなので拾わない"""
    (_, rh), _ = cv2.getTextSize('R', FONT, 4.5, 12)
    a0 = RBOT - rh / 2 + 1.5 * AH
    assert race_no(reader, tmp_path, a0) == []


def test_band_r_keeps_inner_reads(reader: HeaderReader, tmp_path: 'Path') -> None:
    """見出しの範囲の中の道（大きな「7」の右下の R を画像から探す）で読めるページに、下の端の形の合わない「R」（左に数字が無い）を足しても、
    race_no は足す前と1文字も同じ（2026-10-26 下の端の「R」を見出しの範囲の「R」と同じに数えると、大きな数字の道と字のかたまりの道に進まなくなる形を止める）"""
    (_, rh), _ = cv2.getTextSize('R', FONT, 4.5, 12)
    a0 = RBOT - rh / 2 + 4.0 * AH  # 見出しの「7R」は top（a0 − 3.6×AH）より上
    yb = a0 - 2.8 * AH  # 足す「R」の中心：top と下の端（a0 − 2×AH）の間
    before = race_no(reader, tmp_path, a0, r_item=False)
    after = race_no(reader, tmp_path, a0, r_item=False, extra=[box(300, yb - rh / 2, 300 + rh, yb + rh / 2, 'R')])
    assert [x['no'] for x in before] == ['7'] and before[0]['how'] == 'Rの左(Rを画像から探した)'
    assert after == before


def test_tsuhou_page_fills_place_then_dropped() -> None:
    """先頭誘導選手通報書のページ：行は今までどおり作って印を付け、同じ送りの場名の無いページの補いに使ってから、結果を書く前に外す（2026-10-26）。
    高知 10/05 15:10：見出しに場名の無い p01〜p07 を、同じ送り（FAXの印字なし）の p09（通報書）の「高知」で補っていた。照合の最初で通報書を飛ばすと、
    補う元が無くなり、49行が「場名が読めない」になった"""
    from judge import file_race
    from judge.result import drop_nonrace
    from match.page_loop import mark_nonrace

    def rows_of(pg: str, place: str, R: str) -> 'list[dict[str, Any]]':
        return [dict(元ファイル='k.pdf', ページ=pg, 場=place, 送り元FAX='', R=R, 理由='', 車番=str(c), _stime=None, _weakR='', _rc=[R] if R else [], **{'R番号の決め方': ''}) for c in range(1, 8)]

    tsuhou = rows_of('p09', '高知', '')
    unread = [dict(元ファイル='k.pdf', ページ='p09', 名簿の番号の数=4, 見落とし=True, 車番='', 場='', R='', _img='', _box=[])]
    assert mark_nonrace([dict(n='先頭誘導選手通報書'), dict(n='高知 競輪')], tsuhou + unread) == '先頭誘導'
    assert mark_nonrace([dict(n='高知'), dict(n='1R')], rows_of('p01', '', '1')) == ''  # 出走表のページには印を付けない
    # 2026-10-29 予定先頭員の表・あっせん変更状況（「变」と読んだ形も）にも印を付け、出走表の見出しの「先頭員 A2 …」には付けない
    assert mark_nonrace([dict(n='予定先頭員'), dict(n='【10/24変更版】')], rows_of('p09', '熊本', '')) == '予定先頭員'
    assert mark_nonrace([dict(n='あっせん变更状況(取消日順)')], rows_of('p13', '熊本', '')) == 'せん变更状況'
    assert mark_nonrace([dict(n='コせん変更状況(取消日順)')], rows_of('p16', '久留米', '')) == 'せん変更状況'
    assert mark_nonrace([dict(n='先頭員 A2 谷本奨輝'), dict(n='5R')], rows_of('p01', '岐阜', '5')) == ''
    # 2026-10-29 入替表・あっせん選手一覧（直近2場所成績。字の間に空白が入った形も）にも印を付け、出走表の「欠場」「あっせん」の字には付けない
    assert mark_nonrace([dict(n='第1節（FⅡ）入替表'), dict(n='取手競輪')], rows_of('p12', '取手', '')) == '入替表'
    assert mark_nonrace([dict(n='あっ せ ん 選 手 一 覧(直近2場所成績)')], rows_of('p04', '松戸', '')) == '直近2場所'
    assert mark_nonrace([dict(n='あつ せ ん 選手 一 覧（直近 2 場所成績）')], rows_of('p02', '松戸', '')) == '直近 2 場所'
    assert mark_nonrace([dict(n='欠場'), dict(n='あっせん'), dict(n='3R')], rows_of('p03', '熊本', '3')) == ''
    assert mark_nonrace([dict(n='出場あっせん選手一覧表（1）')], rows_of('p08', '熊本', '')) == '出場あっせん'  # 2026-10-29 逆さに読んだ一覧表
    rows = rows_of('p01', '', '1') + rows_of('p02', '', '2') + tsuhou
    file_race.run(rows)
    assert {r['場'] for r in rows if r['ページ'] in ('p01', 'p02')} == {'高知'}  # 通報書の行の場名で補えた
    kept, gone = drop_nonrace(rows, unread)
    assert gone == {('k.pdf', 'p09')}
    assert {r['ページ'] for r in kept} == {'p01', 'p02'} and len(kept) == 14


def band_pc(no: str) -> 'Any':
    """見出しの下の端で拾った R の読みだけを持つページの入れ物の身代わり（照合の段の手がかりと決め方だけを試す）"""
    import types

    bx = [[1500, 800], [1650, 800], [1650, 1056], [1500, 1056]]
    x = dict(no=no, score=1.0, how='Rの左(見出しの下の端で拾った)', shape=True, agree=True, score2=1.0, box=bx)
    job = types.SimpleNamespace(color=lambda _img: np.full((2600, 2400, 3), 255, np.uint8))
    reader = types.SimpleNamespace(reocr=lambda *_a: [])
    return types.SimpleNamespace(J=dict(shape=[2600, 2400, 3], race_no=[x], img='x.png'), head=[], ah=AH, pdf='x.pdf', page='p02', job=job, reader=reader, G=None)


def test_band_only_page_waits_for_check() -> None:
    """見出しの下の端で拾った R だけが手がかりのページは、機械の読み1つだけでは決めず、確かめ待ち（手がかり1つ・1か2）にして AI に見せる箱を作る（2026-10-26）"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head

    for no, flag in (('7', 'one1'), ('2', 'one12')):
        pc = band_pc(no)
        cbox = _cands_head(pc)
        assert pc.cand == [('Rの左(下の端)', no)]
        _decide_race(pc, cbox)
        assert pc.R == no and getattr(pc, flag) and pc.rbox_ is not None


def test_band_page_decided_by_order() -> None:
    """和歌山 10/26 11:00 着の形：1ページ目は 6R に決まり、2ページ目は見出しの下の端の「7」だけ（確かめ待ち）。並びが合うので 7 に決まる。
    前のページが無い（1枚だけの送り）なら、確かめ待ちのまま AI に回る"""
    from judge import file_race

    def rows_of(pg: str, R: str, why: str) -> 'list[dict[str, Any]]':
        return [dict(元ファイル='w.pdf', ページ=pg, 場='和歌山', 送り元FAX='0734', R=R, 理由=why, 車番=str(c), _stime=None, _weakR='', _rc=[R], **{'R番号の決め方': ''}) for c in range(1, 8)]

    wait = 'R番号の確認待ち(手がかり1つ)'
    rows = rows_of('p01', '6', '') + rows_of('p02', '7', wait)
    file_race.run(rows)
    p2 = [r for r in rows if r['ページ'] == 'p02']
    assert all(r['R'] == '7' and wait not in r['理由'] and r['R番号の決め方'] == '前後のページと並びが合う' for r in p2)
    rows = rows_of('p02', '7', wait)
    file_race.run(rows)
    assert all(wait in r['理由'] and r['R番号の決め方'] == '' for r in rows)


def test_band_head_one_not_used(reader: HeaderReader, tmp_path: 'Path') -> None:
    """見出しの下の端の「12R」で、頭の「1」が「2」から離れて読み落ちた形：「2」と読んでも使わない（read_blobs と同じ守り。2026-10-26）"""
    (rw, rh), _ = cv2.getTextSize('R', FONT, 4.5, 12)
    a0 = RBOT - rh / 2 + 3.0 * AH  # R の中心が top と下の端の間
    g = np.full((2600, 2400), 255, np.uint8)
    cv2.putText(g, 'R', (RX, RBOT), FONT, 4.5, 0, 12)
    (sw, sh), _ = cv2.getTextSize('2', FONT, 13.0, 40)
    cv2.putText(g, '2', (RX - 20 - sw, RBOT), FONT, 13.0, 0, 40)
    cv2.putText(g, '1', (RX - 20 - sw - int(0.6 * sh) - sw, RBOT), FONT, 13.0, 0, 40)  # 「2」の左、字の高さの0.6倍あけた所に同じ大きさの「1」
    img = str(tmp_path / 'p01_rot.png')
    cv2.imwrite(img, cv2.cvtColor(g, cv2.COLOR_GRAY2BGR))
    its = [box(RX, RBOT - rh, RX + rw, RBOT, 'R')] + [box(1000, a0 + k * 190 - AH / 2, 1500, a0 + k * 190 + AH / 2, f'1585{k}126期') for k in range(7)]
    jf = str(tmp_path / 'p01.json')
    json.dump(dict(pdf='x.pdf', page='p01', img=img, rot=0, shape=[2600, 2400, 3], items=its), open(jf, 'w'), ensure_ascii=False)
    reader.run_dir(PdfJob(), str(tmp_path), only='p01', quiet=True)
    assert json.load(open(jf))['race_no'] == []


def test_inner_r_only_page_waits_for_check() -> None:
    """見出しの範囲の中の「Rの左(形確認)」だけが手がかりのページも、数字の箱を控えて確かめ待ちにする（2026-10-26 ユーザーの決め。
    前は箱が無く、機械の読み1つだけで決まっていた）。R が1・2 なら「1か2」の確かめ（頭の1の読み落とし）に乗る"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head

    for no, flag in (('7', 'one1'), ('1', 'one12')):
        pc = band_pc(no)
        pc.J['race_no'][0]['how'] = 'Rの左'
        cbox = _cands_head(pc)
        assert pc.cand == [('Rの左(形確認)', no)]
        _decide_race(pc, cbox)
        assert pc.R == no and getattr(pc, flag) and pc.rbox_ is not None


def test_one_or_two_page_decided_by_order() -> None:
    """「1か2」の確かめ待ちの 1R のページは、後ろの 2R・3R と並びが合えば 1 に決まる。並べる相手が無ければ確かめ待ちのまま AI に回る"""
    from judge import file_race

    def rows_of(pg: str, R: str, why: str) -> 'list[dict[str, Any]]':
        return [dict(元ファイル='s.pdf', ページ=pg, 場='佐世保', 送り元FAX='0956', R=R, 理由=why, 車番=str(c), _stime=None, _weakR='', _rc=[R], **{'R番号の決め方': ''}) for c in range(1, 8)]

    wait = 'R番号の確認待ち(1か2)'
    rows = rows_of('p01', '1', wait) + rows_of('p02', '2', '') + rows_of('p03', '3', '')
    file_race.run(rows)
    p1 = [r for r in rows if r['ページ'] == 'p01']
    assert all(r['R'] == '1' and wait not in r['理由'] and r['R番号の決め方'] == '前後のページと並びが合う' for r in p1)
    rows = rows_of('p01', '1', wait)
    file_race.run(rows)
    assert all(wait in r['理由'] and r['R番号の決め方'] == '' for r in rows)


def test_left_read_without_box_not_decided() -> None:
    """数字の箱の無い「Rの左」の読み（前の版で作ったページの読みなど）だけのページは、確かめ待ちにできないので決めない（R を空にして、前後のページと合えば埋める。2026-10-26）"""
    from match.page_race import _decide_race
    from match.race_cands import _cands_head

    for how in ('Rの左(見出しの下の端で拾った)', 'Rの左'):
        pc = band_pc('7')
        pc.J['race_no'][0]['how'] = how
        del pc.J['race_no'][0]['box']
        cbox = _cands_head(pc)
        _decide_race(pc, cbox)
        assert pc.R == '' and pc.weakR == '7' and not pc.one1 and not pc.one12


def lrows(pg: str, R: str, why: str, left: bool = False) -> 'list[dict[str, Any]]':
    """file_race に渡す行の身代わり（1ページ7人。left=True は箱を控えた「Rの左」の手がかりだけで確かめ待ちになったページの印 _leftbox）"""
    return [
        dict(元ファイル='m.pdf', ページ=pg, 場='松阪', 送り元FAX='0598', R=R, 理由=why, 車番=str(c), _stime=None, _weakR='', _rc=[R] if R else [], _leftbox=left, **{'R番号の決め方': ''})
        for c in range(1, 8)
    ]


def test_left_page_out_of_order_waits_for_ai() -> None:
    """ページの順が入れ替わった送り（7・8・10・9・11）：4ページ目は見出しの下の端で正しく 9 と読み、確かめ待ち。前は、この 9 のせいで3ページ目の 10 が
    空けられ、3・4ページ目が前後のページから 9・10 と誤って埋まった（乱数の種254）。今は4ページ目を並びの確かめと埋める元に使わず、確かめ待ちのまま AI に回す"""
    from judge import file_race

    one = 'R番号の確認待ち(手がかり1つ)'
    rows = lrows('p01', '7', '') + lrows('p02', '8', '') + lrows('p03', '10', one) + lrows('p04', '9', one, left=True) + lrows('p05', '11', '')
    file_race.run(rows)
    by = {pg: [r for r in rows if r['ページ'] == pg] for pg in ('p03', 'p04')}
    assert all(r['R'] == '9' and one in r['理由'] and r['R番号の決め方'] == '' for r in by['p04'])
    assert all(r['R'] == '10' and r['R番号の決め方'] != '前後のページから' for r in by['p03'])


def test_left_page_in_order_decided() -> None:
    """箱を控えた「Rの左」の手がかりだけの確かめ待ちのページも、確かめ待ちでない前後のページと並びがぴったり合えば決まる"""
    from judge import file_race

    one = 'R番号の確認待ち(手がかり1つ)'
    rows = lrows('p01', '6', '') + lrows('p02', '7', one, left=True) + lrows('p03', '8', '')
    file_race.run(rows)
    assert all(r['R'] == '7' and one not in r['理由'] and r['R番号の決め方'] == '前後のページと並びが合う' for r in rows if r['ページ'] == 'p02')


def test_left_page_not_used_to_fill() -> None:
    """まだ確かめ待ちの「Rの左」のページは、隣の R の空いたページを埋める元にしない（5（確かめ待ち）・空・7（「Rの左」の確かめ待ち）なら、空のページは埋めない。
    前は 5 と 7 の間を 6 と埋めた。確かめ待ちでない相手がいないので、7 は並びで決まらず AI に回る）"""
    from judge import file_race

    one = 'R番号の確認待ち(手がかり1つ)'
    rows = lrows('p01', '5', one) + lrows('p02', '', 'R番号が読めない') + lrows('p03', '7', one, left=True)
    file_race.run(rows)
    assert all(r['R'] == '' for r in rows if r['ページ'] == 'p02')
    assert all(r['R'] == '7' and one in r['理由'] for r in rows if r['ページ'] == 'p03')
