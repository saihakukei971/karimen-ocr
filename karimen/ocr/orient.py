"""向きをそろえてページを読む（2026-10-09 pages.py から分けた。中身は元のまま）。
・文字の場所探しは1回だけ。長い箱を約24個「そのまま」と「逆さ」で読み比べて向きを決め、その向きで全部の箱を読む。
  横長のページは先に左回りに90度回して縦長にしてから同じことをする。決まらないときだけ、さらに90度回して1回やり直す
・向きの判定に、名簿の全選手の登録番号（Roster.everyone）を使う。読む部品（PageEngine）と一緒に、呼ぶ側（pages.py）から受け取る"""

import re
import unicodedata
import contextlib
import cv2
import numpy as np
from ocr.page_engine import PageEngine, P, DET_SIDE
from common.text import ANCH  # 選手の目印「登録番号＋期」（2026-10-10 見出しの読み直しと同じ中身の写しを1か所にまとめた）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Iterable

# 向きの判定の数（2026-10-10 名前を付けた。値は前のまま）
SAMPLE_BOXES = 24
MIN_ANCHORS = 2
SURE_ANCHORS = 3
WIDE_RATIO = 1.5
WIDE_SHARE = 0.7


def _roster_hit(t: str, everyone: set[int]) -> bool:
    """文字の中の5桁の数字が、名簿にある登録番号か"""
    # 向きの判定には、名簿にある登録番号だけを数える（逆さの紙の数字を別の5桁と読み違えて「向きは正しい」としないため）。everyone：名簿の全選手（引退を含む）
    m = re.search(r'(?<!\d)(\d{5})(?!\d)', t)
    return bool(m) and int(m.group(1)) in everyone


