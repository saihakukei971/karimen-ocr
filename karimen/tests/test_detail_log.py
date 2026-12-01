"""詳しい記録（台帳フォルダの 詳しい記録_日付.log）の試験（2026-10-19 try/except をなくした所の理由と例外の道筋を、ログで切り分けられるようにする）。
・見張りの記録の用意（Recorder.setup）の後、受け止めた失敗（画像が読めない）の注意と例外の道筋、DEBUG の行が詳しい記録に入る
・人が読む記録（記録_日付.txt）には、前と同じく Recorder の行だけが入る（詳しい記録の行は混ざらない）
・設定の「詳しい記録」の細かさが loguru に無い名前なら、起動のときに理由の1行で止まる
・古い詳しい記録は、ほかの記録と同じ日数で消える
loguru の出し先を作り直すので、見張りの記録の用意は別の処理で動かす（ほかの試験の出し先に響かないように）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys
import json
import datetime
import subprocess
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch.base import log as wlog  # noqa: E402

RUN = """
import sys
from loguru import logger
from watch.base.log import Recorder
from common import image_io
rec = Recorder.setup(sys.argv[1])
rec.log('見張りを始めた', 工程='起動', 対象='')
logger.debug('部品の細かい表示')
image_io.imread(sys.argv[1] + '/無い画像.png')
logger.complete()
"""


def test_detail_log_has_reason_and_trace(tmp_path: Path) -> None:
    """受け止めた失敗（画像が読めない）の理由と例外の道筋、DEBUG の行が詳しい記録に入り、人が読む記録には入らないことを確かめる"""
    r = subprocess.run([sys.executable, '-c', RUN, str(tmp_path)], cwd=HERE, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    day = f'{datetime.date.today():%Y%m%d}'
    detail = (tmp_path / f'詳しい記録_{day}.log').read_text(encoding='utf-8-sig')
    assert '部品の細かい表示' in detail and '| DEBUG' in detail
    assert '画像が読めない' in detail and 'FileNotFoundError' in detail and 'Traceback' in detail and '無い画像.png' in detail
    human = (tmp_path / f'記録_{day}.txt').read_text(encoding='utf-8-sig')
    assert '見張りを始めた' in human and '画像が読めない' not in human and '部品の細かい表示' not in human


def test_detail_log_level_checked() -> None:
    """設定の「詳しい記録」の細かさが loguru に無い名前なら、起動のときに理由の1行で止まることを確かめる"""
    c = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    wlog._check(c, 'x')  # 今の設定は通る
    c['詳しい記録']['細かさ'] = 'こまかい'
    with pytest.raises(SystemExit, match='詳しい記録 の「細かさ」が loguru の細かさの名前でない'):
        wlog._check(c, 'x')
    del c['詳しい記録']
    with pytest.raises(SystemExit, match='項目「詳しい記録」が無い'):
        wlog._check(c, 'x')


def test_old_detail_log_is_cleaned(tmp_path: Path) -> None:
    """残す日数より前の 詳しい記録_日付.log は消え、今日の分は残ることを確かめる"""
    today = datetime.date(2026, 10, 20)
    old, new = tmp_path / '詳しい記録_20261012.log', tmp_path / '詳しい記録_20261020.log'
    old.write_text('x', encoding='utf-8')
    new.write_text('x', encoding='utf-8')
    rec = wlog.Recorder(str(tmp_path), 7)
    said: list[str] = []
    rec.log = lambda msg, **kw: said.append(str(msg))  # type: ignore[method-assign]
    assert rec.cleanup(today) == ['詳しい記録_20261012.log']
    assert not old.exists() and new.exists()
