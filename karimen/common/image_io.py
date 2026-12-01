"""画像の読み書き（2026-10-08 構成の作り直しで分けた）。
OpenCV の cv2.imread・cv2.imwrite は、Windows では日本語を含む場所を読み書きできず、エラーにならずに失敗する（None・False を返す）。
そのため、ファイルの読み書きは numpy で行い、画像への変換だけを OpenCV に任せる形にする。Linux では、前と1バイトも同じ画像になる。
・imread：前の cv2.imread と同じく、無い・読めないときは None を返す
・imwrite：書けないときは例外で止める（前は書けなかったことに気づけなかった）"""

import os
import cv2
import numpy as np
from typing import TYPE_CHECKING
from loguru import logger
from common.catch import catch, chained

if TYPE_CHECKING:
    from collections.abc import Sequence


def imread(path: str, flags: int = cv2.IMREAD_COLOR) -> 'np.ndarray | None':
    """画像を読む。入力：場所・読み方（カラー／グレー）。出力：画像。無い・空・壊れているときは None"""
    # 2026-10-19 前は読めない・空・画像にできないときに黙って None を返していた。どの画像がなぜかを画面に出し、WHY に覚える（呼ぶ側が記録に載せるため）
    caught: list[BaseException] = []
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        buf = np.fromfile(path, np.uint8)
    if caught:
        e = caught[0]
        with chained(e):
            _not_read(path, f'ファイルが読めない（{type(e).__name__}: {e}）', e)
        return None
    if buf.size == 0:
        _not_read(path, 'ファイルが空（0バイト）')
        return None
    im = None
    with catch(cv2.error, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        im = cv2.imdecode(buf, flags)
    if im is not None:
        return im
    if caught:
        e = caught[0]
        with chained(e):
            _not_read(path, f'画像にできない（{type(e).__name__}: {e}）', e)
    else:
        _not_read(path, '画像にできない（壊れている・画像の形でない）')
    return None


WHY: dict[str, str] = {}  # 2026-10-19 最後に読めなかった画像の場所（'path'）と理由（'why'）
NOT_READ: list[tuple[str, str]] = []  # 2026-10-19 読めなかった画像の (場所, 理由)。見張りがページを読み終えるたびに take_not_read で取り出して、そのページの記録に載せる


def _not_read(path: str, why: str, e: BaseException | None = None) -> None:
    """読めなかった画像の場所と理由を WHY と NOT_READ に覚え、画面に注意で出す（例外があれば道筋も）"""
    WHY.update(path=path, why=why)
    NOT_READ.append((path, why))
    logger.opt(depth=1, exception=e).warning(f'画像が読めない: {path}。理由: {why}。呼んだ処理は画像なしとして続ける')


def take_not_read() -> dict[str, tuple[str, int]]:
    """前に取り出してから読めなかった画像を、場所 → (最後の理由, 回数) にまとめて返し、空にする（2026-10-19。同じ画像の切り抜きごとに読み直すので、場所ごとに1つにまとめる）"""
    got: dict[str, tuple[str, int]] = {}
    while NOT_READ:
        path, why = NOT_READ.pop(0)
        got[path] = (why, got.get(path, ('', 0))[1] + 1)
    return got


def imwrite(path: str, im: np.ndarray, params: 'Sequence[int]' = ()) -> None:
    """画像を書く。入力：場所（拡張子で形を決める）・画像・書き方。書けないときは例外"""
    ok, buf = cv2.imencode(os.path.splitext(path)[1] or '.png', im, list(params))
    if not ok:
        raise ValueError(f'画像にできない: {path}')
    buf.tofile(path)
