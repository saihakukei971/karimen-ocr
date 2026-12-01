"""予備の道（数字＋期）で補った目印の行で、別人を確定にしない試験（2026-10-20 鬼テスト：「13332 80期」を「133S2 80期」と読み、
13352（同じ80期・A1・同じ年齢で名前の字が半分重なる別人）の目印にして、期で名前の代わりを認め、別人の登録番号のまま行ができた）。
・予備の道の行は、名前の一致率0.6以上のときだけ名前が合ったとする（期で名前の代わりにしない）。合わなければ fix_reg が1字違いで紙の選手に直す
・予備の道の行は、同じ期の名簿にほかに名前が合う選手がいれば名前が合ったとしない（1字抜けに1字の読み違いが重なった「1145 57期」で別人 11451 を通さない）
・予備の道でない行は、前と同じく期で名前の代わりにできる
・固定した試験のデータの実物の紙（佐世保 10/1 9:18）で、1番車の箱を英字入りに書き替え、名簿に名前の半分が重なる別人を足しても、別人の行にならない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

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
from data.names import fix_reg  # noqa: E402
from judge import result  # noqa: E402
from match import page_loop, page_race, page_rows  # noqa: E402
from match.page_context import LOOSE_MARK, PageContext  # noqa: E402

SASEBO = os.path.join(testcfg.load()['試験のデータの置き場'], 'cache', '_2026_10_01_09_18_12_212284', 'p01.json')  # 1番車は「15150110期」
# 鬼テストで、本物の名簿から別人が目印になり名前の照合も通った組の例（箱の文字, 英字を直した番号＝別人, 紙の選手, 期）
PAIRS = [
    ('133S2 80期', '13352', '13332', '80'),
    ('1411Z 91期', '14112', '14117', '91'),
    ('1435O 94期', '14350', '14356', '94'),
    ('1541B 117期', '15418', '15413', '117'),
    ('1584B 123期', '15848', '15843', '123'),
]


def roster(true_reg: str, fake_reg: str, ki: str) -> 'dict[int, dict[str, Any]]':
    """名簿の現役の身代わり：期の範囲の端（53・130）と、紙の選手（山田 太郎）と、同じ期・級班・年齢で名前の字が半分重なる別人（山田 鬼試）"""
    act = {10000: dict(name='', age=30, cls='A1', ki=53), 10001: dict(name='', age=30, cls='A1', ki=130)}
    act[int(true_reg)] = dict(name='山田 太郎', age=40, cls='A1', ki=int(ki))
    act[int(fake_reg)] = dict(name='山田 鬼試', age=40, cls='A1', ki=int(ki))
    return act


@pytest.mark.parametrize('text,fake,true,ki', PAIRS)
def test_loose_row_not_other_person(text: str, fake: str, true: str, ki: str) -> None:
    """予備の道は別人の番号を目印にする（ここは名前を見ない）。行の名前の照らし合わせは期で代わりにせず、fix_reg が紙の選手に直す"""
    act = roster(true, fake, ki)
    assert page_loop.loose_anchor(text, act, page_loop.ki_range(act)) == (fake, ki)
    band = ['A1山田', '太郎', '40才', text]
    ok, _ = page_rows.name_check(band, act[int(fake)], ki, {LOOSE_MARK: True}, act)
    assert '名前' not in ok
    assert fix_reg(act, fake, ki, band) == true
    assert '名前' in page_rows.name_check(band, act[int(true)], ki, {LOOSE_MARK: True}, act)[0]


def test_normal_row_keeps_ki_substitute() -> None:
    """予備の道でない行は、前と同じく期・級班・年齢が合えば名前の字が半分崩れていても名前が合ったとする（防府7R5番 辰己→「宸岂」の形）。予備の道の行はしない"""
    act = roster('13332', '13352', '80')
    band = ['A1山田', '40才']
    assert page_rows.name_check(band, act[13332], '80', {}, act)[0] == ['名前', '級班', '年齢', '期']
    assert '名前' not in page_rows.name_check(band, act[13332], '80', {LOOSE_MARK: True}, act)[0]


# 鬼テストの2件目：1字抜けに1字の読み違いが重なった箱（箱の文字, 目印になる別人, 紙の選手, 期）。別人の名前は紙の選手と3/4字重なる（一致率0.75）
DROP_AND_MISREAD = [
    ('1145 57期', '11451', '11346', '57'),
    ('2899 74期', '12899', '12879', '74'),
]


@pytest.mark.parametrize('text,fake,true,ki', DROP_AND_MISREAD)
def test_loose_row_other_name_match_not_confirmed(text: str, fake: str, true: str, ki: str) -> None:
    """予備の道の行で、目印の選手の名前が0.6以上合っても、同じ期の名簿にほかに名前が合う選手（紙の選手）がいれば名前が合ったとしない。
    fix_reg は別人に直さない（2字以上違えば直さない・1字違いなら紙の選手に直す）。紙の選手に直っても、別人も名前が合うので名前が合ったとせず、人に回る"""
    act = {10000: dict(name='', age=30, cls='A1', ki=53), 10001: dict(name='', age=30, cls='A1', ki=130)}
    act[int(true)] = dict(name='山田 太郎', age=40, cls='A1', ki=int(ki))
    act[int(fake)] = dict(name='山田 太一', age=40, cls='A1', ki=int(ki))
    assert page_loop.loose_anchor(text, act, page_loop.ki_range(act)) == (fake, ki)
    band = ['A1山田', '太郎', '40才', text]
    assert '名前' in page_rows.name_check(band, act[int(fake)], ki, {}, act)[0]  # 印の無い行なら通ってしまう形
    assert '名前' not in page_rows.name_check(band, act[int(fake)], ki, {LOOSE_MARK: True}, act)[0]
    assert fix_reg(act, fake, ki, band) in ('', true)
    assert '名前' not in page_rows.name_check(band, act[int(true)], ki, {LOOSE_MARK: True}, act)[0]


@pytest.mark.parametrize('text', ['14O10 100期', '14D10 100期'])
def test_loose_row_ki_differs_not_confirmed(text: str) -> None:
    """予備の道の行で、読んだ期と目印の選手の名簿の期が違えば名前が合ったとしない（鬼テスト：紙は 14810・100期、O/D を0に直した 14010 は89期）。
    fix_reg が同じ100期の1字違いの紙の選手に直す"""
    act = {10000: dict(name='', age=30, cls='A1', ki=53), 10001: dict(name='', age=30, cls='A1', ki=130)}
    act[14810] = dict(name='山田 太郎', age=30, cls='A3', ki=100)
    act[14010] = dict(name='山田 太一', age=30, cls='A3', ki=89)
    assert page_loop.loose_anchor(text, act, page_loop.ki_range(act)) == ('14010', '100')
    band = ['A3山田', '太郎', '30才', text]
    assert '名前' not in page_rows.name_check(band, act[14010], '100', {LOOSE_MARK: True}, act)[0]
    assert fix_reg(act, '14010', '100', band) == '14810'
    assert '名前' in page_rows.name_check(band, act[14810], '100', {LOOSE_MARK: True}, act)[0]


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物）。立ち上げは重いので1回だけ"""
    if not os.path.exists(SASEBO):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()
    return result.build(Settings.from_env())


