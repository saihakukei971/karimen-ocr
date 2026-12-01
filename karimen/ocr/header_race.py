"""見出しのレース番号（大きな数字＋小さなR）を読み直す。読み取り（ocr/pages.py）のJSONに 'race_no' を書き足す（前の header_pass.py。2026-10-08 ocr フォルダへ移した）。
使い方: python -m ocr.header_race JSONdir [...]   （karimen の中で動かす）
手順: 見出しの「R」の左側を切り抜き → 白黒にして一番背の高い字のかたまりだけを残す → 文字認識（検出なし）
入口（見張りの起動の準備・一括の入口の見出しの段・試験の道具）が HeaderReader を1つだけ作って使う"""

from loguru import logger
from common.logsetup import setup_tool
import sys
import json
import glob
import re
import os
import cv2
import numpy as np
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from rapidocr import RapidOCR
from common.job import PdfJob  # PDF1本の間だけ覚える物（向きをそろえた画像は読み取りと共通）
from common.text import normalize_text, box_center_y, box_left, box_right, box_height  # 文字と箱の位置の小道具（照合と共通。2026-10-08）
from common.text import ANCH, RACE_MAX  # 選手の目印「登録番号＋期」とレース番号の上限（2026-10-10 向きの判定・照合と同じ中身の写しを1か所にまとめた）
from common import image_io  # 画像の読み書き（日本語を含む場所でも読み書きできる形。2026-10-08）
from common.fileio import write_then_replace
from ocr import engine
from ocr.reread.rec import RMIN  # 読みの確からしさの下限（照合と同じ値。2026-10-17 見出しの nR の確かめで使う）
from ocr.reread.race_box import SECOND_H, nr_two_reads  # 2回目の読みの高さと、nR の箱の2通りの読み直し（2026-10-17 照合の段と共有するため race_box.py へ移した。値と読み方は前のまま）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

BIG_H = 2.2  # 見出しの大きな数字とみなす高さ（選手の行の字の高さの何倍より高いか。2026-10-17 名前を付けた。値は前のまま）
NR_H = 1.25  # 見出しの「nR」の語とみなす高さ（選手の行の字の高さの何倍以上か。前走欄・手書きの nR は0.5〜1.16倍、見出しは1.32倍以上だった。2026-10-17）
LEFT_GAP = 1.0  # 字のかたまりから読んだ 1・2 の左に、この幅（数字の高さの何倍）以内に同じくらいの高さの字があれば使わない（2026-10-17）
LEFT_H = (0.6, 1.4)  # 上の「同じくらいの高さ」：数字の高さの何倍から何倍まで（2026-10-17 から read_blobs で使っていた値。2026-10-26 名前を付け、read_band と共有）
BOX_PAD = 1  # 読んだ数字の外枠の中の字のかたまりを探すときの、外枠の左右のゆとり（点の数。外枠とかたまりの端が同じ点のときも中に数える。2026-10-26）
BAND_AH = 2.0  # 見出しの下の端の帯：見出しの範囲の下の端から、1人目の目印の中心より目印の高さのこの倍だけ上まで（1人目の行の中の「6R-6」「R」の欄は、これより下にある。2026-10-26）
BAND_HOW = 'Rの左(見出しの下の端で拾った)'  # read_band が付ける読み方の名前（match/race_cands.py が手がかりの種類を分けるのに使う。2026-10-26）


def left_char(comps: 'list[tuple[int, ...]]', x: float, h: float) -> bool:
    """字のかたまり comps（(左, 上, 幅, 高さ) の並び）に、x の左 LEFT_GAP×h 以内で、高さが h の LEFT_H（0.6〜1.4倍）の字があるか。
    10〜12R の頭の「1」が離れて読み落ちた形（2026-10-03 松阪12Rを2Rで確定した誤り）を止めるため、1・2 の読みに使う（read_blobs と read_band で共有。2026-10-26）"""
    return any(0 <= x - (cx + cw) <= LEFT_GAP * h and LEFT_H[0] * h <= ch <= LEFT_H[1] * h for cx, cy, cw, ch in comps)


