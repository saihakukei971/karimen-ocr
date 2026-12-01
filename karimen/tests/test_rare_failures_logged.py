"""めったに起きない失敗の受け止め（2026-10-19 try/except をなくした所）で、足した記録が本当に出ることの試験（2026-10-20）。
・2026-10-19 の直しで記録を足したが、どの試験でも一度も通っていなかった12か所：画像にできない・版が分からない・メモリの量が分からない・
  古い記録の名前の日付が読めない／消せない・読込済へ移せない・大きさを調べる前に消えた・見張りの繰り返しの3つのエラーと待つ間に止めた・
  照合の読み直しで OpenVINO を使えない・古い詳しい記録が先に消えていた
・2026-10-20 足した記録：前に開けなかったPDFが前に読んだ同じファイルだったとき（unopened_done）・見張りを止めたときに置けていない物（stop_left）
部品はどれも身代わり（読み取り・照合・AI は動かさない）。書けないフォルダは試験の場所に作り、終わったら書けるように戻す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any

import contextlib
import datetime
import os
import subprocess
import sys
import types

import cv2
import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from common import image_io, logsetup  # noqa: E402
from watch import intake, loop  # noqa: E402
from watch.base import ledger as wledger, log as wlog  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402
from test_watch_catch_logs import _intake  # noqa: E402
from test_quiet_failures_logged import said  # noqa: E402

T = datetime.date(2026, 10, 20)


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に出た記録（DEBUG から上）を集める"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def read_only(d: 'Path', done: contextlib.ExitStack) -> None:
    """フォルダ d を書けなくし、with を出るときに書けるように戻す。書けないフォルダを作れない（管理者で動いている）ときは試験を飛ばす"""
    d.chmod(0o555)
    done.callback(d.chmod, 0o755)
    if os.access(str(d), os.W_OK):
        pytest.skip('書けないフォルダを作れない（管理者で動いている）')


# ===== 画像・版・メモリ（読み取りは続ける所）


def test_imread_decode_error_is_logged(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """画像の部品が例外（cv2.error）を出したときは、場所と例外の文を「注意」で出し、例外の道筋を付け、読めなかった一覧に入れて None を返すことを確かめる"""
    p = tmp_path / 'a.png'
    p.write_bytes(b'not an image')
    monkeypatch.setattr(image_io, 'NOT_READ', [])
    monkeypatch.setattr(image_io, 'WHY', {})

    def boom(*a: 'Any') -> 'Any':
        """画像の部品の失敗の身代わり"""
        raise cv2.error('わざとの失敗')

    monkeypatch.setattr(image_io.cv2, 'imdecode', boom)
    assert image_io.imread(str(p)) is None
    ((path, why),) = image_io.NOT_READ
    assert path == str(p) and why.startswith('画像にできない（error: ') and 'わざとの失敗' in why and image_io.WHY == dict(path=str(p), why=why)
    w = said(logs, 'WARNING', f'画像が読めない: {p}。理由: 画像にできない（error: ')
    assert len(w) == 1 and '呼んだ処理は画像なしとして続ける' in w[0]['message'] and w[0]['exception'] is not None


def test_imread_not_an_image_is_logged(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """画像の形でないファイル（部品は例外を出さず空を返す）は、「壊れている・画像の形でない」を理由に「注意」で出すことを確かめる"""
    p = tmp_path / 'b.png'
    p.write_bytes(b'not an image')
    monkeypatch.setattr(image_io, 'NOT_READ', [])
    monkeypatch.setattr(image_io, 'WHY', {})  # 試験の後に元へ戻す（ほかの試験に残さない）
    assert image_io.imread(str(p)) is None
    assert image_io.NOT_READ == [(str(p), '画像にできない（壊れている・画像の形でない）')]
    assert len(said(logs, 'WARNING', f'画像が読めない: {p}。理由: 画像にできない（壊れている・画像の形でない）')) == 1


def test_version_unknown_tells_why(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """版が分からないとき、git が版を返さない（Git の置き場でない）・git を動かせない、のどちらも理由を WHY に覚え、「注意」で出して None を返すことを確かめる"""
    monkeypatch.setattr(wlog, 'WHY', {})
    monkeypatch.setenv('GIT_CEILING_DIRECTORIES', str(tmp_path.parent))  # 試験の場所の上の Git の置き場を見に行かない
    monkeypatch.setenv('LC_ALL', 'C')  # git の文を英語のまま比べる
    assert wlog.version(str(tmp_path)) is None
    assert wlog.WHY['version'].startswith('git が版を返さなかった（終了コード ') and 'not a git repository' in wlog.WHY['version']
    assert len(said(logs, 'WARNING', f'プログラムの版が分からない（{wlog.WHY["version"]}）。記録の版は「不明」になる')) == 1

    def no_git(*a: 'Any', **k: 'Any') -> 'Any':
        """git が入っていないことにする"""
        raise FileNotFoundError(2, 'No such file or directory', 'git')

    monkeypatch.setattr(wlog.subprocess, 'run', no_git)
    assert wlog.version(str(tmp_path)) is None
    assert wlog.WHY['version'] == f"git で {tmp_path} の版を聞けなかった: FileNotFoundError: [Errno 2] No such file or directory: 'git'"
    w = said(logs, 'WARNING', '版を聞けなかった: FileNotFoundError')
    assert len(w) == 1 and w[0]['exception'] is not None


def test_meminfo_unknown_told_once(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """メモリの量が分からないとき、読めない・項目が無いのどちらも理由を WHY に覚え、項目ごとに最初の1回だけ「注意」で出すことを確かめる"""
    monkeypatch.setattr(wlog, 'WHY', {})
    monkeypatch.setattr(wlog, '_MEM_TOLD', set())
    missing = str(tmp_path / '無い')
    assert wlog._meminfo('MemAvailable', missing) is None and wlog._meminfo('MemAvailable', missing) is None
    assert wlog.WHY['MemAvailable'].startswith(f'{missing} を読めなかった: FileNotFoundError')
    w = said(logs, 'WARNING', 'メモリの量（MemAvailable）が分からない')
    assert len(w) == 1 and w[0]['exception'] is not None and '読み取りは続ける' in w[0]['message']
    f = tmp_path / 'meminfo'
    f.write_text('MemTotal: 100 kB\n', encoding='ascii')
    assert wlog._meminfo('VmRSS', str(f)) is None
    assert wlog.WHY['VmRSS'] == f'{f} に項目 VmRSS が無い'
    w2 = said(logs, 'WARNING', 'メモリの量（VmRSS）が分からない')
    assert len(w2) == 1 and w2[0]['exception'] is None


# ===== 古い記録・読込済・受付（見張りは止めない所）


def test_cleanup_odd_name_and_unremovable(tmp_path: 'Path') -> None:
    """古い記録の名前の日付が読めない物は消さずに log_cleanup_odd、消せない物は理由と道筋付きで log_cleanup_fail を、どちらも「注意」で出すことを確かめる"""
    book = tmp_path / 'book'
    book.mkdir()
    odd, old = book / '記録_20261399.txt', book / '記録_20261001.txt'
    for p in (odd, old):
        p.write_text('x', encoding='utf-8')
    rec = Said()
    r = wlog.Recorder(str(book), 7)
    r.log = rec.log  # type: ignore[method-assign]
    with contextlib.ExitStack() as done:
        read_only(book, done)
        assert r.cleanup(T) == []
    assert odd.exists() and old.exists()
    msg, kubun, _, kw = rec.one('log_cleanup_fail')
    assert kubun == '注意' and f'{old.name}（PermissionError: ' in msg and 'そのファイルを開いているソフト' in msg and 'Traceback' in kw['trace']
    msg2, kubun2, _, kw2 = rec.one('log_cleanup_odd')
    assert kubun2 == '注意' and f'消さずに残した: {odd.name}（' in msg2 and kw2['files'][0].startswith(odd.name)


def test_move_done_failure_is_logged(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """元のPDFを読込済へ移せないときは、理由・移す先・道筋を「注意」（move_fail）で出し、元のPDFと「見た」印を残して False を返すことを確かめる"""
    (tmp_path / 'in').mkdir()
    pdf = tmp_path / 'in' / 'a.pdf'
    pdf.write_bytes(b'%PDF-1.4\n%%EOF\n')
    monkeypatch.setattr(wledger, 'datetime', types.SimpleNamespace(date=types.SimpleNamespace(today=lambda: T)))  # 0時をまたいでも同じ日の読込済にする
    dd = tmp_path / 'done' / T.strftime('%Y%m%d')
    dd.mkdir(parents=True)
    seen = {(str(pdf), 15, 0): 'done'}
    rec = Said()
    with contextlib.ExitStack() as done:
        read_only(dd, done)
        assert wledger.move_done(str(pdf), 'h' * 64, str(tmp_path / 'done'), seen, rec) is False  # type: ignore[arg-type]
    assert pdf.exists() and seen == {(str(pdf), 15, 0): 'done'} and 'moved' not in rec.evs()
    msg, kubun, _, kw = rec.one('move_fail')
    assert kubun == '注意' and '理由: PermissionError' in msg and '移す先: ' in msg and kw['dst'] == str(dd / 'a.pdf') and 'Traceback' in kw['trace']


def test_gone_before_size_is_vanished(tmp_path: 'Path') -> None:
    """書き終わりを見る前（大きさを調べる前）にPDFが消えたら、「読む前に消えた」（vanished）を理由と道筋付きで出して None を返すことを確かめる"""
    it, rec = _intake(tmp_path)
    p = str(tmp_path / 'in' / 'a.pdf')  # 置いていない（消えた）
    assert it._finished_size(p, 10, (p, 10, 0)) is None
    msg, kubun, _, kw = rec.one('vanished')
    assert kubun == '注意' and '理由: FileNotFoundError' in msg and 'Traceback' in kw['trace']


def test_unopened_same_done_file_is_reported(tmp_path: 'Path') -> None:
    """前に開けなかったPDFが、前に読んだ同じファイル（読込済フォルダを使わない設定）だったときは、開けなかった回数・分・最後の理由を「正常」の1行で出して数えを外し、
    開けなかったことが無ければ今までどおり何も出さないことを確かめる"""
    rec = Said()
    led = types.SimpleNamespace(load=lambda: [], add=lambda **kw: None)
    it = intake.Intake(make_cfg(tmp_path, done_dir=''), led, None, rec)  # type: ignore[arg-type]
    p, h = '/x/a.pdf', 'h' * 64
    it.done_hash[h] = {'元のファイル': p}
    for _ in range(2):
        it._cannot_open(p, (p, 10, 0), PermissionError(13, 'ほかのソフトが使用中'))
    assert it._same_file_again(p, h, (p, 10, 1)) is True
    msg, kubun, _, kw = rec.one('unopened_done')
    assert kubun == '正常' and kw['対象'] == 'a.pdf' and '前に読んだ同じファイル' in msg
    assert '前に2回・' in msg and '分開けなかった（最後の理由: PermissionError' in msg and p not in it.unopened
    assert it._same_file_again(p, h, (p, 10, 2)) is True and rec.evs().count('unopened_done') == 1


def test_old_detail_already_gone_is_debug(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """古い詳しい記録を消す前に、ほかの処理（見張りなど）が消していたときは、DEBUG の1行だけで、消せなかった「注意」は出さないことを確かめる"""
    old = tmp_path / f'詳しい記録_{datetime.date.today() - datetime.timedelta(days=30):%Y%m%d}.log'
    old.write_text('x', encoding='utf-8')

    def gone(path: str) -> None:
        """消す前に消えていたことにする"""
        raise FileNotFoundError(2, 'No such file or directory', path)

    monkeypatch.setattr(logsetup.os, 'remove', gone)
    logsetup._drop_old_detail(str(tmp_path), 7)
    assert len(said(logs, 'DEBUG', f'古い詳しい記録 {old.name} は、ほかの処理（見張りなど）がもう消していた')) == 1
    assert [r for r in logs if r['level'].name == 'WARNING'] == []


def test_openvino_missing_keeps_reason_and_trace() -> None:
    """照合の読み直しの部品を読み込むとき OpenVINO が読めなければ、理由（DETOV_PROBLEM）と道筋（DETOV_TRACE）を残し、OpenVINO を使わない設定にすることを確かめる（別の処理で動かす）"""
    code = (
        "import sys\nsys.modules['openvino'] = None\nfrom ocr.reread import rec\nfrom loguru import logger\n"
        "logger.remove()\nlogger.add(sys.stdout, format='{message}')\n"
        "logger.info(rec.DETOV_PROBLEM)\nlogger.info(str(rec._DETOV))\nlogger.info(str('Traceback' in rec.DETOV_TRACE))\n"
    )  # 子の処理の答えも loguru で出す
    r = subprocess.run([sys.executable, '-c', code], cwd=HERE, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    problem, detov, traced = r.stdout.strip().splitlines()[-3:]
    assert problem.startswith('ModuleNotFoundError: import of openvino halted') and detov == '{}' and traced == 'True'


# ===== 見張りの繰り返し（部品は身代わり。test_watch_fixes の test_q2_loop_retries_each_round と同じ作り）


def _watch(monkeypatch: pytest.MonkeyPatch, tmp_path: 'Path', scans: 'list[BaseException | None]', **parts: 'Any') -> Said:
    """身代わりの部品で見張りを動かし、記録の身代わりを返す。scans：未分類を1回見るたびに起こす例外（None なら何も起きない。尽きたら待つ間に止める）。
    parts：tick・flush・retry（例外を起こす関数）と、残りの入れ物 pending・fails・pending_out・pending_fails・to_move・unopened"""
    rec = Said()
    rec.cleanup = lambda: []  # type: ignore[attr-defined]
    monkeypatch.setattr(loop.Recorder, 'setup', classmethod(lambda cls, *a: rec))
    for name in ('install_handlers', 'take_lock', 'log_start', 'check_venues', 'prepare_roster'):
        monkeypatch.setattr(loop.startup, name, lambda *a: None)
    proc = types.SimpleNamespace(judge=None, process=None, retry_pending=parts.get('retry', lambda: None), pending_out=parts.get('pending_out', {}), pending_fails=parts.get('pending_fails', {}))
    monkeypatch.setattr(loop.startup, 'prepare_parts', lambda *a: proc)
    daily = types.SimpleNamespace(job=None, sched=None, start=lambda: None, tick=parts.get('tick', lambda *a: None))
    monkeypatch.setattr(loop, 'RosterDaily', lambda *a: daily)
    book = types.SimpleNamespace(flush_pending=parts.get('flush', lambda: None), pending=parts.get('pending', []), fails=parts.get('fails', 0))
    monkeypatch.setattr(loop, 'Ledger', lambda *a: book)
    left = list(scans)

    def scan_once() -> None:
        """決めた例外を順に起こす"""
        e = left.pop(0) if left else None
        if e is not None:
            raise e

    ws = types.SimpleNamespace(did=False, scan_once=scan_once, to_move=parts.get('to_move', {}), unopened=parts.get('unopened', {}))
    monkeypatch.setattr(loop, 'Intake', lambda *a: ws)

    def sleep(s: float) -> None:
        """未分類を見る回が尽きたら、待つ間に手で止めたことにする"""
        if not left:
            raise KeyboardInterrupt

    monkeypatch.setattr(loop.time, 'sleep', sleep)
    loop.Watcher(None, make_cfg(tmp_path)).run()  # type: ignore[arg-type]
    return rec


def test_loop_errors_are_logged_and_stop_while_waiting(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """名簿の確かめ・置き直し・未分類を見る処理の例外を、それぞれ「異常」と理由・対処・道筋で出して続け、待つ間に止めたら「見張りを止めた」で終わることを確かめる"""

    def bad(what: str) -> 'Any':
        """what の名前で失敗する関数を返す"""

        def f(*a: 'Any') -> None:
            """わざと失敗する"""
            raise RuntimeError(f'{what}のわざと')

        return f

    rec = _watch(monkeypatch, tmp_path, [RuntimeError('見るのわざと')], tick=bad('名簿'), flush=bad('台帳'))
    assert rec.evs() == ['roster_error', 'retry_error', 'watch_error', 'watch_stop']
    for ev, text in (
        ('roster_error', '名簿の確かめでエラー（読み取りは続ける。名簿は今のまま使う）: RuntimeError: 名簿のわざと'),
        ('retry_error', '書けなかった台帳・結果の置き直しでエラー（読み取りは続ける。次の回にもう一度置き直す）: RuntimeError: 台帳のわざと'),
        ('watch_error', 'エラー: RuntimeError: 見るのわざと'),
    ):
        msg, kubun, _, kw = rec.one(ev)
        assert kubun == '異常' and text in msg and '対処: 続くときは記録_日付.jsonl の trace を開発者に渡す' in msg and 'Traceback' in kw['trace'], ev
    assert rec.one('watch_stop')[0] == '見張りを止めた（手で止めた）'


def test_stop_reports_what_is_left_before_watch_stop(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """止めるときに、書けていない台帳の行・置けていない結果の CSV・読込済へ移せていないPDF・開けなかったPDFがあれば、「注意」の1行（stop_left）を
    「見張りを止めた」の前に出し、何も残っていなければ出さないことを確かめる"""
    rec = _watch(
        monkeypatch,
        tmp_path,
        [KeyboardInterrupt()],
        pending=[{'元のファイル': '/i/a.pdf'}, {'元のファイル': '/i/b.pdf'}],
        fails=3,
        pending_out={'/o/a.csv': '/c/a/result.csv'},
        pending_fails={'/o/a.csv': (2, 'PermissionError: 使用中')},
        to_move={'/i/b.pdf': 'h' * 64},
        unopened={'/i/c.pdf': [0.0, 4, 'PermissionError: 使用中']},
    )
    assert rec.evs() == ['stop_left', 'watch_stop']
    msg, kubun, _, kw = rec.one('stop_left')
    assert kubun == '注意' and msg.startswith('見張りを止めたので、次の物は置かないまま終わる: 台帳.csv に書けていない行 2行（書けなかった回数 3回。')
    assert f'置けていない結果の CSV {wlog.winpath("/o/a.csv")}（元: {wlog.winpath("/c/a/result.csv")}。置き直しで置けなかった回数 2回・最後の理由: PermissionError: 使用中）' in msg
    assert '読込済へ移せていない元のPDF b.pdf（' in msg and '開けなかったPDF c.pdf（4回・最後の理由: PermissionError: 使用中。' in msg
    assert '対処: 結果の CSV・台帳.csv・PDF を開いているソフトを閉じてから見張りを起動し直す' in msg
    assert kw['rows'] == 2 and kw['outs'] == ['/o/a.csv'] and kw['pdfs'] == ['/i/b.pdf', '/i/c.pdf']
    assert _watch(monkeypatch, tmp_path, [KeyboardInterrupt()]).evs() == ['watch_stop']
