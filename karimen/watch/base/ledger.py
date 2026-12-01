"""台帳（台帳.csv）・PDFの指紋と書き終わりの確かめ・読み終わったPDFの移動（2026-10-08 構成の作り直しで見張りから分けた。2026-10-10 台帳を Ledger にまとめた）"""

import os
import csv
import time
import hashlib
import shutil
import datetime
import traceback
from common.catch import catch, chained
from watch.base.log import Recorder, winpath

WRITE_TRIES = 3
WRITE_GAP_SEC = 1.0
COLS = ['受付日時', '元のファイル', '大きさ', '指紋', '状態', 'ページ数', '行数', '確定', '要確認', '所要秒', '結果ファイル', '受付控え', 'メモ']


class Ledger:
    """台帳（台帳.csv）。1本のPDFを読むたびに1行足す。寿命：起動から終わりまで"""

    def __init__(self, path: str, rec: Recorder | None = None) -> None:
        """台帳.csv の場所を覚える（ファイルは1行目を書くときに作る）"""
        self.path = path
        self.rec = rec
        self.pending: list[dict[str, object]] = []
        self.told = False
        self.fails = 0  # 2026-10-19 「注意」を出してから書き足せるまでに、書けなかった回数（書き足した記録にまとめて出す）

    def _write(self, rows: list[dict[str, object]]) -> None:
        """台帳に行をまとめて足す。ファイルが無ければ見出しの行も書く（BOM 付き。足すときは BOM を付けない）。書けなければ OSError"""
        new = not os.path.exists(self.path)
        with open(self.path, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            new and w.writeheader()  # pyright: ignore[reportUnusedExpression]  新しく作ったときだけ見出しの行を書く（書き方は元のまま）
            w.writerows(rows)

    def _try(self, rows: list[dict[str, object]], tries: int) -> bool:
        """rows を書く。書けなければ WRITE_GAP_SEC あけて tries 回までやり直す。書けたら True。
        ほかのソフト（Excel など）が台帳.csv を開いていると書けない（2026-10-10。前は例外のまま見張りの中のエラーになり、その行は台帳に残らなかった）"""
        err: BaseException | None = None
        for n in range(tries):
            caught: list[BaseException] = []
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                self._write(rows)
                return True
            if caught:
                err = caught[0]
                self.fails += 1
                if n + 1 < tries:
                    time.sleep(WRITE_GAP_SEC)
        if self.rec is not None and not self.told and err is not None:
            with chained(err):  # 2026-10-19 jsonl の trace に例外の道筋も残す（前は型と文だけ）
                self.told = True
                self.rec.log(
                    f'台帳.csv に書けなかった（ほかのソフトで開いている）。閉じれば次の回に書き足す（書けていない行 {len(rows)}行）。理由: {type(err).__name__}: {err}。'
                    f'場所: {winpath(self.path)}。続くときの対処: 台帳.csv を開いているソフト（Excel など）を閉じる',
                    区分='注意',
                    工程='結果',
                    対象='',
                    ev='ledger_busy',
                    rows=len(rows),
                    trace=''.join(traceback.format_exception(err)),
                )
        return False

    def add(self, **kw: object) -> None:
        """台帳に1行足す。kw は列の名前（COLS）と値。無い列は空。前に書けなかった行があれば、先に書き足す（行の順は前のまま）。"""
        self.pending.append({k: kw.get(k, '') for k in COLS})
        self.flush_pending(WRITE_TRIES)

    def flush_pending(self, tries: int = 1) -> None:
        """書けなかった行（pending）を台帳に書き足す。見張りの毎回の繰り返しで呼ぶ（そのときは待たずに1回だけ試す）。無ければ何もしない"""
        if not self.pending:
            return
        rows = self.pending
        if not self._try(rows, tries):
            return
        if self.told and self.rec is not None:
            # 2026-10-19 「注意」の後に黙ってやり直していた回数を、書き足せたときにまとめて出す
            self.rec.log(
                f'台帳.csv に書けなかった行を書き足した（{len(rows)}行。それまでに書けなかった回数 {self.fails}回）', 工程='結果', 対象='', ev='ledger_flushed', rows=len(rows), fails=self.fails
            )
        elif self.fails and self.rec is not None:  # 2026-10-19 前は黙っていた：1回目で書けず、やり直しで書けたとき
            self.rec.log(
                f'台帳.csv に1回目で書けず、やり直して書けた（{len(rows)}行。書けなかった回数 {self.fails}回）',
                区分='注意',
                工程='結果',
                対象='',
                ev='ledger_retry_ok',
                rows=len(rows),
                fails=self.fails,
            )
        self.pending, self.told, self.fails = [], False, 0

    def load(self) -> list[dict[str, str]]:
        """台帳の全部の行を読んで返す（起動のとき、読んだPDFの指紋を覚えるため）。台帳が無ければ空"""
        if not os.path.exists(self.path):
            return []
        return list(csv.DictReader(open(self.path, encoding='utf-8-sig')))


def sha(p: str) -> str:
    """ファイルの中身の指紋（SHA-256 の16進64文字）を返す。同じ中身のPDFを見分けるのに使う（1MB ずつ読むので大きなPDFでもメモリを食わない）"""
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def has_eof(p: str) -> bool:
    """PDFの終わりの印（%%EOF）が、ファイルの最後の2048バイトの中にあるかを返す。無ければ書き込みの途中か壊れたPDF"""
    with open(p, 'rb') as f:
        f.seek(0, 2)
        n = f.tell()
        f.seek(max(0, n - 2048))
        return b'%%EOF' in f.read()


def move_done(path: str, h: str, done_dir: str, seen: dict[tuple[str, int, int], str], rec: Recorder) -> bool:
    """読み終わった元のPDFを読込済フォルダ（done_dir）へ移す。同じ名前があれば指紋を付ける。移せなければ False（次の回にもう一度）。
    seen：見張りが調べたファイルの状態（移したファイルの印を消す）。rec：記録"""
    if not done_dir or not os.path.exists(path):
        return True
    day = datetime.date.today().strftime('%Y%m%d')
    dd = os.path.join(done_dir, day)
    os.makedirs(dd, exist_ok=True)
    dst = os.path.join(dd, os.path.basename(path))
    stem_, n_ = os.path.splitext(os.path.basename(path))[0], 1
    while os.path.exists(dst):  # 同じPDFを何回入れても上書きしない（2回目は指紋付き、3回目からは番号も付ける）
        dst = os.path.join(dd, f'{stem_}__{h[:8]}' + (f'_{n_}' if n_ > 1 else '') + '.pdf')
        n_ += 1
    caught: list[BaseException] = []
    with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        shutil.move(path, dst)
        rec.log(f'元のPDFを読込済へ移した: {winpath(dst)}', 工程='移動', 対象=os.path.basename(path), ev='moved', dst=dst)
        # 移したファイルの「見た」印を消す。消さないと、同じPDF（同じ名前・大きさ・更新時刻）を入れ直したときに素通りして未分類に残る（2026-10-05 の試験で見つけた）
        for k_ in [k_ for k_ in seen if k_[0] == path]:
            seen.pop(k_)
        return True
    if caught:
        e = caught[0]
        with chained(e):  # 2026-10-19 理由に例外の型と移す先を足し、jsonl の trace に例外の道筋も残す（前は文だけ）
            rec.log(
                f'元のPDFを読込済へ移せなかった（結果は置いた。次の回にもう一度移す）。理由: {type(e).__name__}: {e}。移す先: {winpath(dst)}。続くときの対処: PDFを開いているソフトを閉じる',
                区分='注意',
                工程='移動',
                対象=os.path.basename(path),
                ev='move_fail',
                dst=dst,
                trace=''.join(traceback.format_exception(e)),
            )
        return False
