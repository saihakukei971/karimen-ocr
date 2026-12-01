"""整理番号・車番・整理番号の枠を、欄ごとに切り抜いて読み直す（2026-10-09 reader.py から分けた。中身は元のまま）。
eng：欄の読み直しの部品（Rereader.rec）。呼ぶ側から受け取る"""

import re
import unicodedata
import cv2
import numpy as np
from common.text import box_center_y, box_left, box_right
from ocr.reread.rec import RMIN
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from rapidocr import RapidOCR


# 車の列のマスの数字を囲む（car_digit_box。2026-10-17）
CELL_SEARCH = 1.2  # 横線を探す上下の範囲（目印から、行の間隔の何倍まで）
CELL_NO_LINE = 0.6  # 横線が見つからないときのマスの上下（目印から、行の間隔の何倍まで）
HLINE_LEN = 0.8  # 横線とみなす長さ（探す帯の幅の何倍以上か）
VLINE_LEN = 1.5  # 縦線とみなす長さ（車番の数字の高さの何倍以上か。数字の縦棒を線と取り違えない）
DIGIT_MIN_H, DIGIT_MAX = 0.5, 1.5  # 数字のかたまりの高さの下限・高さと幅の上限（車番の数字の高さの何倍か）
NEAR_Y, NEAR_X = 0.3, 0.4  # 芯のかたまりにつなぐ範囲（上下・左右。車番の数字の高さの何倍か）
NOISE_AREA = 0.002  # つながないごみの点の面積の上限（車番の数字の高さの2乗の何倍か）


