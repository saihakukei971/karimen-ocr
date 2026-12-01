"""golden.py の比べ方の試験（2026-10-31 見本の .ambr との比べを外し、版どうしの比べに残る golden.py の動きだけを試す）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))  # 試験の道具（golden）
import golden


def test_jsonl_wait_sec_is_ignored(tmp_path: 'Path') -> None:
    """記録（*.jsonl）の読み取り開始の待った秒（wait_sec）は、毎回変わる値として外して比べる（2026-10-19）。ほかの項目の違いは今までどおり違いになる"""
    a, b, c = tmp_path / 'a.jsonl', tmp_path / 'b.jsonl', tmp_path / 'c.jsonl'
    a.write_text('{"ev": "read_start", "file": "x.pdf", "wait_sec": 3.0}\n', encoding='ascii')
    b.write_text('{"ev": "read_start", "file": "x.pdf", "wait_sec": 56.4}\n', encoding='ascii')
    c.write_text('{"ev": "read_start", "file": "y.pdf", "wait_sec": 3.0}\n', encoding='ascii')
    na = golden.normalize(str(a), 'book/記録_20261019.jsonl', {})
    assert na == golden.normalize(str(b), 'book/記録_20261019.jsonl', {})
    assert na != golden.normalize(str(c), 'book/記録_20261019.jsonl', {})
