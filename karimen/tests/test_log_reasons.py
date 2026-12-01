"""失敗の記録が、ログだけで原因を見分けられる中身になっているかの試験（2026-10-19 try/except をなくす直しで足した記録）。
・二重起動を防ぐ鍵のファイル（watch/startup.py の take_lock）：鍵をほかの見張りが持っていないのに使えない失敗は、二重起動（watch_dup）と書かず、
  鍵のファイルの場所と理由を「異常」で出す（lock_error）。終わり方（終了コード1）は二重起動と同じ
・整理番号の3人目の読み手（ocr/reread/reader.py の TessReader）：動かせない失敗は、種類だけでなく中身の文（許可が無い等）まで数える
・PDF の画像の試しの道具（python -m ocr.pdf.image）：扱えない PDF は、どこで失敗したか（道筋）まで出す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import errno
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from watch import startup  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402


def test_lock_file_error_is_not_called_duplicate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """鍵を取る所で、ほかの見張りが鍵を持っている（BlockingIOError）以外の失敗（ここでは入出力の誤り）が起きたら、
    二重起動とは書かず、鍵のファイルの場所と理由を「異常」で出して終了コード1で終わることを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)

    def broken(fd: object, op: int) -> None:
        """鍵を取る部品の身代わり：入出力の誤りで失敗する"""
        raise OSError(errno.EIO, '入出力の誤り')

    monkeypatch.setattr(startup.fcntl, 'flock', broken)
    said = Said()
    with pytest.raises(SystemExit) as e:
        startup.take_lock(cfg, said)  # pyright: ignore[reportArgumentType]  記録は身代わり（Said）
    assert e.value.code == 1
    assert 'watch_dup' not in said.evs()
    msg, kubun, _, kw = said.one('lock_error')
    assert kubun == '異常' and '.見張り中.lock' in msg and 'OSError' in msg and '入出力の誤り' in msg and '対処:' in msg
    assert kw['path'] == os.path.join(cfg.book_dir, '.見張り中.lock')


def test_tess_cannot_run_reason_has_detail(tmp_path: Path) -> None:
    """動かす許可の無い部品のとき、数える理由が「動かせない（PermissionError: [Errno 13] …）」と中身の文まで入ることを確かめる"""
    import numpy as np
    from ocr.reread import reader as reread
    from common.job import PdfJob

    p = tmp_path / 'tesseract'
    p.write_text('#!/bin/sh\necho 12\n')
    p.chmod(0o644)  # 動かす許可が無い
    t = reread.TessReader(str(p))
    assert t.digits(PdfJob(), [np.full((30, 60), 255, np.uint8)]) == ['']
    (why,) = t.fails
    assert why.startswith('動かせない（PermissionError: [Errno 13]') and str(p) in why, why