def reread_digits(eng: 'RapidOCR', g: np.ndarray, grp: 'list[dict[str, Any]]', ax: float, ah: float) -> str:
    """整理番号の箱のまわりを切り抜き、白黒にして数字の大きさの字だけ残し、文字認識だけで読み直す"""
    yc_ = sum(box_center_y(i) for i in grp) / len(grp)
    ya, yb = int(max(0, yc_ - 0.9 * ah)), int(yc_ + 0.9 * ah)
    xa, xb = int(max(0, min(box_left(i) for i in grp) - 3 * ah)), int(min(ax - 0.05 * ah, max(box_right(i) for i in grp) + 1.5 * ah))
    if xb - xa < 5 or yb - ya < 5:
        return ''
    c = g[ya:yb, xa:xb]
    bw = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    n, lab, st, cen = cv2.connectedComponentsWithStats(bw)
    keep = [k for k in range(1, n) if 0.4 * ah < st[k, 3] < 1.5 * ah and st[k, 2] < 1.5 * ah and abs(cen[k][1] - (yc_ - ya)) < 0.5 * ah]
    if not keep:
        return ''
    keep.sort(key=lambda k: st[k, 0])
    # 元の箱に重なるかたまりから左右へ、間が1.3字以内のものだけをつなぐ
    gx0, gx1 = min(box_left(i) for i in grp) - xa, max(box_right(i) for i in grp) - xa
    core = [k for k in keep if st[k, 0] + st[k, 2] > gx0 and st[k, 0] < gx1]
    if not core:
        return ''
    lo, hi = keep.index(core[0]), keep.index(core[-1])
    while lo > 0 and st[keep[lo], 0] - (st[keep[lo - 1], 0] + st[keep[lo - 1], 2]) < 1.3 * ah:
        lo -= 1
    while hi < len(keep) - 1 and st[keep[hi + 1], 0] - (st[keep[hi], 0] + st[keep[hi], 2]) < 1.3 * ah:
        hi += 1
    sel = keep[lo : hi + 1]
    m = np.full_like(bw, 255)
    for k in sel:
        m[lab == k] = 0
    X0 = min(st[k, 0] for k in sel)
    X1 = max(st[k, 0] + st[k, 2] for k in sel)
    Y0 = min(st[k, 1] for k in sel)
    Y1 = max(st[k, 1] + st[k, 3] for k in sel)
    crop = cv2.copyMakeBorder(m[Y0:Y1, X0:X1], 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
    r = eng(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
    t = unicodedata.normalize('NFKC', r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
    return re.sub(r'\D', '', t)


def reread_car(eng: 'RapidOCR', g: np.ndarray, item: 'dict[str, Any]', ah: float) -> str:
    """車番の欄（左の大きな数字）を読み直す（2026-10-04）。見つかった欄をそのまま切り抜き（2字並びなら右半分＝車番）、
    白い余白を付けて文字認識だけで読む。ページ全体の読みとは切り抜き方が違うので、もう1人の読み手になる。読めなければ空"""
    xs = [p[0] for p in item['box']]
    ys = [p[1] for p in item['box']]
    x0_, x1_, y0_, y1_ = int(max(0, min(xs))), int(max(xs)), int(max(0, min(ys))), int(max(ys))
    if x1_ - x0_ > 0.9 * (y1_ - y0_):
        x0_ = (x0_ + x1_) // 2  # 「44」のように枠番と車番が1つの箱：右が車番
    c = g[y0_:y1_, x0_:x1_]
    if c.size == 0 or c.shape[0] < 5 or c.shape[1] < 3:
        return ''
    c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    c = cv2.resize(c, (max(8, int(c.shape[1] * 96 / c.shape[0])), 96), interpolation=cv2.INTER_AREA)
    r = eng(cv2.cvtColor(c, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
    if not r.txts or (r.scores and r.scores[0] < RMIN):  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
        return ''
    t = re.sub(r'\D', '', unicodedata.normalize('NFKC', r.txts[0]))  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
    return t[-1] if t and t[-1] in '123456789' else ''


def car_digit_box(g: np.ndarray, xa: float, xb: float, ya: float, pitch: float, h: float) -> 'dict[str, Any] | None':
    """車の列（左右 xa〜xb）の、目印の高さ ya の行のマスの中の数字を囲む箱を返す（2026-10-17）。pitch：行の間隔、h：車番の数字の高さ。
    マスは、目印の上と下にあるいちばん近い横線のあいだ（枠・車の列は格子で、横線のあいだの1行が1人の選手）。横線が無ければ目印の上下 CELL_NO_LINE 行。
    マスの中の線を消し、数字の大きさのかたまり（高さ DIGIT_MIN_H〜DIGIT_MAX 字）を囲む（reread_digits・read_cell と同じやり方）。見つからなければ None。
    （上下を「目印＋決まったずれ」で切ると、選手の欄の高さが行ごとに違う紙（松阪 10/1 4R）で数字を切り、「7」を「1」と読んだ）"""
    xa, xb = int(max(0, xa)), int(xb)
    ya0, yb0 = int(max(0, ya - CELL_SEARCH * pitch)), int(min(g.shape[0], ya + CELL_SEARCH * pitch))
    if xb - xa < 5 or yb0 - ya0 < 5:
        return None
    bw = cv2.threshold(g[ya0:yb0, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    hl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(HLINE_LEN * (xb - xa))), 1)))
    vl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(3, int(VLINE_LEN * h)))))
    rows = np.nonzero(hl.max(axis=1))[0]
    up, down = rows[rows < ya - ya0], rows[rows > ya - ya0]
    top = int(up.max()) + 1 if len(up) else int(max(0, ya - CELL_NO_LINE * pitch - ya0))
    bot = int(down.min()) if len(down) else int(min(yb0, ya + CELL_NO_LINE * pitch) - ya0)
    if bot - top < 5:
        return None
    cell = cv2.subtract(bw, hl | vl)[top:bot]  # pyright: ignore[reportOperatorIssue]  OpenCV の型の定義に | が無い
    n, lab, st, cen = cv2.connectedComponentsWithStats(cell)
    big = [k for k in range(1, n) if DIGIT_MIN_H * h < st[k, 3] < DIGIT_MAX * h and st[k, 2] < DIGIT_MAX * h]
    if not big:
        return None
    # いちばん大きな数字のかたまりを芯にし、芯のまわり（上下 NEAR_Y 字・左右 NEAR_X 字）に入るかたまりだけ足す（FAX で「7」の横棒と縦棒が
    # 離れて写る。reread_digits と同じく、元のかたまりから近い物だけつなぐ）。離れた線の切れ端は足さない
    core = max(big, key=lambda k: st[k, 4])
    cx0, cy0, cx1, cy1 = st[core, 0], st[core, 1], st[core, 0] + st[core, 2], st[core, 1] + st[core, 3]
    keep = [
        k
        for k in range(1, n)
        if st[k, 4] > NOISE_AREA * h * h
        and st[k, 0] < cx1 + NEAR_X * h
        and st[k, 0] + st[k, 2] > cx0 - NEAR_X * h
        and st[k, 1] < cy1 + NEAR_Y * h
        and st[k, 1] + st[k, 3] > cy0 - NEAR_Y * h
        and st[k, 3] < DIGIT_MAX * h
    ]
    x0, x1 = xa + min(st[k, 0] for k in keep), xa + max(st[k, 0] + st[k, 2] for k in keep)
    y0, y1 = ya0 + top + min(st[k, 1] for k in keep), ya0 + top + max(st[k, 1] + st[k, 3] for k in keep)
    return dict(box=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]])


