"""場名を選手の顔ぶれとあっせんの表で決める・確かめる試験（2026-11-03 四日市 11/3 16:36 着の仮メン：見出しに場名が刷られておらず、左の余白の手書きだけで、
99人全員が場名なしで人に回った。3R・11R は先頭の選手の行を読み落とし、その選手の近走成績の「熊本」「高知」を場名に拾った）。
・場名が空のページは、読んだ選手の過半が入る開催がちょうど1つなら、その場にする（judge/roster_place.py）
・刷られた・拾った場名が顔ぶれの開催の場と違うページは、場名を変えずに人へ回す理由を足す
・顔ぶれで場を決めた行のうち、あっせんの表で照らせない行は人へ回す（judge/mediation_check.py）
・届いた日が無い・選手が3人より少ない・過半の入る開催が無い・場コードが開催場マスタに無いときは何もしない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from data.mediation import Mediation  # noqa: E402
from judge import mediation_check as mc  # noqa: E402
from judge import roster_place as rp  # noqa: E402
from judge import file_race as fr  # noqa: E402
from test_mediation import tsv  # noqa: E402  書き出しのファイルを作る道具（同じ物を使う）

YOKKA = '四日市_2026_11_03_16_36_52_212284.pdf'  # 四日市 11/3 16:36 着の FAX の名前（届いた日 11/3）
CODES = {'四日市': '48', '熊本': '87', '高知': '74'}
# 四日市 11/5〜11/8 の開催の4人と、11/3 にほかの場で走る1人（14210 は 10/29〜10/31 の青森にも居たが、届いた日の前に終わっている）
SPANS = [
    '48\t2026/11/05\t2026/11/08\t4\t109\t015876\t100\t正あっせん',
    '48\t2026/11/05\t2026/11/08\t4\t050\t013719\t100\t正あっせん',
    '48\t2026/11/05\t2026/11/08\t4\t026\t014890\t100\t正あっせん',
    '48\t2026/11/05\t2026/11/08\t4\t002\t014817\t100\t正あっせん',
    '12\t2026/10/29\t2026/10/31\t3\t016\t014210\t110\t正追加',
    '87\t2026/11/02\t2026/11/04\t3\t011\t015458\t100\t正あっせん',
]
RIDERS = [('15876', '109'), ('13719', '50'), ('14890', '26'), ('14817', '2')]


def row(**kw: 'Any') -> 'dict[str, Any]':
    """照合の後半1の前の四日市の選手の行（場名なし・日付なし・日目1）。kw で書き替える"""
    r = dict(元ファイル=YOKKA, ページ='p01', 場='', 日付='', 日目='1', R='1', 車番='1', 登録番号='15876', 整理番号='109')
    r.update(判定='確定', 入力に使う番号='整理番号', 理由='', 整理番号照合='あっせん表なし', 整理番号の注意='')
    r.update(kw)
    return r


def page(place: str = '', riders: 'list[tuple[str, str]] | None' = None, **kw: 'Any') -> 'list[dict[str, Any]]':
    """1ページの選手の行（車番は上から1〜）"""
    return [row(場=place, 車番=str(n + 1), 登録番号=g, 整理番号=s, **kw) for n, (g, s) in enumerate(riders or RIDERS)]


def test_blank_place_is_filled_from_the_riders_meet(tmp_path: 'Path') -> None:
    """場名が空で、4人とも 11/5 初日の四日市の開催に入る → ページの全行の場を四日市にし、決め方を行に書く。理由は足さない"""
    rows = page()
    out = rp.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r['場'] for r in rows] == ['四日市'] * 4
    assert all(r['理由'] == '' and '4人中4人' in r['_place_roster'] for r in rows)
    assert '11/5 初日の四日市' in out[(YOKKA, 'p01')]


def test_read_place_that_differs_from_the_riders_meet_goes_to_people(tmp_path: 'Path') -> None:
    """近走成績から拾った「熊本」がページの場名で、顔ぶれは四日市 → 場名は熊本のまま、全行に食い違いの理由を足す（人へ）"""
    rows = page('熊本')
    rp.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r['場'] for r in rows] == ['熊本'] * 4
    assert all(r['理由'] == f'{rp.REASON_CONFLICT}(熊本/四日市)' for r in rows)
    assert not any(r.get('_place_roster') for r in rows)


def test_read_place_that_agrees_is_left_as_it_is(tmp_path: 'Path') -> None:
    """刷られた場名が顔ぶれの開催の場と同じ → 行を1文字も変えない"""
    rows = page('四日市')
    before = [dict(r) for r in rows]
    assert rp.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES) == {}
    assert rows == before


def test_nothing_is_decided_without_enough_evidence(tmp_path: 'Path') -> None:
    """選手が2人だけ・過半に届かない（4人中2人）・届いた日が名前に無い・場コードが開催場マスタに無い → どれも行を変えない"""
    med = Mediation(tsv(tmp_path, SPANS))
    cases = [
        page(riders=RIDERS[:2]),
        page(riders=RIDERS[:2] + [('13535', '5'), ('13536', '6')]),
        page(元ファイル='SC759 3F-326100118120.pdf'),
    ]
    for rows in cases:
        before = [dict(r) for r in rows]
        assert rp.run(rows, med, CODES) == {}
        assert rows == before
    rows = page()
    assert rp.run(rows, med, {'熊本': '87'}) == {} and all(r['場'] == '' for r in rows)


def test_meet_that_ended_before_arrival_is_not_used(tmp_path: 'Path') -> None:
    """届いた日 11/3 の前に終わった開催（10/29〜10/31）・3日より後に始まる開催は数えない。開催中の開催（11/2〜11/4）は数える"""
    med = Mediation(tsv(tmp_path, SPANS))
    got = rp._arrived(YOKKA)
    assert got is not None
    assert rp.meet_of({14210}, med, got) is None
    assert rp.meet_of({15458}, med, got) == ('87', got.replace(day=2), 1)


def test_page_filled_from_the_same_sender_is_left_to_the_old_rule(tmp_path: 'Path') -> None:
    """同じ送り元の番号のページで場名を補えたページ（judge/file_race.py の _fill_place）は、顔ぶれの段で印を付けない。
    表に居ない選手の行も、今の決まりのまま確定（顔ぶれで決めた行だけが、表で照らせないと人へ回る）。補えなかったページは顔ぶれで決め、「場名が読めない」を外す"""
    med = Mediation(tsv(tmp_path, SPANS))
    more = lambda rs: rp.run(rs, med, CODES)  # noqa: E731  判定の入口（judge/result.py）と同じ渡し方
    rows = page('四日市', 送り元FAX='0593') + page(ページ='p02', riders=RIDERS + [('13535', '5')], 送り元FAX='0593')
    fr.run(rows, more)
    assert [r['場'] for r in rows] == ['四日市'] * 9 and not any(r.get('_place_roster') for r in rows)
    mc.run(rows, med, CODES)
    assert rows[8]['判定'] == '確定'
    alone = page(riders=RIDERS + [('13535', '5')])
    fr.run(alone, more)
    assert all(r['場'] == '四日市' and r['_place_roster'] and '場名が読めない' not in r['理由'] for r in alone)


def test_roster_place_rows_are_confirmed_only_when_checked_with_the_table(tmp_path: 'Path') -> None:
    """顔ぶれで場を決めた行：表で整理番号が合う行は確定のまま。表に居ない選手の行は人へ回し、理由の頭は AI の確かめに回らない言葉にする。
    場名が刷られた行（顔ぶれで決めていない行）で表に居ない選手は、今の決まりのまま確定"""
    med = Mediation(tsv(tmp_path, SPANS))
    rows = page(riders=RIDERS + [('13535', '5')])
    rp.run(rows, med, CODES)
    mc.run(rows, med, CODES)
    assert [r['判定'] for r in rows] == ['確定'] * 4 + ['要確認']
    assert rows[4]['理由'].startswith(mc.REASON_ROSTER_OFF) and rows[4]['入力に使う番号'] == ''
    printed = page('四日市', riders=RIDERS + [('13535', '5')])
    mc.run(printed, med, CODES)
    assert [r['判定'] for r in printed] == ['確定'] * 5


def test_roster_place_row_listed_without_seiri_is_left_as_it_is(tmp_path: 'Path') -> None:
    """顔ぶれで場を決めた行でも、その開催の表に載っていて整理番号だけが空の選手（正追加など）は、場名が刷られた紙と同じく何もしない（2026-11-06 四日市 11/05 20:49・21:16）。
    表に載っていない選手は今までどおり人へ回す"""
    med = Mediation(tsv(tmp_path, SPANS + ['48\t2026/11/05\t2026/11/08\t4\t\t013800\t110\t正追加']))
    rows = page(riders=RIDERS + [('13800', '108'), ('13535', '5')])
    rp.run(rows, med, CODES)
    mc.run(rows, med, CODES)
    assert [r['判定'] for r in rows] == ['確定'] * 5 + ['要確認'], [(r['登録番号'], r['判定'], r['理由']) for r in rows]
    assert mc.REASON_ROSTER_OFF not in rows[4]['理由'] and rows[5]['理由'].startswith(mc.REASON_ROSTER_OFF)
