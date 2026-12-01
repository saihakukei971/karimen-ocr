"""見出しの「nR」の箱を、形を確かめてから2通りに読み直す（2026-10-17 ocr/header_race.py の _nr_reads から分けた。読み方は前のまま）。
・nr_two_reads：箱の形（上下にはみ出す線・字が無い、左に字が無い）を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の
  「nR」と読めたか。見出しの読み直し（HeaderReader.confirm_nr）と、照合の段の確かめ待ちのページ（match/page_race.py）が使う
・left_read：左に字があれば止めずに、その字まで含めた幅でもう1回読み、番号が変わらない（「12R」「11R」にならない）ことを確かめる
  （照合の段。いわき平「平 1R」の「平」で止めない）。見出しの読み直しは左の字があれば止める"""

import re
import cv2
import numpy as np
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from rapidocr import RapidOCR

from common.text import normalize_text

SECOND_H = 64  # 2回目の読みで、字のかたまりを縮める高さ（画素。ocr/header_race.py から移した。値は前のまま）


def rec_text(eng: 'RapidOCR') -> 'Callable[[np.ndarray], str]':
    """文字読みの部品 eng で、切り抜きを文字読みだけで読んで文字（NFKC でそろえた形）を返す関数を作る（照合の段の読み直しの部品用）"""

    def read(c: np.ndarray) -> str:
        r = eng(c, use_det=False, use_cls=False, use_rec=True)
        return normalize_text(r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

    return read


def nr_two_reads(read: 'Callable[[np.ndarray], str]', g: np.ndarray, w: tuple[str, float, float, float, float], left_read: bool = False) -> bool:
    """見出しの語 w=(番号, 左, 上, 右, 下) の形を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の「nR」と読めたか。
    read：切り抜き（BGR）を文字読みだけで読んで文字を返す。left_read：左の字があれば、その字まで含めた幅の読みでも同じ番号かを確かめる"""
    no, x0, y_0, x1, y_1 = w
    hb = y_1 - y_0
    H, W = g.shape
    ea, eb = int(max(0, y_0 - 0.3 * hb)), int(min(H, y_1 + 0.3 * hb))
    xa, xb = int(max(0, x0 - 1.2 * hb)), int(min(W, x1 + 0.1 * hb))
    bw = cv2.threshold(g[ea:eb, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    _, _, st, _ = cv2.connectedComponentsWithStats(bw)
    xl = None  # 語の左の字のいちばん左（left_read のとき）
    for x, y, w_, h in (tuple(int(v) for v in s[:4]) for s in st[1:]):
        if h < 0.4 * hb:
            continue
        if y <= 0 or y + h >= bw.shape[0]:
            return False  # 上下にはみ出す線・字（罫線・枠・汚れの縦線）
        if not left_read and xa + x + w_ < x0 - 0.05 * hb:
            return False  # 語の左に字がある（頭の1の読み落としの恐れ）
        if left_read and xa + x < x0 - 0.05 * hb:  # 語の箱より左から始まる字（箱の左の端にかかる字も入れる）
            xl = xa + x if xl is None else min(xl, xa + x)
    c = g[int(max(0, y_0 - 0.15 * hb)) : int(min(H, y_1 + 0.15 * hb)), int(max(0, x0 - 0.15 * hb)) : int(min(W, x1 + 0.15 * hb))]
    c1 = cv2.cvtColor(cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
    b = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    keep = np.isin(lab, [k for k in range(1, n) if st[k, 3] >= 0.4 * hb])
    c2 = 255 - keep.astype(np.uint8) * 255
    c2 = cv2.resize(c2, None, fx=SECOND_H / c2.shape[0], fy=SECOND_H / c2.shape[0], interpolation=cv2.INTER_AREA)
    c2 = cv2.cvtColor(cv2.copyMakeBorder(c2, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
    cs = [c1, c2]
    if xl is not None:  # 左の字まで含めた幅：「12R」の頭の「1」なら「12」と読めて番号が変わる
        c3 = g[int(max(0, y_0 - 0.15 * hb)) : int(min(H, y_1 + 0.15 * hb)), int(max(0, xl - 0.1 * hb)) : int(min(W, x1 + 0.15 * hb))]
        cs.append(cv2.cvtColor(cv2.copyMakeBorder(c3, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR))
    reads = [re.match(r'\D*?(\d{1,2})R', read(c_).replace(' ', '').upper()) for c_ in cs]
    return all(m and m.group(1).lstrip('0') == no for m in reads)
