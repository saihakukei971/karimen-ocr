"""R番号の手がかりが割れたページ（確認待ち(割れ)）を、照合の後半で埋まらなければ AI に聞いて決める段の試験（2026-10-22）。本物のAIには送らない（送り口を身代わりに差し替える）。
四日市 10/21 20:53 の2枚目＝7R：Rの左(形確認)「7」・見出し縮小読み「1」に割れ、2枚の FAX で前後のページ・発走時刻から埋める相手が足りず、6人が人に回った。
・AI に聞くのは PDF の最後のページの後だけ。AI の答えが割れた候補の片方と同じで、さらに (a) 2通りの読み直しがその番号に当たった か
  (b) 決まったページと並びも発走時刻も合う ときだけ決める。AI の答えだけでは決めない（judge/ai/race_split.py の _apply_split）
・(a)(b) とも、決まったページが全部「Rの差＝ページの差」でそろわない・時刻が読めていて合わない・2通りの読み直しが AI と別の番号に当たったら決めない
  （2026-10-22 割れの場面の乱数5,000通りで、片側1枚の並び・2通りの読み直しと AI の同じ誤りで26ページを誤って決めた）
・ページの段（割れた候補の控え・理由）と最後の文の試験は test_race_split.py（2026-10-24 1本が360行で350行の決まりを超えたので、段ごとに2本に分けた。試験の中身は前のまま）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os
import sys
import csv
import json
import hashlib

import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from test_ai_send import Fake, make  # noqa: E402  送り口の身代わりと、AIの確かめ（同じ物を使う）
from match import page_race  # noqa: E402
from common.job import PdfJob  # noqa: E402

SPLIT = page_race.RACE_WAIT_SPLIT  # 確認待ち(割れ)の理由（match/page_race.py の名前を使う。2026-10-22 文字の写しをやめた）
SPLIT_FROM = page_race.SPLIT_FROM  # 割れたページに前から付く理由の頭（2026-10-24 試験の入力の文の写しをやめた）
COLS = ['状態', '元ファイル', 'ページ', '場', '日目', 'R', '車番', '整理番号', '登録番号', '選手名', '判定', '入力に使う番号', 'R番号の決め方', '理由', '整理番号の注意', '裏付け', '送り元FAX']


def split_csv(tmp_path: 'Path', with_prev: bool, hit: str, state: str = '完了', place: str = '四日市', times: 'dict[str, int] | None' = None) -> 'tuple[str, PdfJob]':
    """割れたページ（p02。候補1と7）の結果のCSVと行の場所を作る。with_prev なら同じPDF・同じ場・同じ送り元の p01 を6Rで決まったページにする。place は場（空なら場が読めない紙）。
    times は行の場所に書く発走時刻（ページ → 分。judge/result.py の _split_times と同じ形）。省けば四日市 10/21 20:53 の本番の時刻（6R 17時53分・7R 18時17分）"""
    os.makedirs(tmp_path, exist_ok=True)
    img = str(tmp_path / 'p.png')
    g = np.full((200, 200), 255, np.uint8)
    g[60:70, 40:80] = 0
    job = PdfJob()
    job.images[img] = g
    base = dict(状態=state, 元ファイル='a.pdf', 場=place, 日目='1', 選手名='', 入力に使う番号='', 整理番号の注意='', 裏付け='名前,級班', 送り元FAX='')
    rows = []
    if with_prev:
        rows += [dict(base, ページ='p01', R='6', 車番=str(c), 整理番号=str(20 + c), 登録番号=f'1400{c}', 判定='確定', R番号の決め方='', 理由='') for c in (1, 2)]
    rows += [dict(base, ページ='p02', R='', 車番=str(c), 整理番号=str(10 + c), 登録番号=f'1500{c}', 判定='要確認', R番号の決め方='', 理由=f'{SPLIT_FROM}7,1);{SPLIT}') for c in (1, 2)]
    p = str(tmp_path / 'result.csv')
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    boxes = []
    for i, r in enumerate(rows):
        sp = r['ページ'] == 'p02'  # 割れたページの行だけ、レース番号の箱と割れた候補を持つ
        sp_ = {'split': ['1', '7', hit], 'stimes': {'p01': 1073, 'p02': 1097} if times is None else times}
        boxes.append(dict(行=i, img=img, box=[0, 0, 200, 200], rbox=([40, 60, 80, 70] if sp else None), **(sp_ if sp else {})))
    json.dump(boxes, open(p + '.rows.json', 'w'))
    return p, job


def run_ai(
    tmp_path: 'Path', answer: 'dict[str, Any] | None', with_prev: bool, hit: str, state: str = '完了', place: str = '四日市', times: 'dict[str, int] | None' = None
) -> 'tuple[list[dict[str, str]], list[str], Fake]':
    """割れたページの結果を、身代わりの答えで AI の確かめに通す。(書き戻した行, 記録の文, 送り口の身代わり) を返す"""
    (tmp_path / 'ai').mkdir()
    _, _, ai = make(tmp_path / 'ai', n=1, wait_sec=5)
    p, job = split_csv(tmp_path / 'race', with_prev, hit, state, place, times)
    fake = Fake(answer=answer)
    ai.client = fake
    said: list[str] = []
    ai.run(p, str(tmp_path / 'race'), job, log=said.append)
    return [r for r in csv.DictReader(open(p, encoding='utf-8-sig')) if r['ページ'] == 'p02'], said, fake


def test_ai_same_and_reread_decides(tmp_path: 'Path') -> None:
    """AI が7・2通りの読み直しも7に当たっていた（a）・前のページが6Rで並びも時刻も合い、時刻の差20分では7Rだけがありうる → 7Rに決め、ほかの理由が無い行は確定"""
    rows, said, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='7', times={'p01': 1073, 'p02': 1093})
    assert [r['R'] for r in rows] == ['7', '7'] and [r['判定'] for r in rows] == ['確定', '確定']
    assert all(r['R番号の決め方'] == '手がかりが割れ、2通りの読み直しとAIが一致' and r['理由'] == '' for r in rows)
    assert any('機械1Rか7R（手がかりが割れた）・AI7 → 7Rに決定' in m for m in said)


def test_ai_same_and_order_decides(tmp_path: 'Path') -> None:
    """(b)：AI が7・前のページが6R（Rの差1＝ページの差1）・時刻の差20分（2レースなら1レース10分で12分に届かない）→ 7Rだけがありうるので決め、確定"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='', times={'p01': 1073, 'p02': 1093})
    assert [r['R'] for r in rows] == ['7', '7'] and all(r['R番号の決め方'] == '手がかりが割れ、前後のページの並び・発走時刻とAIが一致' for r in rows)
    assert [r['判定'] for r in rows] == ['確定', '確定']


