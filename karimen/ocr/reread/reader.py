"""照合のときの読み直しの部品（2026-10-08 構成の作り直しで照合（extract.py）から分け、紙を読む部品として ocr に置いた。2026-10-10 Rereader・TessReader にまとめた）。
・欄の読み直し（整理番号・車番・整理番号の枠）、名前の帯の読み直し、ページの一部の読み直し、Tesseract（3人目の読み手）
・読み取り部品は起動の準備（warm）で立ち上げ、使い回す。設定は ocr/engine.py
・入口（見張りの起動の準備・一括の入口の照合の段・試験の道具）が Rereader を1つだけ作り、照合へ渡す"""

import os
import gc
import re
import traceback
import collections
import cv2
import numpy as np
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from rapidocr import RapidOCR
from ocr import engine
from common.job import PdfJob
from common.catch import catch
from common.text import normalize_text
from common.config import TESS_TIMEOUT  # 1か所を読む待ちの既定の秒（2026-10-10 ここにあった同じ値の写しをやめ、設定の側の1か所を使う）
from ocr.reread.rec import make_rec, _DETOV, _w, RMIN  # noqa: F401  文字読みの部品と小道具（2026-10-09 rec.py へ分けた。RMIN は照合が ocr.reread.reader から読む）
from ocr.reread.cell import reread_digits, reread_car, read_cell  # noqa: F401  欄ごとの読み直し（2026-10-09 cell.py へ分けた。照合が ocr.reread.reader から読む）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Iterator

IMG_KEEP = 8  # 照合で読み直すページの画像を、メモリに持っておく枚数
TESS_THREADS = 8  # Tesseract を同時に動かす数の上限（2026-10-10 名前を付けた。値は前のまま）
TESS_PAD = 12  # Tesseract に渡す切り抜きのまわりに付ける白い余白（画素。2026-10-10 名前を付けた）


class TessReader:
    """整理番号の3人目の読み手（2026-10-06）：Tesseract（RapidOCRとは別の部品）。2回の読みが割れた行だけ、その数字の所を読ませる。
    寿命：起動から終わりまで
    ・path：Tesseract の場所（設定.json の「Tesseractの場所」）。timeout：1か所を読む待ちの秒
    ・fails：読めなかったのではなく部品が失敗した回数（理由→回数）。見張りがページごとに記録に出して空にする
    ・first_trace：fails に数えた失敗のうち、例外で失敗した最初の1件の道筋（記録の詳しい方に出す。あふれないよう1件だけ。2026-10-19）"""

    def __init__(self, path: str, timeout: float = TESS_TIMEOUT) -> None:
        """Tesseract の場所と1か所を読む待ちの秒を覚え、失敗の数を空にする"""
        self.path = path
        self.timeout = timeout
        self.fails: collections.Counter[str] = collections.Counter()
        self.first_trace = ''

    def _fail(self, job: PdfJob, why: str, key: str | None, err: BaseException | None = None) -> None:
        """部品の失敗を理由（why）ごとに fails に数える。同じPDFの中で同じ切り抜き（key）の失敗は最初の1回だけ数える（key が None なら毎回数える）。
        err：例外で失敗したときの例外。数えた中で最初の1件の道筋を first_trace に覚える"""
        with job.tess_lock:
            if key is not None:
                if key in job.tess_seen:
                    return
                job.tess_seen.add(key)
            self.fails[why] += 1
            if err is not None and not self.first_trace:
                self.first_trace = ''.join(traceback.format_exception(err))[-2000:]

    def digits(self, job: PdfJob, crops: list[np.ndarray]) -> list[str]:
        """数字の切り抜き（画像）のリストを、Tesseractで並行して読む。読んだ数字の文字列のリスト（読めない・部品が無い・失敗したときは ''）。
        失敗（時間切れ・終了コードの誤り・動かせない）は '' のうえで fails に数える（前は読めなかったのと同じ扱いで、どこにも残らなかった）。
        同じPDFの中で同じ切り抜きが何度失敗しても、数えるのは最初の1回だけ（記録に出す数を、そのページで増えた分にする）。
        部品が無いことは、見張りの起動のときに確かめて記録に出す"""
        if not crops or not os.path.exists(self.path):
            return [''] * len(crops)
        import subprocess
        import concurrent.futures
        import hashlib

        def one(c: np.ndarray) -> str:
            """切り抜き1つに白い余白を付けて Tesseract で読み、数字だけの文字列を返す。失敗したときは fails に数えて ''"""
            key = None  # 切り抜きの指紋（同じ行は、どのページの照合でも同じ切り抜きになる）。作れなかったときは毎回数える
            caught: list[BaseException] = []
            with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                c = cv2.copyMakeBorder(c, TESS_PAD, TESS_PAD, TESS_PAD, TESS_PAD, cv2.BORDER_CONSTANT, value=255)
                png = cv2.imencode('.png', c)[1].tobytes()
                key = hashlib.sha1(png).hexdigest()
                r = subprocess.run([self.path, 'stdin', 'stdout', '--psm', '7', '-c', 'tessedit_char_whitelist=0123456789'], input=png, capture_output=True, timeout=self.timeout)
            if caught:
                e = caught[0]
                # 動かせない理由は、種類だけでなく中身の文まで出す（許可が無い・部品の形が違う等をログだけで見分ける。2026-10-19）
                self._fail(job, '時間切れ' if isinstance(e, subprocess.TimeoutExpired) else f'動かせない（{type(e).__name__}: {e}）', key, e)
                return ''
            if r.returncode != 0:  # 失敗したときの出力は読みとして使わない
                self._fail(job, f'終了コード{r.returncode}', key)
                return ''
            return re.sub(r'\D', '', r.stdout.decode('utf-8', 'ignore'))

        with concurrent.futures.ThreadPoolExecutor(min(TESS_THREADS, len(crops))) as ex:
            return list(ex.map(one, crops))


