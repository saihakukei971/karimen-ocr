"""向きをそろえたページの画像が無いときの照合（match/page_loop.py）の試験（2026-10-13）。
・画像がメモリにもディスクにも無いページは、そのページだけ「人が打つ扱い」に回し、次のページへ進む（PDF 1本を失敗にしない）
・記録に残す理由は「向きをそろえた画像が無い」と画像の場所にする（前は OpenCV の内部の例外「!_src.empty()」がそのまま残り、何が起きたか読めなかった）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys
import json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from common.job import PdfJob  # noqa: E402
from match.page_loop import PageMatcher  # noqa: E402


def _page(d: 'Path', name: str, img: str) -> None:
    """ページの読み（JSON）を1枚置く。文字の箱は空、画像の場所だけ指定する"""
    d.mkdir(parents=True, exist_ok=True)
    (d / f'{name}.json').write_text(json.dumps(dict(items=[], page=name, pdf=str(d) + '.pdf', img=img)), encoding='utf-8')


def test_missing_image_goes_to_person_with_clear_reason(tmp_path: 'Path') -> None:
    """画像の無いページは人が打つ扱いになり、理由に「向きをそろえた画像が無い」と場所が残る"""
    d = tmp_path / 'x'
    img = str(d / 'p01_rot.png')  # 置かない
    _page(d, 'p01', img)
    pm = PageMatcher(None, None, None)  # pyright: ignore[reportArgumentType]  画像を読む前に止まるので、名簿・開催場マスタ・読み直しの部品は使わない
    rows: list = []
    unread: list = []
    pm.run(PdfJob(), [str(d)], '', rows, unread, quiet=True)
    assert rows == []
    assert len(unread) == 1 and unread[0]['ページ'] == 'p01'
    assert '向きをそろえた画像が無い' in unread[0]['失敗'] and 'p01_rot.png' in unread[0]['失敗']
    assert len(pm.errors) == 1 and pm.errors[0][2].startswith('FileNotFoundError')


def test_missing_image_does_not_stop_next_page(tmp_path: 'Path') -> None:
    """画像の無いページが2枚続いても、どちらも人が打つ扱いになり、途中で止まらない"""
    d = tmp_path / 'x'
    for n in ('p01', 'p02'):
        _page(d, n, str(d / f'{n}_rot.png'))
    pm = PageMatcher(None, None, None)  # pyright: ignore[reportArgumentType]
    unread: list = []
    pm.run(PdfJob(), [str(d)], '', [], unread, quiet=True)
    assert [u['ページ'] for u in unread] == ['p01', 'p02']
    assert all('向きをそろえた画像が無い' in u['失敗'] for u in unread)
