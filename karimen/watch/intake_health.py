"""見張りの処理の重さの注意（PDF1本の秒・使用メモリ）。Intake が受け継いで使う。
2026-10-19 watch/intake.py の Intake から、中身を変えずに移した（try/except をなくして記録を足すと、intake.py が350行を超えるため）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from watch.base.config import WatchConfig
    from watch.base.ledger import Ledger
    from watch.base.log import Recorder
    from watch.base.roster_daily import RosterDaily
    from watch.intake import Intake
    from watch.process_pdf import PdfProcessor
from watch.base import log as sysinfo  # 使用メモリ（記録に出す）

MEM_LIMIT_MB = 4500


def recycle_why(ws: 'Intake', ledger: 'Ledger', proc: 'PdfProcessor', daily: 'RosterDaily', used_gb: float | None, limit_mb: float, read_any: bool) -> str | None:
    """見張りが自分で終わって起動し直してよいときだけ、記録に出す訳の文を返す。だめなら None（2026-11-04）"""
    # 2026-11-04 起動し直すのは、メモリが目安を超えたうえで、止めても置けない物が残らない回だけ（何も読んでいない・書き込み途中・読込済へ移せていない・
    # 開けなかったPDFが無い・台帳に書けていない行が無い・置けていない結果が無い・名簿の作り直しが走っていない）
    if not limit_mb or used_gb is None or used_gb * 1024 <= limit_mb:
        return None
    # 2026-11-04 起動してから1本も読んでいなければ起動し直さない（メモリは紙を読んで増えるので、起動し直しても減らない。
    # 起動直後のメモリが目安を超えている設定・部品のときに、何も読まない回のたびに起動し直しが続くのを止める）
    if not read_any:
        return None
    if ws.did or ws.pending or ws.to_move or ws.unopened or ledger.pending or proc.pending_out or daily.job is not None:
        return None
    return f'メモリが多いので起動し直す（{used_gb * 1024:.0f}MB・目安 {limit_mb:g}MB）'


class IntakeHealth:
    """PDF1本の秒と見張りの使用メモリが目安を超えたら「注意」を出す。cfg・rec・mem_over は受け継いだ Intake が持つ"""

    cfg: 'WatchConfig'
    rec: 'Recorder'
    mem_over: bool

    def _check_slow(self, sec: float) -> None:
        """PDF1本の秒が目安（設定の「1本の時間の注意_秒」）を超えたら「注意」を出す（2026-10-10）"""
        if sec <= self.cfg.slow_pdf_sec:
            return
        self.rec.log(
            f'PDF1本の読み取りに{sec:.1f}秒かかった（目安 {self.cfg.slow_pdf_sec:g}秒を超えた）。続くときの対処: ほかの重い処理が動いていないか・空きメモリを確かめ、記録_日付.jsonl を開発者に渡す',
            区分='注意',
            工程='完了',
            ev='slow_pdf',
            sec=sec,
            limit=self.cfg.slow_pdf_sec,
        )

    def check_memory(self) -> None:
        """見張りの処理の使用メモリ（RSS）が目安（設定の「見張りのメモリの注意_MB」）を超えたら「注意」を出す（2026-10-10）。"""
        gb_ = sysinfo.mem_used_gb()
        if gb_ is None:
            return
        mb = gb_ * 1024
        if mb <= self.cfg.mem_warn_mb:
            self.mem_over = False
            return
        if self.mem_over:
            return
        self.mem_over = True
        self.rec.log(
            f'見張りの使用メモリが多い: {mb:.0f}MB（目安 {self.cfg.mem_warn_mb:g}MB・上限 {MEM_LIMIT_MB:,}MB。上限を超えると見張りが止められる）。'
            # 2026-11-04 手が空いた回に見張りが自分で起動し直すようにしたので、人に頼む文を、起動し直しが効いていないときの対処に直した
            f'見張りは手が空いた回に、{self.cfg.recycle_mb:g}MB を超えていれば自分で起動し直す（設定の「見張りの起動し直し_MB」）。'
            '続くときの対処: PDFを読んでいない間に、画面を閉じて起動.bat で起動し直し、記録_日付.jsonl を開発者に渡す',
            区分='注意',
            工程='見張り',
            対象='',
            ev='mem_high',
            mb=round(mb),
            limit=self.cfg.mem_warn_mb,
        )
