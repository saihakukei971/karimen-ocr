"""古い記録を消す処理（watch/base/log.py の Recorder.cleanup）の試験（2026-10-08）。
日付をずらした名前のファイルを置き、残す日数より前の物だけが消え、今日の分・形の違う名前・台帳などは残ることを確かめる。
2026-10-10 足した：A6 落ちたときの記録を日付の名前で開き直し、開いているファイルは消さない・毎日の名簿の時刻に開き直してから片付ける"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys
import types
import datetime

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch.base import log as wlog  # noqa: E402
from watch.base.roster_daily import RosterDaily  # noqa: E402
from test_watch_checks import make_cfg  # noqa: E402


def test_cleanup_keeps_recent_and_others(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """残す日数（7日）より前の記録だけが消え、今日・ちょうど7日前の記録と、形の違う名前・台帳などは残り、消した件数が記録に1回「正常」で出ることを確かめる"""
    today = datetime.date(2026, 10, 20)

    def d(n: int) -> str:
        """今日から n 日前の日付を、ファイル名に入る形（20261020 など）で返す"""
        return (today - datetime.timedelta(days=n)).strftime('%Y%m%d')

    names = {
        f'記録_{d(0)}.txt': True,
        f'記録_{d(0)}.jsonl': True,  # 今日：残す
        f'記録_{d(7)}.txt': True,
        f'名簿づくり_{d(7)}.txt': True,  # ちょうど7日前：残す（7日より前ではない）
        f'記録_{d(8)}.txt': False,
        f'記録_{d(8)}.jsonl': False,  # 8日前：消す
        f'名簿づくり_{d(30)}.txt': False,
        f'落ちたときの記録_{d(9)}.txt': False,
        f'記録_{d(30)}.txt.bak': True,
        f'記録_{d(30)}_控え.txt': True,  # 形の違う名前：残す
        '台帳.csv': True,
        'AI使用量.json': True,
        '生存.txt': True,
        f'結果_{d(30)}.csv': True,
    }
    for n in names:
        (tmp_path / n).write_text('x', encoding='utf-8')
    said = []
    rec = wlog.Recorder(str(tmp_path), 7)
    monkeypatch.setattr(rec, 'log', lambda msg, **k: said.append((msg, k.get('区分', '正常'))))
    gone = rec.cleanup(today)
    left = set(os.listdir(tmp_path))
    assert sorted(gone) == sorted(n for n, keep in names.items() if not keep)
    assert left == {n for n, keep in names.items() if keep}
    assert len(said) == 1 and '4件' in said[0][0] and said[0][1] == '正常'


def test_cleanup_says_nothing_when_nothing_old(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """消す物が無いときは、何も消さず、記録にも何も出さないことを確かめる"""
    today = datetime.date(2026, 10, 20)
    (tmp_path / f'記録_{today:%Y%m%d}.txt').write_text('x', encoding='utf-8')
    said = []
    rec = wlog.Recorder(str(tmp_path), 7)
    monkeypatch.setattr(rec, 'log', lambda msg, **k: said.append(msg))
    assert rec.cleanup(today) == [] and said == []


@pytest.mark.parametrize('bad', [0, -1, 1.5, '7', True, None])  # 2026-10-19 値ごとの試験に分けた（落ちたときにどの値か出る）
def test_settings_check(bad: object) -> None:
    """今の settings/logging.json は通り、残す日数が 0・負・小数・文字・真偽・空のときは「残す日数」を理由に止まることを確かめる"""
    import json

    c = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    wlog._check(c, 'x')  # 今の設定は通る
    c2 = dict(c, 残す日数=bad)
    with pytest.raises(SystemExit) as stopped:  # 2026-10-19 try/except をなくす（精髄 04 I15）。止まらなければ試験が落ちる
        wlog._check(c2, 'x')
    assert '残す日数' in str(stopped.value)


# ===== A6 落ちたときの記録


def test_a6_crash_file_reopened_by_date_and_not_cleaned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """落ちたときの記録は日付の名前で開き直し（同じ日は開き直さない）、前のファイルは閉じ、開いているファイルは古い記録の片付けで消さないことを確かめる"""
    enabled: list[str] = []
    monkeypatch.setattr(wlog.faulthandler, 'enable', lambda f: enabled.append(os.path.basename(f.name)))  # 試験の処理の落ちたときの出し先は変えない
    rec = wlog.Recorder(str(tmp_path), 7)
    monkeypatch.setattr(rec, 'log', lambda msg, **k: None)
    rec.open_crash_file(datetime.date(2026, 10, 1))
    first = rec.crash_file
    rec.open_crash_file(datetime.date(2026, 10, 1))
    rec.open_crash_file(datetime.date(2026, 10, 2))
    assert enabled == ['落ちたときの記録_20261001.txt', '落ちたときの記録_20261002.txt']
    assert first is not None and first.closed and rec.crash_file is not None and not rec.crash_file.closed
    gone = rec.cleanup(datetime.date(2026, 10, 30))  # どちらも残す日数より前。開いている 10/2 は残す
    assert gone == ['落ちたときの記録_20261001.txt'] and (tmp_path / '落ちたときの記録_20261002.txt').exists()
    rec.crash_file.close()


def test_a6_roster_time_reopens_before_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """毎日の名簿の時刻に、落ちたときの記録を開き直してから古い記録を片付けることを確かめる"""
    cfg = make_cfg(tmp_path, roster_time='00:00')
    rec = wlog.Recorder(str(tmp_path), 7)
    order: list[str] = []
    monkeypatch.setattr(rec, 'open_crash_file', lambda: order.append('開き直す'))
    monkeypatch.setattr(rec, 'cleanup', lambda: order.append('片付け'))
    monkeypatch.setattr(rec, 'log', lambda msg, **k: None)
    d = RosterDaily(cfg, rec)
    monkeypatch.setattr(d, 'start', lambda: (types.SimpleNamespace(poll=lambda: None), None))
    r = types.SimpleNamespace(changed=lambda p: False, mtime=datetime.datetime.now().timestamp(), rows=1, n_active=1)
    from test_watch_checks import NO_MED  # 照合の入口の身代わり（2026-10-22 足した。期待は変えていない）

    d.tick(r, NO_MED)  # type: ignore[arg-type]
    assert order == ['開き直す', '片付け']
