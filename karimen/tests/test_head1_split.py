"""頭の1の組（1 と 11、2 と 12）に割れたページの試験（2026-10-31 弥彦 11/1 11R：全体の読みが右の「1」だけを拾って 1、Rの左は形を確かめて 11 に割れ、きれいな紙の7人が人に回った）。
・高い番号の形の確認・2通りの読みの一致・箱がそろうページだけ AI に回す
・字の形の読み・AI・DB の予定表の3つが同じ高い番号のときだけ決める。1枚だけの FAX でも決める。どれかが違えば人へ"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import datetime
import hashlib
import os
import sys
import types

import numpy as np
import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from data import schedule  # noqa: E402
from match import page_race, race_cands  # noqa: E402
from judge import schedule_check  # noqa: E402
from judge.ai import race_split  # noqa: E402
from judge.ai.settings import RACE_AI_NG  # noqa: E402
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（同じ物を使う）

WHY = f'{page_race.SPLIT_FROM}1,11,1);{page_race.RACE_WAIT_SPLIT}'
SHAPE_11 = dict(no='11', score=1.0, how='Rの左', shape=True, agree=True, score2=1.0, box=[[1338, 829], [1586, 829], [1586, 1093], [1338, 1093]])  # 弥彦の実際の読み


def item(n: str, x: float, y: float, w: float, h: float, score: float = 0.99) -> 'dict[str, Any]':
    """見出しの読み1か所の身代わり（左上 x・y、幅 w、高さ h のページの座標の箱）"""
    return {'box': [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], 'n': n, 'txt': n, 'score': score}


def yahiko_page(monkeypatch: pytest.MonkeyPatch, nos: 'list[dict[str, Any]]', head: 'list[dict[str, Any]] | None' = None, two_reads: str = '11') -> 'Any':
    """弥彦 11/1 11R の実際の読みのページの身代わり（番号の箱の2通りの読み直しは two_reads の番号にだけ当たる）"""
    monkeypatch.setattr(race_cands, 'rec_text', lambda _rec: None)
    monkeypatch.setattr(race_cands, 'nr_two_reads', lambda _read, _g, cue, left_read=True: cue[0] == two_reads)
    head = head if head is not None else [item('1', 1403, 837, 275, 252, 0.999), item('R', 1646, 988, 114, 108)]
    pc = race_pc(head=head, ah=87.0, J={'shape': [5569, 4000, 3], 'race_no': nos, 'race_nr': [], 'img': 'x.png'})
    pc.A = [({'box': [[580, 1400], [780, 1400], [780, 1480], [580, 1480]], 'n': '14235 92期'}, '14235', '92')]
    pc.job = types.SimpleNamespace(color=lambda _img: np.zeros((5569, 4000, 3), dtype=np.uint8))
    pc.reader = types.SimpleNamespace(reocr=lambda *_: [], rec=None)
    pc.G = None
    pc.weakR, pc.split_, pc.split_hit = '', [], ''
    cbox = race_cands._cands_head(pc)
    race_cands._cands_shrunk(pc, cbox)
    race_cands._cands_alone(pc, cbox)
    page_race._decide_race(pc, cbox)
    page_race._date_and_flags(pc, '11月1日', [])
    return pc


def test_yahiko_page_goes_to_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    """弥彦の実際の読み：R は空のまま 1 と 11 の割れの確かめ待ちになり、AI に見せる箱を控える（決めるのはここではない）"""
    pc = yahiko_page(monkeypatch, [SHAPE_11])
    assert pc.R == '' and pc.split_ == ['1', '11'] and pc.split_hit == '11' and pc.rbox_ is not None
    assert page_race.RACE_WAIT_SPLIT in pc.race_flags


def test_yahiko_real_shape_hit_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """弥彦の実物の形：低い番号は Rの左の読みの外から来て、2通りの読み直しはどちらにも当たらない。それでも AI に回す"""
    pc = yahiko_page(monkeypatch, [SHAPE_11], two_reads='')
    assert pc.R == '' and pc.split_ == ['1', '11'] and pc.split_hit == '' and page_race.RACE_WAIT_SPLIT in pc.race_flags


def test_sure_line_is_inclusive(monkeypatch: pytest.MonkeyPatch) -> None:
    """2回の確からしさの低い方がちょうど下限 0.8 なら AI に回す"""
    pc = yahiko_page(monkeypatch, [dict(SHAPE_11, score2=race_cands.HEAD1_SURE_MIN)])
    assert pc.split_ == ['1', '11']


@pytest.mark.parametrize(
    'nos',
    [
        [dict(SHAPE_11, shape=False)],
        [dict(SHAPE_11, agree=False)],
        [dict(SHAPE_11, score2=0.79)],
        [{k: v for k, v in SHAPE_11.items() if k != 'box'}],
    ],
)
def test_weak_high_read_stays_with_human(monkeypatch: pytest.MonkeyPatch, nos: 'list[dict[str, Any]]') -> None:
    """高い番号の形の確認・2通りの読みの一致・確からしさ・箱のどれかが欠ければ、前のまま AI に回さず人へ"""
    pc = yahiko_page(monkeypatch, nos + [dict(no='11', score=0.9, how='Rの左', shape=False, agree=False, score2=0.9)])
    assert pc.split_ == [] and page_race.RACE_WAIT_SPLIT not in pc.race_flags


def test_not_sent_to_ai_is_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    """頭の1の組で AI に回さないページは、訳を詳しい記録に1行出す（黙って捨てない）"""
    got: 'list[str]' = []
    sink = logger.add(got.append, level='DEBUG', format='{message}')
    yahiko_page(monkeypatch, [dict(SHAPE_11, agree=False)])  # 形の確認だけある読みは手がかりに残り、2回の読みが割れているので AI に回さない
    logger.remove(sink)
    assert any('形の確認がそろわないので AI に回さない' in x and "['1', '11']" in x for x in got)


def test_low_read_in_race_no_stays_with_human(monkeypatch: pytest.MonkeyPatch) -> None:
    """「Rの左」の読みに低い番号もある紙は、高い番号の形の確認がそろっても AI に回さない（紙 1R で 11 とも読んだ形）"""
    pc = yahiko_page(monkeypatch, [SHAPE_11, dict(SHAPE_11, no='1', shape=False, agree=False, score=0.6, score2=0.6)])
    assert pc.split_ == [] and page_race.RACE_WAIT_SPLIT not in pc.race_flags


@pytest.mark.parametrize(('low', 'high', 'ok'), [('1', '11', True), ('2', '12', True), ('1', '10', False), ('1', '12', False), ('2', '11', False), ('2', '10', False)])
def test_only_two_pairs_are_head_one_drop(low: str, high: str, ok: bool) -> None:
    """頭の「1」の読み落としとして扱うのは 1 と 11、2 と 12 の2通りだけ"""
    assert race_cands.head1_drop(low, high) is ok


def rows_one(ms: str = '11') -> 'list[dict[str, Any]]':
    """弥彦の1枚だけの FAX の行（7人を1行で代表させる）"""
    return [dict(元ファイル='y.pdf', 場='弥彦', ページ='p01', R='', 理由=WHY, 判定='要確認', _ms=ms, **{'送り元FAX': '0256943933', 'R番号の決め方': ''})]


def apply_ai(rows: 'list[dict[str, Any]]', i0: int, answer: str, ms: str = '11', split: 'tuple[str, str, str]' = ('1', '11', '11'), times: 'dict[str, int] | None' = None) -> None:
    """AI の答えの控えを身代わりで渡して、確認待ち(割れ)の決め方を通す（料金のかかる AI には送らない）"""
    h = 'R:' + hashlib.sha1(b'crop').hexdigest()
    job: 'Any' = types.SimpleNamespace(race_logged={})
    b = dict(split=list(split), stimes=times or {}, ms=ms)
    where = (rows[i0]['元ファイル'], rows[i0]['ページ'])
    race_split._apply_split(rows, [dict(r) for r in rows], where, (b, [i0], page_race.RACE_WAIT_SPLIT), b'crop', {h: {'数字': answer}}, lambda _: None, job, {})


def test_three_reads_same_decides_on_single_page_fax() -> None:
    """字の形の読み・AI・予定表が 11 にそろえば、1枚だけの FAX でも 11R に決まる（弥彦）"""
    rows = rows_one()
    apply_ai(rows, 0, '11')
    assert rows[0]['R'] == '11' and rows[0]['R番号の決め方'] == race_split.HEAD1_HOW and rows[0]['理由'] == ''


def test_hit_not_found_still_decides() -> None:
    """2通りの読み直しがどちらにも当たらなくても、3つがそろえば決まる（読み直しは合わないと言うためにだけ使う）"""
    rows = rows_one()
    apply_ai(rows, 0, '11', split=('1', '11', ''))
    assert rows[0]['R'] == '11'


@pytest.mark.parametrize(
    ('answer', 'ms', 'split'),
    [
        ('1', '1', ('1', '11', '11')),  # AI と予定表が低い番号：紙は 1R かもしれない。高い番号の形の読みと違うので人へ
        ('1', '11', ('1', '11', '11')),  # AI が低い番号
        ('7', '11', ('1', '11', '11')),  # AI が候補の外
        ('', '11', ('1', '11', '11')),  # AI が読めない
        ('11', '', ('1', '11', '11')),  # 予定表を引けない（予定表が無い・発走時刻が読めない）
        ('11', '無し', ('1', '11', '11')),  # 予定表に紙の時刻のレースが無い（時刻の読み違いか予定表の古さ）
        ('11', '12', ('1', '11', '11')),  # 予定表が別の番号
        ('11', '1', ('1', '11', '11')),  # 予定表が低い番号
        ('11', '11', ('1', '11', '1')),  # 2通りの読み直しが低い番号を指した
    ],
)
def test_any_mismatch_goes_to_human(answer: str, ms: str, split: 'tuple[str, str, str]') -> None:
    """3つのどれかが違えば決めずに人へ"""
    rows = rows_one(ms)
    apply_ai(rows, 0, answer, ms, split)
    assert rows[0]['R'] == '' and RACE_AI_NG in rows[0]['理由']


def rows_two(known_r: str, second_page: bool = True) -> 'list[dict[str, Any]]':
    """同じ送りの2枚：p01 が決まったページ、p02 が頭の1の組の確かめ待ち"""
    base = dict(元ファイル='y.pdf', 場='弥彦', **{'送り元FAX': '0256943933', 'R番号の決め方': ''})
    return [dict(base, ページ='p01', R=known_r, 理由='', 判定='確定'), dict(base, ページ='p02', R='', 理由=WHY, 判定='要確認', _ms='11')] if second_page else []


def test_order_mismatch_with_decided_page_goes_to_human() -> None:
    """同じ送りの決まったページと続き番号でなければ、3つがそろっても人へ（p01 が 5R で p02 を 11R にしない）"""
    rows = rows_two('5')
    apply_ai(rows, 1, '11')
    assert rows[1]['R'] == ''


def test_order_match_with_decided_page_decides() -> None:
    """同じ送りの決まったページと続き番号なら決まる（p01 が 10R で p02 が 11R）"""
    rows = rows_two('10')
    apply_ai(rows, 1, '11')
    assert rows[1]['R'] == '11'


def test_two_pages_with_same_high_go_to_human() -> None:
    """同じ送りの別の空いたページの候補にも 11 があれば、同じレースは2枚来ないので人へ"""
    rows = rows_one()
    rows.append(dict(rows[0], ページ='p02'))
    apply_ai(rows, 0, '11')
    assert rows[0]['R'] == ''


class FakeSchedule:
    """予定表の身代わり：弥彦 11/1 の 15時31分だけ 11R・3日目・7車"""

    state = 'loaded'

    def race_at(self, code: str, day: datetime.date, minute: int) -> 'tuple[tuple[int, int, int] | None, str]':
        """本物と同じ形で返す。その時刻のレースが無ければ本物と同じ訳を返す"""
        return ((11, 3, 1), '') if minute == 15 * 60 + 31 else (None, schedule_check.NO_TIME_WHY)

    def minutes_of(self, code: str, day: datetime.date, race: int) -> 'list[int]':
        """低い番号の 1R の時刻（本物の弥彦は 11時05分で 15時31分と3字違い）"""
        return [self.low_minute] if race == 1 else []

    low_minute = 11 * 60 + 5


def schedule_row(minute: int) -> 'dict[str, Any]':
    """予定表の段に渡す、頭の1の組の確かめ待ちのページの行（予定表の身代わりの車立てに合わせて1行）"""
    return dict(元ファイル='y.pdf', ページ='p01', 場='弥彦', 日付='11/1', R='', 理由=WHY, _split=['1', '11', '11'], _stime=minute, **{'送り元FAX': '0256943933'})


def test_schedule_writes_ms_only() -> None:
    """予定表の段は _ms を書くだけで、R は決めない。照らしたページの数にも入れない"""
    rows = [schedule_row(15 * 60 + 31)]
    n, notes = schedule_check.run(rows, FakeSchedule(), {'弥彦': '21'}, datetime.date(2026, 10, 31))  # type: ignore[arg-type]
    assert rows[0]['_ms'] == '11' and rows[0]['R'] == '' and n['決めたページ'] == 0 and n['照らしたページ'] == 0
    assert '読み11R' in notes[('y.pdf', 'p01')][1]


@pytest.mark.parametrize('low', [15 * 60 + 21, 11 * 60 + 31, 15 * 60 + 30])
def test_time_one_char_from_low_race_marks_near(low: int) -> None:
    """紙の時刻（15時31分）が低い番号の時刻と1字違いなら、決めない印を書く。AI と予定表が 11 でも人へ回る"""
    sched = FakeSchedule()
    sched.low_minute = low
    rows = [schedule_row(15 * 60 + 31)]
    _, notes = schedule_check.run(rows, sched, {'弥彦': '21'}, datetime.date(2026, 10, 31))  # type: ignore[arg-type]
    assert rows[0]['_ms'] == schedule_check.MS_NEAR_LOW and rows[0]['R'] == '' and '1字違い' in notes[('y.pdf', 'p01')][1]
    apply_rows = rows_one(schedule_check.MS_NEAR_LOW)
    apply_ai(apply_rows, 0, '11', schedule_check.MS_NEAR_LOW)
    assert apply_rows[0]['R'] == '' and RACE_AI_NG in apply_rows[0]['理由']


@pytest.mark.parametrize('low', [11 * 60 + 5, 15 * 60 + 25, 14 * 60 + 21])
def test_time_two_or_more_chars_from_low_race_stays(low: int) -> None:
    """低い番号の時刻と2字以上違えば、予定表の R をそのまま書く（弥彦は 11時05分で3字違い）"""
    sched = FakeSchedule()
    sched.low_minute = low
    rows = [schedule_row(15 * 60 + 31)]
    schedule_check.run(rows, sched, {'弥彦': '21'}, datetime.date(2026, 10, 31))  # type: ignore[arg-type]
    assert rows[0]['_ms'] == '11'


def test_minutes_of_returns_only_that_race(tmp_path: 'Any') -> None:
    """予定表の minutes_of は、その場・その日のその R の時刻だけを返す。無ければ空"""
    p = tmp_path / 'y.csv'
    p.write_text('21,20261030,3,01,1105,7\n21,20261030,3,11,1531,7\n21,20261030,2,01,1100,7\n', encoding='utf-8')
    s = schedule.Schedule(str(p))
    assert s.minutes_of('21', datetime.date(2026, 11, 1), 1) == [11 * 60 + 5]
    assert s.minutes_of('21', datetime.date(2026, 11, 1), 12) == [] and s.minutes_of('22', datetime.date(2026, 11, 1), 1) == []


def test_schedule_time_missing_marks_no_time() -> None:
    """その日の予定表に紙の発走時刻のレースが無ければ、決めない印を書く"""
    rows = [schedule_row(10 * 60)]
    schedule_check.run(rows, FakeSchedule(), {'弥彦': '21'}, datetime.date(2026, 10, 31))  # type: ignore[arg-type]
    assert rows[0]['_ms'] == schedule_check.MS_NO_TIME