ROT = {0: None, 180: cv2.ROTATE_180, 90: cv2.ROTATE_90_CLOCKWISE, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def _is_anchor(t: str, everyone: set[int]) -> bool:
    """選手の目印（登録番号＋期、または名簿にある登録番号だけ）の文字か"""
    return bool(ANCH.search(t) or (re.fullmatch(r'\s*\d{5}\s*', t) and _roster_hit(t, everyone)))


def _score(txts: 'Iterable[str | None]', everyone: set[int]) -> int:
    """読んだ文字の一覧のうち、選手の目印の数（向きの判定の点数）"""
    return sum(1 for t0 in txts if _is_anchor(unicodedata.normalize('NFKC', t0 or ''), everyone))


def _wide(box: 'list[list[float]]') -> bool:
    """箱（4つの角の座標）が横長（幅が高さの WIDE_RATIO＝1.5倍より大きい）か"""
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    return (max(xs) - min(xs)) > WIDE_RATIO * (max(ys) - min(ys))


def _flip(c: np.ndarray) -> np.ndarray:
    """画像を180度回して返す"""
    return cv2.rotate(c, cv2.ROTATE_180)


def _content_box(im: np.ndarray) -> tuple[int, int, int, int]:
    """字のある範囲（上下左右の白い余白を除く）。8分の1に縮めて黒い点のある行・列を探し、まわりに少し余白を付ける。
    FAXの小さな汚れは縮めると消えるので範囲を広げない"""
    H, W = im.shape[:2]
    g = im if im.ndim == 2 else im[:, :, 0]
    sm = cv2.resize(g, (max(1, W // 8), max(1, H // 8)), interpolation=cv2.INTER_AREA)
    dark = sm < 128
    rows = np.where(dark.sum(1) >= 2)[0]
    cols = np.where(dark.sum(0) >= 2)[0]
    if len(rows) == 0 or len(cols) == 0:
        return 0, H, 0, W
    m = 12  # 縮めた画像で12画素＝元の約100画素の余白
    y0, y1 = max(0, (rows[0] - m) * 8), min(H, (rows[-1] + 1 + m) * 8)
    x0, x1 = max(0, (cols[0] - m) * 8), min(W, (cols[-1] + 1 + m) * 8)
    if (y1 - y0) * (x1 - x0) > 0.9 * H * W:
        return 0, H, 0, W
    return y0, y1, x0, x1


def _try(pe: PageEngine, im: np.ndarray, everyone: set[int]) -> 'tuple[bool, list[dict[str, Any]] | None, int, int] | None':
    """1つの向き（0度か180度か）を決めて読む。返り値：(逆さか, 文字の一覧, 目印の数, 見本の点数) / 箱が無ければ None"""
    e = pe.get()
    H, W = im.shape[:2]
    # 場所探しは、白い余白を除いた部分だけで行う（拡大率はページ全体のときと同じにそろえる＝見つかる箱は同じ。速さのため）
    y0, y1, x0, x1 = _content_box(im)
    sub = im[y0:y1, x0:x1]
    pe.det_side = max(32, int(round(DET_SIDE * max(sub.shape[:2]) / max(H, W))))
    with contextlib.ExitStack() as undo:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。抜けるとき（例外でも）場所探しの幅を元に戻す
        undo.callback(setattr, pe, 'det_side', DET_SIDE)
        det = e.text_det(sub)
    if det.boxes is None or len(det.boxes) == 0:
        return None
    boxes = det.boxes + np.array([x0, y0], dtype=det.boxes.dtype)
    crops = e.crop_text_regions(im, boxes)
    ws = [max(p[0] for p in b) - min(p[0] for p in b) for b in boxes]
    hs = [max(p[1] for p in b) - min(p[1] for p in b) for b in boxes]
    idx = sorted(range(len(boxes)), key=lambda i: -ws[i] / max(1, hs[i]))[:SAMPLE_BOXES]  # 見本：横長の箱を長い順に24個
    ra = e.recognize_txt([crops[i] for i in idx])
    sa = _score(ra.txts or [], everyone)
    # 逆さも必ず読んで比べる（切り貼りの紙は1枚の中に向きの違う部分が混ざり、そのままで目印が3つ読めても逆さのほうが多いことがある。
    # 「3つ読めたら逆さは読まない」にしたら武雄の2ページで向きを取り違えた：2026-10-02実測）
    sf = _score(e.recognize_txt([_flip(crops[i]) for i in idx]).txts or [], everyone)
    pre = {}  # 先に読んだ箱の結果（向き決めのために全部読んだときは、本読みで読み直さない）
    if max(sa, sf) < MIN_ANCHORS:
        # 見本の24箱に目印が2つ未満でも、すぐに「文字のないページ」とはしない：手書きのコメントや成績の欄が横長の箱を占めると、
        # 目印の箱が見本に入らない（2026-10-03 松山12R・きれいな紙を対象外にした。松戸p01も同じ）。全部の箱をそのまま読んで決め直し、
        # それでも2つ未満なら逆さで全部読む。それでも2つ未満なら、これまでどおり目印なしとする
        rall = e.recognize_txt(crops)
        n_up = _score(rall.txts or [], everyone)
        if n_up >= MIN_ANCHORS:
            sa, sf = n_up, 0
            pre = {i: (t, float(s)) for i, (t, s) in enumerate(zip(rall.txts or [], rall.scores or []))}
        else:
            n_dn = _score(e.recognize_txt([_flip(c) for c in crops]).txts or [], everyone)
            if n_dn < MIN_ANCHORS:
                return (False, None, 0, max(n_up, n_dn))
            sa, sf = n_up, n_dn
    flipped = sf > sa
    if flipped:
        # 逆さの紙：画像ごと180度回し、箱も回した画像の座標に移してから切り出す（正しい向きの紙とまったく同じ読み方になる。
        # 切り出した後に回すと、背の高い箱（見出しの大きな字）を部品が90度回す向きが逆になり、文字化けした）
        im = cv2.rotate(im, cv2.ROTATE_180)
        boxes = np.ascontiguousarray((np.array([W - 1, H - 1], dtype=boxes.dtype) - boxes)[:, [2, 3, 0, 1], :])
        crops = e.crop_text_regions(im, boxes)
    PB = [[[float(x), float(y)] for x, y in b] for b in boxes]
    txt: list[str | None] = [None] * len(boxes)
    scr = [0.0] * len(boxes)
    if not flipped:  # 見本の24箱は読んだ結果をそのまま使う（同じ切り抜きを同じ部品で読むので結果は同じ）
        for i, t, s in zip(idx, ra.txts or [], ra.scores or []):
            txt[i] = t
            scr[i] = float(s)
        for i, (t, s) in pre.items():
            txt[i] = t
            scr[i] = s

    def rec_idx(ix: list[int]) -> None:
        """ix の番号の箱をまとめて読み、txt・scr に読んだ文字と確からしさを入れる"""
        if not ix:
            return
        r = e.recognize_txt([crops[i] for i in ix])
        for i, t, s in zip(ix, r.txts or [], r.scores or []):
            txt[i] = t
            scr[i] = float(s)

    # まだ読んでいない箱を全部読む（2026-10-10 環境変数 OCR_SELECT=1 のときだけ動いた「2段で読む」道を消した。使っていない道で、
    # 既定の動き（全部読む）はこの1行で前と同じ）
    rec_idx([i for i in range(len(boxes)) if txt[i] is None])
    its: list[dict[str, Any]] = [dict(box=PB[i], txt=txt[i], score=scr[i]) for i in range(len(boxes)) if txt[i] is not None and scr[i] >= P["Global.text_score"]]
    n = sum(1 for i in its if _wide(i['box']) and _is_anchor(unicodedata.normalize('NFKC', i['txt']), everyone))
    return (flipped, its, n, max(sa, sf))


def read_oriented(pe: PageEngine, gray: np.ndarray, everyone: set[int]) -> 'tuple[int, np.ndarray, list[dict[str, Any]], int]':
    """グレー画像を受け取り、向きをそろえて読む。返り値：(向き(度), 向きをそろえた画像, 文字の一覧, 目印の数)"""
    H0, W0 = gray.shape[:2]
    first = 270 if W0 > H0 else 0  # 横長の紙は、まず左回りに90度回して縦長にする
    best = None
    for base in (first, (first + 90) % 360):
        im = gray if ROT[base] is None else cv2.rotate(gray, ROT[base])
        r = _try(pe, cv2.cvtColor(im, cv2.COLOR_GRAY2BGR), everyone)
        if r is None:
            continue
        flipped, its, n, s = r
        deg = (base + 180) % 360 if flipped else base
        if best is None or n > best[3]:
            best = (deg, cv2.rotate(im, cv2.ROTATE_180) if flipped else im, its or [], n)  # 逆さなら画像も直す（座標は直した画像の座標）
        if n >= SURE_ANCHORS:
            break  # 決まった：もう1方向は試さない
        if its and sum(1 for i in its if _wide(i['box'])) >= WIDE_SHARE * len(its):
            break  # 横長の箱が7割以上＝横書きの向きは合っている。90度は試さない
    if best is None:
        return 0, gray, [], 0
    return best
