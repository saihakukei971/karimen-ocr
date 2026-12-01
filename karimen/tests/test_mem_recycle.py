"""見張りの起動し直しの試験（2026-11-04）：手が空いた回に使用メモリが目安（見張りの起動し直し_MB）を超えていたら、止める記録を出して終わり、
終了コード 75 で起動.bat が起動し直す。置けていない物が残る回は起動し直さない。起動し直しの後は、前回の止まり方を正常の行で出し、起動のときの名簿の作り直しを飛ばす。
・部品は身代わり（test_watch_fixes.py の見張りの繰り返しの試験と同じ形）。起動.bat の分かれ道は本物の cmd.exe・wsl.exe で動かす（見張りは起動しない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os
import shutil
import subprocess
import sys
import types

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from common.logsetup import stop_reasons  # noqa: E402
from watch import intake, loop, startup  # noqa: E402
from watch.base import log as sysinfo  # noqa: E402
from watch.base.ledger import Ledger  # noqa: E402
from watch.intake_health import recycle_why  # noqa: E402
from test_intake import _ledger, _setup  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402


def parts(**kw: Any) -> tuple[Any, Any, Any, Any]:
    """recycle_why に渡す4つの部品の身代わり（どれも空いている形）。kw で1つだけ忙しい形に替える"""
    ws = types.SimpleNamespace(did=False, pending={}, to_move={}, unopened={})
    ledger = types.SimpleNamespace(pending=[])
    proc = types.SimpleNamespace(pending_out={})
    daily = types.SimpleNamespace(job=None)
    for k, v in kw.items():
        obj, name = k.split('_', 1)
        setattr({'ws': ws, 'ledger': ledger, 'proc': proc, 'daily': daily}[obj], name, v)
    return ws, ledger, proc, daily


def test_recycle_only_when_idle_and_over() -> None:
    """空いていて目安を超えたときだけ起動し直し、訳の文に MB と目安が入ることを確かめる。目安以下・量が分からない・目安0（使わない）・起動してから1本も読んでいないときは起動し直さない"""
    why = recycle_why(*parts(), used_gb=2.5, limit_mb=2048, read_any=True)
    assert why == 'メモリが多いので起動し直す（2560MB・目安 2048MB）'
    assert recycle_why(*parts(), used_gb=2.0, limit_mb=2048, read_any=True) is None  # 2048MB ちょうどは超えていない
    assert recycle_why(*parts(), used_gb=None, limit_mb=2048, read_any=True) is None
    assert recycle_why(*parts(), used_gb=9.0, limit_mb=0, read_any=True) is None
    # 2026-11-04 起動してから1本も読んでいなければ、目安を超えていても起動し直さない（起動直後に目安を超える設定で起動し直しが続かないため）
    assert recycle_why(*parts(), used_gb=9.0, limit_mb=2048, read_any=False) is None


@pytest.mark.parametrize(
    'busy',
    [
        dict(ws_did=True),  # この回に読んだ
        dict(ws_pending={'/in/a.pdf': 1}),  # 書き込み途中のPDF
        dict(ws_to_move={'/in/a.pdf': 'h'}),  # 読込済へ移せていないPDF
        dict(ws_unopened={'/in/a.pdf': [0.0, 1, 'x']}),  # 開けなかったPDF
        dict(ledger_pending=[['行']]),  # 台帳に書けていない行
        dict(proc_pending_out={'/out/a.csv': '/cache/a.csv'}),  # 置けていない結果
        dict(daily_job=('名簿づくり', None)),  # 名簿の作り直しが走っている
    ],
)
def test_no_recycle_while_something_is_left(busy: dict[str, Any]) -> None:
    """置けていない物・走っている物が1つでもあれば、メモリが超えていても起動し直さないことを確かめる（条件ごと）"""
    assert recycle_why(*parts(**busy), used_gb=4.0, limit_mb=2048, read_any=True) is None


def test_prev_stop_recycle_is_normal(tmp_path: Path) -> None:
    """前回の最後の行が watch_recycle なら、起動の記録に「前回はメモリが多いので起動し直した」が正常で出て、log_start が前回の止まり方を返すことを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)
    open(os.path.join(cfg.book_dir, '生存.txt'), 'w', encoding='utf-8').write('2026-11-04 15:00:00')
    open(os.path.join(cfg.book_dir, '記録_20261104.jsonl'), 'w', encoding='ascii').write('{"ev": "watch_recycle"}\n')
    rec = Said()
    got = startup.log_start(cfg, rec)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('prev_stop')
    assert got == (sysinfo.RECYCLED, '2026-11-04 15:00:00')
    assert kubun == '正常' and msg == '前回はメモリが多いので起動し直した（最後に動いていた時刻 2026-11-04 15:00:00）' and kw['how'] == sysinfo.RECYCLED


