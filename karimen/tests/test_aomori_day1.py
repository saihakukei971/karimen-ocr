"""日付も日目も無い紙を開催の1日目と決める試験（2026-10-27 青森 10/27 15:45 の仮メン：紙には「(仮)・〇R・青森」と選手だけで、日付も「第N日」も無く、
日目が空のままで仮メン入力が1人も使えなかった）。
・同じ紙・同じ場の行がみな日付も日目も空で、届いた日にその場の開催が無く、届いた日の後3日以内に始まる開催がちょうど1つ、同じ紙に同じ R のページが2つ無く、
  その開催の表と読んだ整理番号が合う選手が行の過半のときだけ、行の日目に 1 を入れ、その開催の初日で照らす（日付の欄は空のまま）
・どれかが欠ければ行を1文字も変えず、照らしも飛ばし、訳に決めなかった理由を書く（照らしで行を下げることもしない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import copy
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from data.mediation import Mediation  # noqa: E402
from judge import mediation_check as mc  # noqa: E402
from watch import mediation_log  # noqa: E402
from test_mediation import tsv  # noqa: E402  書き出しのファイルを作る道具（同じ物を使う）

AOMORI = '_2026_10_27_15_45_40_212284.pdf'  # 青森 10/27 15:45 着の FAX の名前（届いた日 10/27）
CODES = {'青森': '12'}
# 青森の開催2つ（10/24〜10/26 は届いた日の前に終わった開催・10/29〜10/31 は次の開催）。選手は 1R の2人と 2R の1人
SPANS = [
    '12\t2026/10/24\t2026/10/26\t3\t030\t014206\t100\t正あっせん',
    '12\t2026/10/29\t2026/10/31\t3\t057\t014206\t100\t正あっせん',
    '12\t2026/10/29\t2026/10/31\t3\t082\t015414\t100\t正あっせん',
    '12\t2026/10/29\t2026/10/31\t3\t011\t014000\t100\t正あっせん',
]


def row(**kw: 'Any') -> 'dict[str, Any]':
    """照合の後半3まで済んだ青森の選手の行（日付も日目も無い・確定）。kw で書き替える"""
    r = dict(元ファイル=AOMORI, ページ='p01', 場='青森', 日付='', 日目='', R='1', 車番='1', 登録番号='14206', 整理番号='57')
    r.update(判定='確定', 入力に使う番号='整理番号', 理由='', 整理番号照合='あっせん表なし', 整理番号の注意='')
    r.update(kw)
    return r


def paper() -> 'list[dict[str, Any]]':
    """青森の紙の形：1R の2人・2R の2人（2R 1番は表に居ない選手 13535。紙も 13535）と、読み取れなかった行の控え（場の欄が無い）"""
    return [
        row(),
        row(車番='2', 登録番号='15414', 整理番号='82'),
        row(ページ='p02', R='2', 車番='1', 登録番号='13535', 整理番号='5'),
        row(ページ='p02', R='2', 車番='2', 登録番号='14000', 整理番号='11'),
        dict(元ファイル=AOMORI, ページ='p03', 判定='要確認', 理由='読み取れない'),
    ]


def test_aomori_paper_gets_day1_and_is_checked_on_1029(tmp_path: 'Path') -> None:
    """届いた日 10/27（10/24〜26 の開催は終わっている）・次の開催は 10/29 初日の1つ・合う選手は4人中3人 → 選手の行の日目に 1、10/29 の開催の表で照らす。
    日付の欄は空のまま。表に居ない選手（13535）は今の決まりのまま確定（照らせない欄を書くだけ）。記録のページの1行に決め方"""
    rows = paper()
    out = mc.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r.get('日目') for r in rows] == ['1', '1', '1', '1', None]
    assert all(r.get('日付', '') == '' for r in rows)
    assert [r['判定'] for r in rows[:4]] == ['確定'] * 4
    assert rows[2]['整理番号照合'] == mc.COL_OFF and '_md' not in rows[2]
    info = out[(AOMORI, 'p01')]
    how = '紙に日付も日目も無いので、届いた日10/27と 10/29 初日の開催の表（読んだ整理番号が4人中3人と合う）から1日目とした'
    assert (info['日付'], info['照らした'], info['一致'], info['決め方']) == ('10/29', 2, 2, how)
    assert mediation_log.page_lines(info)[0] == ('正常', f'整理番号を表と照らした：2人中2人一致（{how}）')


def test_mismatch_after_day1_goes_to_human(tmp_path: 'Path') -> None:
    """1日目と決めた紙で、表と整理番号の違う行は今の照らしのとおり要確認に下げる（止めるだけ。合う選手は過半のまま）"""
    rows = paper()
    rows[1]['整理番号'] = '28'
    rows.append(row(ページ='p02', R='2', 車番='3', 登録番号='14500', 整理番号='22'))
    mc.run(rows, Mediation(tsv(tmp_path, SPANS + ['12\t2026/10/29\t2026/10/31\t3\t022\t014500\t100\t正あっせん'])), CODES)
    assert rows[1]['日目'] == '1' and (rows[1]['判定'], rows[1]['入力に使う番号']) == ('要確認', '')
    assert rows[1]['理由'] == 'あっせんの表と整理番号が違う（読み28・表では82）'


def not_decided(tmp_path: 'Path', lines: 'list[str]', rows: 'list[dict[str, Any]]', why: str) -> None:
    """1日目と決めない形：行の欄を1文字も変えず（日目は空のまま・判定も下げない）、ページの訳に決めなかった理由"""
    before = copy.deepcopy(rows)
    out = mc.run(rows, Mediation(tsv(tmp_path, lines, name=f'{len(lines)}_{abs(hash(why))}.tsv')), CODES)
    assert [{k: v for k, v in r.items() if not k.startswith('_')} for r in rows] == before, why  # _ で始まる印（_day1_no）は結果の CSV に出ない
    info = out[(AOMORI, 'p01')]
    assert info['訳'] == f'日付が読めない（紙に日付も日目も無く、{why}）' and info['日付'] == '' and '決め方' not in info


def test_arrived_while_meeting_is_not_day1(tmp_path: 'Path') -> None:
    """届いた日がその場の開催中（初日の当日も含む）なら、次の日の分かもしれないので決めない（3日以内に次の開催があっても）"""
    not_decided(tmp_path, SPANS + ['12\t2026/10/26\t2026/10/28\t3\t001\t014999\t100\t正あっせん'], paper(), '届いた日10/27はこの場の開催中')
    not_decided(tmp_path, [x.replace('2026/10/29', '2026/10/27') for x in SPANS], paper(), '届いた日10/27はこの場の開催中')


def test_no_or_two_meetings_is_not_day1(tmp_path: 'Path') -> None:
    """届いた日の後3日以内に始まる開催が0（4日後に初日）・2つなら決めない"""
    not_decided(tmp_path, [x.replace('2026/10/29', '2026/10/31') for x in SPANS], paper(), '届いた日10/27の後3日以内に始まる開催が表に0つ')
    two = SPANS + ['12\t2026/10/30\t2026/11/01\t3\t001\t014999\t100\t正あっせん']
    not_decided(tmp_path, two, paper(), '届いた日10/27の後3日以内に始まる開催が表に2つ')


def test_same_r_twice_is_not_day1(tmp_path: 'Path') -> None:
    """同じ紙に同じ R のページが2つあれば（2日分が1つの FAX に入った形）決めない"""
    rows = paper()
    rows[2]['R'] = rows[3]['R'] = '1'
    not_decided(tmp_path, SPANS, rows, '同じ紙に同じ R のページが2つあるか、R の読めないページがある')


def test_page_without_r_is_not_day1(tmp_path: 'Path') -> None:
    """R の読めないページがあれば（同じ R のページかを確かめられない）決めない"""
    rows = paper()
    rows[2]['R'] = rows[3]['R'] = ''
    not_decided(tmp_path, SPANS, rows, '同じ紙に同じ R のページが2つあるか、R の読めないページがある')


def test_same_rider_twice_counts_once(tmp_path: 'Path') -> None:
    """同じ登録番号を2行に読んでも1人に数える（合う選手を水増ししない）：合うのは 14206 の1人だけで、ほかの2人は合わない → 3人中1人で決めない"""
    rows = paper()[:4]
    rows[1]['整理番号'], rows[3]['整理番号'] = '1', '1'
    rows[2].update(登録番号='14206', 整理番号='57', 車番='3', ページ='p01', R='1')
    not_decided(tmp_path, SPANS, rows, '10/29 初日の開催の表と合う選手が3人中1人で過半でない')


def test_few_matches_is_not_day1_and_rows_are_not_lowered(tmp_path: 'Path') -> None:
    """表と整理番号が合う選手が過半でなければ（別の開催の紙の形）決めず、表と違う行も下げない（決めない日で照らさない）"""
    rows = paper()
    rows[0]['整理番号'], rows[1]['整理番号'] = '30', '1'
    not_decided(tmp_path, SPANS, rows, '10/29 初日の開催の表と合う選手が4人中1人で過半でない')


def test_paper_with_date_or_dayno_keeps_old_path(tmp_path: 'Path') -> None:
    """同じ紙のどこかのページに日付か日目があれば、この決め方は使わない（今までの道：ほかのページの日付・紙の日目で照らす）"""
    rows = paper()
    rows[3]['日目'] = '2'
    mc.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r.get('日目') for r in rows] == ['', '', '', '2', None] and '_day1' not in rows[0]


def test_date_on_page_without_place_keeps_old_path(tmp_path: 'Path') -> None:
    """場の読めないページに日付が刷られていれば（同じ紙のどこかに日付か日目がある）、場の読めたページも1日目と決めない"""
    rows = paper()
    rows.append(dict(元ファイル=AOMORI, ページ='p04', 場='', 日付='10/30', 日目='', R='4', 車番='1', 登録番号='14000', 整理番号='11', 判定='要確認', 理由=''))
    mc.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r.get('日目') for r in rows] == ['', '', '', '', None, ''] and '_day1' not in rows[0]


def test_no_mediation_file_does_nothing(tmp_path: 'Path') -> None:
    """あっせんの表が無いときは日目を入れない（表で確かめられないため）"""
    rows = paper()
    before = copy.deepcopy(rows)
    mc.run(rows, Mediation(str(tmp_path / 'ない.tsv')), CODES)
    assert rows == before


def test_same_rider_twice_reaches_majority(tmp_path: 'Path') -> None:
    """合う2人と合わない1人で、合わない1人を2行に読んだ形：行で数えると4行中2で過半に届かないが、登録番号で数えると3人中2人で過半 → 1日目と決める（数え方を固定する）"""
    rows = paper()[:4]
    rows[1]['整理番号'] = '28'
    rows[2].update(登録番号='15414', 整理番号='28')
    mc.run(rows, Mediation(tsv(tmp_path, SPANS)), CODES)
    assert [r['日目'] for r in rows] == ['1'] * 4
    assert '読んだ整理番号が3人中2人と合う' in rows[0]['_day1']


def test_row_order_does_not_change_count(tmp_path: 'Path') -> None:
    """同じ選手を2行に読み、片方だけ表と合う形：行の並びを逆にしても、合う人数・決めたかどうか・決め方の文が同じ（その選手は合うと数えない。ほかの2人が合うので3人中2人）"""
    got = []
    for rev in (False, True):
        rows = paper()[:4]
        rows[2].update(登録番号='14206', 整理番号='5', 車番='3', ページ='p01', R='1')  # 14206 の2行目（表は57、読みは5）
        rows = rows[::-1] if rev else rows
        out = mc.first_day(rows, Mediation(tsv(tmp_path, SPANS, name=f'order{rev}.tsv')), CODES)
        got.append((out[(AOMORI, '青森')], sorted(r.get('日目', '') for r in rows if r.get('場'))))
    assert got[0] == got[1]
    assert got[0][0] == '紙に日付も日目も無いので、届いた日10/27と 10/29 初日の開催の表（読んだ整理番号が3人中2人と合う）から1日目とした'
