"""見張りの起動と繰り返し（2026-10-08 構成の作り直しで見張り（watcher.py）から分けた。2026-10-09 起動の準備を watch/startup.py、
名簿の毎日の作り直しを watch/base/roster_daily.py、未分類を1回見る処理を watch/intake.py へ分けた。中身と順番は変えていない。
2026-10-09 設定と状態・記録・台帳・名簿の毎日の作り直しを watch/base/ へ。2026-10-10 Watcher にまとめた）。
・起動：記録の出し先 → 例外の仕掛け → 二重起動の鍵 → 起動の記録 → 古い記録を消す → 開催場マスタの確かめ → 名簿の準備 → 部品の準備 →
  名簿の作り直しを裏で始める（2026-11-04 前回が起動し直しで、名簿が今日作った物なら飛ばす） → 台帳を読む
・繰り返し：名簿の確かめ → 書けなかった台帳の行と結果を置き直す → 未分類フォルダを見て、書き終わったPDFを1本ずつ読む →
  （2026-11-04 手が空いてメモリが目安を超えていれば、止めた記録を出して終わる） → 少し待つ"""

import os
import time
import datetime
import traceback
from common.catch import catch, chained
from watch.base.log import RECYCLED, Recorder, winpath
from watch.base.ledger import Ledger
from watch.base.roster_daily import RosterDaily
from watch import startup
from watch.intake import Intake
from watch.intake_health import recycle_why
from watch.base import log as sysinfo  # 使用メモリ（起動し直すかを決める）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from common.config import Settings
    from watch.base.config import WatchConfig
    from watch.process_pdf import PdfProcessor

RECYCLE_EXIT = 75  # 2026-11-04 見張りがメモリのために自分で終わったときの終了コード。起動.bat はこの番号のときだけ最初に戻って起動し直す