def run_loop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mem_gb: float, last: Any, made_today: bool, busy_first: bool = False, read_first: bool = True) -> tuple[loop.Watcher, Said, list[str]]:
    """見張りの繰り返しを身代わりの部品で動かす。1回目に1本読み（read_first）、その後は何も読まない回が続き、4回目に手で止めたことにする。
    mem_gb：使用メモリ（GB）。last：log_start が返す前回の止まり方。made_today：名簿.csv が今日作った物か。busy_first：1・2回目は読込済へ移せていないPDFがある"""
    calls: list[str] = []
    rec = Said()
    rec.cleanup = lambda: []  # type: ignore[attr-defined]
    monkeypatch.setattr(loop.Recorder, 'setup', classmethod(lambda cls, *a: rec))
    for name in ('install_handlers', 'take_lock', 'check_venues', 'prepare_roster'):
        monkeypatch.setattr(loop.startup, name, lambda *a: None)
    monkeypatch.setattr(loop.startup, 'log_start', lambda *a: last)
    monkeypatch.setattr(loop.startup, 'roster_made_today', lambda p: made_today)
    proc = types.SimpleNamespace(judge=None, process=None, retry_pending=lambda: None, pending_out={}, pending_fails={})
    monkeypatch.setattr(loop.startup, 'prepare_parts', lambda *a: proc)
    monkeypatch.setattr(sysinfo, 'mem_used_gb', lambda: mem_gb)

    class Daily:
        """名簿の毎日の作り直しの身代わり：起動のときに作り直したかを残す"""

        def __init__(self, *a: Any) -> None:
            """走っていない"""
            self.job = self.sched = None

        def start(self) -> None:
            """作り直しを始めたことだけ残す（走っていない形のまま返す）"""
            calls.append('起動の名簿づくり')

        def tick(self, *a: Any) -> None:
            """何もしない"""

    class Book:
        """台帳の身代わり（書けていない行は無い）"""

        def __init__(self, *a: Any) -> None:
            """空にする"""
            self.pending: list[Any] = []
            self.fails = 0

        def flush_pending(self) -> None:
            """何もしない"""

    class Look:
        """未分類を見る処理の身代わり：1回目だけ読む（read_first）。4回目に手で止めたことにする"""

        def __init__(self, *a: Any) -> None:
            """回数を0にする"""
            self.did, self.n = False, 0
            self.pending: dict[str, Any] = {}
            self.to_move: dict[str, str] = {'/in/a.pdf': 'h'} if busy_first else {}
            self.unopened: dict[str, list[Any]] = {}

        def scan_once(self) -> None:
            """見たことを残す。1回目は読んだ形にし、3回目からは読込済へ移せた形にし、4回目は手で止める"""
            calls.append('未分類を見る')
            self.n += 1
            self.did = read_first and self.n == 1
            if self.n >= 3:
                self.to_move = {}
            if self.n == 4:
                raise KeyboardInterrupt

    monkeypatch.setattr(loop, 'RosterDaily', Daily)
    monkeypatch.setattr(loop, 'Ledger', Book)
    monkeypatch.setattr(loop, 'Intake', Look)
    monkeypatch.setattr(loop.time, 'sleep', lambda s: None)
    w = loop.Watcher(None, make_cfg(tmp_path))  # type: ignore[arg-type]
    w.run()
    return w, rec, calls