def test_yokkaichi_one_partner_uses_real_interval(tmp_path: 'Path') -> None:
    """四日市の形：前のページ6R 17時53分・割れたページ 18時17分（24分）。片側1枚だけの相手なので、1レースの間隔は本物の紙の幅（20〜26分）で見る。
    7Rなら24分で幅の中、間のページが抜けた8Rなら1レース12分で幅の外 → 7Rだけがありうるので、AI の7で決める（2026-10-22）"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='')
    assert [r['R'] for r in rows] == ['7', '7'] and [r['判定'] for r in rows] == ['確定', '確定']


def test_two_sides_make_one_number() -> None:
    """両側に決まったページ（6R・8R）があれば、並びで7Rだけがありうる → (b) で時刻も合えば決める"""
    rows = direct([('p01', '6', ''), ('p02', '', ''), ('p03', '8', '')], 'p02', '', '7', {'p01': 1073, 'p02': 1097, 'p03': 1121})
    assert rows[1]['R'] == '7'


def test_two_gap_shape_goes_to_human() -> None:
    """2枚だけの送りで間の1レースが抜けた形（作り物で数えた穴）：前のページ6R・割れたページの紙は8R・候補{1, 7}で AI が7。時刻の差50分は
    片側1枚だけの相手なので1レースの間隔は20〜26分で見る。7Rなら50分で幅の外、8Rなら25分で幅の中 → ありうるのは8Rだけで、AI の7とは違うので決めない（3678cd8 では7Rに誤って決めた）"""
    rows = direct([('p01', '6', ''), ('p02', '', '')], 'p02', '', '7', {'p01': 600, 'p02': 650})
    assert rows[1]['R'] == '' and rows[1]['判定'] == '要確認'


def test_order_without_times_goes_to_human(tmp_path: 'Path') -> None:
    """(b) は発走時刻が両方読めたときだけ：前のページが6Rで並びは合っても、割れたページの時刻が読めなければ人へ"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='', times={'p01': 1073})
    assert [r['R'] for r in rows] == ['', ''] and [r['判定'] for r in rows] == ['要確認', '要確認']


