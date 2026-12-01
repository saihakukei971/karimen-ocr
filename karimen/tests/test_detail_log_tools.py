"""見張り以外の入口の詳しい記録（台帳フォルダの 詳しい記録_日付.log）の試験（2026-10-19 common/logsetup.add_detail）。
・setup_tool の後に add_detail(台帳フォルダ) を呼ぶと、DEBUG の行と、受け止めた失敗（画像が読めない）の理由・例外の道筋が詳しい記録に入る。画面の出方（INFO から）は変わらない
・台帳フォルダが設定に無いときは書かず、画面にも何も出さない（一括の入口が照合の段の画面の1行目を読むため）。無い場所なら理由と対処を注意で出して続ける
・古い詳しい記録は「残す日数」より前の物だけを消し、今日の物とほかのファイルは残す
・設定.json の「台帳フォルダ」は、Settings.load で環境変数（OCR_BOOK）にも入り、別の処理の段（Settings.from_env・book_dir_from_env）にも渡る
・本物の入口：一括の入口（run.py）と画像の道具（python -m ocr.pdf.image）が、台帳フォルダの詳しい記録に書く
loguru の出し先を作り直すので、入口は別の処理で動かす（ほかの試験の出し先に響かないように）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os
import sys
import json
import datetime
import subprocess
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from common import config  # noqa: E402

DAY = f'{datetime.date.today():%Y%m%d}'

RUN = """
import sys
from loguru import logger
from common.logsetup import setup_tool, add_detail
from common import image_io
setup_tool()
ok = add_detail(sys.argv[1])
logger.info(f'足せたか {ok}')
logger.debug('部品の細かい表示')
image_io.imread(sys.argv[1] + '/無い画像.png')
logger.complete()
"""


def _run(code: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """karimen の中で、別の処理として python を動かす"""
    return subprocess.run([sys.executable, '-c', code, *args], cwd=HERE, capture_output=True, text=True, timeout=60, env=env)


def _detail(book: Path) -> str:
    """今日の詳しい記録の中身"""
    return (book / f'詳しい記録_{DAY}.log').read_text(encoding='utf-8-sig')


def test_tool_detail_has_debug_and_trace(tmp_path: Path) -> None:
    """DEBUG の行と、受け止めた失敗の理由・例外の道筋が詳しい記録に入り、画面には DEBUG の行が出ないことを確かめる"""
    r = _run(RUN, str(tmp_path))
    assert r.returncode == 0, r.stderr
    detail = _detail(tmp_path)
    assert '部品の細かい表示' in detail and '| DEBUG' in detail and '足せたか True' in detail
    assert '画像が読めない' in detail and 'FileNotFoundError' in detail and 'Traceback' in detail and '無い画像.png' in detail
    assert '足せたか True' in r.stdout and '部品の細かい表示' not in r.stdout  # 画面は前と同じ INFO から


def test_no_book_writes_nothing_and_stays_quiet(tmp_path: Path) -> None:
    """台帳フォルダが設定に無い（空）ときは、詳しい記録を書かず、画面にも足す行が無いことを確かめる"""
    r = _run(RUN, '')
    assert r.returncode == 0, r.stderr
    assert '足せたか False' in r.stdout and '台帳フォルダ' not in r.stdout
    assert not list(tmp_path.iterdir())


def test_missing_book_is_warned(tmp_path: Path) -> None:
    """無い台帳フォルダのときは、理由と対処を注意で出して続け、ファイルを作らないことを確かめる"""
    gone = tmp_path / '無いフォルダ'
    r = _run(RUN, str(gone))
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[0].endswith('足せたか False')  # 画面の標準出力の1行目は前と同じ（一括の入口が読む所。2026-10-19 注意は標準エラーへ）
    warn = f'台帳フォルダ {gone} が無いので、詳しい記録は書かずに続ける。対処: 設定.json の「台帳フォルダ」の場所を確かめる'
    assert warn in r.stderr and warn not in r.stdout
    assert not gone.exists()


def test_old_detail_logs_are_dropped(tmp_path: Path) -> None:
    """「残す日数」より前の詳しい記録だけを消し、日数の中の物・今日の物・名前の違うファイルは残すことを確かめる"""
    days = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))['残す日数']
    today = datetime.date.today()
    old = tmp_path / f'詳しい記録_{today - datetime.timedelta(days=days + 1):%Y%m%d}.log'
    keep = tmp_path / f'詳しい記録_{today - datetime.timedelta(days=days):%Y%m%d}.log'
    other = tmp_path / f'記録_{today - datetime.timedelta(days=days + 5):%Y%m%d}.txt'  # 見張りの記録は見張りが消す（ここでは触らない）
    for p in (old, keep, other):
        p.write_text('x', encoding='utf-8')
    r = _run(RUN, str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert not old.exists() and keep.exists() and other.exists()
    assert f'古い詳しい記録を消した（{days}日より前）: {old.name}' in _detail(tmp_path)


def _conf(tmp_path: Path, book: Path, **more: str) -> Path:
    """必須の項目と台帳フォルダを書いた設定.json を作る（場所の中身は読まないので、置き場の名前だけでよい。more で項目を足す）"""
    c = {
        '名簿ファイル': str(tmp_path / '名簿.csv'),
        '開催場マスタ': str(tmp_path / 'master.csv'),
        'Tesseractの場所': 'tesseract',
        'Windowsの一時フォルダ': str(tmp_path / 'tmp'),
        'AIのキーのファイル': str(tmp_path / 'key.txt'),
        '台帳フォルダ': str(book),
        **more,
    }
    p = tmp_path / '設定.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    return p


def test_settings_carry_book_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """設定.json の「台帳フォルダ」が Settings.book_dir と環境変数 OCR_BOOK に入り、環境変数から作った側にも渡ることを確かめる"""
    book = tmp_path / 'book'
    for e in list(config.NEEDED.values()) + list(config.EXTRA.values()) + list(config.SHARED.values()) + ['OCR_CONF', 'OCR_TESS_TIMEOUT']:
        monkeypatch.setenv(e, os.environ.get(e, '-'))  # 今の値を覚えさせ、試験の後に pytest が元の状態へ戻す（ほかの試験へ値を漏らさない）
        monkeypatch.delenv(e)
    s = config.Settings.load(str(_conf(tmp_path, book)))
    assert s.book_dir == str(book) and os.environ['OCR_BOOK'] == str(book)
    assert config.Settings.from_env().book_dir == str(book) and config.book_dir_from_env() == str(book)


def test_run_entry_writes_detail(tmp_path: Path) -> None:
    """一括の入口（run.py）が、設定.json の台帳フォルダに詳しい記録を書くことを確かめる（読むPDFは0本）"""
    book = tmp_path / 'book'
    book.mkdir()
    (tmp_path / 'in').mkdir()
    r = subprocess.run([sys.executable, 'run.py', '--conf', str(_conf(tmp_path, book)), str(tmp_path / 'in'), str(tmp_path / 'out')], cwd=HERE, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr + r.stdout
    detail = _detail(book)
    assert '一括の読み取りを始める' in detail and '一括の読み取りを終えた: 処理0本' in detail


def test_image_tool_writes_detail_with_trace(tmp_path: Path) -> None:
    """画像の道具（python -m ocr.pdf.image）が、環境変数の台帳フォルダの詳しい記録に、扱えないPDFの理由と例外の道筋を書くことを確かめる"""
    book = tmp_path / 'book'
    book.mkdir()
    r = subprocess.run([sys.executable, '-m', 'ocr.pdf.image', str(tmp_path / '無い.pdf')], cwd=HERE, capture_output=True, text=True, timeout=120, env=dict(os.environ, OCR_BOOK=str(book)))
    assert r.returncode == 0, r.stderr + r.stdout
    detail = _detail(book)
    assert '無い.pdf 扱えない' in detail and 'Traceback' in detail


def test_make_roster_entry_writes_detail(tmp_path: Path) -> None:
    """名簿づくり（python -m data.make_roster）が、設定.json の台帳フォルダの詳しい記録に、名簿を作れなかった理由を書くことを確かめる
    （DB の接続先だけを書いて DB 名を書かない設定で、DB にはつながずに止まる形で動かす）"""
    book = tmp_path / 'book'
    book.mkdir()
    conf = _conf(tmp_path, book, 名簿_DBの接続先='localhost')
    r = subprocess.run([sys.executable, '-m', 'data.make_roster', str(conf)], cwd=HERE, capture_output=True, text=True, timeout=120)
    assert r.returncode == 1, r.stderr + r.stdout
    assert '名簿を作れなかった（前のまま）: 設定.json に「名簿_DBの接続先」があるのに' in _detail(book)


BROKEN = """
import sys
from loguru import logger
from common.logsetup import setup_tool, add_detail
setup_tool()
ok = add_detail(sys.argv[1], sys.argv[2])
logger.info(f'足せたか {ok}・入口は続く')
"""


@pytest.mark.parametrize(
    ('change', 'why'),
    [
        (lambda c: c['詳しい記録'].pop('ファイル'), "KeyError: 'ファイル'"),
        (lambda c: c.pop('詳しい記録'), "KeyError: '詳しい記録'"),
        (lambda c: c['詳しい記録'].update(細かさ='こまかい'), 'ValueError'),
        (lambda c: c['詳しい記録'].update(文字コード='無い文字コード'), 'LookupError'),
        (lambda c: c['詳しい記録'].update(改行='x'), 'ValueError: 「改行」は'),
        (lambda c: c['詳しい記録'].update(切り替え='いつか'), 'ValueError'),
        (lambda c: c.update(残す日数=0), 'ValueError: 「残す日数」は1以上の整数（0）'),
    ],
)
def test_broken_setting_does_not_stop_entry(tmp_path: Path, change: Any, why: str) -> None:
    """詳しい記録の設定（logging.json）の項目が無い・値が違うときは、入口を止めずに、理由（例外の型と文）と対処を注意で画面に出して続け、
    詳しい記録を作らないことを確かめる（2026-10-19 レビューの直し。前は「ファイル」が無いと KeyError で入口ごと止まった）"""
    book = tmp_path / 'book'
    book.mkdir()
    c = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    change(c)
    setting = tmp_path / 'logging.json'
    setting.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
    r = _run(BROKEN, str(book), str(setting))
    assert r.returncode == 0, r.stderr + r.stdout
    assert r.stdout.splitlines()[0].endswith('足せたか False・入口は続く')  # 標準出力の1行目は前と同じ（注意は標準エラーへ）
    assert f'表示の設定 {setting} の「詳しい記録」「残す日数」が使えないので、詳しい記録は書かずに続ける: {why}' in r.stderr
    assert '対処: settings/logging.json を見張りの記録の設定と同じ形に直す' in r.stderr and '詳しい記録は書かずに続ける' not in r.stdout
    assert not list(book.iterdir())


def test_unlistable_book_is_warned_and_entry_goes_on(tmp_path: Path) -> None:
    """台帳フォルダの一覧が取れない（読む権限が無い）ときは、古い詳しい記録を消さずに、理由と対処を標準エラーの注意で出して続けることを確かめる"""
    book = tmp_path / 'book'
    book.mkdir()
    book.chmod(0o300)  # 書けて入れるが、一覧は取れない
    r = _run(RUN, str(book))
    book.chmod(0o700)
    assert r.returncode == 0, r.stderr + r.stdout
    assert f'台帳フォルダ {book} の一覧が取れないので、古い詳しい記録は消さずに続ける: PermissionError' in r.stderr
    assert '対処: 台帳フォルダを開けるか' in r.stderr and '一覧が取れない' not in r.stdout
    assert '部品の細かい表示' in _detail(book)  # 詳しい記録そのものは書けている


def test_odd_date_name_is_kept_and_warned(tmp_path: Path) -> None:
    """詳しい記録の名前の形なのに日付として読めないファイルは、消さずに残し、見張りと同じく別の注意の1行で出すことを確かめる"""
    odd = tmp_path / '詳しい記録_20261399.log'
    odd.write_text('x', encoding='utf-8')
    r = _run(RUN, str(tmp_path))
    assert r.returncode == 0, r.stderr + r.stdout
    assert odd.exists()
    assert '古い詳しい記録の名前の日付が読めないので、消さずに残した: 詳しい記録_20261399.log（' in r.stderr
    assert '対処: 手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す' in r.stderr
    assert '消せなかった' not in r.stderr


def test_stage_first_line_unchanged_when_book_missing(tmp_path: Path) -> None:
    """照合の段と同じく、詳しい記録の用意の後に結果の行を出す段で、台帳フォルダが無くても標準出力の1行目が結果の行のままであることを確かめる
    （一括の入口 run.py は、照合の段の標準出力の1行目を自分の表示に使う）"""
    stage = 'import sys\nfrom loguru import logger\nfrom common.logsetup import setup_tool, add_detail\nsetup_tool()\nadd_detail(sys.argv[1])\nlogger.info(\'全3行 確定3 -> result.csv\')\n'
    r = _run(stage, str(tmp_path / '無いフォルダ'))
    assert r.returncode == 0, r.stderr + r.stdout
    assert r.stdout.splitlines()[0].endswith('全3行 確定3 -> result.csv') and len(r.stdout.splitlines()) == 1
    assert '台帳フォルダ' in r.stderr