def test_real_page_loose_row(judge: 'Any', tmp_path: 'Path') -> None:
    """実物の紙の1番車「15150110期」を「15S50110期」に書き替え、名簿に 15550（同じ期・級班・年齢、名前の字が半分重なる別人）を足す。
    1番車の行は 15550 にならず、fix_reg で 15150 に直り、名前・級班・年齢が名簿と合う"""
    with open(SASEBO, encoding='utf-8') as f:
        J = json.load(f)
    J['img'] = testcfg.page_image(SASEBO, J['img'])
    for i in J['items']:
        if i['txt'].startswith('15150110期'):
            i['txt'] = i['txt'].replace('15150', '15S50', 1)
    jf = tmp_path / 'p01.json'
    jf.write_text(json.dumps(J, ensure_ascii=False), encoding='utf-8')
    m = judge.matcher
    me = m.roster.active[15150]
    nm = me['name'].replace(' ', '')
    other = dict(name=nm[: len(nm) // 2] + '鬼' * (len(nm) - len(nm) // 2), age=me['age'], cls=me['cls'], ki=me['ki'])
    pc = PageContext([], [], str(jf), 'p', 'p01', m.roster, m.venues, m.reader, PdfJob())
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(m.roster.active, 15550, other)  # 名簿に別人を足す（試験の後で元に戻る）
        assert not page_loop.anchors(pc)
        assert not page_race.run(pc)
        assert not page_rows.run(pc)
    assert any(a[1] == '15550' and a[0].get(LOOSE_MARK) for a in pc.A)
    first = pc.rows[0]
    assert first['登録番号'] == '15150'
    assert '登録番号を名簿で1字補正' in first['裏付け'] and '名前' in first['裏付け']
    assert all(r['登録番号'] != '15550' for r in pc.rows)
