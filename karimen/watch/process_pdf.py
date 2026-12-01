"""PDFを1本読む（受付控えへ写す→ページを読む→見出しの読み直し→照合→AIの確かめ→結果を置く）（2026-10-08 構成の作り直しで見張りから分けた。2026-10-10 PdfProcessor にまとめた）。
ページごとの記録（page_report・row_check・settle_report）は 2026-10-19 に watch/page_log.py へ移した
読み取りと照合の部品は、起動の準備（watch/startup.py）が作って PdfProcessor に渡す
2026-10-10 開発の基準との照合で直したこと
・AIの確かめが例外になっても、そのページは機械の読みのまま置いて続ける（「異常」と呼び出しの道筋を記録。前は PDF1本ごと失敗した）
・照合は Judge.run（引数の形を組み立てずに呼ぶ口）で呼び、Tesseract の失敗は Judge.take_tess_fails で受け取る
・AIの記録の区分は、文の言葉でなく値（judge/ai/check.py の AiNote）で受け取る
・結果の CSV を置けない（ほかのソフトで開いている）ときは、1秒あけて3回までやり直し、だめなら同じ名前のまま次の回に置き直す（別名は使わない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from ocr.pages import PageReader
    from ocr.header_race import HeaderReader
    from judge.result import Judge
    from judge.ai.check import AiChecker
    from watch.base.config import WatchConfig

import os
import re
import csv
import glob
import time
import shutil
import datetime
import traceback
from common.catch import catch, chained
from watch.base.log import Recorder, winpath
from watch.base.ledger import sha
from common.job import PdfJob  # PDF1本の間だけ覚える物（PDF ごとに新しく作る）
from common.fileio import write_then_replace
from common import image_io  # 読めなかった画像を取り出してページの記録に載せる（2026-10-19）
from watch import page_log  # ページごとの記録（2026-10-19 PdfProcessor の page_report・row_check・settle_report を移した）
from watch import mediation_log  # 整理番号のマスタ（あっせんの表）と照らせなかったページの記録（2026-10-22）
from watch.check_text import race_no_note  # noqa: F401  R番号の決まり方の文（試験が process_pdf から読む。2026-10-17 check_text.py へ移した）
from watch.check_text import missed  # 車番の決まらなかった読み落としの行か（人が確かめるに数える。2026-10-20）


RESULT_WRITE_RETRIES = 3
RESULT_WRITE_WAIT_SEC = 1.0


def write_csv(rows_csv: str, out: str) -> None:
    """結果のCSVを置く（一時ファイル→名前変更。書きかけを置かない）"""
    with write_then_replace(out) as tmp:
        shutil.copy(rows_csv, tmp)


class PdfProcessor:
    """PDF1本を読む（受付控えに写す→ページごとに読み取り・見出しの読み直し・照合→結果を置く。AIの確かめは紙1本の最後のページで1回。2026-10-28）。寿命：起動から終わりまで
    ・cfg：見張りの設定（受付控え・作業フォルダ・読取結果フォルダ）
    ・pages・header・judge・ai：読み取り（PageReader）・見出しの読み直し（HeaderReader）・照合の入口（Judge）・AIの確かめ（AiChecker）。起動の準備で作った物
    ・rec：記録（今どのページのどの工程かも持つ）
    ・pending_out：置けなかった結果の CSV（置く先 → 置く元の結果の CSV の場所）。retry_pending が次の回に同じ名前で置き直す（2026-10-10）
    ・pending_fails：置き直しでも置けなかった回数と最後の理由（置く先 → (回数, 理由)）。置けた・やめたときの記録に出す（2026-10-19 前は毎回黙っていた）"""

    def __init__(self, cfg: 'WatchConfig', pages: 'PageReader', header: 'HeaderReader', judge: 'Judge', ai: 'AiChecker', rec: Recorder) -> None:
        """起動の準備（watch/startup.py）が1回だけ作った読み取り・照合・AIの部品を受け取って覚える"""
        self.cfg = cfg
        self.rec = rec
        self.pages = pages
        self.header = header
        self.judge = judge
        self.ai = ai
        self.pending_out: dict[str, str] = {}
        self.pending_fails: dict[str, tuple[int, str]] = {}

    def ailog(self, m: object) -> None:
        """AIの確かめ（judge/ai/check.py）の記録を書く。区分（正常・注意）と記録の種類（ev）は、AIの確かめが文に付けた値（AiNote の kubun・ev）を使う。
        値の無い文は「正常」・ev='ai'（2026-10-10 開発の基準との照合で直した。前は文の中の言葉（人に回す・上限など）で区分を決めていた）"""
        kubun = getattr(m, 'kubun', '正常')
        ev = getattr(m, 'ev', 'ai')
        m = str(m).strip()
        extra: dict[str, Any] = {}
        hit = re.search(r'AIに(\d+)行を送った', m)
        if hit:
            extra['ai_rows'] = int(hit[1])
        if self.ai.fail_detail:
            extra['fail_detail'] = dict(self.ai.fail_detail)
        self.rec.log(
            m,
            区分=kubun,
            工程='AI',
            ページ=self.rec.where['page'],
            ev=ev,
            **extra,
        )

    def place_result(self, src: str, out: str) -> bool:
        """結果の CSV（src）を置く先（out）に置く。置けない（ほかのソフトで開いている等）ときは RESULT_WRITE_WAIT_SEC 秒あけて RESULT_WRITE_RETRIES 回までやり直し、
        それでもだめなら pending_out に残して「注意」を1回出す（次の回に retry_pending が同じ名前で置き直す。別名は使わない）。置けたかを返す
        （2026-10-10。前は置けないと例外になり、3回で PDF の全員を人が打つ扱いになった）"""
        why = ''
        fails: list[BaseException] = []  # やり直しの間に置けなかった例外（2026-10-19 try/except をなくす。やり直しで置けたときも回数と理由を記録に出す。前は黙っていた）
        for n in range(RESULT_WRITE_RETRIES + 1):
            caught: list[BaseException] = []
            catch(OSError, caught.append)(write_csv)(src, out)  # 2026-10-19 try/except をなくす（精髄 04 I15）。置けなければ caught に入る
            if not caught:
                break
            fails.append(caught[0])
            why = f'{type(caught[0]).__name__}: {caught[0]}'
            if n < RESULT_WRITE_RETRIES:
                time.sleep(RESULT_WRITE_WAIT_SEC)
        else:
            with chained(fails[-1]):
                if out not in self.pending_out:
                    self.rec.log(
                        f'結果の CSV を置けなかった（ほかのソフトで開いている）。閉じれば次の回に置き直す。{len(fails)}回試し、{RESULT_WRITE_WAIT_SEC:g}秒ずつ待った。'
                        f'置く先: {winpath(out)}。理由: {why}',
                        区分='注意',
                        工程='結果',
                        ev='result_busy',
                        out=out,
                        why=why,
                        tries=len(fails),
                        trace=''.join(traceback.format_exception(fails[-1]))[-2000:],
                    )
                self.pending_out[out] = src
            return False
        if fails:
            with chained(fails[-1]):
                self.rec.log(
                    f'結果の CSV を置くのに{len(fails)}回失敗し、{RESULT_WRITE_WAIT_SEC:g}秒ずつ待ってやり直して置けた（ほかのソフトが開いていた恐れ）。置く先: {winpath(out)}。最後の理由: {why}',
                    区分='注意',
                    工程='結果',
                    ev='result_retried',
                    out=out,
                    why=why,
                    tries=len(fails),
                    trace=''.join(traceback.format_exception(fails[-1]))[-2000:],
                )
        if self.pending_out.pop(out, None) is not None:
            self.rec.log(f'前に置けなかった結果の CSV を置いた: {winpath(out)}{self._pending_note(out)}', 工程='結果', ev='result_placed_later', out=out)
        return True

    def _pending_note(self, out: str) -> str:
        """置き直しでも置けなかった回数と最後の理由の文（無ければ空）。数えた分は外す（2026-10-19）"""
        n, why = self.pending_fails.pop(out, (0, ''))
        return f'（それまでに置き直しで{n}回置けなかった。最後の理由: {why}）' if n else ''

    def retry_pending(self) -> None:
        """前に置けなかった結果の CSV（pending_out）を、同じ名前で置き直す（見張りが毎回呼ぶ）。置けたら「正常」を記録して外す。"""
        for out, src in list(self.pending_out.items()):
            if not os.path.exists(src):
                self.pending_out.pop(out)
                self.rec.log(
                    f'置けなかった結果の CSV の元が無くなったので、置き直しをやめた（同じPDFを読み直したときは、その結果が置かれる）。'
                    f'置く先: {winpath(out)}。元: {winpath(src)}{self._pending_note(out)}',
                    区分='注意',
                    工程='結果',
                    対象=os.path.basename(out),
                    ev='result_pending_gone',
                    out=out,
                )
                continue
            caught: list[BaseException] = []
            catch(OSError, caught.append)(write_csv)(src, out)  # 2026-10-19 try/except をなくす（精髄 04 I15）。まだ置けなければ数えて次の回（毎回は出さない）
            if caught:
                self.pending_fails[out] = (self.pending_fails.get(out, (0, ''))[0] + 1, f'{type(caught[0]).__name__}: {caught[0]}')
                continue
            self.pending_out.pop(out)
            self.rec.log(f'前に置けなかった結果の CSV を置いた: {winpath(out)}{self._pending_note(out)}', 工程='結果', 対象=os.path.basename(out), ev='result_placed_later', out=out)

    def _image_notes(self, page: str) -> None:
        """読めなかった画像（common/image_io.py が数えた物）を、場所ごとに1行「注意」で記録に出す（2026-10-19。前は黙って画像なしで続けていた）"""
        for path, (why, n) in image_io.take_not_read().items():
            self.rec.log(
                f'画像が読めない（{n}回）: {winpath(path)}。理由: {why}。呼んだ処理は画像なしで続けた。例外の道筋は台帳フォルダの 詳しい記録_日付.log',
                区分='注意',
                工程='読取',
                ページ=page,
                ev='image_unread',
                path=path,
                n=n,
            )

    def process(self, path: str, h: str) -> dict[str, Any]:
        """1つのPDFを読む。1ページ読むごとに、そこまでの結果でCSVを書き直す（10枚のPDFでも1枚目の結果をすぐ置く）。
        CSVの「状態」列：読み取り中(k/N)＝まだ後ろのページがある（後のページとの照合で判定が変わることがある。AIの確かめもまだ）／完了
        AIの確かめは最後のページ（状態が完了の照合の後）で1回だけ呼ぶ（2026-10-28。途中のページの答えは最後の照合で使い直すだけで、待ちだけが延びていた）
        ページの照合の失敗（page_error）は、このPDFの処理の中で1ページにつき1回だけ記録に出す（照合は控えから出したページの失敗も毎回返す）"""
        stem = os.path.splitext(os.path.basename(path))[0]
        key = f'{stem}__{h[:8]}'
        day = datetime.date.today().strftime('%Y%m%d')
        os.makedirs(os.path.join(self.cfg.recv_dir, day), exist_ok=True)
        copy = os.path.join(self.cfg.recv_dir, day, key + '.pdf')
        shutil.copy2(path, copy)
        if sha(copy) != h:
            raise RuntimeError('写しの中身が元と違う（コピー中に元が変わった）')
        t = time.time()
        cdir = os.path.join(self.cfg.cache_dir, key)
        os.makedirs(cdir, exist_ok=True)
        # 前に同じPDFを読んだ作業フォルダが残っていたら、古いページの読み（p*.json）と結果を消す。残すと1ページ目の照合で古い全ページを照合して
        # AIにもまとめて送り、1ページ目の結果が遅れる（2026-10-04 武雄：10/2の読みが残っていて1ページ目まで37.2秒。AIの答えの控え ai_cache.json は残す）
        for f_ in glob.glob(os.path.join(cdir, 'p*.json')) + glob.glob(os.path.join(cdir, 'result.csv*')):
            os.remove(f_)
        job = PdfJob()  # このPDFの間だけ覚える物（向きをそろえた画像・AIの答えが返らなかった問い合わせ・Tesseract の失敗を数えた切り抜き）。前のPDFの物は持ち越さない
        self.rec.where['stage'] = '画像の取り出し'
        pages, how = self.pages.load_pages(copy, os.path.basename(self.cfg.cache_dir.rstrip('/')) + '_' + key)
        self._image_notes('')  # PDF を画像にする間に読めなかった画像（描き直した画像など）
        out = os.path.join(self.cfg.out_dir, stem + '.csv')
        if os.path.exists(out):
            # 同じ名前の結果がすでにある：同じ中身のPDFの結果（途中で見張りを止めて「読み取り中」のまま残った分など）なら同じ名前に上書きする。
            # 中身が違うPDFのときだけ指紋を付けて別名にする（2026-10-05 佐世保：読んでいる途中で見張りを起動し直し、1ページだけの結果が元の名前に残り、
            # 全ページの結果が指紋付きの別名に出た）
            prev, caught = '', []
            with catch((OSError, ValueError, csv.Error), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。読めなければ prev は空のまま
                prev = next(csv.DictReader(open(out, encoding='utf-8-sig')), {}).get('元ファイル', '')
            if caught:
                with chained(caught[0]):
                    self.rec.log(
                        f'同じ名前の前の結果のCSVが読めないので、この結果は指紋付きの別名で置く。前の結果: {winpath(out)}。理由: {type(caught[0]).__name__}: {caught[0]}',
                        区分='注意',
                        工程='結果',
                        ev='prev_result_unreadable',
                        out=out,
                        trace=''.join(traceback.format_exception(caught[0]))[-2000:],
                    )
            if prev != key + '.pdf':
                out = os.path.join(self.cfg.out_dir, key + '.csv')
        tmp = os.path.join(cdir, 'result.csv')
        anchors = []
        rows = []
        first = None
        seen: dict[str, Any] = {}  # 記録に出したページの確定の数（後ろのページの照合で変わったら出す。2026-10-17）
        err_logged: set[tuple[str, str]] = set()  # 記録に出したページの失敗 (PDF, ページ)。同じページの失敗は、PDF1本の処理の中で1回だけ出す（2026-10-10）
        N = len(pages)
        for k, (name, g) in enumerate(pages, 1):  # 次のページを裏で同時に読む形は、CPUの取り合いで速くならず1ページ目が遅れた（2026-10-02実測）ため使わない
            tp = time.time()
            self.rec.where['page'] = f'{k}/{N}'
            self.rec.where['stage'] = '文字の読み取り'
            anchors.append(self.pages.ocr_image(job, g, name, cdir, copy))
            t1_ = time.time()
            self.rec.where['stage'] = 'R番号の確かめ読み'
            self.header.run_dir(job, cdir, only=name, quiet=True)
            t2_ = time.time()
            t3_ = t4_ = t2_
            if anchors[-1] == 0:
                self.rec.log(
                    f'登録番号が見つからないページ（成績表など出走表ではない紙か、汚れて読めない紙）・{time.time() - tp:.1f}秒',
                    工程='読取',
                    ページ=f'{k}/{N}',
                    ev='page_noanchor',
                    sec=round(time.time() - tp, 2),
                )
            if sum(anchors) == 0:
                continue
            self.rec.where['stage'] = '名簿との照合'
            self.judge.errors.clear()
            rows = self.judge.run([cdir], tmp, f'読み取り中({k}/{N})' if k < N else '完了', True, job)
            t3_ = time.time()
            tf_ = self.judge.take_tess_fails()
            if tf_:  # 整理番号の3人目の読み手（Tesseract）が失敗した（読めなかったのではない）
                self.rec.log(
                    '整理番号の3人目の読み手（Tesseract）が失敗した（読み取りは続ける。その行はAIか人に回る）。'
                    + '・'.join(f'{k_}{v_}回' for k_, v_ in sorted(tf_.items()))
                    + '。対処: 続くときは、パソコンが混んでいないか・Tesseract の入れ直しを確かめる',
                    区分='異常',
                    工程='照合',
                    ページ=f'{k}/{N}',
                    ev='tess_fail',
                    fails=tf_,
                    trace=getattr(self.judge, 'tess_fail_trace', ''),  # そのページで最初に例外で失敗した1件の道筋（judge/result.py が take_tess_fails と同時に入れ替える。2026-10-19）
                )
            for pdf_, pg_, e_, tb_ in self.judge.errors:
                # 2026-10-10：照合は控えから出したページの失敗も返すので、このPDFの処理で記録に出したページは飛ばす（同じページの失敗は1回だけ出す）
                if (pdf_, pg_) in err_logged:
                    continue
                err_logged.add((pdf_, pg_))
                self.rec.log(f'このページの照合で失敗した（このページは人が紙を見て打つ。ほかのページは続ける）。エラー: {e_}', 区分='異常', 工程='照合', ページ=f'{k}/{N}', ev='page_error', trace=tb_)
            self.rec.where['stage'] = 'AIでの確かめ'
            if rows and k == N:  # 2026-10-28 AIの確かめは最後のページで1回だけ（仮メン入力は状態が完了の結果しか読まない。ページごとに待つと汚い紙で1枚6〜8秒延びた）
                ai_caught: list[BaseException] = []  # 共通の catch は受けた例外を BaseException として渡す（2026-10-19 型の検査に合わせた）
                with catch(Exception, ai_caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。道筋は受けた例外から出す（前の format_exc と同じ文）
                    if self.ai.run(tmp, cdir, job, self.ailog):  # 要確認の行だけAIで確かめ、機械と一致した行を確定にする（結果を置く前に済ませる）
                        rows = list(csv.DictReader(open(tmp, encoding='utf-8-sig')))
                if ai_caught:  # AIの確かめの失敗で、PDF1本を失敗にしない（2026-10-10 開発の基準との照合で直した）。道筋は trace に残す
                    e = ai_caught[0]
                    with chained(e):  # 記録や結果の読み直しで別の例外が起きても、道筋に AI の失敗をつなぐ（2026-10-19）
                        self.rec.log(
                            f'AIでの確かめで失敗した（このページは機械の読みのまま置き、読み取りは続ける。要確認の行は人が確かめる）。エラー: {type(e).__name__}: {e}。'
                            '対処: 続くときは、台帳フォルダの AI使用量.json と、作業フォルダの AIの答えの控え（ai_cache.json）が開けるかを確かめる',
                            区分='異常',
                            工程='AI',
                            ページ=f'{k}/{N}',
                            ev='ai_error',
                            trace=''.join(traceback.format_exception(e)),
                        )
                        rows = list(csv.DictReader(open(tmp, encoding='utf-8-sig')))
            t4_ = time.time()
            self._image_notes(f'{k}/{N}')  # このページの読み・確かめ読み・AI の切り抜きで読めなかった画像
            if anchors[-1] or any(r.get('ページ') == name for r in rows):  # 登録番号が無いページも、結果に「人が打つ」の行を置いたときは記録に出す
                md_ = next((v for (_, p_), v in self.judge.mediation_pages.items() if p_ == name), None)  # このページを整理番号のマスタと照らした数（2026-10-22）
                ai_on = getattr(self.ai, 'enabled', False)  # AI を使う設定か（途中のページで AI に送る行を確かめ待ちに数える。2026-10-28）
                page_log.page_report(self.rec, k, N, name, rows, cdir, time.time() - tp, dict(読み取り=t1_ - tp, 見出し=t2_ - t1_, 照合=t3_ - t2_, AI=t4_ - t3_), seen, md_, ai_on)
            if rows:
                page_log.settle_report(self.rec, k, N, rows, seen)
            if rows and k == N:  # 紙1本の終わりに、整理番号の照合を飛ばしたページを場・日付・訳ごとに1行（2026-10-22）
                mediation_log.skipped(self.rec, N, self.judge.mediation_pages)
                mediation_log.schedule_pages(self.rec, N, self.judge.schedule_pages)  # R番号を予定表と照らしたページを1行ずつ（2026-10-26）
            if rows:
                self.rec.where['stage'] = '結果を置く'
                if self.place_result(tmp, out) and first is None:
                    first = time.time() - t
                    self.rec.log(f'1ページ目の結果を置いた（読み始めから{first:.1f}秒）: {winpath(out)}', 工程='結果', ページ=f'{k}/{N}', ev='first_result', sec=round(first, 2), out=out)
        page_log.note_bad_total(self.rec, seen, N)  # 行の場所の控えが読めなかったページの数（2ページ以上のとき。2026-10-19）
        self.rec.where['stage'] = '後片付け'
        job.flush()
        if sum(anchors) == 0:
            return dict(状態='対象外', ページ数=N, 所要秒=f'{time.time() - t:.1f}', 受付控え=copy, メモ='登録番号＋期が見つからない')
        if not rows:
            return dict(状態='対象外', ページ数=N, 所要秒=f'{time.time() - t:.1f}', 受付控え=copy, メモ='仮メンの行が取れない（あっせん表など）')
        # 選手を読み取れなかったページ（人が打つ）。車番の決まらなかった読み落としの行は、ページは読めているので入れず、人が確かめるに数える（2026-10-20
        # 取手 10/20 14:34 の5R：7番車の行を読み落とし、読み取り終了の行が「人が確かめる0人」「読み取れないページ: p01」と出た）
        miss = [r for r in rows if missed(r)]
        bad_pages = sorted({r['ページ'] for r in rows if not r.get('車番') and not missed(r)})
        real = [r for r in rows if r.get('車番')]
        ok = sum(1 for r in real if r['判定'].startswith('確定'))
        st = '読取済' if real else '仮メンらしいが読めない'
        memo = ('読み取れないページ（人が打つ）: ' + ','.join(bad_pages)) if bad_pages else ''
        memo += f' 画像の取り出し:{how} 1ページ目まで{first:.1f}秒' if first is not None else f' 画像の取り出し:{how}'
        return dict(
            状態=st,
            ページ数=N,
            行数=len(real) + len(miss),
            確定=ok,
            要確認=len(real) - ok + len(miss),
            所要秒=f'{time.time() - t:.1f}',
            結果ファイル=out,
            受付控え=copy,
            メモ=memo.strip(),
            _first=f'{first:.1f}' if first is not None else '-',
            _how=how,
            _memo2=('読み取れないページ（人が打つ）: ' + ','.join(bad_pages)) if bad_pages else '',
        )