class Rereader:
    """照合のときの読み直しの部品をまとめて持つ。寿命：起動から終わりまで（部品の立ち上げは重いので1回だけ）
    ・rec：欄の読み直しの文字読みの部品
    ・tess：Tesseract（3人目の読み手）
    ・_name：名前の帯と、ページの一部の読み直しに使う部品（初めて使うときに作る。1つを共用してメモリを節約）
    ・_pages：照合で読み直すページの画像（画像の場所 → カラーの画像）。最大 IMG_KEEP 枚
    ・_bands：名前の帯の読み直しの結果（(画像の場所, 帯, 倍率) → 読んだ文字の一覧）。同じ帯を2回読まない"""

    def __init__(self, tess_path: str, tess_timeout: float = TESS_TIMEOUT) -> None:
        """欄の読み直しの部品と Tesseract の読み手を作る。名前の帯の部品は初めて使うときに作る"""
        self.rec = make_rec()
        self.tess = TessReader(tess_path, tess_timeout)
        self._name = None
        self._pages: dict[str, np.ndarray | None] = {}
        self._bands: dict[tuple[str, tuple[int, ...], float], list[str]] = {}

    def warm(self) -> None:
        """照合で使う部品を立ち上げ、遅い1回目を済ませる（見張りの起動時に呼ぶ）"""
        w = np.full((120, 400, 3), 255, np.uint8)
        cv2.putText(w, '12345', (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 3)
        self.rec(w, use_det=False, use_cls=False, use_rec=True)
        self.reocr(w, 0, 0, 400, 120, 1.0)
        job = PdfJob()  # 立ち上げのためだけの入れ物（帯の画像をメモリから渡す）
        job.images['__warm__'] = w[:, :, 0].copy()
        list(self.band(job, '__warm__', [0, 0, 400, 120]))
        self._pages.clear()
        self._bands.clear()

    def name_engine(self) -> RapidOCR:
        """名前の帯と、ページの一部の読み直しに使う部品を返す（初めて呼ばれたときに作る）"""
        if self._name is None:
            self._name = _w(RapidOCR(params=engine.name(_DETOV)))  # 設定は ocr\engine.py（2026-10-08）
        return self._name

    def band(self, job: PdfJob, path: str, box: list[int]) -> 'Iterator[list[str]]':
        """行の帯を切り出し、1倍・1.5倍・2倍で読み直した文字を全部返す（名前・級班・年齢の照合用）"""
        if path not in self._pages:
            if len(self._pages) >= IMG_KEEP:
                self._pages.clear()
            self._pages[path] = job.color(path)
        img = self._pages[path]
        name = self.name_engine()
        x0_, y0_, x1_, y1_ = box
        c = img[max(0, y0_) : y1_, max(0, x0_) : x1_]  # pyright: ignore[reportOptionalSubscript]  画像が無いと None（照合の側で人に回る）
        for sc in (1.5, 1.0, 2.0):  # 1.5倍で合えばそこで終わり（呼び出し側が合った時点で止める）。合わなければ前と同じく3つの倍率をすべて読む
            k_ = (path, tuple(box), sc)
            if k_ not in self._bands:
                r = name(cv2.resize(c, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC))
                self._bands[k_] = [normalize_text(t) for t in (r.txts or [])]  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
                del r
                # 2026-11-04 Python 3.14は大きな画像のゴミの片付けを溜める。照合の1回で帯を何十回も読み直すと片付けが追いつかず、
                # 四日市 11/3 16:36 着の紙で帯114回に 2.5GB→4.5GB と増えて見張りが落ちた。1回ごとに片付けると 294MB→712MB で止まり、秒は変わらない（ocr/pages.py・judge/result.py と同じ片付け）
                gc.collect()
            yield self._bands[k_]

    def reocr(self, img: 'Any', xa: float, ya: float, xb: float, yb: float, scale: float) -> 'list[dict[str, Any]]':
        """画像の一部を切り出して拡大し、文字の場所探し＋読み取りをやり直す。座標はページの座標に戻して返す"""
        full = self.name_engine()  # 名前の帯の読み直しと同じ設定の部品なので1つを共用（メモリ節約）
        xa, ya = max(0, int(xa)), max(0, int(ya))
        c = img[ya : int(yb), xa : int(xb)]
        if c.size == 0:
            return []
        c = cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        r = full(c)
        out = []
        for b, t, sc in zip(r.boxes if r.boxes is not None else [], r.txts or [], r.scores or []):  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
            out.append(dict(box=[[xa + float(x) / scale, ya + float(y) / scale] for x, y in b], txt=t, score=float(sc), n=normalize_text(t)))
        return out