def test_image_tool_shows_where_it_failed(tmp_path: Path) -> None:
    """PDF の画像の試しの道具に無い PDF を渡すと、「扱えない」の行に続けて、どこで失敗したか（Traceback）が出て、次の PDF へ進むことを確かめる"""
    gone = str(tmp_path / '無い.pdf')
    r = subprocess.run([sys.executable, '-m', 'ocr.pdf.image', gone, gone], cwd=HERE, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    out = r.stdout + r.stderr
    assert out.count('扱えない') == 2 and out.count('Traceback (most recent call last)') == 2 and 'FileNotFoundError' in out, out[-2000:]


def test_lock_file_error_keeps_trace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """鍵のファイルの失敗（lock_error）は、詳しい記録（trace）に道筋も残すことを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)

    def broken(fd: object, op: int) -> None:
        """鍵を取る部品の身代わり：入出力の誤りで失敗する"""
        raise OSError(errno.EIO, '入出力の誤り')

    monkeypatch.setattr(startup.fcntl, 'flock', broken)
    said = Said()
    with pytest.raises(SystemExit):
        startup.take_lock(cfg, said)  # pyright: ignore[reportArgumentType]  記録は身代わり（Said）
    _, _, _, kw = said.one('lock_error')
    assert kw['trace'].startswith('Traceback (most recent call last)') and 'in take_lock' in kw['trace'] and 'OSError: [Errno 5]' in kw['trace']


@pytest.mark.skipif(os.geteuid() == 0, reason='管理者では読めない許可でも読めてしまう')
def test_venue_unreadable_says_kind_fix_and_trace(tmp_path: Path) -> None:
    """開催場マスタが読めない（OSError）とき、止める記録（venue_bad）に例外の種類・対処が入り、詳しい記録に道筋が残ることを確かめる"""
    import types

    p = tmp_path / '開催場マスタ.csv'
    p.write_text('正式名\n大宮\n', encoding='utf-8')
    p.chmod(0o000)
    said = Said()
    with pytest.raises(SystemExit) as e:
        startup.check_venues(types.SimpleNamespace(venue_master=str(p)), said)  # pyright: ignore[reportArgumentType]  設定と記録は身代わり
    p.chmod(0o644)
    assert e.value.code == 1
    msg, kubun, _, kw = said.one('venue_bad')
    assert kubun == '異常' and 'PermissionError' in msg and '対処:' in msg and str(p) in msg
    assert 'PermissionError' in kw['trace'] and 'Traceback' in kw['trace']


def test_openvino_guard_failure_keeps_trace(tmp_path: Path) -> None:
    """OpenVINO の利用状況の送信を止められない（同意のファイルの置き場がファイルで、フォルダを作れない）とき、
    理由（PROBLEM）に加えて道筋（TRACE）も残すことを確かめる（起動の記録 ovguard_fail の詳しい方に出す）"""
    (tmp_path / 'intel').write_text('フォルダではない')
    code = 'import openvino_guard as g; print(g.PROBLEM); print(g.TRACE)'
    r = subprocess.run([sys.executable, '-c', code], cwd=HERE, capture_output=True, text=True, timeout=60, env=dict(os.environ, HOME=str(tmp_path)))
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.startswith(('NotADirectoryError', 'FileExistsError')), r.stdout
    assert 'Traceback (most recent call last)' in r.stdout and 'openvino_guard.py' in r.stdout, r.stdout


def test_venue_not_utf8_says_byte_and_fix(tmp_path: Path) -> None:
    """開催場マスタが UTF-8 でない（Shift_JIS で保存した）とき、見張りを止める記録（venue_bad）に、どのファイルの頭から何バイト目が読めないかと、
    UTF-8 で保存し直す対処が入り、詳しい記録に道筋が残ることを確かめる（前は思わぬ例外として止まり、現場向けの文が出なかった）"""
    import types

    p = tmp_path / '開催場マスタ.csv'
    p.write_bytes('正式名\n大宮\n'.encode('cp932'))
    said = Said()
    with pytest.raises(SystemExit) as e:
        startup.check_venues(types.SimpleNamespace(venue_master=str(p)), said)  # pyright: ignore[reportArgumentType]  設定と記録は身代わり
    assert e.value.code == 1
    msg, kubun, _, kw = said.one('venue_bad')
    assert kubun == '異常' and 'UTF-8 で読めない（頭から1バイト目' in msg and str(p) in msg and 'UTF-8 で保存し直す' in msg, msg
    assert 'UnicodeDecodeError' in kw['trace']


def test_venue_bad_byte_counts_from_file_head(tmp_path: Path) -> None:
    """読めないバイトの位置は、ファイルの頭から数える（読む部品の区切りの中の位置ではない）ことを確かめる：1万バイトの読める字の後の1バイト"""
    from watch import venue_check

    p = tmp_path / 'x.csv'
    p.write_bytes(b'a' * 10000 + b'\x82\xa0')
    assert venue_check._bad_byte(str(p)) == 10001
    (tmp_path / 'ok.csv').write_text('大宮', encoding='utf-8')
    assert venue_check._bad_byte(str(tmp_path / 'ok.csv')) == 0


def test_tess_problem_gives_trace_when_asked(tmp_path: Path) -> None:
    """Tesseract を動かせない（動かす許可が無い）とき、tb を渡すと道筋が入り、渡さなければ前と同じく理由だけ返すことを確かめる"""
    p = tmp_path / 'tesseract'
    p.write_text('#!/bin/sh\necho 1\n')
    p.chmod(0o644)
    tb: list[str] = []
    why = startup.tess_problem(str(p), tb)
    assert why is not None and why.startswith('動かせない（PermissionError') and len(tb) == 1 and 'PermissionError' in tb[0] and 'in tess_problem' in tb[0]
    assert startup.tess_problem(str(p)) == why


def test_tess_first_trace_passed_once_per_take(tmp_path: Path) -> None:
    """読み手が例外で失敗したら最初の1件の道筋を覚え、take_tess_fails が数と一緒に受け取って tess_fail_trace に入れ、読み手の側は空にすることを確かめる。
    次の take_tess_fails で失敗が無ければ tess_fail_trace は '' に戻る（前のページの道筋を持ち越さない）"""
    import types
    import numpy as np
    from ocr.reread import reader as reread
    from common.job import PdfJob
    from judge.result import Judge

    p = tmp_path / 'tesseract'
    p.write_text('#!/bin/sh\necho 12\n')
    p.chmod(0o644)
    t = reread.TessReader(str(p))
    crops = [np.full((30, 60), v, np.uint8) for v in (255, 200)]
    assert t.digits(PdfJob(), crops) == ['', '']
    assert sum(t.fails.values()) == 2 and t.first_trace.count('Traceback (most recent call last)') == 1 and 'PermissionError' in t.first_trace
    j = types.SimpleNamespace(reader=types.SimpleNamespace(tess=t), tess_fail_trace='')
    fails = Judge.take_tess_fails(j)  # pyright: ignore[reportArgumentType]  照合の入口の身代わり
    assert list(fails.values()) == [2] and next(iter(fails)).startswith('動かせない（PermissionError: [Errno 13]'), fails
    assert 'PermissionError' in j.tess_fail_trace and t.first_trace == '' and not t.fails
    Judge.take_tess_fails(j)  # pyright: ignore[reportArgumentType]  照合の入口の身代わり
    assert j.tess_fail_trace == ''


@pytest.mark.skipif(os.geteuid() == 0, reason='管理者では読めない許可でも読めてしまう')
def test_ensure_script_unreadable_gives_reason_and_trace(tmp_path: Path) -> None:
    """一時フォルダの台本が読めない（許可が無い）とき、写し直して写した訳「読めない（PermissionError: …）」を返し、画面の注意に道筋も付けることを確かめる"""
    from loguru import logger
    from ocr import pages

    src = tmp_path / 'src.ps1'
    src.write_bytes(b'param()\r\n')
    win = tmp_path / 'win'
    win.mkdir()
    dst = win / 'render.ps1'
    dst.write_bytes(b'old')
    dst.chmod(0o000)
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    why = pages.ensure_script(str(win), str(src))
    logger.remove(hid)
    assert why.startswith('読めない（PermissionError') and dst.read_bytes() == src.read_bytes()
    w = [r for r in got if r['level'].name == 'WARNING']
    assert len(w) == 1 and '読めない（PermissionError' in w[0]['message'] and w[0]['exception'] is not None
