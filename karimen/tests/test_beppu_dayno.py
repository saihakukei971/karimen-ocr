"""日付の無い紙の日目と整理番号の照らしの試験（2026-10-27 別府 10/27 10:03 の仮メン：紙に日付が無く、かすれた「第1日」だけ。
機械は「第1日」を7ページとも1つの箱で読めていたが、見出しの範囲の下の端より下、最初の選手の行のすぐ上に刷られていて日目が空になり、日付も無いので整理番号の照合を飛ばした）。
・見出しの範囲に日目が無ければ、見出しの下の端から最初の目印の真ん中までの箱で、箱1つが丸ごと「第N日」か「N日目」の物を日目にする。違う数が2つなら決めない
・見出しの範囲で日目が決まるとき（第N日・N日目・割れ）は、今までどおり（下は見ない）
・照らし：日付が無く日目が読めた行は、紙の届いた日（FAX の PDF の名前）から3日以内に始まる、その場の開催がちょうど1つのときだけ、初日＋日目−1 の日で照らす。
  決まらなければ今までどおり飛ばし、訳に日目・届いた日・開催の数を書く。照らしは止めるだけの段（合わなければ要確認に下げる。確定に上げない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any, Iterator

import copy
import os
import sys

import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from data.mediation import Mediation  # noqa: E402
from judge import mediation_check as mc  # noqa: E402
from judge import file_race  # noqa: E402
from match import page_race  # noqa: E402
from watch import mediation_log  # noqa: E402
from test_mediation import tsv  # noqa: E402  書き出しのファイルを作る道具（同じ物を使う）
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（目印の真ん中 y=510〜810・見出しの下の端 top=400）

BEPPU = '_2026_10_27_10_03_56_212284'  # 別府 10/27 10:03 着の FAX の名前（届いた日 10/27）
CODES = {'別府': '86'}
# 2026-10-26 05:02 のバックアップの別府の開催3つ（10/28〜10/30・11/04〜11/06・11/15〜11/17）と同じ形。紙の 1R 1番車 守安 政雄（整理番号20・登録番号14408）
SPANS = [
    '86\t2026/10/28\t2026/10/30\t3\t020\t014408\t100\t正あっせん',
    '86\t2026/11/04\t2026/11/06\t3\t011\t014408\t100\t正あっせん',
    '86\t2026/11/15\t2026/11/17\t3\t005\t014335\t100\t正あっせん',
]


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に loguru で出た表示を、細かさ DEBUG から全部集める（集めた物は loguru の記録の dict の一覧）"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def box(n: str, y: float) -> 'dict[str, Any]':
    """箱1つの身代わり（y は箱の上の端。高さ80で、真ん中は y+40）"""
    return {'box': [[550, y], [800, y], [800, y + 80], [550, y + 80]], 'n': n, 'txt': n, 'score': 0.9}


def dayno(head: 'list[str]', below: 'list[tuple[str, float]]') -> str:
    """見出しの箱の字 head と、見出しの下の箱 below（字, 上の端）で、照合の2段目の日付・日目の段を通した日目"""
    its = [box(t, y) for t, y in below]
    pc = race_pc(head=[box(t, 100 + 60 * k) for k, t in enumerate(head)], its=its)
    page_race._date_and_flags(pc, ' '.join(head), [])
    return pc.dayno


def test_dai1nichi_below_head_is_dayno(logs: 'list[Any]') -> None:
    """別府の形：見出しの範囲（top=400 より上）に日目が無く、下の端と最初の目印（真ん中510）のあいだに「第1日」の箱 → 日目1。
    直す前は見出しの範囲しか見ず空だった。どこから読んだかを詳しい記録に1行"""
    assert dayno(['別府競輪番組', 'モーニング7', '1R'], [('第1日', 380)]) == '1'
    assert any('日目を見出しの範囲の下' in r['message'] for r in logs if r['level'].name == 'DEBUG')
    assert dayno([], [('2日目', 400)]) == '2'  # 「N日目」の形も同じ


def test_below_first_anchor_is_not_used() -> None:
    """最初の目印の真ん中より下（選手の行の中）の箱は見ない。見出しの下の端より上でない箱も、見出しの範囲の物として今までどおり"""
    assert dayno([], [('第1日', 480)]) == ''  # 真ん中520 は目印の真ん中510 より下
    assert dayno([], [('第1日', 300)]) == ''  # 真ん中340 は見出しの範囲（top=400 より上）。見出しの範囲は pc.head だけを見る（前のまま）


def test_head_dayno_comes_first() -> None:
    """見出しの範囲で日目が決まれば（第N日・N日目）、下は見ない"""
    assert dayno(['第2日'], [('第1日', 380)]) == '2'
    assert dayno(['3日目'], [('第1日', 380)]) == '3'


def test_head_split_stays_empty() -> None:
    """見出しの範囲で違う数が2つ読めて決めなかったときは、下でも決めない（空のまま。前と同じ）"""
    assert dayno(['1日目', '2日目'], [('第1日', 380)]) == ''


def test_two_numbers_below_stay_empty(logs: 'list[Any]') -> None:
    """見出しの下で違う数が2つ読めたら決めない（空）。詳しい記録に候補を1行"""
    assert dayno([], [('第1日', 360), ('第2日', 420)]) == ''
    said = [r['message'] for r in logs if r['level'].name == 'DEBUG' and '見出しの下で割れた' in r['message']]
    assert len(said) == 1 and "['1', '2']" in said[0]


def test_not_whole_box_is_not_dayno() -> None:
    """箱の一部だけが日目の形の箱・日付・日数・二桁は日目にしない"""
    for t in ('第1日 チャレンジ', '10月27日', '第12日', '26日間', '一日日', 'モーニング7'):
        assert dayno([], [(t, 380)]) == '', t


def row(**kw: 'Any') -> 'dict[str, Any]':
    """照合の後半3まで済んだ別府の選手の行（日付なし・日目1・確定）。kw で書き替える"""
    r = dict(元ファイル=BEPPU + '.pdf', ページ='p01', 場='別府', 日付='', 日目='1', R='1', 車番='1', 登録番号='14408', 整理番号='20')
    r.update(判定='確定', 入力に使う番号='整理番号', 理由='', 整理番号照合='あっせん表なし', 整理番号の注意='')
    r.update(kw)
    return r


def test_beppu_paper_is_checked_on_1028(tmp_path: 'Path') -> None:
    """届いた日 10/27・日目1・3日以内に始まる開催は 10/28〜10/30 の1つ → 10/28 の開催で照らす（11/04 の整理番号11 ではなく 20 と一致）。
    記録のページの1行に、決めた日と決め方を書く"""
    m = Mediation(tsv(tmp_path, SPANS))
    ok, ng = row(), row(車番='2', 整理番号='11')
    info = mc.run([ok, ng], m, CODES)[(ok['元ファイル'], 'p01')]
    assert (ok['判定'], ok['整理番号照合'], ok['_md']) == ('確定', 'DBのあっせん表と一致', '20')
    assert (ng['判定'], ng['入力に使う番号']) == ('要確認', '') and ng['理由'] == 'あっせんの表と整理番号が違う（読み11・表では20）'
    assert (info['日付'], info['照らした'], info['一致'], info['違う']) == ('10/28', 2, 1, 1)
    assert info['決め方'] == '紙に日付が無いので、日目1と届いた日10/27から 10/28 初日の開催の10/28として照らした'
    assert mediation_log.page_lines(info)[0] == ('注意', f'整理番号を表と照らした：2人中1人一致・1人は合わない（下の人が確かめる行）（{info["決め方"]}）')


def test_day_two_uses_start_plus_dayno(tmp_path: 'Path') -> None:
    """日目2 なら 初日＋1日 の 10/29 として照らす（照らす整理番号は同じ開催の表）"""
    info = mc.run([row(日目='2')], Mediation(tsv(tmp_path, SPANS)), CODES)[(BEPPU + '.pdf', 'p01')]
    assert (info['日付'], info['一致']) == ('10/29', 1) and '10/29として照らした' in info['決め方']


def test_not_decided_keeps_rows_and_says_why(tmp_path: 'Path') -> None:
    """決まらなければ行を1文字も変えず飛ばし、訳に日目・届いた日・開催の数を書く：3日以内の開催が0・2つ、届いた日が名前に無い、日目が開催の日数を超える、日目も無い"""
    two = SPANS + ['86\t2026/10/30\t2026/11/01\t3\t007\t014408\t100\t正あっせん']
    cases = [
        (SPANS[1:], row(), '届いた日10/27から3日以内に始まる開催が表に0つ'),
        (two, row(), '届いた日10/27から3日以内に始まる開催が表に2つ'),
        (SPANS, row(元ファイル='SC759 3F-3261027100300.pdf'), '紙の届いた日がファイルの名前に無い'),
        (SPANS, row(日目='4'), '日目4が、届いた日10/27の後に始まる開催 10/28 初日の日数を超える'),  # この形だけ「読めたが」を付けない
        (SPANS, row(元ファイル='SC759 3F-3261027100300.pdf', 日目=''), ''),  # 2026-10-27 日目も無く届いた日も無い紙（届いた日がある紙は tests/test_aomori_day1.py）
    ]
    for lines, r, why in cases:
        before = copy.deepcopy(r)
        info = mc.run([r], Mediation(tsv(tmp_path, lines, name=f'{len(lines)}{why[:4]}.tsv')), CODES)[(r['元ファイル'], 'p01')]
        assert r == before, why
        head = '' if why.startswith('日目') else f'日目{r["日目"]}は読めたが、'
        assert info['訳'] == (f'日付が読めない（{head}{why}）' if why else mc.SKIP_NO_DATE)
        assert info['日付'] == '' and '決め方' not in info


def test_read_date_wins_over_dayno(tmp_path: 'Path') -> None:
    """紙の日付が読めた行は今までどおり紙の日付で引く（日目と届いた日は使わない。10/31 は別府の表の開催に無いので飛ばす）"""
    r = row(日付='10/31')
    info = mc.run([r], Mediation(tsv(tmp_path, SPANS)), CODES)[(r['元ファイル'], 'p01')]
    assert info['訳'].startswith(mc.SKIP_NO_KAISAI) and '決め方' not in info and r['判定'] == '確定'


def page_row(page: str, day: str, place: str = '別府', f: str = BEPPU + '.pdf') -> 'dict[str, Any]':
    """後半1（judge/file_race.py）に渡す選手の行の身代わり（ページ・日目・場・元ファイル）"""
    return dict(元ファイル=f, ページ=page, 場=place, 日目=day, R='', 車番='1', 登録番号='14408', 整理番号='20', 判定='確定', 理由='')


def test_split_dayno_in_one_paper_is_cleared(logs: 'list[Any]') -> None:
    """同じ紙・同じ場のページで日目が 1 と 2 に割れたら（読み違いの形）、その紙の行の日目を全部空にし、詳しい記録に1行。
    日目が空のページはそのまま空。そろっていれば変えない。別の場・別の紙は巻き込まない"""
    rows = [page_row('p01', '1'), page_row('p02', '2'), page_row('p03', ''), page_row('p01', '1', '佐世保'), page_row('p01', '3', f='_2026_10_27_11_00_00_212284.pdf')]
    file_race._dayno_agree(rows)
    assert [r['日目'] for r in rows] == ['', '', '', '1', '3']
    said = [r['message'] for r in logs if r['level'].name == 'INFO' and '日目が同じ紙のページで割れた' in r['message']]
    assert len(said) == 1 and "日目['1', '2']" in said[0] and "ページ['p01', 'p02']" in said[0]
    same = [page_row('p01', '1'), page_row('p02', '1'), page_row('p03', '')]
    file_race._dayno_agree(same)
    assert [r['日目'] for r in same] == ['1', '1', '']
