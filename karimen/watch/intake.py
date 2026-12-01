"""未分類フォルダを1回見て、書き終わったPDFを1本ずつ読む（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。中身は変えていない）。
見張りが覚えておく物（前に読んだ指紋・待っているPDF・失敗の回数・移せなかったPDF・調べたファイルの状態）は Intake が持ち、繰り返しのあいだ持ち続ける（2026-10-10 Intake にまとめた）。
2026-10-10 scan_once を段ごとに名前を付けた関数に分けた（文の順と結果は前と同じ）。開けないPDFは、そのPDFだけ飛ばして次へ進む。"""

import os
import glob
import time
import datetime
import traceback
from common.catch import catch, chained
from watch.base.log import Recorder, now, winpath
from watch.base.ledger import Ledger, sha, has_eof, move_done
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Callable
    from watch.base.config import WatchConfig
from watch.base import log as sysinfo  # 使用メモリ（記録に出す）


STEP_OF_STAGE = {
    '文字の読み取り': '読取',
    'R番号の確かめ読み': '読取',
    '画像の取り出し': '読取',
    'AIでの確かめ': 'AI',
    '結果を置く': '結果',
    '名簿との照合': '照合',
}
from watch.intake_health import IntakeHealth, MEM_LIMIT_MB  # noqa: F401  秒・メモリの注意（2026-10-19 intake_health.py へ移した）

BROKEN = 'PDFが壊れている可能性'  # 2026-11-04 台帳の状態の文（書くときと、起動のときに読み直すときの1か所）


