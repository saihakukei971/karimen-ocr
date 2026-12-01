"""見張りの例外の受け止め（2026-10-19 try/except をなくした）で、前は黙っていた所・理由や道筋を書いていなかった所が、記録に出ることの試験。
・一覧を取った後に消えたPDF、結果の CSV をやり直しで置けたとき、置き直しでも置けなかった回数、確かめ読みの控え・行の場所の控えが読めないとき
・受け止めた後の記録の中で別の例外が起きても、道筋に最初の失敗がつながる（chained）
部品はどれも身代わり（読み取り・照合・AI は動かさない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from test_watch_checks import Said, make_cfg  # noqa: E402
from test_process_fixes import _proc, _pdf, _Judge, ROW  # noqa: E402
from watch import intake, page_log, process_pdf  # noqa: E402


def _intake(tmp_path: Path, rec: Any = None, process: Any = None) -> tuple[intake.Intake, Any]:
    """身代わりの台帳と記録で Intake を作り、(Intake, 記録) を返す"""
    rec = rec or Said()
    rec.sep = lambda: None
    led = types.SimpleNamespace(load=lambda: [], add=lambda **kw: None)
    return intake.Intake(make_cfg(tmp_path), led, process, rec), rec  # type: ignore[arg-type]


def test_gone_after_list_is_logged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """一覧を取った後、大きさを調べる前に消えたPDFを「注意」（vanished_after_list）で、理由と道筋を付けて出し、候補には入れないことを確かめる"""
    it, rec = _intake(tmp_path)
    os.makedirs(it.cfg.in_dir, exist_ok=True)
    p = os.path.join(it.cfg.in_dir, 'a.pdf')
    open(p, 'wb').close()

    def gone(path: str) -> Any:
        """大きさを調べる前に消えたことにする"""
        raise FileNotFoundError(2, '消えた', path)

    monkeypatch.setattr(intake, 'os', types.SimpleNamespace(path=os.path, stat=gone))
    assert it._new_files() == []
    msg, kubun, _, kw = rec.one('vanished_after_list')
    assert kubun == '注意' and 'a.pdf' == kw['対象'] and 'FileNotFoundError' in msg and 'FileNotFoundError' in kw['trace']


def test_gone_after_list_of_waiting_pdf_is_vanished(tmp_path: Path) -> None:
    """前の回から待っているPDFなら「読む前に消えた」（vanished）として理由付きで出し、待ちの一覧から外すことを確かめる"""
    it, rec = _intake(tmp_path)
    it.pending['/x/a.pdf'] = 1
    it._gone_after_list('/x/a.pdf', FileNotFoundError(2, '消えた'))
    msg, kubun, _, kw = rec.one('vanished')
    assert kubun == '注意' and '理由: FileNotFoundError' in msg and kw['trace'] and '/x/a.pdf' not in it.pending


def test_failed_record_error_keeps_first_failure(tmp_path: Path) -> None:
    """読み取りの失敗を記録に書く途中で別の例外が起きても、その例外の道筋に読み取りの失敗がつながる（chained）ことを確かめる"""

    class Broken(Said):
        """読み取りの失敗の記録だけ書けない記録の身代わり"""

        def log(self, msg: object, 区分: str = '正常', ev: str = '', **kw: Any) -> None:
            """read_fail のときだけ書けない"""
            if ev == 'read_fail':
                raise OSError('記録に書けない')
            super().log(msg, 区分, ev, **kw)

    def boom(p: str, h: str) -> dict[str, Any]:
        """読み取りが失敗する身代わり"""
        raise ValueError('読みのわざと')

    it, _ = _intake(tmp_path, Broken(), boom)
    with pytest.raises(OSError) as got:
        it._read('/x/a.pdf', 10, ('/x/a.pdf', 10, 0), 'h' * 64)
    assert isinstance(got.value.__context__, ValueError)


def test_result_placed_after_retry_is_logged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """結果の CSV が2回置けず3回目で置けたとき、「注意」（result_retried）で回数と理由を出し、result_busy は出さないことを確かめる"""
    pdf, h = _pdf(tmp_path)
    monkeypatch.setattr(process_pdf, 'RESULT_WRITE_WAIT_SEC', 0.0)
    real = process_pdf.write_csv
    n = {'tries': 0}

    def twice(src: str, out: str) -> None:
        """2回目までは置けない置き方の身代わり"""
        n['tries'] += 1
        if n['tries'] <= 2:
            raise PermissionError(13, 'ほかのソフトが使用中', out)
        real(src, out)

    monkeypatch.setattr(process_pdf, 'write_csv', twice)
    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))())
    proc.process(pdf, h)
    msg, kubun, _, kw = rec.one('result_retried')
    assert kubun == '注意' and '2回失敗' in msg and kw['tries'] == 2 and 'PermissionError' in kw['trace']
    assert 'result_busy' not in rec.evs() and os.path.exists(os.path.join(cfg.out_dir, '仮メン.csv'))


def test_pending_failures_counted_then_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """置き直しでも置けなかった回は毎回は出さず数え、置けたときの result_placed_later に回数と最後の理由を足すことを確かめる"""
    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(fail_detail={}))())
    src = tmp_path / 'src.csv'
    src.write_text('a\n', encoding='utf-8')
    out = os.path.join(cfg.out_dir, 'a.csv')
    proc.pending_out[out] = str(src)
    busy = {'on': True}
    real = process_pdf.write_csv

    def locked(s: str, o: str) -> None:
        """開いている間は置けない身代わり"""
        if busy['on']:
            raise PermissionError(13, 'ほかのソフトが使用中', o)
        real(s, o)

    monkeypatch.setattr(process_pdf, 'write_csv', locked)
    proc.retry_pending()
    proc.retry_pending()
    assert rec.lines == [] and proc.pending_fails[out][0] == 2
    busy['on'] = False
    proc.retry_pending()
    msg, kubun, _, _ = rec.one('result_placed_later')
    assert kubun == '正常' and '置き直しで2回置けなかった' in msg and 'PermissionError' in msg and proc.pending_fails == {}


def test_pending_gone_reports_count(tmp_path: Path) -> None:
    """置き直す元が無くなってやめたときも、それまでに置けなかった回数を書くことを確かめる"""
    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(fail_detail={}))())
    out = os.path.join(cfg.out_dir, 'a.csv')
    proc.pending_out[out] = str(tmp_path / '無い.csv')
    proc.pending_fails[out] = (3, 'PermissionError: 使用中')
    proc.retry_pending()
    assert '置き直しで3回置けなかった' in rec.one('result_pending_gone')[0] and proc.pending_fails == {}


def test_unreadable_controls_are_logged_with_trace(tmp_path: Path) -> None:
    """確かめ読みの控え（p01.json）と行の場所の控えが読めないとき、ページの行は前の文のまま、別に「注意」（race_note_bad・note_bad）を理由と道筋付きで出すことを確かめる"""
    rec = Said()
    page_log.page_report(rec, 1, 2, 'p01', [ROW], str(tmp_path), 1.0, None, {})  # type: ignore[arg-type]
    assert '確かめ読みの控えが読めない: FileNotFoundError' in rec.one('page')[0]
    msg, kubun, _, kw = rec.one('race_note_bad')
    assert kubun == '注意' and 'p01.json' in msg and 'FileNotFoundError' in kw['trace']
    msg2, kubun2, _, kw2 = rec.one('note_bad')
    assert kubun2 == '注意' and 'result.csv.rows.json' in msg2 and 'FileNotFoundError' in kw2['trace']


def test_unopened_count_reported_when_read(tmp_path: Path) -> None:
    """開けなかったPDFは「開けない」を同じ状態につき1回だけ出し、回数は毎回数え、開けて読み始めた行に「前に n回・m分開けなかった（最後の理由）」を足すことを確かめる"""

    def boom(p: str, h: str) -> dict[str, Any]:
        """読み取りの身代わり（読み始めの行だけ見たいので失敗させる）"""
        raise ValueError('読みのわざと')

    it, rec = _intake(tmp_path, process=boom)
    k = ('/x/a.pdf', 10, 0)
    for _ in range(2):
        it._cannot_open('/x/a.pdf', k, PermissionError(13, 'ほかのソフトが使用中'))
    assert rec.evs() == ['pdf_unreadable'] and it.unopened['/x/a.pdf'][1] == 2
    it._read('/x/a.pdf', 10, k, 'h' * 64)
    msg = rec.one('read_start')[0]
    assert '前に2回・' in msg and '分開けなかった（最後の理由: PermissionError' in msg and '/x/a.pdf' not in it.unopened


def test_unopened_then_gone_is_vanished(tmp_path: Path) -> None:
    """開けないまま消えたPDFを、次の回に「読む前に消えた」で、開けなかった回数を付けて出すことを確かめる（前は黙っていた）"""
    it, rec = _intake(tmp_path)
    os.makedirs(it.cfg.in_dir, exist_ok=True)
    gone = os.path.join(it.cfg.in_dir, 'a.pdf')
    it._cannot_open(gone, (gone, 10, 0), PermissionError(13, 'ほかのソフトが使用中'))
    assert it._new_files() == []
    msg, kubun, _, _ = rec.one('vanished')
    assert kubun == '注意' and '前に1回・' in msg and it.unopened == {}


def test_note_bad_total_counts_pages(tmp_path: Path) -> None:
    """行の場所の控えが読めないページが続いても、詳しい行は最初のページだけ出し、PDF の終わりに読めなかったページの数を1行出すことを確かめる"""
    rec = Said()
    seen: dict[str, Any] = {}
    for k, name in enumerate(('p01', 'p02', 'p03'), 1):
        page_log.page_report(rec, k, 3, name, [dict(ROW, ページ=name)], str(tmp_path), 1.0, None, seen)  # type: ignore[arg-type]
    page_log.note_bad_total(rec, seen, 3)  # type: ignore[arg-type]
    assert rec.evs().count('note_bad') == 1
    msg, kubun, _, kw = rec.one('note_bad_total')
    assert kubun == '注意' and '3ページのうち3ページ' in msg and kw['pages'] == 3


def test_read_end_memory_unknown_has_reason(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """使用メモリが分からないとき、読み取り終了の行に「不明」と分からない理由（sysinfo.WHY['VmRSS']）を載せることを確かめる（2026-10-19）"""
    it, rec = _intake(tmp_path)
    monkeypatch.setattr(intake.sysinfo, 'mem_used_gb', lambda: None)
    monkeypatch.setitem(intake.sysinfo.WHY, 'VmRSS', '/proc/self/status を読めなかった: PermissionError: わざと')
    res = dict(状態='読取済', 所要秒='1.0', 要確認=0, ページ数=1, 行数=7, 確定=7, 結果ファイル='')
    it._finished('/x/a.pdf', 10, ('/x/a.pdf', 10, 0), 'h' * 64, res)
    msg, _, _, kw = rec.one('read_end')
    assert '使用メモリ 不明（分からない理由: /proc/self/status を読めなかった: PermissionError: わざと）' in msg and kw['used_gb'] == 0


def test_start_line_has_unknown_reasons(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """起動の行で、版・空きメモリが分からないとき、分からない理由（sysinfo.WHY の version・MemAvailable）を載せることを確かめる（2026-10-19）"""
    from watch import startup

    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir, exist_ok=True)
    monkeypatch.setattr(startup.sysinfo, 'version', lambda here: None)
    monkeypatch.setattr(startup.sysinfo, 'mem_avail_gb', lambda: None)
    monkeypatch.setitem(startup.sysinfo.WHY, 'version', 'git で版を聞けなかった: FileNotFoundError: git')
    monkeypatch.setitem(startup.sysinfo.WHY, 'MemAvailable', '/proc/meminfo に項目 MemAvailable が無い')
    rec = Said()
    startup.log_start(cfg, rec)  # type: ignore[arg-type]
    msg = rec.one('watch_start')[0]
    assert '版 不明（git で版を聞けなかった: FileNotFoundError: git）' in msg and '空きメモリ 不明（分からない理由: /proc/meminfo に項目 MemAvailable が無い）' in msg


def test_unread_images_go_to_page_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """読めなかった画像を、ページの記録に場所ごと1行（理由と回数）で載せ、出したら空にすることを確かめる（2026-10-19。前は画面にしか出なかった）"""
    from common import image_io

    monkeypatch.setattr(image_io, 'NOT_READ', [])
    proc, rec, _ = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(fail_detail={}))())
    gone, empty = str(tmp_path / '無い.png'), tmp_path / '空.png'
    empty.write_bytes(b'')
    assert image_io.imread(gone) is None and image_io.imread(gone) is None and image_io.imread(str(empty)) is None
    proc._image_notes('2/3')
    got = {kw['path']: (msg, kubun, kw['n'], kw['ページ']) for msg, kubun, ev, kw in rec.lines if ev == 'image_unread'}
    assert got[gone][1:] == ('注意', 2, '2/3') and 'FileNotFoundError' in got[gone][0]
    assert got[str(empty)][2] == 1 and 'ファイルが空（0バイト）' in got[str(empty)][0]
    proc._image_notes('3/3')
    assert sum(1 for x in rec.lines if x[2] == 'image_unread') == 2