class Watcher:
    """見張り。起動の準備をして、手で止める（Ctrl+C・画面を閉じる）まで未分類フォルダを見続ける。寿命：起動から終わりまで
    ・settings：設定.json（Settings）。cfg：見張りの設定（WatchConfig）
    ・stop_why：見張りを止めた理由（Ctrl+C は「手で止めた」。画面を閉じた・止める合図は、起動の準備の仕掛けが書き換える）
    ・recycle：手が空いた回にメモリが目安を超えて、自分で終わったか（2026-11-04）"""

    def __init__(self, settings: 'Settings', cfg: 'WatchConfig') -> None:
        """設定を覚える（部品は run の中で、記録の出し先を用意してから作る）"""
        self.settings = settings
        self.cfg = cfg
        self.stop_why = '手で止めた'
        self.recycle = False

    def run(self) -> None:
        """見張りを始める。手で止める（Ctrl+C・画面を閉じる）か、手が空いた回にメモリが目安を超えるまで戻らない"""
        cfg = self.cfg
        rec = Recorder.setup(cfg.book_dir)  # 記録の出し先を用意する（settings/logging.json のとおり。2026-10-08 loguru に替えた）
        startup.install_handlers(self, rec)
        lockf = startup.take_lock(cfg, rec)  # noqa: F841  見張りが終わるまで持つ（手放すと鍵が外れる）
        last_stop = startup.log_start(cfg, rec)
        rec.cleanup()  # 古い記録を消す（起動時）
        venues = startup.check_venues(self.settings, rec)
        daily = RosterDaily(cfg, rec)
        roster = startup.prepare_roster(cfg, daily, rec)
        proc = startup.prepare_parts(cfg, self.settings, roster, venues, rec)
        if last_stop and last_stop[0] == RECYCLED and startup.roster_made_today(cfg.roster_file):
            # 2026-11-04 起動し直しのたびに名簿を作り直さない（毎朝のバックアップから約380秒かかる）。毎日の定時の作り直しは今のまま動く
            rec.log(f'起動し直しの後で、名簿は今日作った物なので、起動のときの名簿の作り直しは飛ばした: {winpath(cfg.roster_file)}', 工程='名簿', 対象='', ev='roster_skip')
        else:
            daily.job = daily.start()  # 起動時に名簿を作り直す（裏で。終わったら読み直す）
        daily.sched = datetime.date.today() if datetime.datetime.now().strftime('%H:%M') >= cfg.roster_time else None  # 今日の定時の分は起動時の分で済ませる

        ledger = Ledger(cfg.ledger_file, rec)  # 台帳（ほかのソフトが開いていて書けない行は貯めて、次の回に書き足す。2026-10-10）
        ws = Intake(cfg, ledger, proc.process, rec)  # 見張りが繰り返しのあいだ覚えておく物
        read_any = False  # 2026-11-04 起動してから1本でも読んだか（読んでいなければ起動し直さない。recycle_why）

        while True:
            ws.did = False
            # 2026-10-19 try/except をなくす（精髄 04 I15）。名簿の確かめ・置き直し・1回見るの失敗は共通の catch が受け、下で理由・道筋・対処を記録して続ける。
            # 記録の中で別の例外が起きても、道筋に受けた失敗をつなぐ（chained）。1回見る・待つの間に手で止めた（KeyboardInterrupt）ときは止めた記録を出して終わる
            caught: list[BaseException] = []
            with catch(Exception, caught.append):
                daily.tick(roster, proc.judge)
            if caught:
                e = caught.pop()
                with chained(e):
                    rec.log(
                        f'名簿の確かめでエラー（読み取りは続ける。名簿は今のまま使う）: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        区分='異常',
                        工程='名簿',
                        対象='',
                        ev='roster_error',
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    )
            with catch(Exception, caught.append):
                # 前の回に書けなかった台帳の行と結果の CSV を置き直す（Excel で開いていた等。2026-10-10）
                ledger.flush_pending()
                proc.retry_pending()
            if caught:
                e = caught.pop()
                with chained(e):
                    rec.log(
                        f'書けなかった台帳・結果の置き直しでエラー（読み取りは続ける。次の回にもう一度置き直す）: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        区分='異常',
                        工程='結果',
                        対象='',
                        ev='retry_error',
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    )
            with catch((KeyboardInterrupt, Exception), caught.append):
                ws.scan_once()
            if caught and isinstance(caught[0], KeyboardInterrupt):
                self._log_stop(rec, ledger, proc, ws)  # 2026-10-20 置けていない物があれば先に出す
                break
            if caught:
                e = caught.pop()
                with chained(e):
                    rec.log(
                        f'見張りの中でエラー（見張りは続ける）。工程: {rec.where["stage"] or "-"}。エラー: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        区分='異常',
                        工程='見張り',
                        ページ=rec.where['page'],
                        ev='watch_error',
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    )
            # 2026-11-04 手が空いた回にメモリが目安を超えていたら、止める記録を出して終わる（起動.bat が起動し直す）。
            # 紙を読むたびにメモリが積み上がって減らず、長く回すと上限 4,500MB に届くため。置けていない物が残る回は起動し直さない（recycle_why）
            read_any = read_any or ws.did
            why_ = recycle_why(ws, ledger, proc, daily, sysinfo.mem_used_gb(), cfg.recycle_mb, read_any)
            if why_:
                self.stop_why, self.recycle = why_, True
                self._log_stop(rec, ledger, proc, ws, ev='watch_recycle')
                break
            with catch(KeyboardInterrupt, caught.append):
                time.sleep(cfg.after_read_sec if ws.did else cfg.interval)  # 何か読んだ直後は、すぐ次を見る（読んでいる間に届いたPDFを待たせない）
            if caught:
                self._log_stop(rec, ledger, proc, ws)  # 2026-10-20 置けていない物があれば先に出す
                break

    def _log_stop(self, rec: Recorder, ledger: Ledger, proc: 'PdfProcessor', ws: Intake, ev: str = 'watch_stop') -> None:
        """見張りを止めた記録を出す。台帳・結果・読込済へまだ置けていない物と、開けなかったPDFが残っていれば、先に「注意」の1行で出す"""
        # 2026-11-04 最後の行の出来事の名前を ev で受ける（起動し直すときは watch_recycle。次の起動が前回の止まり方を見分けるのに使う）
        # 2026-10-20 前は止めるときに残っていた物を黙って捨てていた（台帳の行と結果はメモリにだけ持つので、止めると置かれない）。
        # 置く動きは変えず、何が残ったか・現場がすることを記録に足す。前回の止まり方は記録の最後の出来事で決めるので、見張りを止めた行を必ず最後にする
        left: list[str] = []
        if ledger.pending:
            left.append(f'台帳.csv に書けていない行 {len(ledger.pending)}行（書けなかった回数 {ledger.fails}回。この行は台帳に残らない）')
        for out, src in proc.pending_out.items():
            n, why = proc.pending_fails.get(out, (0, ''))
            left.append(f'置けていない結果の CSV {winpath(out)}（元: {winpath(src)}。置き直しで置けなかった回数 {n}回' + (f'・最後の理由: {why}' if why else '') + '）')
        for p in ws.to_move:
            left.append(f'読込済へ移せていない元のPDF {os.path.basename(p)}（未分類に残るので、次に起動したときにもう一度読む）')
        for p, (_, n, why) in ws.unopened.items():
            left.append(f'開けなかったPDF {os.path.basename(p)}（{n}回・最後の理由: {why}。未分類に残るので、次に起動したときにもう一度見る）')
        if left:
            rec.log(
                '見張りを止めたので、次の物は置かないまま終わる: ' + '／'.join(left) + '。対処: 結果の CSV・台帳.csv・PDF を開いているソフトを閉じてから見張りを起動し直す。'
                '置けていない結果の CSV は、元（作業フォルダの result.csv）を置く先へ写す（中身は同じ）',
                区分='注意',
                工程='終了',
                対象='',
                ev='stop_left',
                rows=len(ledger.pending),
                outs=list(proc.pending_out),
                pdfs=list(ws.to_move) + list(ws.unopened),
            )
        rec.log(f'見張りを止めた（{self.stop_why}）', 工程='終了', 対象='', ev=ev)
