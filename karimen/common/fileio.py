"""書きかけのファイルを置かないための書き方を1か所にまとめる（2026-10-10。前は8か所で同じ手順を別々に書いていた）。"""

import contextlib
import os
from collections.abc import Iterator


@contextlib.contextmanager
def write_then_replace(path: str, tmp_suffix: str = '.tmp') -> Iterator[str]:
    """一時ファイルの場所（path に tmp_suffix を付けた物）を渡し、with を抜けたら path に置き替える"""
    tmp = path + tmp_suffix
    yield tmp
    os.replace(tmp, path)
