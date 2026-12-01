"""未分類フォルダを1回見る処理（watch/intake.py の Intake.scan_once）の試験（2026-10-09）。PDF1本の処理（process）は身代わりを渡す。
・書き終わったPDFを1本読む：身代わりの処理が1回呼ばれ、台帳に結果の行が入り、元のPDFが読込済へ移る
・終わりの印（%%EOF）が無いPDF：1回目・2回目は待ち、3回目で「壊れている」として人に回す（読まない）
・読む前に消えた：書き込み途中で待っている間に消えたPDFは、台帳に「読む前に消えた」と書く
（入れ物の名前の取り違えで PDF を1本も読めなかった不具合は、軽い試験を全部すり抜け、重い試験でしか見つからなかったため足した）
2026-10-10 足した：A4 開けないPDFはそのPDFだけ飛ばして次を読む（「注意」は1回）・Q3 1本の秒と使用メモリの「注意」
2026-10-17 足した：読み取り開始の「見つけてから n 秒」は、見張りが最初に見つけた時刻から数え、ファイルの更新日時は別に出す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import os
import sys
import csv
import datetime

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch import intake  # noqa: E402
from watch.base import ledger  # noqa: E402
from watch.base.config import WatchConfig  # noqa: E402
from watch.base.log import Recorder  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, result: dict[str, Any] | None = None) -> tuple[intake.Intake, list[Any], list[str]]:
    """未分類・台帳・読込済を tmp_path の中に作り、記録と待ちの秒と PDF1本の処理を身代わりにする。(受付, 記録の出来事, 処理を呼んだPDF) を返す"""
    for d in ('in', 'book', 'done'):
        (tmp_path / d).mkdir()
    t = str(tmp_path)
    cfg = WatchConfig(
        here=t,
        conf_path=t + '/設定.json',
        in_dir=t + '/in',
        out_dir=t + '/out',
        recv_dir=t + '/recv',
        book_dir=t + '/book',
        done_dir=t + '/done',
        cache_dir=t + '/cache',
        ledger_file=t + '/book/台帳.csv',
        interval=5.0,
        roster_file=t + '/名簿.csv',
        roster_time='05:00',
    )
    evs, called = [], []
    rec = Recorder(t + '/book')  # 記録は書かず、出来事の種類だけ数える
    monkeypatch.setattr(rec, 'log', lambda msg, **k: evs.append(k.get('ev')))
    monkeypatch.setattr(rec, 'sep', lambda: None)
    monkeypatch.setattr(intake.time, 'sleep', lambda s: None)  # 書き込み途中かを見る3秒の待ちを飛ばす

    def process(p: str, h: str) -> dict[str, Any]:
        """PDF1本の処理の身代わり：PDF（場所 p・指紋 h）の名前を called に足し、決まった結果（result、無ければ読取済の7行の結果）を返す"""
        called.append(os.path.basename(p))
        return result or dict(状態='読取済', ページ数=1, 行数=7, 確定=7, 要確認=0, 所要秒='1.0', 結果ファイル='x.csv', _first='1.0', _how='直接')

    ws = intake.Intake(cfg, ledger.Ledger(cfg.ledger_file), process, rec)  # 本物の PDF1本の処理は読み取りの部品を立ち上げるので使わない
    return ws, evs, called


def _ledger(ws: intake.Intake) -> list[str]:
    """台帳の「状態」の列を上から順に返す（台帳がまだ無ければ空）"""
    return [r['状態'] for r in csv.DictReader(open(ws.ledger.path, encoding='utf-8-sig'))] if os.path.exists(ws.ledger.path) else []


def test_reads_one_finished_pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """書き終わったPDFを1本読む：処理が1回呼ばれ、台帳に「読取済」が入り、元のPDFが読込済へ移り、次の回は何もしないことを確かめる"""
    ws, evs, called = _setup(tmp_path, monkeypatch)
    (tmp_path / 'in' / 'a.pdf').write_bytes(b'%PDF-1.4\n' + b'x' * 100 + b'\n%%EOF\n')
    ws.scan_once()
    assert called == ['a.pdf']
    assert _ledger(ws) == ['読取済']
    assert os.listdir(tmp_path / 'in') == [] and [f for _, _, fs in os.walk(tmp_path / 'done') for f in fs] == ['a.pdf']
    assert 'read_start' in evs and 'read_end' in evs and ws.did
    ws.scan_once()  # 次の回：もう未分類に無いので何もしない
    assert called == ['a.pdf']


def test_pdf_without_end_mark_goes_to_person_on_third_look(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """終わりの印（%%EOF）が無いPDFは、1回目・2回目は待ち、3回目で「壊れている」として台帳に書いて人に回し（読まず、移さない）、4回目はもう見ないことを確かめる"""
    ws, evs, called = _setup(tmp_path, monkeypatch)
    (tmp_path / 'in' / 'b.pdf').write_bytes(b'%PDF-1.4\n' + b'x' * 100)  # 終わりの印が無い
    for _ in range(3):
        ws.scan_once()
    assert evs.count('wait_eof') == 2 and evs.count('broken_pdf') == 1
    assert called == [] and _ledger(ws) == ['PDFが壊れている可能性']
    assert os.path.exists(tmp_path / 'in' / 'b.pdf')  # 読込済へは移さない（人が見る）
    ws.scan_once()  # 4回目：同じ状態のファイルはもう見ない
    assert evs.count('broken_pdf') == 1


def test_pdf_vanished_before_reading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """書き込み途中（大きさ0）として待っている間に消えたPDFは、読まずに台帳に「読む前に消えた」と書き、待ちの一覧から外すことを確かめる"""
    ws, evs, called = _setup(tmp_path, monkeypatch)
    p = tmp_path / 'in' / 'c.pdf'
    p.write_bytes(b'')  # 大きさ0：書き込み途中として待つ
    ws.scan_once()
    assert evs == ['wait_write'] and ws.pending
    p.unlink()  # 待っている間に誰かが動かした・消した
    ws.scan_once()
    assert 'vanished' in evs and called == [] and _ledger(ws) == ['読む前に消えた'] and not ws.pending


def make_intake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sec: str = '1.0', **kw: Any) -> tuple[intake.Intake, Said, list[str]]:
    """未分類・台帳・読込済を tmp_path に作り、記録は身代わり、PDF1本の処理は所要秒 sec の結果を返す身代わりにした Intake を返す"""
    (tmp_path / 'in').mkdir()
    for d in ('book', 'done'):
        (tmp_path / d).mkdir()
    cfg = make_cfg(tmp_path, **kw)
    rec = Said()
    rec.sep = lambda: None  # type: ignore[attr-defined]
    called: list[str] = []
    monkeypatch.setattr(intake.time, 'sleep', lambda s: None)

    def process(p: str, h: str) -> dict[str, Any]:
        """PDF1本の処理の身代わり（読んだPDFの名前を覚え、決まった結果を返す）"""
        called.append(os.path.basename(p))
        return dict(状態='読取済', ページ数=1, 行数=7, 確定=7, 要確認=0, 所要秒=sec, 結果ファイル='x.csv', _first='1.0', _how='直接')

    ws = intake.Intake(cfg, ledger.Ledger(cfg.ledger_file), process, rec)  # type: ignore[arg-type]
    return ws, rec, called


def pdf(path: Path, n: int) -> None:
    """終わりの印のある小さなPDFの身代わりを書く（n で大きさを変える）"""
    path.write_bytes(b'%PDF-1.4\n' + b'x' * n + b'\n%%EOF\n')


# ===== A4 開けないPDF


@pytest.mark.parametrize('where', ['has_eof', 'sha'])
def test_a4_unreadable_pdf_is_skipped_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    """開けないPDF（小さい順で先頭）があっても、その回の次のPDFを読み、「注意」は同じ状態のファイルにつき1回だけ。開けるようになったら読むことを確かめる"""
    ws, rec, called = make_intake(tmp_path, monkeypatch)
    pdf(tmp_path / 'in' / 'a.pdf', 10)  # 小さいので先に見る
    pdf(tmp_path / 'in' / 'b.pdf', 100)
    real = getattr(intake, where)
    busy = {'on': True}

    def locked(p: str) -> Any:
        """a.pdf だけ、ほかのソフトが開いている（PermissionError）ことにする"""
        if busy['on'] and p.endswith('a.pdf'):
            raise PermissionError(13, 'ほかのソフトが開いている')
        return real(p)

    monkeypatch.setattr(intake, where, locked)
    ws.scan_once()
    assert called == ['b.pdf']
    msg, kubun, _, kw = rec.one('pdf_unreadable')
    assert kubun == '注意' and 'PermissionError' in msg and '次のPDFへ進む' in msg and kw['対象'] == 'a.pdf'
    ws.scan_once()  # 同じ状態のまま：もう「注意」は出さない
    assert rec.evs().count('pdf_unreadable') == 1 and called == ['b.pdf']
    busy['on'] = False
    ws.scan_once()  # 開けるようになった：読む
    assert called == ['b.pdf', 'a.pdf']


# ===== Q3 1本の秒・使用メモリ


def test_q3_slow_pdf_warns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """PDF1本の秒が「1本の時間の注意_秒」を超えたら「注意」（秒と対処）が出て、超えなければ出ないことを確かめる"""
    ws, rec, _ = make_intake(tmp_path, monkeypatch, sec='400.0')
    pdf(tmp_path / 'in' / 'a.pdf', 10)
    ws.scan_once()
    msg, kubun, _, kw = rec.one('slow_pdf')
    assert kubun == '注意' and '400.0秒' in msg and '目安 300秒' in msg and '対処' in msg and kw['sec'] == 400.0


def test_q3_fast_pdf_says_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """目安より速いPDFでは「注意」が出ないことを確かめる"""
    ws, rec, _ = make_intake(tmp_path, monkeypatch, sec='299.9')
    pdf(tmp_path / 'in' / 'a.pdf', 10)
    ws.scan_once()
    assert 'slow_pdf' not in rec.evs() and 'read_end' in rec.evs()


def test_q3_memory_warns_once_per_crossing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """使用メモリが目安を超えた時に1回だけ「注意」が出て、超えている間は出さず、下がってまた超えたらもう1回出ることを確かめる"""
    ws, rec, _ = make_intake(tmp_path, monkeypatch)
    seq = iter([4.0, 4.2, 3.0, 4.1, None])  # GB（4.0GB＝4096MB は目安3600MBを超える）。None は分からない
    monkeypatch.setattr(intake.sysinfo, 'mem_used_gb', lambda: next(seq))
    for _ in range(5):
        ws.check_memory()
    hits = [x for x in rec.lines if x[2] == 'mem_high']
    assert len(hits) == 2 and hits[0][1] == '注意' and '4096MB' in hits[0][0] and '上限 4,500MB' in hits[0][0] and '起動し直す' in hits[0][0]


# ===== 2026-10-17 読み取り開始の時刻（取手 15:35：更新日時から数えて「608.7秒待った」と出た）


class Clock:
    """時計の身代わり（intake.time.time の代わり）。now の秒を返し、進めるときは now を足す"""

    def __init__(self, now: float) -> None:
        """始めの時刻（秒）を覚える"""
        self.now = now

    def __call__(self) -> float:
        """今の時刻（秒）を返す"""
        return self.now


def test_read_start_counts_from_first_seen_not_file_time(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """更新日時が1時間前の PDF（エクスプローラーで写した形）をすぐ読むと、「見つけてから」は0秒で、更新日時は1時間前のまま別に出ることを確かめる"""
    ws, rec, called = make_intake(tmp_path, monkeypatch)
    p = tmp_path / 'in' / 'a.pdf'
    pdf(p, 10)
    t0 = 1_800_000_000.0
    os.utime(p, (t0 - 3600, t0 - 3600))
    monkeypatch.setattr(intake.time, 'time', Clock(t0))
    ws.scan_once()
    assert called == ['a.pdf']
    msg, kubun, _, kw = rec.one('read_start')
    old = datetime.datetime.fromtimestamp(t0 - 3600).strftime('%Y-%m-%d %H:%M:%S')
    seen = datetime.datetime.fromtimestamp(t0).strftime('%Y-%m-%d %H:%M:%S')
    assert kubun == '正常' and msg.startswith(f'読み取り開始（見張りが見つけた時刻 {seen}・見つけてから 0.0秒・ファイルの更新日時 {old}・')
    assert '待った' not in msg and kw['found'] == seen and kw['placed'] == old and kw['wait_sec'] == 0.0
    assert ws.found == {}  # 読んだら外す


def test_read_start_counts_from_first_look_while_waiting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """1回目に終わりの印が無くて待ち、時計を25秒進めてから印を足して読むと、「見つけてから」は1回目に見つけた時刻から数えた25秒になることを確かめる"""
    ws, rec, called = make_intake(tmp_path, monkeypatch)
    p = tmp_path / 'in' / 'a.pdf'
    p.write_bytes(b'%PDF-1.4\n' + b'x' * 10)  # 終わりの印が無い：書き終わるのを待つ
    clock = Clock(1_800_000_000.0)
    monkeypatch.setattr(intake.time, 'time', clock)
    ws.scan_once()
    assert called == [] and 'wait_eof' in rec.evs()
    clock.now += 25
    pdf(p, 10)  # 書き終わった（終わりの印が付いた）
    ws.scan_once()
    assert called == ['a.pdf']
    msg, _, _, kw = rec.one('read_start')
    first = datetime.datetime.fromtimestamp(1_800_000_000.0).strftime('%Y-%m-%d %H:%M:%S')
    assert f'見張りが見つけた時刻 {first}・見つけてから 25.0秒・' in msg and kw['wait_sec'] == 25.0


def test_found_time_dropped_when_vanished(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """読む前に消えた PDF は、見つけた時刻の入れ物から外れる（同じ名前で入れ直したら、見つけた時刻を数え直す）ことを確かめる"""
    ws, rec, called = _setup(tmp_path, monkeypatch)
    p = tmp_path / 'in' / 'c.pdf'
    p.write_bytes(b'')  # 大きさ0：書き込み途中として待つ
    ws.scan_once()
    assert str(p) in ws.found
    p.unlink()
    ws.scan_once()
    assert ws.found == {} and called == []