def _ytop(i: 'dict[str, Any]') -> float:
    """箱の上の端"""
    return min(p[1] for p in i['box'])


def _ybot(i: 'dict[str, Any]') -> float:
    """箱の下の端"""
    return max(p[1] for p in i['box'])


def big_blob(g: np.ndarray, minh: float, info: 'dict[str, Any] | None' = None) -> np.ndarray | None:
    """グレーの切り抜きを白黒にし、高さ minh 以上で横長すぎない字のかたまりだけを残して切り出し、白い余白を付けたカラー（BGR）の画像を返す。"""
    bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw)
    keep = [k for k in range(1, n) if st[k, 3] >= minh and st[k, 2] < 3 * st[k, 3]]
    if not keep:
        return None
    xs = [st[k, 0] for k in keep]
    ys = [st[k, 1] for k in keep]
    xe = [st[k, 0] + st[k, 2] for k in keep]
    ye = [st[k, 1] + st[k, 3] for k in keep]
    if info is not None:  # 形の確認用：かたまりの外枠（切り抜きの中の座標）と、いちばん細いかたまりの幅、かたまりの数
        info.update(x0=min(xs), y0=min(ys), x1=max(xe), y1=max(ye), minw=min(st[k, 2] for k in keep), n=len(keep))
    m = np.zeros_like(bw)
    [m.__setitem__(lab == k, 255) for k in keep]
    c = 255 - m[min(ys) : max(ye), min(xs) : max(xe)]
    c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(c, cv2.COLOR_GRAY2BGR)


# 2026-10-10：使っていない引数 ya・yb（切り抜きの上下）を外した（結果は変わらない）
def shape_ok(f: 'dict[str, Any]', h: float, xa: int, xb: int, rbot: float) -> bool:
    """「Rの左」のかたまりが、レース番号の数字の形か（表の縦線などではないか）。h はRの字の高さ。
    (1) 上端が切り抜きの上端に接していない（縦線は切り抜きの外まで続くので接する）(2) 下端がRの下端とそろう
    (3) 高さがRの2〜4.4倍 (4) 右端がRのすぐ左 (5) どのかたまりも幅がRの0.35倍以上（細い線ではない）(6) かたまりは1〜2個"""
    H = f['y1'] - f['y0']
    return f['y0'] > 2 and abs(f['y1'] - rbot) <= 0.45 * h and 2.0 * h <= H <= 4.4 * h and (xb - xa) - f['x1'] <= 1.8 * h and f['minw'] >= 0.35 * h and 1 <= f['n'] <= 2