def test_loop_recycles_on_first_idle_round(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """1本読んだ後の空いた1回目にメモリが目安（既定 2048MB）を超えていれば、そこで止める記録（watch_recycle）を最後に出して終わり、recycle が立つことを確かめる（読んだ回は起動し直さない）"""
    w, rec, calls = run_loop(tmp_path, monkeypatch, mem_gb=3.0, last=None, made_today=True)
    assert w.recycle and calls == ['起動の名簿づくり', '未分類を見る', '未分類を見る']
    msg, kubun, _, _ = rec.one('watch_recycle')
    assert rec.evs()[-1] == 'watch_recycle' and kubun == '正常' and msg == '見張りを止めた（メモリが多いので起動し直す（3072MB・目安 2048MB））'


def test_loop_waits_until_left_items_are_placed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """読込済へ移せていないPDFがある間（読んだ後の空いた2回目）は起動し直さず、移せた3回目に起動し直すことを確かめる"""
    w, rec, calls = run_loop(tmp_path, monkeypatch, mem_gb=3.0, last=None, made_today=True, busy_first=True)
    assert w.recycle and calls.count('未分類を見る') == 3 and rec.evs()[-1] == 'watch_recycle'


def test_loop_keeps_running_under_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """メモリが目安以下なら起動し直さず、今までどおり手で止めるまで回り、最後の行は watch_stop のままであることを確かめる"""
    w, rec, calls = run_loop(tmp_path, monkeypatch, mem_gb=1.5, last=None, made_today=True)
    assert not w.recycle and calls.count('未分類を見る') == 4 and rec.evs()[-1] == 'watch_stop' and 'watch_recycle' not in rec.evs()


def test_loop_no_recycle_before_first_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """起動してから1本も読んでいなければ、メモリが目安を超えていても起動し直さず、手で止めるまで回ることを確かめる（2026-11-04 起動直後に目安を超える設定で起動し直しが続かないため）"""
    w, rec, calls = run_loop(tmp_path, monkeypatch, mem_gb=3.0, last=None, made_today=True, read_first=False)
    assert not w.recycle and calls.count('未分類を見る') == 4 and rec.evs()[-1] == 'watch_stop' and 'watch_recycle' not in rec.evs()


@pytest.mark.parametrize(('last', 'made_today', 'skipped'), [((sysinfo.RECYCLED, 't'), True, True), ((sysinfo.RECYCLED, 't'), False, False), (('手で止めた', 't'), True, False), (None, True, False)])
def test_roster_rebuild_skipped_only_after_recycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, last: Any, made_today: bool, skipped: bool) -> None:
    """起動のときの名簿の作り直しを飛ばすのは、前回が起動し直しで、名簿.csv が今日作った物のときだけで、そのとき記録に roster_skip が出ることを確かめる"""
    _, rec, calls = run_loop(tmp_path, monkeypatch, mem_gb=1.5, last=last, made_today=made_today)
    assert ('起動の名簿づくり' not in calls) == skipped and ('roster_skip' in rec.evs()) == skipped


def test_roster_made_today(tmp_path: Path) -> None:
    """名簿.csv が無い・前の日に作った物は False、今日作った物は True になることを確かめる"""
    p = tmp_path / '名簿.csv'
    assert not startup.roster_made_today(str(p))
    p.write_text('登録番号\n', encoding='utf-8')
    assert startup.roster_made_today(str(p))
    os.utime(p, (p.stat().st_mtime - 2 * 86400, p.stat().st_mtime - 2 * 86400))
    assert not startup.roster_made_today(str(p))


def test_exit_code_passes_stop_reasons() -> None:
    """入口の stop_reasons の中で終了コード 75 で終えても、文の SystemExit と違って 1 に替えられず 75 のまま外へ出ることを確かめる"""
    with pytest.raises(SystemExit) as e, stop_reasons():
        raise SystemExit(loop.RECYCLE_EXIT)
    assert e.value.code == 75


