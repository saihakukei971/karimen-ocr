"""予定表（data/schedule.py）で R番号の確かめ待ちのページを照らす試験（2026-10-26。judge/schedule_check.py・judge/ai/rows.py）。
R番号は「処理 → 予定表 → AI → 予定表 → 人」の順で決める。和歌山 10/26 初日の2日目（紙の日付 10/27）：10:29 着の 1R・2R と 11:00 着の 6R・7R が、
並びで決まらず確かめ待ちのまま AI に回っていた（main では 1R・2R・6R が確定、7R は人へ）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import datetime
import hashlib
import os
import sys
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from data.schedule import Schedule  # noqa: E402
from judge import schedule_check  # noqa: E402
from judge.ai import rows as ai_rows  # noqa: E402

TODAY = datetime.date(2026, 10, 27)
CODES = {'和歌山': '55', '大宮': '25'}
# 和歌山 10/26 初日の2日目（1R 8:30 … 7R 10:35）と3日目。大宮の同じ日に、同じ時刻のレースが2つある形（引けない）
LINES = [f'55,20261026,2,{r:02d},{t},7' for r, t in enumerate(['0830', '0850', '0911', '0932', '0953', '1014', '1035'], 1)]
LINES += [f'55,20261026,3,{r:02d},{t},7' for r, t in enumerate(['0840', '0900', '0920', '0940', '1000', '1020', '1040'], 1)]
LINES += ['25,20261027,1,01,1045,7', '25,20261027,1,02,1045,7', '25,20261027,1,03,1112,9']


def sched(tmp: 'Path') -> Schedule:
    """試験の予定表を書いて読む"""
    p = tmp / '予定表_DB書き出し.csv'
    p.write_text('\n'.join(['kplacecd,ksdate,rdayno,rno,rhtime,rsno'] + LINES) + '\n', encoding='utf-8')
    return Schedule(str(p))


def page(pg: str, R: str, why: str, st: 'int | None', place: str = '和歌山', md: str = '10/27', n: int = 7, weak: str = '') -> 'list[dict[str, Any]]':
    """照合の後半1の後のページの行の身代わり（n人）"""
    return [dict(元ファイル='w.pdf', ページ=pg, 場=place, 日付=md, R=R, 理由=why, 車番=str(c), _stime=st, _weakR=weak, **{'R番号の決め方': ''}) for c in range(1, n + 1)]


ONE = 'R番号の確認待ち(手がかり1つ)'
ONE12 = 'R番号の確認待ち(1か2)'


def test_read_and_lookup(tmp_path: 'Path') -> None:
    """レースの日＝初日＋何日目−1 で引く。同じ時刻のレースが2つ・その時刻が無い・その日が無いときは引けない（訳を返す）。見出しの行は読み飛ばす"""
    s = sched(tmp_path)
    assert s.state == 'loaded' and s.counts == dict(行=17, 使った行=17, 読めない行=0)
    assert s.race_at('55', datetime.date(2026, 10, 27), 10 * 60 + 35) == ((7, 2, 7), '')
    assert s.race_at('55', datetime.date(2026, 10, 28), 10 * 60 + 40) == ((7, 3, 7), '')
    assert s.race_at('25', datetime.date(2026, 10, 27), 10 * 60 + 45)[0] is None
    assert s.race_at('55', datetime.date(2026, 10, 27), 10 * 60 + 36) == (None, 'その発走時刻のレースが予定表に無い')
    assert s.race_at('55', datetime.date(2026, 10, 29), 10 * 60 + 35) == (None, 'その場・その日のレースが予定表に無い')
    assert Schedule(str(tmp_path / '無い.csv')).state == 'missing' and Schedule('').state == 'off'


def test_wakayama_pages_decided(tmp_path: 'Path') -> None:
    """和歌山の4ページ（1R・2R は「1か2」、6R・7R は手がかり1つの確かめ待ち）は、紙の発走時刻の予定表のレースと機械の読みが同じなので決まる"""
    rows = page('p01', '1', ONE12, 8 * 60 + 30) + page('p02', '2', ONE12, 8 * 60 + 50) + page('p03', '6', ONE, 10 * 60 + 14) + page('p04', '7', ONE, 10 * 60 + 35)
    n, notes = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert n['決めたページ'] == 4 and n['決めた人数'] == 28
    assert all(r['理由'] == '' and r['R番号の決め方'] == schedule_check.SCHEDULE_HOW and r['_ms'] == r['R'] for r in rows)
    assert notes[('w.pdf', 'p04')] == ('正常', 'p04・7R：紙の見出しの読みと、紙の発走時刻（和歌山 10/27 発走10時35分）の DB の予定表のレースが同じ 7R なので決めた → 7人')


def test_mismatch_goes_to_ai(tmp_path: 'Path') -> None:
    """機械の読み 1（7R の頭の読み違いなど）と予定表の 7 が食い違えば決めず、確かめ待ちのまま AI に回し、予定表の R を控える"""
    rows = page('p04', '1', ONE12, 10 * 60 + 35)
    n, notes = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert n['食い違ったページ'] == 1 and all(r['R'] == '1' and ONE12 in r['理由'] and r['_ms'] == '7' for r in rows)
    assert notes[('w.pdf', 'p04')][0] == '注意' and '紙の発走時刻（和歌山 10/27 発走10時35分）は DB の予定表では7R、紙の見出しの読みは1R で食い違う' in notes[('w.pdf', 'p04')][1]


def test_not_checked_with_reason(tmp_path: 'Path') -> None:
    """引けないページは何も変えず、確かめなかった訳を1行ずつ記録に出す：同じ時刻のレースが2つ・車立てが合わない・発走時刻が読めない・予定表が無い"""
    s = sched(tmp_path)
    two = page('p01', '1', ONE12, 10 * 60 + 45, place='大宮')
    cars = page('p02', '3', ONE, 11 * 60 + 12, place='大宮')
    nost = page('p03', '7', ONE, None)
    rows = two + cars + nost
    n, notes = schedule_check.run(rows, s, CODES, TODAY)
    assert n['確かめなかったページ'] == 3 and n['決めたページ'] == 0
    assert all(ONE12 in r['理由'] or ONE in r['理由'] for r in rows) and not any(r.get('_ms') for r in rows)
    assert '予定表に2つ以上' in notes[('w.pdf', 'p01')][1] and '車立て9車とページの選手7人が合わない' in notes[('w.pdf', 'p02')][1]
    assert '紙の発走時刻が読めない' in notes[('w.pdf', 'p03')][1]
    rows = page('p04', '7', ONE, 10 * 60 + 35)
    n, notes = schedule_check.run(rows, Schedule(str(tmp_path / '無い.csv')), CODES, TODAY)
    assert rows[0]['R'] == '7' and ONE in rows[0]['理由'] and notes == {} and n['照らしたページ'] == 0  # 無いことは起動の1行で知らせる


def test_weak_read_page_decided(tmp_path: 'Path') -> None:
    """「Rの左を読み直し」だけ（弱い手がかり）で R が空のページも、その読みと予定表が同じなら決まる。決まっていたページ・割れたページは触らない"""
    rows = page('p03', '6', '', 10 * 60 + 14) + page('p04', '', 'R番号が読めない', 10 * 60 + 35, weak='7') + page('p06', '', 'R番号の手がかりが食い違う(7,1)', 10 * 60 + 35)
    n, _ = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert n['決めたページ'] == 1 and n['照らしたページ'] == 1
    assert all(r['R'] == '7' and r['理由'] == '' for r in rows if r['ページ'] == 'p04')
    assert all(r['R'] == '' for r in rows if r['ページ'] == 'p06')


def test_ai_answer_checked_against_schedule() -> None:
    """AI の後も予定表と照らす：機械の読みと AI が同じ 1 でも、予定表の R が 7 なら決めずに人へ。予定表の R と同じなら今までどおり決まる"""
    png = b'x'
    cache = {'R:' + hashlib.sha1(png).hexdigest(): {'数字': '1'}}
    for ms, want in (('7', ''), ('1', '1')):
        rows = page('p01', '1', ONE12, 10 * 60 + 35)
        pend = {('w.pdf', 'p01', '1'): [dict(rbox=[0, 0, 1, 1], ms=ms), list(range(7)), ONE12]}
        notes: list[Any] = []
        ai_rows._apply_race_numbers(rows, pend, {('w.pdf', 'p01', '1'): png}, cache, notes.append, types.SimpleNamespace(race_logged={}), {})  # pyright: ignore[reportArgumentType]  PDF1本の入れ物の身代わり
        assert all(r['R'] == want for r in rows)
        if not want:
            assert all('R番号がAIと予定表で食い違う(AI1/予定表7)' in r['理由'] for r in rows)


def test_schedule_read_checked_against_order(tmp_path: 'Path') -> None:
    """予定表と機械の読みが同じでも、同じ送りのほかのページと R が重なる・前後の並びに入らないページは決めない（R の読み違いと発走時刻の読み違いが
    同じ別のレースにそろう形。崩した紙の乱数で、この照らしの無い版は後だけの誤確定が出た。2026-10-26）。AI の確かめに回す"""
    s = sched(tmp_path)
    # 5R・7R（1つ目の 7R は読み違い：正しくは 6R で、発走時刻も 10:35 と読み違えた）・7R
    rows = page('p01', '5', '', 9 * 60 + 53) + page('p02', '7', ONE, 10 * 60 + 35) + page('p03', '7', '', 10 * 60 + 35)
    n, notes = schedule_check.run(rows, s, CODES, TODAY)
    assert n['並びと合わないページ'] == 1 and all(ONE in r['理由'] and r['R番号の決め方'] == '' for r in rows if r['ページ'] == 'p02')
    assert '同じ FAX の p03 も7R' in notes[('w.pdf', 'p02')][1]
    # 1R・7R（確かめ待ち）・3R：7 が 1 と 3 の間に入らない
    rows = page('p01', '1', '', 8 * 60 + 30) + page('p02', '7', ONE, 10 * 60 + 35) + page('p03', '3', '', 9 * 60 + 11)
    n, notes = schedule_check.run(rows, s, CODES, TODAY)
    assert n['並びと合わないページ'] == 1 and 'すぐ前・すぐ後の R の決まったページ（p01 1R・p03 3R）と続き番号にならない' in notes[('w.pdf', 'p02')][1]


def test_startup_line_says_freshness(tmp_path: 'Path') -> None:
    """起動の1行：読めた予定表のいちばん新しいレースの日とファイルの更新日時を出し、今日のレースが入っていなければ注意（書き出しが古い）。無いときは無いと置き場・作り方"""
    from watch import mediation_log

    got: list[tuple[str, dict[str, Any]]] = []
    rec = types.SimpleNamespace(log=lambda m, **k: got.append((m, k)))
    s = sched(tmp_path)
    mediation_log.schedule_loaded(rec, s)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    old = datetime.date.today() > datetime.date(2026, 10, 28)
    assert 'いちばん新しいレースの日 10/28' in got[0][0] and got[0][1]['区分'] == ('注意' if old else '正常') and ('書き出しが古い' in got[0][0]) == old
    s.newest = datetime.date.today()
    mediation_log.schedule_loaded(rec, s)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    assert got[1][1]['区分'] == '正常' and '書き出しが古い' not in got[1][0]
    mediation_log.schedule_loaded(rec, Schedule(str(tmp_path / '無い.csv')))  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    assert got[2][0].startswith('DB の予定表が無いので、R番号を予定表で確かめずに続ける') and got[2][1]['ev'] == 'schedule_missing' and got[2][1]['区分'] == '注意'


def test_schedule_reloaded_when_file_replaced(tmp_path: 'Path') -> None:
    """DB の予定表のファイルが置き換わったら、見張りの頭（watch/base/roster_daily.py の tick）で読み直し、新しい表で引ける。置き換わっていなければ読まない（2026-10-26）。
    毎朝の名簿づくりがバックアップから作り直すので、起動のときに1回読むだけでは、その日の紙に新しい予定表が効かなかった"""
    from watch import mediation_log

    got: list[tuple[str, dict[str, Any]]] = []
    rec = types.SimpleNamespace(log=lambda m, **k: got.append((m, k)))
    p = tmp_path / '予定表_DB書き出し.csv'
    judge = types.SimpleNamespace(schedule=Schedule(str(p)))  # 起動のときはまだ無い
    assert judge.schedule.state == 'missing'
    mediation_log.schedule_reload_if_changed(rec, judge)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    assert got == []
    s = sched(tmp_path)  # 名簿づくりが書いた
    mediation_log.schedule_reload_if_changed(rec, judge)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    assert judge.schedule.state == 'loaded' and judge.schedule.race_at('55', datetime.date(2026, 10, 27), 10 * 60 + 35)[0] == (7, 2, 7)
    assert got[0][1]['ev'] == 'schedule_reload' and '17レース' in got[0][0]
    mediation_log.schedule_reload_if_changed(rec, judge)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり（置き換わっていない）
    assert len(got) == 1
    p.write_text('55,20261027,1,01,0900,7\n', encoding='utf-8')
    os.utime(p, (s.tried + 60, s.tried + 60))
    mediation_log.schedule_reload_if_changed(rec, judge)  # pyright: ignore[reportArgumentType]  記録の部品の身代わり
    assert judge.schedule.race_at('55', datetime.date(2026, 10, 27), 9 * 60)[0] == (1, 1, 7) and len(got) == 2


def test_no_machine_read_page_is_logged_not_decided(tmp_path: 'Path') -> None:
    """機械の読みが無いページは、発走時刻が読めていても決めず、照らさなかったことを記録に出す（2026-10-31 黙って飛ばしていた）。数は数えない"""
    rows = page('p02', '', 'R番号が読めない', 10 * 60 + 35)
    n, notes = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert {r['R'] for r in rows} == {''} and {r['理由'] for r in rows} == {'R番号が読めない'}
    assert n['照らしたページ'] == 0 and n['確かめなかったページ'] == 0
    assert notes[('w.pdf', 'p02')][0] == '注意' and '照らさなかった' in notes[('w.pdf', 'p02')][1]


def test_out_of_range_split_only_keeps_schedule_number(tmp_path: 'Path') -> None:
    """1〜12 の外の読みの確かめ待ちのページ：R は決めず、AI と比べる予定表の R だけを行に控える。普通の割れのページは照らさない"""
    why = 'R番号の手がかりが食い違う(7,0);R番号の確認待ち(割れ)'
    rows = page('p02', '', why, 10 * 60 + 35)
    for r in rows:
        r['_split'] = ['7', '0', '']
    _, notes = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert {r['_ms'] for r in rows} == {'7'} and {r['R'] for r in rows} == {''} and {r['理由'] for r in rows} == {why}
    assert 'AI の答えと比べる' in notes[('w.pdf', 'p02')][1]
    plain = page('p02', '', 'R番号の手がかりが食い違う(7,5);R番号の確認待ち(割れ)', 10 * 60 + 35)
    for r in plain:
        r['_split'] = ['5', '7', '']
    schedule_check.run(plain, sched(tmp_path), CODES, TODAY)
    assert not any('_ms' in r for r in plain)


def test_out_of_range_split_time_not_in_schedule(tmp_path: 'Path') -> None:
    """1〜12 の外の読みのページ：その日の予定表に紙の時刻のレースが無ければ印を付けて注意を出す。その日の予定表が無いページには付けない。普通の割れのページにも付けない"""
    why = 'R番号の手がかりが食い違う(7,0);R番号の確認待ち(割れ)'
    rows = page('p02', '', why, 10 * 60 + 36)
    for r in rows:
        r['_split'] = ['7', '0', '']
    _, notes = schedule_check.run(rows, sched(tmp_path), CODES, TODAY)
    assert {r['_ms'] for r in rows} == {schedule_check.MS_NO_TIME} and {r['R'] for r in rows} == {''}
    assert notes[('w.pdf', 'p02')][0] == '注意' and '人へ' in notes[('w.pdf', 'p02')][1]
    other_day = page('p02', '', why, 10 * 60 + 35, md='10/29')
    for r in other_day:
        r['_split'] = ['7', '0', '']
    schedule_check.run(other_day, sched(tmp_path), CODES, TODAY)
    assert not any('_ms' in r for r in other_day)
    plain = page('p02', '', 'R番号の手がかりが食い違う(5,7);R番号の確認待ち(割れ)', 10 * 60 + 36)
    for r in plain:
        r['_split'] = ['5', '7', '']
    schedule_check.run(plain, sched(tmp_path), CODES, TODAY)
    assert not any('_ms' in r for r in plain)