def r_glyph(g: np.ndarray, i: 'dict[str, Any]', ah: float) -> tuple[int, int, int, int] | None:
    """OCRの箱の中で、いちばん右にある字のかたまり（＝見出しの「R」の字）の外枠を返す。(左, 上, 右, 下) ページの座標。見つからなければ None
    （2026-10-06 松山6R：「R」の箱が左の大きな「6」の右端まで広がり高さ172（ふつうは107〜111）になり、Rの左を切り抜いても「6」が入らず読めなかった。
      松山5R：「5R」がひとかたまりの字として読まれ、「R」だけの箱が無かった。どちらも箱の中の字の形から「R」の字そのものの位置を取り直す）"""
    X0, X1 = int(max(0, box_left(i))), int(box_right(i))
    Y0 = int(max(0, min(p[1] for p in i['box'])))
    Y1 = int(max(p[1] for p in i['box']))
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return None
    bw = cv2.threshold(g[Y0:Y1, X0:X1], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    n, _, st, _ = cv2.connectedComponentsWithStats(bw)
    # 字のかたまりの高さの下限は、選手の行の字の高さ（ah）の半分。箱の高さを基準にすると、箱が縦に大きいとき（「5R」は400）小さな「R」が落ちる
    ks = [k for k in range(1, n) if st[k, 3] >= 0.5 * ah and st[k, 2] >= 3]
    if not ks:
        return None
    k = max(ks, key=lambda k: st[k, 0] + st[k, 2])
    return X0 + st[k, 0], Y0 + st[k, 1], X0 + st[k, 0] + st[k, 2], Y0 + st[k, 1] + st[k, 3]


def r_right_of(g: np.ndarray, d: 'dict[str, Any]', ah: float) -> tuple[int, int, int, int] | None:
    """見出しの大きな数字（OCRの箱 d）のすぐ右下にある小さな「R」の字を、画像の字のかたまりから探す。(左, 上, 右, 下) か None
    （2026-10-06 大宮3R：見出しの「R」が字として1つも拾われず、「R」を手がかりにする確かめ読みが動けなかった）"""
    hd = box_height(d)
    X0, X1 = box_left(d), box_right(d)
    yb_d = max(p[1] for p in d['box'])
    xa, xb = int(max(0, X0 + 0.4 * (X1 - X0))), int(min(g.shape[1], X1 + 0.9 * hd))
    ya, yb = int(max(0, yb_d - 0.7 * hd)), int(min(g.shape[0], yb_d + 0.15 * hd))
    if xb - xa < 4 or yb - ya < 4:
        return None
    bw = cv2.threshold(g[ya:yb, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    n, _, st, _ = cv2.connectedComponentsWithStats(bw)
    # 「R」の候補：切り抜きの上端に接していない（接しているのは大きな数字の下半分）・高さが数字の0.15〜0.6倍で選手の字の半分以上・
    # 下端が数字の下端とそろう
    ks = [k for k in range(1, n) if st[k, 1] > 0 and max(0.5 * ah, 0.15 * hd) <= st[k, 3] <= 0.6 * hd and st[k, 2] >= 3 and abs(ya + st[k, 1] + st[k, 3] - yb_d) <= 0.15 * hd]
    if not ks:
        return None
    k = min(ks, key=lambda k: st[k, 0])
    return xa + st[k, 0], ya + st[k, 1], xa + st[k, 0] + st[k, 2], ya + st[k, 1] + st[k, 3]


def _head_one_left(comps: 'list[tuple[int, ...]]', bx: 'list[list[int]]') -> bool:
    """読んだ数字の外枠 bx（4つの角）の中で、いちばん右の数字の高さの字のかたまりを読んだ数字の字とし、その左に同じくらいの高さの字があるか（left_char）。
    外枠は「Rの左」の切り抜きのかたまり全部を囲むので、離れた頭の「1」が外枠に入っていても見分けられる（2026-10-26）"""
    x0, y0, x1, y1 = bx[0][0], bx[0][1], bx[2][0], bx[2][1]
    own = [c for c in comps if x0 - BOX_PAD <= c[0] and c[0] + c[2] <= x1 + BOX_PAD and LEFT_H[0] * (y1 - y0) <= c[3] <= LEFT_H[1] * (y1 - y0)]
    if not own:
        return False
    cx, _, _, ch = max(own, key=lambda c: c[0] + c[2])
    return left_char(comps, cx, ch)


class HeaderReader:
    """見出しのR番号を読み直す部品。寿命：起動から終わりまで（文字読みの部品の立ち上げは重いので1回だけ）
    ・eng：文字読みだけの部品（設定は ocr/engine.py の1か所で決める。2026-10-08）"""

    def __init__(self) -> None:
        """文字読みだけの部品を立ち上げる（設定は ocr/engine.py の header）"""
        self.eng = RapidOCR(params=engine.header())

    def rec(self, img: np.ndarray) -> tuple[str, float]:
        """画像を文字読みだけで読み、(読んだ文字（NFKC でそろえた形）, 確からしさ) を返す。読めなければ ('', 0.0)"""
        r = self.eng(img, use_det=False, use_cls=False, use_rec=True)
        return (normalize_text(r.txts[0]) if r.txts else ''), (float(r.scores[0]) if r.scores else 0.0)  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

    def read_left(self, g: np.ndarray, h: float, xr: float, ycr: float) -> 'dict[str, Any] | None':
        """「R」の字（高さ h・左端 xr・上下の真ん中 ycr）の左にある大きな数字を切り抜いて2通りに読む。読めた番号の dict か None。
        数字のかたまりの外枠（ページの座標の4つの角）を box に入れる。照合の段が、この読みだけが手がかりのページを確かめ待ちにする箱に使う
        （2026-10-26 下の端の読みだけで入れ、その日のうちに全部の道に広げた。番号・確からしさ・読み方・形・2通りの一致の中身は前のまま）"""
        ya, yb = int(max(0, ycr - 4.5 * h)), int(ycr + 0.8 * h)
        xa, xb = int(max(0, xr - 5 * h)), int(xr + 0.2 * h)
        f = {}
        c = big_blob(g[ya:yb, xa:xb], 1.8 * h, f)
        if c is None:
            return None
        t, s = self.rec(c)
        m = re.fullmatch(r'\D*(\d{1,2})\D*', t)
        ok = shape_ok(f, h, xa, xb, (ycr + h / 2) - ya)
        # もう1回：かたまりを小さく（高さ64）してから読む。2回とも同じ数字かを記録する（1回の読みだけに頼らない）
        c2 = cv2.resize(c, None, fx=SECOND_H / c.shape[0], fy=SECOND_H / c.shape[0], interpolation=cv2.INTER_AREA)
        c2 = cv2.copyMakeBorder(c2, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        t2, s2 = self.rec(c2)
        m2 = re.fullmatch(r'\D*(\d{1,2})\D*', t2)
        agree = bool(m and m2 and m.group(1) == m2.group(1))
        if m and 1 <= int(m.group(1)) <= RACE_MAX:
            x = dict(no=m.group(1), score=round(s, 2), how='Rの左', shape=bool(ok), agree=agree, score2=round(s2, 2))
            x0, y0, x1, y1 = (int(v) for v in (xa + f['x0'], ya + f['y0'], xa + f['x1'], ya + f['y1']))  # ページの JSON に書くので Python の整数にする
            x['box'] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            return x
        return None

    def is_r(self, g: np.ndarray, b: tuple[int, int, int, int]) -> bool:
        """ページの (左, 上, 右, 下) の字だけを切り抜いて読み、「R」と読めたか（2026-10-17。「A級」の「級」を R とみなして「A」を数字と読む穴を止める）"""
        h = b[3] - b[1]
        c = g[max(0, b[1] - h // 4) : b[3] + h // 4, max(0, b[0] - h // 4) : b[2] + h // 4]
        if c.size == 0:
            return False
        c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        return self.rec(cv2.cvtColor(c, cv2.COLOR_GRAY2BGR))[0].strip().upper() == 'R'

    def read_blobs(self, g: np.ndarray, top: float, ah: float) -> 'list[dict[str, Any]]':
        """見出しの範囲の字のかたまりから大きな数字を取り、右下の小さな字が「R」と読めるものだけ「Rの左」で読む（2026-10-17）。
        形の確認と2通りの読みの一致がそろった物だけ。車番の列（同じ大きさの数字が縦に3つ以上）の数字は使わない。番号が1つに決まらなければ使わない"""
        bw = cv2.threshold(g[0 : int(top), :], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        _, _, st, _ = cv2.connectedComponentsWithStats(bw)
        comps = [tuple(int(v) for v in s[:4]) for s in st[1:]]
        got = []
        for x, y, w, h in comps:
            if h <= BIG_H * ah or w >= h or y <= 2:  # 大きな数字の形だけ（横長の字・帯の上の端に触れる字は使わない）
                continue
            b = r_right_of(g, dict(box=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]), ah)
            if b is None or not self.is_r(g, b):
                continue
            r = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
            # 1・2 は、左に同じくらいの高さの字があれば使わない（10〜12R の頭の「1」が離れて読み落ちた形。2026-10-03 松阪12Rを2Rで確定した誤りと同じ道を開けない）
            if r and r['no'] in ('1', '2') and left_char(comps, x, h):
                continue
            if r and r['shape'] and r['agree']:
                r['how'] = 'Rの左(字のかたまりから)'
                got.append((r, (x, y, w, h)))
        boxes = [c for _, c in got]
        got = [(r, c) for r, c in got if sum(1 for o in boxes if o is not c and abs(o[0] + o[2] / 2 - (c[0] + c[2] / 2)) < max(c[2], 0.6 * c[3]) and 0.7 < o[3] / c[3] < 1.4) < 2]
        return [r for r, _ in got] if len({r['no'] for r, _ in got}) == 1 else []

    def read_band(self, g: np.ndarray, its: 'list[dict[str, Any]]', ah: float, top: float, sel: float) -> 'list[dict[str, Any]]':
        """見出しの下の端（top 以上・sel 未満）の「R」「nR」・大きな数字を、run_dir の道と同じ読み方で読む（2026-10-26）。
        数字の形の確認と2通りの読みの一致がそろった物だけ。読む順も run_dir と同じ（Rの左 → Rの箱を取り直し・数字とRがひとかたまり → Rを画像から探した）で、前の段で読めたら次の段は読まない。
        1・2 は、左に同じくらいの高さの字があれば使わない（read_blobs と同じ守り left_char）。数字のかたまりの外枠を box に入れる（照合の段が確かめ待ちの箱に使う）"""
        band = [i for i in its if top <= box_center_y(i) < sel and box_height(i) >= 0.6 * ah]
        rs = [i for i in band if normalize_text(i['txt']).strip().upper() == 'R']
        nr = [i for i in band if re.fullmatch(r'\d{1,2}\s?R', normalize_text(i['txt']).strip().upper())]
        bigd = [i for i in band if re.fullmatch(r'\d{1,2}', normalize_text(i['txt']).strip()) and 1 <= int(normalize_text(i['txt']).strip()) <= RACE_MAX and box_height(i) > BIG_H * ah]
        steps = [[(box_height(r_), box_left(r_), box_center_y(r_)) for r_ in rs]]
        steps.append([(b[3] - b[1], b[0], (b[1] + b[3]) / 2) for b in (r_glyph(g, r_, ah) for r_ in rs + nr) if b is not None and b[3] - b[1] >= 0.4 * ah])
        steps.append([(b[3] - b[1], b[0], (b[1] + b[3]) / 2) for b in (r_right_of(g, d_, ah) for d_ in bigd) if b is not None])
        bw = cv2.threshold(g[0 : int(sel + BAND_AH * ah), :], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]  # 見出しから1人目の目印の中心まで
        comps = [tuple(int(v) for v in s_[:4]) for s_ in cv2.connectedComponentsWithStats(bw)[2][1:]]
        for step in steps:
            got = [x for x in (self.read_left(g, h, xr, ycr) for h, xr, ycr in step) if x and x['shape'] and x['agree']]
            got = [x for x in got if not (x['no'] in ('1', '2') and _head_one_left(comps, x['box']))]
            for x in got:
                x['how'] = BAND_HOW
            if got:
                return got
        return []

    def confirm_nr(self, g: np.ndarray, its: 'list[dict[str, Any]]', ah: float, y0: float) -> list[str]:
        """見出しの「nR」（R が数字と同じ大きさの書式）を、語の箱の切り抜きで2通りに読み直し、同じ番号のものを返す（2026-10-17）。
        見出しの語＝高さが選手の字の NR_H 倍以上・下端が最初の目印より選手の字1つ分以上上。前走欄・手書きの nR（選手の字の0.5〜1.16倍）は入らない。
        罫線・枠が上下にはみ出す、語の左に字がある（頭の1の読み落としの恐れ）ときは使わない。番号が1つに決まらなければ空"""
        big = [i for i in its if box_height(i) >= NR_H * ah and _ybot(i) <= y0 - ah and i.get('score', 0) >= RMIN]
        words = []
        for i in big:
            m = re.match(r'(\d{1,2})R(?![-\d])', normalize_text(i['txt']).replace(' ', '').upper())
            if m and 1 <= int(m.group(1)) <= RACE_MAX:
                words.append((m.group(1).lstrip('0'), box_left(i), _ytop(i), box_right(i), _ybot(i)))
        for d_ in big:  # 「数字」と「R」が別々の語に分かれた組
            t = normalize_text(d_['txt']).strip()
            if not (re.fullmatch(r'\d{1,2}', t) and 1 <= int(t) <= RACE_MAX):
                continue
            hd = box_height(d_)
            for r_ in big:
                near = abs(_ybot(r_) - _ybot(d_)) <= 0.25 * hd and -0.3 * hd <= box_left(r_) - box_right(d_) <= 1.0 * hd  # 下の端がそろい、R が数字のすぐ右
                if normalize_text(r_['txt']).strip().upper() == 'R' and 0.7 <= box_height(r_) / hd <= 1.4 and near:
                    words.append((t.lstrip('0'), box_left(d_), min(_ytop(d_), _ytop(r_)), box_right(r_), max(_ybot(d_), _ybot(r_))))
        got = {w[0] for w in words if self._nr_reads(g, w)}
        return list(got) if len(got) == 1 else []

    def _nr_reads(self, g: np.ndarray, w: tuple[str, float, float, float, float]) -> bool:
        """見出しの語 w=(番号, 左, 上, 右, 下) の形を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の「nR」と読めたか。
        中身は ocr/reread/race_box.py の nr_two_reads（左の字は全部止める。2026-10-17 照合の段と共有するため移した）"""
        return nr_two_reads(lambda c_: self.rec(c_)[0], g, w)

    def run_dir(self, job: PdfJob, d: str, only: str | None = None, quiet: bool = False) -> None:
        """1つのPDFのJSONdirに、見出しのR番号の読み直し結果（race_no）を書き足す。only を付けるとそのページだけ。
        quiet=True のときは見張りの画面に何も出さない（見張りは自分で分かる言葉の記録を出す）"""
        for jf in sorted(glob.glob(d + '/p*.json')):
            if only and os.path.splitext(os.path.basename(jf))[0] != only:
                continue
            J = json.load(open(jf))
            its = J['items']
            A = sorted([i for i in its if ANCH.search(normalize_text(i['txt']))], key=box_center_y)
            if not A:
                continue
            ah = sorted(box_height(a) for a in A)[len(A) // 2]
            top = box_center_y(A[0]) - 1.2 * ah * 3
            g = job.images.get(J['img'])
            if g is None:
                im_ = image_io.imread(J['img'])
                if (
                    im_ is None
                ):  # 向きをそろえた画像が無い：このページの確かめ読みはしない（R番号は見出しの読みと前後のページで決め、決まらなければ人へ。2026-10-09。前は PDF 1本ごと「読み取りに失敗」になった）
                    continue
                g = cv2.cvtColor(im_, cv2.COLOR_BGR2GRAY)
            res = []
            rs = [i for i in its if box_center_y(i) < top and normalize_text(i['txt']).strip().upper() == 'R' and box_height(i) >= 0.6 * ah]
            for r_ in rs:
                x = self.read_left(g, box_height(r_), box_left(r_), box_center_y(r_))
                if x:
                    res.append(x)
            # 上のやり方で1つも読めなかったときだけ：「R」の字そのものの位置を取り直して、もう一度読む（今まで読めていたページの結果は変えない）
            nr = [i for i in its if box_center_y(i) < top and re.fullmatch(r'\d{1,2}\s?R', normalize_text(i['txt']).strip().upper()) and box_height(i) >= 0.6 * ah]
            if not res:
                for r_, kind in [(i, 'Rの箱を取り直し') for i in rs] + [(i, '数字とRがひとかたまり') for i in nr]:
                    b = r_glyph(g, r_, ah)
                    if b is None or b[3] - b[1] < 0.4 * ah:
                        continue
                    x = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
                    # 取り直しの読みは、数字の形を確かめられて、2通りの読みが同じときだけ使う（過去の紙で、形を確かめられない読みは
                    # 12Rを「1」「4」、8Rを「11」と読んだ。2026-10-06 過去の紙の全ページで確かめ：形と2通りがそろった読みは19ページとも正解と一致）
                    if x and x['shape'] and x['agree']:
                        x['how'] = 'Rの左(' + kind + ')'
                        res.append(x)
            # それでも読めず、見出しの「R」が字として拾われていないとき：大きな数字（1〜12）の右下の小さな「R」を画像から探し、同じやり方で読む
            bigd = [
                i
                for i in its
                if box_center_y(i) < top and re.fullmatch(r'\d{1,2}', normalize_text(i['txt']).strip()) and 1 <= int(normalize_text(i['txt']).strip()) <= RACE_MAX and box_height(i) > BIG_H * ah
            ]
            if not res and not rs and not nr:
                for d_ in bigd:
                    b = r_right_of(g, d_, ah)
                    if b is None:
                        continue
                    x = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
                    if x and x['shape'] and x['agree']:
                        x['how'] = 'Rの左(Rを画像から探した)'
                        res.append(x)
            # 大きな数字も字として拾われていないとき：大きな数字を画像の字のかたまりから取り、同じやり方で読む（2026-10-17 大垣9R・武雄4R・別府5R/6R/12R が R番号の読めないまま人に回った）
            if not res and not rs and not nr and not bigd:
                res = self.read_blobs(g, top, ah)
            # 上の道が全部読めなかったときだけ：見出しの下の端（top から、1人目の目印の中心の目印の高さ2つ分上まで）の「R」「nR」・大きな数字を読む（2026-10-26）。
            # 和歌山 10/26 11:00 着の2ページ目（7R）：見出しと表の間が狭く、目印の箱の高さが大きい（118）紙で、見出しの「R」（中心 1004）が top（986）の外に落ち、
            # 紙に「7R」がはっきり刷られているのに R が空のまま7人が人に回った。1人目の行の中の「6R-6」「R」の欄は、この下の端より下にある。
            # 上の道で読めたページは通らないので、前に読めていたページの race_no は変わらない。形の確認と2通りの読みの一致がそろった物だけ使う（取り直しの道と同じ守り）
            if not res:
                res = self.read_band(g, its, ah, top, box_center_y(A[0]) - BAND_AH * ah)
            J['race_no'] = res
            # 見出しの「nR」を2通りに読み直して同じ番号のもの。照合の段が別の種類の手がかりとして足す（2026-10-17 松阪・静岡・いわき平・武雄の R が数字と同じ大きさの見出しが「手がかり1つ」で止まった）
            # 照合の段が使うのはほかの手がかりが無いページだけなので、見出しの読み直しで何か読めたページでは動かさない（2026-10-17 汚い紙で遅くなった）
            J['race_nr'] = self.confirm_nr(g, its, ah, box_center_y(A[0])) if not res else []
            with write_then_replace(jf) as tmp, open(tmp, 'w') as fw:
                json.dump(J, fw, ensure_ascii=False)
            if not quiet:
                logger.info(f"{os.path.basename(d)} {J['page']} {res}")


if __name__ == '__main__':
    setup_tool()
    from common.config import book_dir_from_env
    from common.logsetup import add_detail

    add_detail(book_dir_from_env())  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（この段は設定.json を読まないので、入口が環境変数に入れた台帳フォルダを使う）
    _hr = HeaderReader()
    for d in sys.argv[1:]:
        _hr.run_dir(PdfJob(), d)