def test_broken_pdf_not_written_twice_after_recycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """未分類に残った壊れたPDF（終わりの印が無い）は、見張りが起動し直した後にもう一度見ても、台帳に二重に書かず「注意」（broken_again）の1行だけ出し、
    スキャンし直して大きさが変わったPDFは、今までどおり台帳に書くことを確かめる（2026-11-04 起動し直しのたびに台帳の行が増えたため）"""
    ws, evs, called = _setup(tmp_path, monkeypatch)
    b = tmp_path / 'in' / 'b.pdf'
    b.write_bytes(b'%PDF-1.4\n' + b'x' * 100)  # 終わりの印が無い
    for _ in range(3):
        ws.scan_once()
    assert _ledger(ws) == [intake.BROKEN] and evs.count('broken_pdf') == 1
    again = intake.Intake(ws.cfg, Ledger(ws.cfg.ledger_file), ws.process, ws.rec)  # 起動し直した見張り（覚えた物は空、台帳は同じ）
    for _ in range(3):
        again.scan_once()
    assert _ledger(again) == [intake.BROKEN] and evs.count('broken_pdf') == 1 and evs.count('broken_again') == 1 and called == []
    b.write_bytes(b'%PDF-1.4\n' + b'y' * 200)  # スキャンし直した（大きさが違う。まだ終わりの印は無い）
    third = intake.Intake(ws.cfg, Ledger(ws.cfg.ledger_file), ws.process, ws.rec)
    for _ in range(3):
        third.scan_once()
    assert _ledger(third) == [intake.BROKEN, intake.BROKEN] and evs.count('broken_pdf') == 2


SITE_TRY = os.environ.get('KARIMEN_SITE_BAT_DIR', '')  # 起動し直しの2行を足した起動.bat の置き場（現場の物はマージの後に入れ替える）


@pytest.mark.skipif(not (shutil.which('cmd.exe') and shutil.which('wsl.exe') and SITE_TRY), reason='Windows の cmd.exe・wsl.exe と、試す起動.bat の置き場（KARIMEN_SITE_BAT_DIR）が要る')
@pytest.mark.parametrize(('codes', 'runs', 'paused'), [('75 75 0', 3, False), ('75 1', 2, True), ('0', 1, False), ('1', 1, True)])
def test_bat_restarts_only_on_75(tmp_path: Path, codes: str, runs: int, paused: bool) -> None:
    """起動.bat の見張りを起こす行を、決めた終了コードを順に返す身代わりに替えて本物の cmd.exe で動かし、
    75 のときだけ最初に戻って起こし直し、1 のときは今までどおり pause に入り、0 のときは止まらずに閉じることを確かめる（見張りは起動しない）"""
    text = open(os.path.join(SITE_TRY, '起動.bat'), 'rb').read().decode('cp932')
    lines = text.split('\r\n')
    i = [n for n, ln in enumerate(lines) if ln.startswith('wsl.exe -e bash -lc "cd ~/ocr_prod/karimen')]
    assert len(i) == 1 and lines[i[0] - 1] == ':start' and lines[i[0] + 1] == 'if errorlevel 75 if not errorlevel 76 goto start'
    fake = tmp_path / 'fake_watcher.sh'
    count = tmp_path / 'count.txt'
    fake.write_text(f'#!/bin/bash\nn=$(cat {count} 2>/dev/null || echo 0); n=$((n+1)); echo $n > {count}\nset -- {codes}; shift $((n-1)); exit ${{1:-0}}\n', encoding='utf-8')
    fake.chmod(0o755)
    lines[i[0]] = f'wsl.exe -e {fake}'
    lines = [ln for ln in lines if 'mount -t drvfs' not in ln]  # O:\ をつなぐ行は試験では動かさない
    d = os.path.join(testcfg.get('Windowsの一時フォルダ'), 'bat_test', tmp_path.name)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, '起動_起動し直しの試験.bat')
    open(p, 'wb').write('\r\n'.join(lines).encode('cp932'))
    win = subprocess.run(['wslpath', '-w', p], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(['cmd.exe', '/c', win], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    shutil.move(d, str(tmp_path / 'bat'))  # 写しの bat は消さずに試験の場所へ移す
    out = r.stdout.decode('cp932', errors='replace')
    assert int(count.read_text().strip()) == runs
    assert ('続行するには何かキーを押してください' in out) == paused