def test_order_with_far_time_goes_to_human(tmp_path: 'Path') -> None:
    """途中のページの抜けの疑い：前のページが6Rで並びは合っても、発走の間隔が1レースの範囲（12〜50分）の外（17時53分→19時03分の70分）なら人へ"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='', times={'p01': 1073, 'p02': 1143})
    assert [r['R'] for r in rows] == ['', '']


def test_reread_with_bad_time_goes_to_human(tmp_path: 'Path') -> None:
    """(a) でも、時刻が読めていて合わなければ決めない（2通りの読み直しと AI が同じ誤りを指した形を時刻で止める）"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='7', times={'p01': 1073, 'p02': 1143})
    assert [r['R'] for r in rows] == ['', '']


def test_reread_and_ai_differ_goes_to_human(tmp_path: 'Path') -> None:
    """2通りの読み直しが1に当たり、AI は7：並び・時刻が7に合っても決めない（どちらかが誤り）"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='1')
    assert [r['R'] for r in rows] == ['', '']


def direct(pages: 'list[tuple[str, str, str]]', split_page: str, hit: str, ai: str, times: 'dict[str, int]') -> 'list[dict[str, str]]':
    """AI の確かめの段（_apply_race_numbers）を、作り物の行で直に通す。pages：(ページ, R, 理由)。割れたページは候補1と7・当たり hit・AI の答え ai"""
    from judge.ai import rows as ai_rows

    base = dict(状態='完了', 元ファイル='a.pdf', 場='四日市', 送り元FAX='', 整理番号='11', 整理番号の注意='', 判定='確定', 入力に使う番号='整理番号', R番号の決め方='')
    rows = [dict(base, ページ=pg, R=R, 理由=why) for pg, R, why in pages]
    i = next(n for n, r in enumerate(rows) if r['ページ'] == split_page)
    rows[i].update(R='', 判定='要確認', 入力に使う番号='', 理由=f'{SPLIT_FROM}7,1);{SPLIT}')
    png = b'png-' + split_page.encode()
    pend = {('a.pdf', split_page, ''): [{'rbox': [0, 0, 1, 1], 'split': ['1', '7', hit], 'stimes': times}, [i], SPLIT]}
    rpng: 'dict[tuple[str, str, str], bytes | None]' = {('a.pdf', split_page, ''): png}
    ai_rows._apply_race_numbers(rows, pend, rpng, {'R:' + hashlib.sha1(png).hexdigest(): {'数字': ai}}, lambda m: None, PdfJob(), {})
    return rows


@pytest.mark.parametrize(
    'pages,split_page,hit,times',
    [
        ([('p01', '6', ''), ('p02', '', ''), ('p03', '7', '')], 'p02', '', {'p01': 1073, 'p02': 1097, 'p03': 1121}),  # 番号が後ろの決まったページの7Rと重なる
        ([('p01', '7', ''), ('p02', '', '')], 'p02', '7', {}),  # (a) でも、前の決まったページの7Rと重なれば決めない
        ([('p01', '8', ''), ('p02', '', '')], 'p02', '', {'p01': 1121, 'p02': 1097}),  # 降順の送り（8R の次に7R）：並びに合わない
        ([('p01', '5', ''), ('p02', '6', ''), ('p03', '', ''), ('p04', '9', '')], 'p03', '', {'p01': 1049, 'p02': 1073, 'p03': 1097}),  # 決まったページどうしがそろわない（途中の抜け）
        ([('p01', '6', ''), ('p02', '', ''), ('p03', '2', '')], 'p02', '7', {}),  # (a) でも、別の送りが混ざる疑い（6R・?・2R）なら決めない
        ([('p01', '', ''), ('p02', '', ''), ('p03', '8', '')], 'p02', '7', {}),  # (a) で相手1つの並びだけ・時刻なし（並び2924：降順の途中の入れ替わりを見分けられない）
    ],
)
def test_order_guards_stop(pages: 'list[tuple[str, str, str]]', split_page: str, hit: str, times: 'dict[str, int]') -> None:
    """(a)(b) とも、決まったページが全部「Rの差＝ページの差」でそろわなければ決めない（割れの場面の乱数で誤って決めた形：重なり・降順・抜け・別の送り）"""
    rows = direct(pages, split_page, hit, '7', times)
    r = next(x for x in rows if x['ページ'] == split_page)
    assert r['R'] == '' and r['判定'] == '要確認'


def test_reread_alone_goes_to_human() -> None:
    """1枚だけの送り：照らす決まったページが無いときは、(a)（2通りの読み直しと AI が同じ番号）でも決めない（割れの場面の乱数の並び515：
    2通りの読み直しと AI が同じ誤った相手を指し、紙9Rを8Rに決めた）。今と同じく人へ"""
    rows = direct([('p01', '', '')], 'p01', '7', '7', {})
    assert rows[0]['R'] == '' and rows[0]['判定'] == '要確認'


def test_one_side_partner_must_be_next_page() -> None:
    """(b) で決まったページが片側にしか無いときは、隣のページだけ：間に人へのページを挟んだ相手（並び2536：p04の7R・時刻25分で1Rあたり12.5分）では決めない。
    隣のページが相手なら決める"""
    far = direct([('p01', '', ''), ('p02', '', ''), ('p03', '', ''), ('p04', '9', '')], 'p02', '', '7', {'p02': 410, 'p04': 435})
    assert far[1]['R'] == '' and far[1]['判定'] == '要確認'
    near = direct([('p01', '', ''), ('p02', '', ''), ('p03', '8', '')], 'p02', '', '7', {'p02': 410, 'p03': 430})
    assert near[1]['R'] == '7'


def test_reread_with_two_partners_decides() -> None:
    """(a) は、時刻を照らせなくても、決まったページ2つ以上とそろえば決める（6R・?・8R の真ん中を、2通りの読み直しと AI が7と読んだ）"""
    rows = direct([('p01', '6', ''), ('p02', '', ''), ('p03', '8', '')], 'p02', '7', '7', {})
    assert rows[1]['R'] == '7' and rows[1]['R番号の決め方'] == '手がかりが割れ、2通りの読み直しとAIが一致'


def test_pending_page_reading_stops_but_never_decides() -> None:
    """穴の組の並び3412 の形：決まったページ（p02 8R）とは並びが合っても、R の入った確かめ待ちのページ（p03。R なしで2と読んだ）の読みと並びが合わなければ決めない
    （決まったページの方が読み違いのこともある）。確かめ待ちのページは合わないと言うためにだけ使い、合っても決める相手には数えない"""
    rows = direct([('p01', '', ''), ('p02', '8', ''), ('p03', '2', 'R番号の確認待ち(Rなし)')], 'p01', '', '7', {'p01': 1073, 'p02': 1097})
    assert rows[0]['R'] == '' and rows[0]['判定'] == '要確認'
    ok = direct([('p01', '', ''), ('p02', '8', ''), ('p03', '9', 'R番号の確認待ち(Rなし)')], 'p01', '', '7', {'p01': 1073, 'p02': 1093})
    assert ok[0]['R'] == '7'
    alone = direct([('p01', '', ''), ('p02', '8', 'R番号の確認待ち(Rなし)')], 'p01', '', '7', {'p01': 1073, 'p02': 1097})
    assert alone[0]['R'] == ''  # 確かめ待ちのページだけでは決めない


def test_split_times_only_same_group() -> None:
    """行の場所に書く発走時刻は、同じPDF・同じ場・同じ送り元の、時刻の読めたページだけ"""
    from judge.result import _split_times

    b = dict(元ファイル='a.pdf', 場='四日市', 送り元FAX='')
    rows = [dict(b, ページ='p01', _stime=1073), dict(b, ページ='p02', _stime=None), dict(b, ページ='p03', 場='松山', _stime=900), dict(b, ページ='p04', 送り元FAX='1', _stime=950)]
    assert _split_times(rows, rows[1]) == {'p01': 1073}


def test_no_place_does_not_use_order(tmp_path: 'Path') -> None:
    """場が読めない紙：場の空のページどうしを同じ組にしない（judge/file_race.py と同じ）。前のページが6Rでも (b) は使わず、人へ"""
    rows, _, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='', place='')
    assert [r['R'] for r in rows] == ['', ''] and [r['判定'] for r in rows] == ['要確認', '要確認']


@pytest.mark.parametrize('first', ['p01', 'p02'])
def test_order_ignores_pages_decided_in_same_step(first: str) -> None:
    """(b) の並びは、AI の段で先に決まったページを使わない：前のページ p01 が手がかり1つの確かめ待ち（6R）で、同じ段で AI が6と決めても、
    割れたページ p02 の相手には数えない。並べる順（p01 が先・p02 が先）で答えが変わらない（どちらも p02 は人へ、p01 は6Rに決まる）"""
    from judge.ai import rows as ai_rows

    base = dict(状態='完了', 元ファイル='a.pdf', 場='四日市', 送り元FAX='', 整理番号='11', 整理番号の注意='', 判定='要確認', 入力に使う番号='', R番号の決め方='')
    rows = [dict(base, ページ='p01', R='6', 理由='R番号の確認待ち(手がかり1つ)'), dict(base, ページ='p02', R='', 理由=f'{SPLIT_FROM}7,1);{SPLIT}')]
    png = {'p01': b'png-p01', 'p02': b'png-p02'}
    cache = {'R:' + hashlib.sha1(png['p01']).hexdigest(): {'数字': '6'}, 'R:' + hashlib.sha1(png['p02']).hexdigest(): {'数字': '7'}}
    pend = {('a.pdf', 'p01', '6'): [{'rbox': [0, 0, 1, 1]}, [0], 'R番号の確認待ち(手がかり1つ)'], ('a.pdf', 'p02', ''): [{'rbox': [0, 0, 1, 1], 'split': ['1', '7', '']}, [1], SPLIT]}
    order = sorted(pend, key=lambda k: k[1] != first)
    pend = {k: pend[k] for k in order}
    rpng: 'dict[tuple[str, str, str], bytes | None]' = {k: png[k[1]] for k in pend}
    ai_rows._apply_race_numbers(rows, pend, rpng, cache, lambda m: None, PdfJob(), {})
    assert rows[0]['R'] == '6' and rows[1]['R'] == '' and rows[1]['判定'] == '要確認'


def test_ai_same_but_no_guard_goes_to_human(tmp_path: 'Path') -> None:
    """AI が7でも、2通りの読み直しも並べる相手も無い → 決めずに人へ（AI の答えだけでは決めない）"""
    rows, said, _ = run_ai(tmp_path, {'数字': '7'}, with_prev=False, hit='')
    assert [r['R'] for r in rows] == ['', ''] and [r['判定'] for r in rows] == ['要確認', '要確認']
    assert all(r['理由'] == 'R番号が機械とAIで食い違う(1か7/7)' for r in rows)
    assert any('決められない（レース番号を空けて要確認。同じ送りに決まったページが無い）' in m for m in said)  # 決めなかった訳を記録に書く（2026-10-22）


def test_ai_wrong_side_is_stopped_by_order(tmp_path: 'Path') -> None:
    """AI が割れた向きと同じ誤り「1」（ノートで上の切れた7Rを1と読んだ形）：前のページが6Rなので並びに合わず、人へ（誤って確定しない）"""
    rows, _, _ = run_ai(tmp_path, {'数字': '1'}, with_prev=True, hit='')
    assert [r['R'] for r in rows] == ['', ''] and [r['判定'] for r in rows] == ['要確認', '要確認']


def test_ai_other_number_goes_to_human(tmp_path: 'Path') -> None:
    """AI が候補と違う番号（5）→ 人へ"""
    rows, _, _ = run_ai(tmp_path, {'数字': '5'}, with_prev=True, hit='7')
    assert [r['R'] for r in rows] == ['', ''] and all(r['理由'] == 'R番号が機械とAIで食い違う(1か7/5)' for r in rows)


def test_ai_no_answer_goes_to_human(tmp_path: 'Path') -> None:
    """AI が答えない（通信の失敗）→ 人へ。記録には答えなかった訳を書く"""
    rows, said, _ = run_ai(tmp_path, None, with_prev=True, hit='7')
    assert [r['R'] for r in rows] == ['', ''] and all(r['理由'] == 'R番号が機械とAIで食い違う(1か7/読めない)' for r in rows)
    assert any('AIが答えなかった' in m and '決められない' in m for m in said)


def test_asked_only_after_last_page(tmp_path: 'Path') -> None:
    """PDF の最後のページを読むまでは聞かない（きれいな紙の1枚5秒を守る）"""
    rows, _, fake = run_ai(tmp_path, {'数字': '7'}, with_prev=True, hit='7', state='読み取り中(2/3)')
    assert fake.calls == 0 and [r['R'] for r in rows] == ['', '']


def test_old_reasons_untouched(monkeypatch: 'pytest.MonkeyPatch', tmp_path: 'Path') -> None:
    """今の4つの確認待ち（ここでは1か2）は、割れの決まりを通らない（AI が機械の読みと同じ番号なら決める、前のまま）"""
    called: list[Any] = []
    from judge.ai import rows as ai_rows

    monkeypatch.setattr(ai_rows, '_apply_split', lambda *a: called.append(a) or True)
    from test_ai_quota import race_csv

    (tmp_path / 'ai').mkdir()
    _, _, ai = make(tmp_path / 'ai', n=1, wait_sec=5)
    p, job = race_csv(tmp_path / 'race')
    ai.client = Fake(answer={'数字': '1'})
    ai.run(p, str(tmp_path / 'race'), job, log=lambda m: None)
    got = {r['ページ']: r['R'] for r in csv.DictReader(open(p, encoding='utf-8-sig'))}
    assert called == [] and got == {'p01': '1', 'p02': ''}
