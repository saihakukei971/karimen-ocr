"""照合のときの読み直しで使う文字読みの部品と、その小道具（2026-10-09 reader.py から分けた。中身は元のまま）。
・make_rec：欄の読み直しの部品を作る（照合の読み直しの部品 Rereader が1つだけ作って持つ）。_w：文字読みの最低幅をそろえる。RMIN：読みの確からしさの下限
・向きをそろえた画像を読むのは、PDF1本の入れ物（common/job.py の PdfJob.color）"""

import os
import traceback
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from rapidocr import RapidOCR
from ocr import engine
from common.catch import catch

RECW = int(os.environ.get('OCR_RECW_X', '96'))  # 照合で使う読み取り部品の最低幅（本体と同じ考え方。既定320は小さな箱を広げすぎて遅い）
DETOV_PROBLEM = ''
DETOV_TRACE = ''  # 使えなかったときの道筋（起動の記録の詳しい方に出す。2026-10-19）
_caught: list[BaseException] = []
with catch(Exception, _caught.append):  # 場所探しはOpenVINO（入っていれば）。読み取り本体と同じ。2026-10-19 try/except をなくす（精髄 04 I15）
    from rapidocr import EngineType
    import openvino  # noqa

    _DETOV = {"Det.engine_type": EngineType.OPENVINO} if os.environ.get('OCR_DET_ENGINE', 'openvino') == 'openvino' else {}
if _caught:
    _DETOV = {}
    DETOV_PROBLEM = f'{type(_caught[0]).__name__}: {_caught[0]}'
    DETOV_TRACE = ''.join(traceback.format_exception(_caught[0]))[-2000:]


def _w(e: RapidOCR) -> RapidOCR:
    """文字読みの部品の最低幅を RECW にそろえ、同じ部品を返す（部品の既定320は小さな箱を広げすぎて遅い）"""
    e.text_rec.rec_image_shape = [3, 48, RECW]
    return e


def make_rec() -> RapidOCR:
    """欄の読み直しの部品を作る。設定は ocr/engine.py の1か所で決める（2026-10-08）"""
    return _w(RapidOCR(params=engine.rec()))


# レース番号の手がかりに使う読みの確からしさの下限。似た字の読み違い（A→4、縦線→1 など）は確からしさが低く出るので使わない
RMIN = 0.7
