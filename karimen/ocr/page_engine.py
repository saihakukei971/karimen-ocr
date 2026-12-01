"""ページ全体を読む部品（1つだけ）と、その設定（2026-10-09 pages.py から分けた。2026-10-10 PageEngine にまとめた）。
・PageEngine.get()：部品を1回だけ立ち上げて使い回す。場所探しに渡す画像の大きさ（det_side）は、向きをそろえて読む所（orient.py）が読むたびに決める"""

import os
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from rapidocr import RapidOCR
from ocr import engine as engine_cfg  # 読み取り部品の設定（部品の名前とまぎれないように別の名前で読む）

P = engine_cfg.page()  # ページ全体を読む部品の設定（スレッド数などは ocr\engine.py の1か所で決める。2026-10-08）
# 場所探しに渡す画像の長い辺（部品の既定は「max」指定だと2000に固定される。ここで直接決める）
DET_SIDE = int(os.environ.get('OCR_DET', '2000'))
DET_ENGINE = os.environ.get('OCR_DET_ENGINE', 'openvino')
REC_MINW = int(os.environ.get('OCR_RECW', '96'))  # 正解269人で誤り0を確認済み(2026-10-02)


class PageEngine:
    """ページ全体を読む部品。寿命：起動から終わりまで（立ち上げは重いので1回だけ）
    ・det_side：今の場所探しの大きさ（余白を除いた切り抜きでは、ページ全体と同じ拡大率になるよう小さくする）"""

    def __init__(self) -> None:
        """部品はまだ立ち上げず、場所探しの大きさ（det_side）を既定の DET_SIDE にしておく"""
        self._eng = None
        self.det_side = DET_SIDE

    def get(self) -> RapidOCR:
        """ページ全体を読む部品を返す。初めて呼ばれたときだけ立ち上げる（OCR_DET_ENGINE が openvino なら場所探しは OpenVINO。場所探しの大きさは det_side、文字読みの最低幅は REC_MINW）"""
        if self._eng is None:
            prm = dict(P)
            if DET_ENGINE == 'openvino':
                from rapidocr import EngineType

                prm["Det.engine_type"] = EngineType.OPENVINO  # 場所探しだけOpenVINO（実測で約3倍速く、結果は全741箱で同じ）。文字読みは今の部品のほうが速い
            eng = RapidOCR(params=prm)
            from rapidocr.ch_ppocr_det.utils import DetPreProcess

            d = eng.text_det
            d.get_preprocess = lambda max_wh: DetPreProcess(self.det_side, 'max', d.mean, d.std)
            # 文字読みの最低幅：部品の既定は320（1〜2字の小さな箱も7字分の幅に広げて読むため遅い）
            eng.text_rec.rec_image_shape = [3, 48, REC_MINW]
            self._eng = eng
        return self._eng