def read_cell(eng: 'RapidOCR', g: np.ndarray, xa: float, xb: float, ycen: float, ah: float) -> tuple[str, str, int]:
    """整理番号の枠を切り抜き、罫線を消して数字の大きさのかたまりだけ残し、2通りで読む。
    A：かたまりを詰めて並べた1枚を読む　B：かたまりを1字ずつ読む。両方の結果と字数を返す"""
    ya, yb = int(max(0, ycen - 0.9 * ah)), int(ycen + 0.9 * ah)
    xa, xb = int(max(0, xa)), int(xb)
    if xb - xa < 5 or yb - ya < 5:
        return '', '', 0
    c = g[ya:yb, xa:xb]
    bw = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    L = max(3, int(1.6 * ah))
    lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, L))) | cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (L, 1)))  # pyright: ignore[reportOperatorIssue]  OpenCV の型の定義に | が無い
    bw = cv2.subtract(bw, lines)
    n, lab, st, cen = cv2.connectedComponentsWithStats(bw)
    # 切り抜きの上端・下端に触れるかたまりは除く：整理番号の数字は枠の真ん中にあり端に届かない。端に触れるのは左の大きな車番の切れ端や罫線
    # （2026-10-04 防府・松山・小松島：車番「3」の右端の切れ端を「1」と読み、22を122と読んで「桁落ちの疑い」で16行がAIに回った。16行とも元の読みが正しかった）
    H_ = bw.shape[0]
    keep = [
        k
        for k in range(1, n)
        if 0.33 * ah < st[k, 3] < 1.4 * ah
        and 0.08 * ah < st[k, 2] < 1.2 * ah
        and abs(cen[k][1] - (ycen - ya)) < 0.45 * ah
        and st[k, 4] > 0.025 * ah * ah  # 面積の下限：細い「1」「7」が落ちない値（松阪正メン12R：ah 129で「1」532画素・「7」648画素が0.04では落ちた）
        and st[k, 1] > 0.1 * ah
        and st[k, 1] + st[k, 3] < H_ - 0.1 * ah
    ]  # 端から0.1字以内も端とみなす（白黒にした境で1画素ずれる）
    if not keep:
        return '', '', 0
    keep.sort(key=lambda k: st[k, 0])
    # 右端のかたまりから左へ、間が1.6字以内のものだけをつなぐ（枠の右寄せの数字）
    sel = [keep[-1]]
    # 左へつなぐのは、右端の数字と上端・下端がそろう（0.2字以内）かたまりだけ。同じ字の大きさで横に並んで印刷されている。
    # 左の大きな車番の切れ端は高さがずれる（2026-10-04 大宮4R：車番「6」の切れ端を「1」と読み、76・77を176・177と読んだ）
    t0_, b0_ = st[keep[-1], 1], st[keep[-1], 1] + st[keep[-1], 3]
    for k in reversed(keep[:-1]):
        if abs(st[k, 1] - t0_) > 0.2 * ah or abs(st[k, 1] + st[k, 3] - b0_) > 0.2 * ah:
            continue
        if st[sel[0], 0] - (st[k, 0] + st[k, 2]) < 1.6 * ah:
            sel.insert(0, k)
        else:
            break
    if len(sel) > 3:
        return '', '', len(sel)
    # 余白と高さは、目印の箱の高さ（ah）ではなく実際の数字の高さから決める。目印の箱が下線まで含んで大きく取れたページ（松阪正メン12R：ah 129・数字67）で、
    # 数字が小さく写って「10」「17」「27」を読めなかった（2026-10-04）
    hd_ = max(st[k, 3] for k in sel)
    pad = int(0.35 * hd_)
    H = int(1.6 * hd_)

    def comp_img(k: int) -> np.ndarray:
        """かたまり k だけを黒、ほかを白にした画像（かたまりの外枠の大きさ）を返す"""
        m = np.where(lab[st[k, 1] : st[k, 1] + st[k, 3], st[k, 0] : st[k, 0] + st[k, 2]] == k, 0, 255).astype(np.uint8)
        return m

    parts = []
    for k in sel:
        m = comp_img(k)
        top = (H - m.shape[0]) // 2
        parts.append(cv2.copyMakeBorder(m, top, H - m.shape[0] - top, pad, pad, cv2.BORDER_CONSTANT, value=255))

    def rec(img: np.ndarray) -> str:
        """白い余白を付けて文字読みだけで読み、読んだ文字（NFKC でそろえた形）を返す。読めなければ ''"""
        img = cv2.copyMakeBorder(img, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
        r = eng(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
        return unicodedata.normalize('NFKC', r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

    A = rec(np.hstack(parts)).replace(' ', '')
    B = ''.join(rec(p_).replace(' ', '') for p_ in parts)
    A = A.lstrip('0') if re.fullmatch(r'\d{1,3}', A) else ''  # 整理番号は0で始まらない（頭の0は枠の線の読み。松阪10R9番 30を030）
    B = B.lstrip('0') if re.fullmatch(r'\d{1,3}', B) else ''
    return A, B, len(sel)
