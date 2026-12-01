"""選手名簿の毎日の作り直し（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。2026-10-10 RosterDaily にまとめた）。
名簿づくり data/make_roster.py を別の処理として動かし、終わったら読み直す。古すぎる名簿は記録に出す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import TextIO
    from data.roster import Roster
    from judge.result import Judge
    from watch.base.config import WatchConfig

import os
import csv
import sys
import time
import datetime
import subprocess
from common.catch import catch
from watch.base.log import Recorder, winpath
from watch import mediation_log  # 整理番号のマスタ（あっせんの表）の読み直しの記録（2026-10-22）


class RosterDaily:
    """選手名簿の毎日の作り直し（名簿づくり data/make_roster.py を別の処理として動かし、終わったら読み直す）。寿命：起動から終わりまで
    ・cfg：見張りの設定（名簿の場所・毎日の更新時刻・台帳フォルダ）。rec：記録（古い記録は名簿の作り直しと同じ時刻に消す）
    ・job：動いている名簿づくり (処理, 記録ファイル)。無ければ None
    ・sched：名簿づくりを始めた日（その日の定時の分は済み）
    ・bad：読めなかった名簿の更新時刻（同じ名簿の読めない知らせを2回出さない）
    ・old：名簿が古いと記録に出した日（1日1回だけ出す）"""

    def __init__(self, cfg: 'WatchConfig', rec: Recorder) -> None:
        """設定と記録を覚え、名簿づくりの段取りの印を空にする（属性の意味はクラスの説明）"""
        self.cfg = cfg
        self.rec = rec
        self.job: tuple[subprocess.Popen[bytes], TextIO] | None = None
        self.sched: datetime.date | None = None
        self.bad = 0.0
        self.old: datetime.date | None = None
        self.gone: datetime.date | None = None
        self.started = 0.0
        self.med_bad: dict[str, float] = {}  # 読めなかった整理番号のマスタの更新時刻（同じファイルの読めない知らせを2回出さない。2026-10-22）
        self.med_old: datetime.date | None = None  # 整理番号のマスタが無い・古いと記録に出した日（1日1回だけ出す。2026-10-26）

    def start(self) -> 'tuple[subprocess.Popen[bytes], TextIO]':
        """名簿づくり（data/make_roster.py）を別の処理として始める。終わるのは待たない。(処理, 記録ファイル) を返す"""
        lf = open(os.path.join(self.cfg.book_dir, f'名簿づくり_{datetime.date.today():%Y%m%d}.txt'), 'a', encoding='utf-8')
        self.started = time.time()
        return subprocess.Popen([sys.executable, '-m', 'data.make_roster', self.cfg.conf_path], stdout=lf, stderr=subprocess.STDOUT, cwd=self.cfg.here), lf

    def finish(self, job: 'tuple[subprocess.Popen[bytes], TextIO]') -> None:
        """終わった名簿づくりの結果を記録に出す"""
        rc = job[0].returncode
        job[1].close()
        sec = round(time.time() - self.started, 1)
        if rc == 0:
            n, act, why = count(self.cfg.roster_file)
            self.rec.log(
                f'名簿を作り直した（選手{n}人・現役{act}人・{sec:.1f}秒）' if why is None else f'名簿を作り直した（{sec:.1f}秒。人数は数えられなかった: {why}）',
                工程='名簿',
                対象='',
                ev='roster_made',
                rc=rc,
                rows=n,
                active=act,
                sec=sec,
            )
        elif rc == 3:
            self.rec.log(f'名簿の材料が新しくないので、名簿は前のまま使う（問題なし・{sec:.1f}秒）', 工程='名簿', 対象='', ev='roster_same', rc=rc, sec=sec)
        else:
            self.rec.log(
                f'名簿づくりに失敗した（{sec:.1f}秒）。名簿は前のまま使う（読み取りは続ける）。対処: {winpath(self.cfg.book_dir)}\\名簿づくり_{datetime.date.today():%Y%m%d}.txt を見る',
                区分='異常',
                工程='名簿',
                対象='',
                ev='roster_fail',
                rc=rc,
                sec=sec,
            )

    @staticmethod
    def note(roster: 'Roster') -> str:
        """記録に出す名簿の要約（選手の人数・現役の人数・作成日時）"""
        return f'選手{roster.rows}人・現役{roster.n_active}人・{datetime.datetime.fromtimestamp(roster.mtime):%Y-%m-%d %H:%M}に作成'

    def tick(self, roster: 'Roster', judge: 'Judge') -> None:
        """毎回の見張りの頭で呼ぶ：名簿づくりの終わりを拾う・定時に名簿づくりを始める（落ちたときの記録の開き直しと古い記録の片付けも）・置き換わった名簿を読み直す・古すぎる名簿を記録に出す"""
        if self.job and self.job[0].poll() is not None:
            self.finish(self.job)
            self.job = None
        today = datetime.date.today()
        if self.job is None and self.sched != today and datetime.datetime.now().strftime('%H:%M') >= self.cfg.roster_time:
            self.job = self.start()
            self.sched = today
            self.rec.open_crash_file()  # 落ちたときの記録を今日の名前で開き直す（2026-10-10。開いたままの古いファイルを、下の片付けが消しにいかないように）
            self.rec.cleanup()  # 古い記録を消す（名簿の作り直しと同じ時刻）
        if not os.path.exists(self.cfg.roster_file) and self.gone != today:
            self.gone = today
            self.rec.log(
                f'名簿のファイルが見つからないので、前に読んだ名簿のまま使う: {winpath(self.cfg.roster_file)}。対処: 名簿づくりの記録（名簿づくり_日付.txt）と、名簿のフォルダを見る',
                区分='注意',
                工程='名簿',
                対象='',
                ev='roster_gone',
            )
        if roster.changed(self.cfg.roster_file):
            mt = os.path.getmtime(self.cfg.roster_file)
            if roster.reload(self.cfg.roster_file):
                judge.forget()  # 照合の途中の結果の控えを空にする（名簿を入れ替えたので）
                self.rec.log(f'新しい名簿に入れ替えた（{self.note(roster)}）', 工程='名簿', 対象='', ev='roster_reload')
            elif mt != self.bad:
                self.bad = mt
                self.rec.log(f'新しい名簿が読めないので、前の名簿のまま使う。理由: {roster.error}', 区分='注意', 工程='名簿', 対象='', ev='roster_reload_fail')
        mediation_log.reload_if_changed(self.rec, judge.mediation, self.med_bad)  # 名簿と同じく、置き換わった整理番号のマスタを読み直す（2026-10-22）
        # 2026-10-26 置き換わった DB の予定表も読み直す（毎朝の名簿づくりがバックアップから作り直す。起動のときの名簿づくりの後もここで拾う）
        mediation_log.schedule_reload_if_changed(self.rec, judge)
        if self.med_old != today and self.job is None:  # 名簿づくり（あっせんの書き出しも作る）が終わってから、無い・古いを1日1回知らせる（2026-10-26）
            self.med_old = today
            mediation_log.stale(self.rec, judge.mediation, self.cfg.roster_old_days, time.time())
        if self.old != today and time.time() - roster.mtime > self.cfg.roster_old_days * 86400:
            self.old = today
            self.rec.log(
                f'名簿が{self.cfg.roster_old_days:g}日以上古い（{self.note(roster)}）。新しい選手が名簿に無いと人に回る。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る',
                区分='注意',
                工程='名簿',
                対象='',
                ev='roster_old',
            )


def count(path: str) -> tuple[int, int, str | None]:
    """作り直した名簿.csv の (選手の人数, 現役の人数, 数えられなかった理由) を返す。数えられたら理由は None。"""
    caught: list[BaseException] = []
    rows: list[dict[str, str]] = []
    with catch((OSError, ValueError, csv.Error), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
    if caught:
        e = caught[0]
        return 0, 0, f'{type(e).__name__}: {e}'
    return len(rows), sum((r.get('現役') or '').strip() == '1' for r in rows), None
