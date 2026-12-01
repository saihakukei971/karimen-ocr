"""読み取り（ocr）・照合の前半（match）・あっせん表の道具（assen_ocr.py）の直しの試験（2026-10-10）。（描き直しの台本・取り出せない理由・調べ物の表示）
・A5：描き直しの台本 render.ps1 を、Windows の一時フォルダに無い・中身が違うときだけ写す。写せないときは理由付きで失敗（試験の一時フォルダで。PowerShell は動かさない）
・B1：画像を直接取り出せないときの理由の全文と道筋を「注意」で出す（台帳のメモは前のまま）
・B7：調べ物の表示は環境変数なしで logger.debug を呼び、出し先の細かさ（logging.json）で出る・出ないが決まる"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any

import contextlib
import json
import os
import re
import sys
import types

import cv2
import numpy as np
import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from ocr import pages  # noqa: E402
from ocr.pdf.parse import PdfErr  # noqa: E402
from match import page_race  # noqa: E402

ENV_KEYS = ('OCR_CONF', 'OCR_ROSTER', 'OCR_MASTER', 'OCR_TESS', 'OCR_WINTMP', 'OCR_AIKEY', 'OCR_WORKDB', 'OCR_TESS_TIMEOUT')


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に loguru で出た表示を、細かさ DEBUG から全部集める（集めた物は loguru の記録の dict の一覧）"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def said(got: 'list[Any]', level: str) -> list[str]:
    """集めた表示のうち、細かさ level の本文の一覧"""
    return [r['message'] for r in got if r['level'].name == level]


# ---- A5：描き直しの台本を写す ----


def test_script_copied_when_missing(tmp_path: Path, logs: 'list[Any]') -> None:
    """一時フォルダ（まだ無い）に台本が無いときは、元を写して写した訳「無い」を返し（2026-10-19 前は True）、写したことを「注意」で出すことを確かめる"""
    src = tmp_path / 'src.ps1'
    src.write_bytes(b'param()\r\n# 1\r\n')
    win = tmp_path / 'win'
    assert pages.ensure_script(str(win), str(src)) == '無い'
    assert (win / 'render.ps1').read_bytes() == src.read_bytes()
    w = said(logs, 'WARNING')
    assert len(w) == 1 and '一時フォルダに無いので、プログラムの置き場の物を写した' in w[0] and str(win / 'render.ps1') in w[0]
    assert not (win / 'render.ps1.tmp').exists()  # 一時ファイルは置き替えで消えている


def test_script_copied_when_different(tmp_path: Path, logs: 'list[Any]') -> None:
    """一時フォルダの台本の中身が1バイトでも違う（改行だけ違う）ときは写し直し、写した訳「中身が違う」を返して（2026-10-19 前は True）、「中身が違う」と出すことを確かめる"""
    src = tmp_path / 'src.ps1'
    src.write_bytes(b'param()\r\n# 1\r\n')
    win = tmp_path / 'win'
    win.mkdir()
    (win / 'render.ps1').write_bytes(b'param()\n# 1\n')
    assert pages.ensure_script(str(win), str(src)) == '中身が違う'
    assert (win / 'render.ps1').read_bytes() == src.read_bytes()
    assert any('中身が違うので' in m for m in said(logs, 'WARNING'))


def test_script_kept_when_same(tmp_path: Path, logs: 'list[Any]') -> None:
    """同じ中身の台本がもうあるときは写さず（ファイルの時刻も変えず）'' を返し（2026-10-19 前は False）、何も出さないことを確かめる"""
    src = tmp_path / 'src.ps1'
    src.write_bytes(b'param()\r\n')
    win = tmp_path / 'win'
    win.mkdir()
    dst = win / 'render.ps1'
    dst.write_bytes(b'param()\r\n')
    os.utime(dst, (1_000_000_000, 1_000_000_000))
    assert pages.ensure_script(str(win), str(src)) == ''
    assert dst.stat().st_mtime == 1_000_000_000
    assert said(logs, 'WARNING') == []


def test_script_copy_failure_raises(tmp_path: Path) -> None:
    """写せないとき（一時フォルダに書けない・一時フォルダの場所がファイル・元が無い）は、理由と対処を付けた RuntimeError になることを確かめる"""
    src = tmp_path / 'src.ps1'
    src.write_bytes(b'param()\r\n')
    ro = tmp_path / 'ro'
    ro.mkdir()
    ro.chmod(0o500)  # 書けないフォルダ
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに書けるフォルダへ戻す
        done.callback(ro.chmod, 0o700)
        if os.access(str(ro), os.W_OK):
            pytest.skip('書けないフォルダを作れない（管理者で動いている）')
        with pytest.raises(RuntimeError, match=r'一時フォルダに無いので写そうとしたが、写せないので、PDFを画像にできません: .*PermissionError.*対処: 設定.json の「Windowsの一時フォルダ」'):
            pages.ensure_script(str(ro), str(src))
    afile = tmp_path / 'afile'
    afile.write_text('x')
    with pytest.raises(RuntimeError, match=r'写せないので'):
        pages.ensure_script(str(afile / 'sub'), str(src))
    with pytest.raises(RuntimeError, match=r'描き直しの台本の元が読めないので.*FileNotFoundError.*対処'):
        pages.ensure_script(str(tmp_path / 'win'), str(tmp_path / '無い.ps1'))


def test_script_source_is_program_copy() -> None:
    """写す元は、プログラムの置き場の karimen/render.ps1 であることを確かめる"""
    assert pages.SCRIPT_SRC == os.path.join(HERE, 'render.ps1') and os.path.isfile(pages.SCRIPT_SRC)


def fake_powershell(seen: 'dict[str, Any]', make: bool = True) -> types.SimpleNamespace:
    """PowerShell の呼び出しの身代わり（画面も PowerShell も動かさない）。呼ばれたときの引数と、そのとき台本があったかを seen に入れ、
    make=True なら -outdir に p01.png を作る"""

    def run(cmd: list[str], **kw: Any) -> types.SimpleNamespace:
        """呼ばれた引数を控え、画像を作って終了コード0を返す"""
        seen['cmd'] = cmd
        seen['script_there'] = os.path.isfile(cmd[cmd.index('-File') + 1])
        if make:
            out = cmd[cmd.index('-outdir') + 1]
            cv2.imwrite(os.path.join(out, 'p01.png'), np.full((10, 10), 255, np.uint8))
        return types.SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

    return types.SimpleNamespace(run=run)


def test_render_copies_script_before_powershell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """描き直しは、台本を写してから PowerShell を呼ぶこと・幅は前と同じ 4000・置き場は sub で変えられることを確かめる"""
    seen: dict[str, Any] = {}
    monkeypatch.setattr(pages, 'subprocess', fake_powershell(seen))
    monkeypatch.setattr(pages, 'wslpath_to_win', lambda p: p)  # 場所はそのまま渡す（wslpath を呼ばない）
    win = tmp_path / 'win'
    got = pages.render(str(win), str(tmp_path / 'x.pdf'), 'k', sub='assen')
    assert got == [str(win / 'assen' / 'k' / 'p01.png')]
    assert seen['script_there'] and (win / 'render.ps1').read_bytes() == open(pages.SCRIPT_SRC, 'rb').read()
    c = seen['cmd']
    assert c[:6] == ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(win / 'render.ps1')]
    assert c[6:] == ['-pdf', str(tmp_path / 'x.pdf'), '-outdir', str(win / 'assen' / 'k'), '-width', '4000']
    seen.clear()
    assert pages.render(str(win), str(tmp_path / 'x.pdf'), 'k', sub='assen') == got and seen == {}  # 画像がもう有れば呼ばない


def test_render_fails_before_powershell_when_copy_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """台本を写せないときは PowerShell を呼ばずに、理由付きの RuntimeError で失敗することを確かめる"""
    seen: dict[str, Any] = {}
    monkeypatch.setattr(pages, 'subprocess', fake_powershell(seen))
    monkeypatch.setattr(pages, 'SCRIPT_SRC', str(tmp_path / '無い.ps1'))
    monkeypatch.setattr(pages.ensure_script, '__defaults__', (str(tmp_path / '無い.ps1'),))
    with pytest.raises(RuntimeError, match='描き直しの台本の元が読めない'):
        pages.render(str(tmp_path / 'win'), str(tmp_path / 'x.pdf'), 'k')
    assert seen == {}


# ---- B1：直接取り出せない理由の全文と道筋 ----


def test_load_pages_logs_full_reason_and_trace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, logs: 'list[Any]') -> None:
    """画像を直接取り出せないときは、理由の全文（40字より長い）と道筋（例外の記録）を「注意」で出し、台帳のメモ（取り出し方）は前のまま頭の40字であることを確かめる"""
    why = '1ページに画像が1枚ではない（試験のために長くした理由の文。四十字を超えると前は切れていた。ここまで全部出るか）'

    def broken(path: str) -> list[Any]:
        """直接の取り出しの身代わり：いつも PdfErr を出す"""
        raise PdfErr(why)

    png = tmp_path / 'p01.png'
    cv2.imwrite(str(png), np.full((8, 6), 255, np.uint8))
    monkeypatch.setattr(pages.pdfimg, 'pages', broken)
    monkeypatch.setattr(pages, 'render', lambda win_tmp, pdf, key: [str(png)])
    pr = pages.PageReader(str(tmp_path), set())
    got, how = pr.load_pages(str(tmp_path / 'x.pdf'), 'k')
    assert [n for n, _ in got] == ['p01'] and got[0][1].shape == (8, 6)
    assert how == f'描き直し({why[:40]})'
    w = [r for r in logs if r['level'].name == 'WARNING']
    assert len(w) == 1 and why in w[0]['message'] and 'PdfErr' in w[0]['message'] and str(tmp_path / 'x.pdf') in w[0]['message']
    assert w[0]['exception'] is not None and w[0]['exception'].type is PdfErr  # 道筋（呼び出しの記録）が付いている


# ---- B7：調べ物の表示 ----


def test_no_debug_env_switches_left() -> None:
    """ocr・match のどのファイルにも、調べ物の表示を切り替える環境変数（DBG・DBGR）を読む所が残っていないことを確かめる"""
    for d in ('ocr', 'match'):
        for f in sorted(os.listdir(os.path.join(HERE, d))):
            if f.endswith('.py'):
                src = open(os.path.join(HERE, d, f), encoding='utf-8').read()
                assert not re.search(r"environ\.get\(['\"]DBGR?['\"]", src), f


def race_pc(**kw: Any) -> Any:
    """照合の2段目の試験に使うページの入れ物の身代わり（目印4つ・見出しなし・手がかりなし）。kw で項目を差し替える。
    返すのは SimpleNamespace（段の関数が読む項目だけを持つ。型の検査ではページの入れ物 PageContext の代わりとして通すため Any にする）"""
    A = [({'box': [[100, y], [300, y], [300, y + 20], [100, y + 20]], 'n': '15106 117期'}, '15106', '117') for y in (500, 600, 700, 800)]
    pc = types.SimpleNamespace(
        pdf='試験.pdf', page='p01', cand=[], head=[], A=A, pitch=100.0, ah=20.0, roster=types.SimpleNamespace(active={}), vonly=False, one12=False, one1=False, R='', weakR='', cue_box=[]
    )
    pc.split_, pc.split_hit = [], ''  # 2026-10-31 割れの候補（match/page_race.py の _date_and_flags が見る）
    pc.its, pc.top = [], 400.0  # 2026-10-27 見出しの下の箱と見出しの範囲の下の端（match/page_race.py の _dayno_below_head が見る）
    for k, v in kw.items():
        setattr(pc, k, v)
    return pc


def test_debug_called_without_env_and_level_decides(monkeypatch: pytest.MonkeyPatch, logs: 'list[Any]') -> None:
    """環境変数 DBGR が無くても R番号の手がかりの調べ物の表示（logger.debug）が呼ばれ、
    logging.json の「道具の画面」の形の出し先で、細かさ DEBUG なら出て、INFO（今の既定）なら出ないことを確かめる"""
    monkeypatch.delenv('DBG', raising=False)
    monkeypatch.delenv('DBGR', raising=False)
    tool = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))['道具の画面']
    shown: dict[str, list[str]] = {'DEBUG': [], 'INFO': []}
    ids = [logger.add(lambda m, k=k: shown[k].append(str(m)), level=k, format=tool['形式']) for k in shown]
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに足した出し先を外す
        for i in ids:
            done.callback(logger.remove, i)
        pc = race_pc(cand=[('nR', '3'), ('数字+R', '3')])
        page_race._decide_race(pc, {})
    assert pc.R == '3'
    assert any(m.startswith("Rcand 試験.pdf p01 [('nR', '3'), ('数字+R', '3')] | ") for m in said(logs, 'DEBUG'))  # 出す文は前のまま
    assert any('| DEBUG    | match.page_race:_decide_race:' in s and 'Rcand' in s for s in shown['DEBUG'])
    assert not any('Rcand' in s for s in shown['INFO'])