class Intake(IntakeHealth):
    """未分類フォルダを見て、書き終わったPDFを1本ずつ読む。寿命：起動から終わりまで（覚えた物を繰り返しのあいだ持ち続ける）
    ・cfg：見張りの設定（フォルダの場所）。ledger：台帳。process：PDF1本の処理（PdfProcessor.process。試験では身代わり）。rec：記録
    ・done_hash：読み終わった・対象外・失敗にした指紋 → 台帳の行。pending：見つけたがまだ読めていないファイル → 何回目か
    ・fails：指紋 → 読み取りに失敗した回数。lastsize：終わりの印が無いPDFの、前の回の大きさ。to_move：移せなかった元のPDF → 指紋
    ・seen：(パス, 大きさ, 更新時刻) → 結果。同じ状態のファイルを毎回調べ直さない
    ・found：見つけたPDF → 見張りが最初に見つけた時刻（time.time の秒）。読み取り開始の「見つけてから n 秒」に使い、読んだら・消えたら外す
    ・did：この回に何か読んだか（読んだ直後は、すぐ次を見る）
    ・broken_rows：壊れていると台帳に書いたPDFの (場所, 大きさ)（2026-11-04）"""

    def __init__(self, cfg: 'WatchConfig', ledger: Ledger, process: 'Callable[[str, str], dict[str, Any]]', rec: Recorder) -> None:
        """部品と、繰り返しのあいだ覚える物の入れ物を用意する（属性の意味はクラスの説明）"""
        self.cfg = cfg
        self.rec = rec
        self.ledger = ledger
        self.process = process
        rows = ledger.load()
        self.done_hash = {r['指紋']: r for r in rows if r['状態'] in ('読取済', '対象外', '失敗')}
        # 2026-11-04 壊れていると台帳に書いたPDF（場所, 大きさ）。見張りが起動し直しても、同じPDFの行を台帳に二重に書かない
        self.broken_rows = {(r['元のファイル'], r['大きさ']) for r in rows if r['状態'] == BROKEN}
        self.pending = {}
        self.fails = {}
        self.lastsize = {}
        self.to_move = {}
        self.seen: dict[tuple[str, int, int], str] = {}
        self.found: dict[str, float] = {}
        self.unreadable: set[tuple[str, int, int]] = set()
        self.unopened: dict[str, list[Any]] = {}  # 開けなかったPDF → [最初に開けなかった時刻, 回数, 最後の理由]（開けた・消えたときの行に出す。2026-10-19）
        self.mem_over = False
        self.did = False

    def _vanished(self, p: str, e: BaseException | None = None) -> None:
        """見つけたが読む前に消えたPDF（誰かが動かした・消した）を、記録と台帳に残し、待ちの一覧から外す。例外 e で気づいたときは理由と道筋も残す（2026-10-19）"""
        why = f'。理由: {type(e).__name__}: {e}' if e else ''
        trace = ''.join(traceback.format_exception(e))[-2000:] if e else ''
        msg = f'読む前にPDFが消えた（誰かが動かした・消した）。読まない{why}{self._unopened_note(p)}'
        self.rec.log(msg, 区分='注意', 工程='受付', 対象=os.path.basename(p), ev='vanished', trace=trace)
        self.ledger.add(受付日時=now(), 元のファイル=p, 状態='読む前に消えた')
        self.pending.pop(p, None)
        self.found.pop(p, None)

    def scan_once(self) -> None:
        """未分類フォルダを1回見て、書き終わったPDFを読む。手で止めた（KeyboardInterrupt）・思わぬ例外は、呼んだ側（見張りの繰り返し）が受ける。"""
        self._write_alive()
        self._retry_moves()
        self.check_memory()
        cand = self._new_files()
        if cand:
            time.sleep(self.cfg.write_wait_sec)  # 書き込み途中かどうか：少しあけて（既定3秒）大きさを見直す
        for p, size, k in cand:
            size2 = self._finished_size(p, size, k)
            if size2 is None:
                continue
            self.pending.pop(p, None)
            h = self._fingerprint(p, k)
            if h is None:
                continue
            if self._same_file_again(p, h, k):
                continue
            self._read(p, size2, k, h)

    def _write_alive(self) -> None:
        """生存.txt に今の時刻を書く（止まったことに気づくための印）"""
        with open(os.path.join(self.cfg.book_dir, '生存.txt'), 'w', encoding='utf-8') as f:
            f.write(now() + '\n')

    def _retry_moves(self) -> None:
        """前の回に読込済へ移せなかった元のPDFを、もう一度移す"""
        for p_, h_ in list(self.to_move.items()):
            if move_done(p_, h_, self.cfg.done_dir, self.seen, self.rec):
                self.to_move.pop(p_)

    def _new_files(self) -> list[tuple[str, int, tuple[str, int, int]]]:
        """未分類フォルダのPDFのうち、前の回から状態の変わった物を、小さい順に (パス, 大きさ, 状態) で返す。前の回までに見つけて、読む前に消えた物は記録に残す"""
        files = [p for p in glob.glob(os.path.join(self.cfg.in_dir, '**', '*'), recursive=True) if p.lower().endswith('.pdf') and os.path.isfile(p)]
        # 前回までに見つけて、読む前に消えたもの（開けないまま消えたPDFも。2026-10-19 前は黙っていた）
        for p in list(self.pending) + [q for q in self.unopened if q not in self.pending]:
            if not os.path.exists(p):
                self._vanished(p)
        cand = []
        for p in files:
            caught: list[BaseException] = []
            st = catch(FileNotFoundError, caught.append, default=None)(os.stat)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。一覧を取った後に消えたPDFは飛ばす
            if caught:
                with chained(caught[0]):
                    self._gone_after_list(p, caught[0])
                continue
            k = (p, st.st_size, st.st_mtime_ns)
            if k in self.seen:
                continue
            cand.append((p, st.st_size, k))
            self.found.setdefault(p, time.time())  # 見張りが最初に見つけた時刻（書き込みの途中で待っても、最初の時刻のまま）
        cand.sort(key=lambda c: c[1])  # 小さい（ページの少ない）PDFから先に読む：汚い長いPDFの後ろで待たせない
        return cand

    def _gone_after_list(self, p: str, e: BaseException) -> None:
        """一覧を取った後に消えたPDFを記録に出す（2026-10-19。前は黙って飛ばした）。前の回から待っているPDFなら「読む前に消えた」として台帳にも残す（2回出さない）"""
        if p in self.pending:
            self._vanished(p, e)
            return
        self.rec.log(
            f'未分類フォルダの一覧を取った後、大きさを調べる前にPDFが消えた（誰かが動かした・消した）。読まずに飛ばす（また入れば次の回に読む）。理由: {type(e).__name__}: {e}',
            区分='注意',
            工程='受付',
            対象=os.path.basename(p),
            ev='vanished_after_list',
            trace=''.join(traceback.format_exception(e))[-2000:],
        )

    def _cannot_open(self, p: str, k: tuple[str, int, int], e: OSError) -> None:
        """開けないPDF（ほかのソフトが開いている・権限が無い等）を、同じ状態のファイルにつき1回だけ「注意」で記録に出す。
        読んだ印は付けないので、次の回にもう一度見る（2026-10-10。前は例外のままその回の残りのPDFを読まず、小さい順なので毎回先頭で止まりえた）"""
        u = self.unopened.setdefault(p, [time.time(), 0, ''])  # 毎回数え、開けた・消えたときにまとめて出す（2026-10-19 前は2回目からは黙っていた）
        u[1] += 1
        u[2] = f'{type(e).__name__}: {e}'
        if k in self.unreadable:
            return
        self.unreadable.add(k)
        self.rec.log(
            f'PDFを開けないので、このPDFは飛ばして次のPDFへ進む（次の回にもう一度見る）。理由: {type(e).__name__}: {e}。続くときの対処: PDFを開いているソフトを閉じる・ファイルの権限を確かめる',
            区分='注意',
            工程='受付',
            対象=os.path.basename(p),
            ev='pdf_unreadable',
            trace=''.join(traceback.format_exception(e))[-2000:],  # 2026-10-19 道筋も詳しい方の記録に残す
        )

    def _unopened_note(self, p: str) -> str:
        """開けなかった回数・分・最後の理由の文（開けなかったことが無ければ空）。数えた分は外す（2026-10-19）"""
        u = self.unopened.pop(p, None)
        return f'。前に{u[1]}回・{(time.time() - u[0]) / 60:.1f}分開けなかった（最後の理由: {u[2]}）' if u else ''

    def _finished_size(self, p: str, size: int, k: tuple[str, int, int]) -> int | None:
        """PDFが書き終わったかを見る。書き終わっていれば今の大きさを返す。書き込み途中・終わりの印が無い・壊れている・消えた・開けないときは None（記録は出す）"""
        caught: list[BaseException] = []
        size2 = catch(FileNotFoundError, caught.append, default=None)(os.path.getsize)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えたら下で記録
        if caught:
            with chained(caught[0]):
                self._vanished(p, caught[0])
            return None
        n = self.pending.get(p, 0) + 1
        if size2 != size or size == 0:
            self.pending[p] = n
            self.rec.log(f'PDFを書き込んでいる途中なので、書き終わるのを待つ（{n}回目）', 工程='受付', 対象=os.path.basename(p), ev='wait_write', n=n)
            return None
        caught = []
        eof = catch(OSError, caught.append, default=None)(has_eof)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えた・開けないは下で分ける
        if caught:
            self._open_failed(p, k, caught[0])
            return None
        if not eof:
            if self.lastsize.get(p) != size2:
                n = 1  # 前の回から大きさが変わった＝まだ書いている。数え直す
            self.lastsize[p] = size2
            if n < self.cfg.eof_tries:
                self.pending[p] = n
                self.rec.log(f'PDFの終わりの印が無いので、書き終わるのを待つ（{n}回目。{self.cfg.eof_tries}回目で人に回す）', 区分='注意', 工程='受付', 対象=os.path.basename(p), ev='wait_eof', n=n)
                return None
            self.pending.pop(p, None)
            self.found.pop(p, None)  # 読まずに人に回す：同じ名前で入れ直したら、見つけた時刻を数え直す
            self.seen[k] = 'broken'
            if (p, str(size2)) in self.broken_rows:
                # 2026-11-04 前の起動で壊れていると台帳に書いたPDFと同じ場所・同じ大きさ（見張りが起動し直した後など）。終わりの印の確かめは今までどおりして、台帳には書き足さない
                self.rec.log(
                    f'前に壊れていると台帳に書いたPDFと同じ（同じ場所・同じ大きさ）。読まずに人に回したまま、台帳には書き足さない。対処: スキャンし直して入れ直す{self._unopened_note(p)}',
                    区分='注意',
                    工程='受付',
                    対象=os.path.basename(p),
                    ev='broken_again',
                )
                return None
            self.broken_rows.add((p, str(size2)))
            self.rec.log(
                f'PDFが壊れている（終わりの印が無いまま大きさが変わらない）。読まずに人に回す。対処: スキャンし直して入れ直す{self._unopened_note(p)}',
                区分='異常',
                工程='受付',
                対象=os.path.basename(p),
                ev='broken_pdf',
            )
            self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 状態=BROKEN, メモ='終わりの印(%%EOF)が無い。スキャンし直してください')
            return None
        return size2

    def _fingerprint(self, p: str, k: tuple[str, int, int]) -> str | None:
        """PDFの中身の指紋を返す。消えた・開けないときは None（記録は出す）"""
        caught: list[BaseException] = []
        h = catch(OSError, caught.append, default=None)(sha)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えた・開けないは下で分ける
        if not caught:
            return h
        self._open_failed(p, k, caught[0])
        return None

    def _open_failed(self, p: str, k: tuple[str, int, int], e: BaseException) -> None:
        """PDFを開いて調べる（終わりの印・指紋）ときの失敗を、消えていたら「読む前に消えた」、ほかは「開けない」として記録に出す（2026-10-19 try/except をなくす）"""
        with chained(e):
            if isinstance(e, FileNotFoundError):
                self._vanished(p, e)
            elif isinstance(e, OSError):
                self._cannot_open(p, k, e)

    def _same_file_again(self, p: str, h: str, k: tuple[str, int, int]) -> bool:
        """前に読んだ同じファイル（読込済フォルダを使わない設定で、見張りを止めて再開したとき）なら True（何もしない）。"""
        if h in self.done_hash and self.done_hash[h].get('元のファイル') == p and not self.cfg.done_dir:
            self.seen[k] = 'done'
            self.found.pop(p, None)
            # 2026-10-20 前は開けなかった数えを黙って捨てていた。読まないので開けた行が無く、ここで回数・分・最後の理由を出してから外す
            note = self._unopened_note(p)
            if note:
                self.rec.log(f'前に開けなかったPDFが開けたが、前に読んだ同じファイル（読込済フォルダを使わない設定）なので読まない{note}', 工程='受付', 対象=os.path.basename(p), ev='unopened_done')
            return True  # 読込済フォルダを使わない設定で、見張りを止めて再開したとき：前に読んだ同じファイル。何もしない
        if h in self.done_hash:
            # 同じ中身のPDFがまた入った：もう一度読んで結果を出し直す（何回でも試験できるように。2026-10-05。
            # 前は読まずに読込済へ移していた）
            self.rec.log('前に読んだPDFと同じ中身。もう一度読んで結果を出し直す', 工程='受付', 対象=os.path.basename(p), ev='same_again')
        return False

    def _read(self, p: str, size2: int, k: tuple[str, int, int], h: str) -> None:
        """PDFを1本読む：開始を記録に出し、PDF1本の処理を呼び、失敗なら _failed、読めたら _finished"""
        self.rec.where.update(file=os.path.basename(p), page='', stage='受付')
        mt_ = datetime.datetime.fromtimestamp(k[2] / 1e9)  # ファイルの更新日時
        # 2026-10-17 取手 15:35：更新日時はエクスプローラーで写しても元のまま（FAX が届いた時刻）残り、見張りが止まらずに動いていたのに
        # 「608.7秒待った」と出た。待った秒は、見張りが最初に見つけた時刻から数える（更新日時は別に出す）
        t_ = time.time()
        f_ = self.found.get(p, t_)  # 見張りが最初に見つけた時刻（見つけた記録が無ければ今）。読み取りの失敗のやり直しでも最初の時刻から数えるので、外すのは読み終えた・人に回した時（2026-10-17）
        seen_ = f'{datetime.datetime.fromtimestamp(f_):%Y-%m-%d %H:%M:%S}'
        self.rec.log(
            f'読み取り開始（見張りが見つけた時刻 {seen_}・見つけてから {t_ - f_:.1f}秒・ファイルの更新日時 {mt_:%Y-%m-%d %H:%M:%S}・大きさ {size2 / 1024:.0f}KB・指紋 {h[:8]}）'
            + self._unopened_note(p),  # 開けなかった回数・分（2026-10-19）
            工程='受付',
            ev='read_start',
            size=size2,
            placed=f'{mt_:%Y-%m-%d %H:%M:%S}',
            found=seen_,
            wait_sec=round(t_ - f_, 1),
            sha8=h[:8],
        )
        self.did = True
        caught: list[BaseException] = []  # 共通の catch は受けた例外を BaseException として渡す（2026-10-19 型の検査に合わせた）
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。失敗はこのPDFだけ数えて見張りは続ける
            res = self.process(p, h)
        if caught:
            with chained(caught[0]):
                self._failed(p, size2, k, h, caught[0])
            return
        self._finished(p, size2, k, h, res)  # pyright: ignore[reportPossiblyUnboundVariable]  失敗のときは上で戻る

    def _failed(self, p: str, size2: int, k: tuple[str, int, int], h: str, e: BaseException) -> None:
        """読み取りに失敗したPDF：失敗の回数を数えて記録に出し、決まりの回数に届いたら台帳に「失敗」と書いて人に回す"""
        self.fails[h] = self.fails.get(h, 0) + 1
        self.rec.log(
            f'読み取りに失敗した（{self.fails[h]}回目）。止まった工程: {self.rec.where["stage"] or "-"}。エラー: {type(e).__name__}: {e}。'
            + (
                f'{self.cfg.fail_tries}回失敗したので、このPDFは人が紙を見て打つ。見張りは続ける。対処: PDFを開いて中身を見る・スキャンし直す'
                if self.fails[h] >= self.cfg.fail_tries
                else '次の回にもう一度読む。見張りは続ける'
            ),
            区分='異常',
            工程=STEP_OF_STAGE.get(self.rec.where['stage'], '受付'),
            ページ=self.rec.where['page'],
            ev='read_fail',
            n=self.fails[h],
            stage=self.rec.where['stage'],
            trace=''.join(traceback.format_exception(e))[-2000:],  # 2026-10-19 例外を受けた外で呼ぶので、例外から道筋を出す（前の format_exc と同じ文）
        )
        self.rec.sep()
        self.rec.where.update(file='', page='', stage='')
        if self.fails[h] >= self.cfg.fail_tries:
            self.found.pop(p, None)  # 人に回した：同じ名前で入れ直したら、見つけた時刻を数え直す
            self.seen[k] = 'fail'
            self.done_hash[h] = dict(元のファイル=p)
            self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 指紋=h, 状態='失敗', メモ=str(e)[:200])

    def _finished(self, p: str, size2: int, k: tuple[str, int, int], h: str, res: 'dict[str, Any]') -> None:
        """読み終えたPDF：元のPDFを読込済へ移し、台帳に1行足し、終わりの行（と、秒・メモリが目安を超えたときの「注意」）を記録に出す"""
        self.seen[k] = 'done'
        self.found.pop(p, None)  # 読み終えた
        self.done_hash[h] = dict(元のファイル=p, 結果ファイル=res.get('結果ファイル', ''))
        if not move_done(p, h, self.cfg.done_dir, self.seen, self.rec):
            self.to_move[p] = h
        self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 指紋=h, **res)
        ng_ = int(res.get('要確認') or 0)
        used_ = sysinfo.mem_used_gb()  # 分からないときは理由（sysinfo.WHY['VmRSS']）も文に載せる（2026-10-19 前は「不明」だけ）
        mem_ = sysinfo.gb(used_) + (f'（分からない理由: {sysinfo.WHY.get("VmRSS", "-")}）' if used_ is None else '')
        if res['状態'] == '読取済':
            msg_ = (
                f'読み取り終了: {res.get("ページ数")}ページ {res.get("行数")}人 → 確定{res.get("確定")}人・人が確かめる{ng_}人／{res["所要秒"]}秒'
                f'（1ページ目まで{res.get("_first", "-")}秒）／結果: {winpath(res.get("結果ファイル", ""))}' + (f'／{res["_memo2"]}' if res.get('_memo2') else '') + f'／使用メモリ {mem_}'
            )
        elif res['状態'] == '対象外':
            msg_ = f'読み取り終了: 仮メンではない紙（{res.get("メモ", "")}）。結果は作らない／{res.get("ページ数")}ページ {res["所要秒"]}秒'
        else:
            msg_ = f'読み取り終了: 仮メンらしいが選手を1人も読めない。人が紙を見て打つ／{res.get("ページ数")}ページ {res["所要秒"]}秒'
        self.rec.log(
            msg_,
            区分='注意' if ng_ or res.get('_memo2') or res['状態'] not in ('読取済', '対象外') else '正常',
            工程='完了',
            ev='read_end',
            state=res['状態'],
            pages=res.get('ページ数'),
            rows=res.get('行数', 0),
            ok=res.get('確定', 0),
            check=ng_,
            sec=float(res['所要秒']),
            first=res.get('_first', ''),
            out=res.get('結果ファイル', ''),
            how=res.get('_how', ''),
            used_gb=round(used_ or 0, 1),
        )
        self._check_slow(float(res['所要秒']))
        self.check_memory()
        self.rec.sep()
        self.rec.where.update(file='', page='', stage='')
