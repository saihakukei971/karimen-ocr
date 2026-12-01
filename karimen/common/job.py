"""PDF1本の間だけ覚える物を1つの入れ物にまとめる（2026-10-10。前は common/state.py の IMCACHE と、読み取り・AIの確かめ・Tesseract の
それぞれの部品の中の入れ物に分かれていて、新しいPDFの前に3か所の new_pdf() を呼んで空にしていた）。
・見張りは PDF ごとに PdfJob を新しく作り、読み取り・見出しの読み直し・照合・AIの確かめへ渡す（前のPDFの物を空にし忘れることが無い）
・一括の入口の各段（別の処理）と試験の道具は、それぞれ1つ作って使う"""

import threading
import cv2
from common import image_io
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np


class PdfJob:
    """PDF1本の間だけ覚える物。寿命：PDF1本（見張りは PDF ごとに作り直す）
    ・images：向きをそろえたページの画像（画像の場所 → グレーの画像）。照合・見出しの読み直し・AIの切り抜きが、ディスクから読み直さずに使う
    ・writers：裏で画像を保存しているスレッド（flush で書き終わりを待つ）
    ・ai_noans：AIの答えが返らなかった問い合わせの指紋（このPDFの間は聞き直さない。控えには入れない）
    ・tess_seen：Tesseract の失敗を数えた切り抜きの指紋（照合は1ページ読むごとに前のページの行も読み直すので、同じ切り抜きの失敗を重ねて数えない）
    ・race_logged：レース番号の確認を記録に出したページ (元ファイル, ページ) → 出した文（同じ文を2回出さない。中身が変わったときだけ出し直す。2026-10-17）
    ・ai_probed：AIを残高切れで止めている間に、この紙で試しの1回を許したか（紙ごとに1回だけ。2026-10-17）
    ・ai_stop_noted：この紙で「残高切れのため送っていない」を記録に出したか（紙ごとに1行。2026-10-17）"""

    def __init__(self) -> None:
        """空の入れ物を作る（画像・保存中のスレッド・答えの無かった問い合わせ・数えた切り抜きの指紋は、どれも空から始める）"""
        self.images: dict[str, np.ndarray] = {}
        self.writers: list[threading.Thread] = []
        self.ai_noans: set[str] = set()
        self.tess_seen: set[str] = set()
        self.race_logged: dict[tuple[str, str], str] = {}
        self.ai_probed = False
        self.ai_stop_noted = False
        self.tess_lock = threading.Lock()  # tess_seen を数えるときの鍵（Tesseract は並行して読む）

    def color(self, path: str) -> 'np.ndarray | None':
        """向きをそろえたページの画像をカラー（BGR）で返す。メモリに無ければディスクから読む。無ければ None"""
        g = self.images.get(path)
        return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) if g is not None else image_io.imread(path)

    def flush(self) -> None:
        """裏で書いている画像ファイルを書き終えるまで待つ"""
        while self.writers:
            self.writers.pop().join()
