"""見張りの起動の準備（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。中身は変えていない）。
・例外と落ちたときの記録の仕掛け → 二重起動の鍵 → 起動の記録（版・空きメモリ・前回の止まり方）
・開催場マスタの確かめ（無い・列が足りない・0件なら止める。2026-10-10）→ 名簿の準備（無ければ作る・読めなければ前回の名簿・それも無ければ待つ）→ 読み取りと照合の部品の準備 → Tesseract とAIの確かめ
・名簿（Roster）・開催場マスタ（VenueMaster）・読み取りと照合とAIの確かめの部品はここで1回だけ作り、見張り（watch/loop.py の Watcher）へ返す。
  開催場マスタは、名簿を待つより前に確かめるため、名簿の準備の前に読む（2026-10-10。前は照合の部品を読み込む時点）。ほかの順番は前と同じ"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from types import FrameType, TracebackType
    from typing import TextIO
    from common.config import Settings
    from data.roster import Roster
    from data.venues import VenueMaster
    from watch.base.config import WatchConfig
    from watch.base.roster_daily import RosterDaily
    from watch.loop import Watcher
    from watch.process_pdf import PdfProcessor

import os
import sys
import time
import datetime
import fcntl
import traceback
import subprocess
from loguru import logger
from common.catch import catch, chained
from watch.base.log import Recorder, winpath
from watch.base import log as sysinfo  # 版・メモリ・前回の止まり方（記録に出す環境の情報）
from watch.venue_check import check_venues  # noqa: F401  開催場マスタの確かめ（2026-10-19 行数のため venue_check.py へ分けた。見張り・試験はここから呼ぶ）


def tess_problem(path: str, tb: 'list[str] | None' = None) -> str | None:
    """整理番号の3人目の読み手（Tesseract）が動くかを確かめる。動けば None、動かなければ理由。
    読み手の部品は、部品が無いと何も言わずに空の答えを返すので、起動のときにここで確かめて記録に出す。
    tb を渡すと、動かせなかった（例外になった）ときの道筋をそこへ足す（起動の記録の詳しい方に出す。2026-10-19）"""
    if not path or not os.path.isfile(path):
        return f'部品が無い（{path}）'
    caught: list[BaseException] = []
    with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        r = subprocess.run([path, '--version'], capture_output=True, timeout=10)
    if caught:
        e = caught[0]
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            if tb is not None:
                tb.append(''.join(traceback.format_exception(e))[-2000:])
            return f'動かせない（{type(e).__name__}: {e}）'
    if r.returncode != 0:
        return f'動かない（終了コード {r.returncode}: {(r.stderr or r.stdout).decode("utf-8", "ignore").strip()[:200]}）'
    return None


def install_handlers(w: 'Watcher', rec: Recorder) -> None:
    """裏の処理の例外・落ちる直前の例外・部品の中で落ちたとき・画面を閉じた／止める合図を、記録に残す仕掛けを入れる"""
    import threading

    # 裏の処理（画像の保存など）で起きた例外と、落ちる直前の例外を記録に残す（2026-10-08。前は画面にしか出ず、記録に残らなかった）
    def _thread_err(a: threading.ExceptHookArgs) -> None:
        """裏の処理（スレッド）の例外を「異常」で記録に残す。読み取りは続ける"""
        rec.log(
            f'裏の処理で例外が起きた（読み取りは続ける）。処理: {a.thread.name if a.thread else "-"}。エラー: {a.exc_type.__name__}: {a.exc_value}。'
            '対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
            区分='異常',
            工程='見張り',
            ページ=rec.where['page'],
            ev='thread_error',
            trace=''.join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback))[-2000:],
        )

    threading.excepthook = _thread_err

    def _fatal(t: type[BaseException], v: BaseException, tb: TracebackType | None) -> None:
        """受け止めなかった例外（見張りが止まる）を、呼び出しの道筋（trace）付きで記録に残し、画面にも loguru で出す"""
        if issubclass(t, KeyboardInterrupt):  # 起動の途中で止めた（Ctrl+C・画面を閉じた）：手で止めた扱い
            rec.log(f'見張りを止めた（起動の途中で{w.stop_why}）', 工程='終了', 対象='', ev='watch_stop')
            return
        rec.log(
            f'見張りが例外で止まった。エラー: {t.__name__}: {v}。対処: 記録_日付.jsonl の trace を開発者に渡し、起動.bat で起動し直す',
            区分='異常',
            工程='終了',
            対象='',
            ev='watch_crash',
            trace=''.join(traceback.format_exception(t, v, tb))[-2000:],
        )
        logger.opt(exception=(t, v, tb)).critical('見張りが例外で止まった（呼び出しの道筋）')

    sys.excepthook = _fatal
    # 部品の中で落ちたとき（Python の例外にならない落ち方）の記録。日付ごとのファイル（古い物は消す）。毎日の名簿の時刻に開き直す（2026-10-10）
    rec.open_crash_file()
    import signal

    def _stop(sig: int, frm: FrameType | None) -> None:
        """画面を閉じた（SIGHUP）・止める合図（SIGTERM）を、Ctrl+C と同じく受け取り、記録に「見張りを止めた」を残して止める"""
        w.stop_why = '画面を閉じた・止める合図'  # 記録に出る文。2026-10-10 言葉を「画面」にそろえた
        raise KeyboardInterrupt

    for s_ in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(s_, _stop)


def take_lock(cfg: 'WatchConfig', rec: Recorder) -> 'TextIO':
    """同時に2つ動かさない。鍵のファイルを返す（持っている間だけ鍵が効くので、呼んだ側が見張りの終わりまで持つ）"""
    path = os.path.join(cfg.book_dir, '.見張り中.lock')
    lockf = open(path, 'w')
    caught: list[BaseException] = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if caught:
        e = caught[0]
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 2026-10-19 鍵をほかの見張りが持っている（BlockingIOError）ときだけ二重起動と書く。前はどの失敗も二重起動と書き、鍵のファイルの不具合を見分けられなかった
            if isinstance(e, BlockingIOError):
                rec.log('すでに見張りが動いています。この画面は終わります（2つ目は動かさない決まり）。', 区分='注意', 工程='起動', 対象='', ev='watch_dup')
            else:
                rec.log(
                    f'二重起動を防ぐ鍵のファイルを使えないので、この画面は終わります。鍵のファイル: {winpath(path)}。理由: {type(e).__name__}: {e}。'
                    '対処: 台帳フォルダに書けるか・ディスクに空きがあるかを確かめ、見張りを起動し直す',
                    区分='異常',
                    工程='起動',
                    対象='',
                    ev='lock_error',
                    path=path,
                    trace=''.join(traceback.format_exception(e))[-2000:],
                )
            sys.exit(1)
    return lockf


def log_start(cfg: 'WatchConfig', rec: Recorder) -> tuple[str, str] | None:
    """起動の行（版・空きメモリ・見るフォルダ）と、前回の止まり方を記録に出し、前回の止まり方を返す"""
    # 2026-11-04 前回の止まり方を返すようにした（前回が起動し直しなら、起動のときの名簿の作り直しを飛ばすのに使う）
    last_stop = sysinfo.prev_stop(cfg.book_dir)  # 前回の止まり方（生存.txt と記録を、今回の起動の行を書く前に見る）
    ver_, mem_ = sysinfo.version(cfg.here), sysinfo.mem_avail_gb()
    # 2026-10-19 版・空きメモリが分からないときは、分からない理由（sysinfo.WHY）も記録の文に載せる（前は「不明」だけで、理由は画面にしか出なかった）
    vtxt = ver_ or f'不明（{sysinfo.WHY.get("version", "-")}）'
    mtxt = sysinfo.gb(mem_) + (f'（分からない理由: {sysinfo.WHY.get("MemAvailable", "-")}）' if mem_ is None else '')
    rec.log(
        f'見張りを始めた（版 {vtxt}・空きメモリ {mtxt}）。見るフォルダ: {winpath(cfg.in_dir)}（{cfg.interval:g}秒ごと）',
        工程='起動',
        対象='',
        ev='watch_start',
        folder=cfg.in_dir,
        interval=cfg.interval,
        ver=ver_,
        mem_gb=round(mem_, 1) if mem_ is not None else None,
    )
    if last_stop and last_stop[0] == '手で止めた':
        rec.log(f'前回は手で止めた（最後に動いていた時刻 {last_stop[1]}）', 工程='起動', 対象='', ev='prev_stop', how=last_stop[0], last_alive=last_stop[1])
    elif last_stop and last_stop[0] == sysinfo.RECYCLED:
        # 2026-11-04 手が空いた回に見張りが自分で終わり、起動.bat が起動し直した（正常の動き。訳とメモリの量は前回の記録の最後の行）
        rec.log(f'前回はメモリが多いので起動し直した（最後に動いていた時刻 {last_stop[1]}）', 工程='起動', 対象='', ev='prev_stop', how=last_stop[0], last_alive=last_stop[1])
    elif last_stop and last_stop[0] == '例外で止まった':
        rec.log(
            f'前回は例外で止まった（最後に動いていた時刻 {last_stop[1]}）。対処: その時刻の記録_日付.jsonl の trace を開発者に渡す',
            区分='注意',
            工程='起動',
            対象='',
            ev='prev_stop',
            how=last_stop[0],
            last_alive=last_stop[1],
        )
    elif last_stop and last_stop[0] == '起動の確かめで止めた':
        rec.log(
            f'前回は起動の確かめで止めた（最後に動いていた時刻 {last_stop[1]}）。理由は前回の記録の最後の「異常」の行。対処: その行の対処のとおりに直してから起動する',
            区分='注意',
            工程='起動',
            対象='',
            ev='prev_stop',
            how=last_stop[0],
            last_alive=last_stop[1],
        )
    elif last_stop and last_stop[0].startswith('記録が読めない'):
        # last_stop[0] は「記録が読めない（理由）」。頭の「記録」を外した残り（「が読めない（理由）」）をつなぐ（2026-10-10。前は「生存.txt が」の後につないで「がが」になっていた）
        rec.log(
            f'前回の止まり方が分からない（前回の記録か生存.txt {last_stop[0][2:]}）。対処: 台帳フォルダの いちばん新しい 記録_日付.jsonl と 生存.txt を開けるか確かめる',
            区分='注意',
            工程='起動',
            対象='',
            ev='prev_stop',
            how=last_stop[0],
            last_alive=last_stop[1],
        )
    elif last_stop:
        rec.log(
            f'前回は記録を残さずに止まった（最後に動いていた時刻 {last_stop[1]}）。パソコンを落とした・メモリの上限で止められた、のどれか。'
            '続くときの対処: その時刻の前後の記録と、台帳フォルダの 落ちたときの記録_日付.txt を見る',
            区分='注意',
            工程='起動',
            対象='',
            ev='prev_stop',
            how=last_stop[0],
            last_alive=last_stop[1],
        )
    return last_stop


def roster_made_today(path: str) -> bool:
    """名簿.csv が今日作った物か"""
    # 2026-11-04 起動し直しのたびに、毎朝のバックアップからの名簿づくり（11/4 の記録で 379.9秒）を走らせないため
    return os.path.exists(path) and datetime.date.fromtimestamp(os.path.getmtime(path)) == datetime.date.today()


def prepare_roster(cfg: 'WatchConfig', daily: 'RosterDaily', rec: Recorder) -> 'Roster':
    """選手名簿（名簿.csv）を用意して返す。読み取り部品より先に作る"""
    os.environ['OCR_ROSTER'] = cfg.roster_file
    if not os.path.exists(cfg.roster_file):
        rec.log(f'名簿が無いので、読み取りの前に作る: {winpath(cfg.roster_file)}', 区分='注意', 工程='名簿', 対象='', ev='roster_missing')
        roster_job = daily.start()
        roster_job[0].wait()
        daily.finish(roster_job)
    from data.roster import Roster

    roster = Roster(cfg.roster_file)  # 名簿（名簿の場所を決めたこの時点で読む）

    _prev = os.path.join(os.path.dirname(cfg.roster_file), '名簿_前回.csv')
    if not roster.ok() and os.path.exists(_prev) and roster.reload(_prev):
        rec.log(f'名簿が読めないので、前回の名簿で動く: {winpath(_prev)}。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る', 区分='注意', 工程='名簿', 対象='', ev='roster_prev')
    while not roster.ok():
        rec.log(
            f'名簿が読めないので、読み取りを止めている（{cfg.roster_retry_sec:g}秒ごとに作り直す）。理由: {roster.error}。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る',
            区分='異常',
            工程='名簿',
            対象='',
            ev='roster_bad',
        )
        time.sleep(cfg.roster_retry_sec)
        roster_job = daily.start()
        roster_job[0].wait()
        daily.finish(roster_job)
        roster.reload(cfg.roster_file)
    rec.log(f'名簿を読んだ: {winpath(roster.loaded_path)}（{daily.note(roster)}）', 工程='起動', 対象='', ev='roster_loaded', rows=roster.rows)
    return roster


def prepare_parts(cfg: 'WatchConfig', settings: 'Settings', roster: 'Roster', venues: 'VenueMaster', rec: Recorder) -> 'PdfProcessor':
    """読み取りと照合の部品を立ち上げ、Tesseract とAIを確かめて、PDF1本の処理（PdfProcessor）を返す（名簿を用意した後に呼ぶ。開催場マスタは check_venues で読んだ物）"""
    t0 = time.time()  # 読み取り部品の準備の時間は、名簿を待った時間を含めない
    import cv2
    import numpy as np
    from ocr.pages import PageReader  # 読み取り（前と同じこの時点で読み込む）
    from ocr.header_race import HeaderReader  # 見出しの読み直し
    from ocr.reread.reader import Rereader  # 照合のときの読み直し
    from judge.result import Judge  # 照合の入口（前の extract.py）
    from watch.process_pdf import PdfProcessor  # PDF1本の処理

    pages = PageReader(settings.win_tmp, roster.everyone)
    header = HeaderReader()
    from data.mediation import Mediation  # 整理番号のマスタ（あっせんの表。2026-10-22）
    from watch import mediation_log

    from data.schedule import Schedule  # 予定表（R番号を紙の発走時刻で照らす。2026-10-26）

    judge = Judge(roster, venues, Rereader(settings.tesseract, settings.tess_timeout), Mediation(settings.mediation_file), Schedule(settings.schedule_file))
    mediation_log.loaded(rec, judge.mediation)  # 読めた・無い（照合は飛ばす）・読めないを1行
    mediation_log.schedule_loaded(rec, judge.schedule)  # 予定表を読めた・無い（照らしは飛ばす）・読めないを1行（2026-10-26）

    _w = np.full((200, 600, 3), 255, np.uint8)
    cv2.putText(_w, '12345', (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 6)
    pages.engine.get()(_w)  # 立ち上げ直後の遅い1回目をここで済ませる（真っ白の画像だと部品が「字が見つからない」の警告を見張りの画面に出すので、字を書いた画像で 2026-10-06）
    judge.warm()  # 照合で使う部品も先に立ち上げる（1枚目の結果が遅れないように）

    tess_tb: list[str] = []
    tess_reason = tess_problem(settings.tesseract, tess_tb)
    if tess_reason:
        rec.log(
            f'整理番号の3人目の読み手（Tesseract）が使えない。理由: {tess_reason}。読み取りは続けるが、2回の読みが割れた行はAIか人に回る（確定の数が減る）。'
            '対処: Tesseract を入れ直す・場所の設定（OCR_TESS）を確かめる',
            区分='異常',
            工程='起動',
            対象='',
            ev='tess_missing',
            path=settings.tesseract,
            why=tess_reason,
            trace=''.join(tess_tb),
        )
    # 描き直しの台本（render.ps1）を起動のときに用意する（無い・プログラムの置き場の物と違えば写す。PowerShell は台本が無くても成功を返すので、
    # 起動のときに確かめて記録に残す。描き直しの前にも毎回同じ確かめをする（ocr/pages.py の render）。2026-10-10）
    from ocr.pages import ensure_script

    ps1 = os.path.join(settings.win_tmp, 'render.ps1')
    caught: list[BaseException] = []
    with catch(RuntimeError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        if why := ensure_script(settings.win_tmp):  # 写した訳（無い・中身が違う・読めない（種類: 文））を記録に出す（2026-10-19 前は「無い・古い」とだけ）
            rec.log(f'PDF を画像に描き直す台本（render.ps1）が{why}ので、プログラムの置き場から写した: {winpath(ps1)}', 区分='注意', 工程='起動', 対象='', ev='render_copied', path=ps1, why=why)
    if caught:
        e = caught[0]
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            rec.log(
                f'PDF を画像に描き直す台本（render.ps1）を用意できない。理由: {e}。読み取りは続けるが、画像を直接取り出せない PDF は読み取りに失敗し、3回で人に回る。'
                '対処: 設定.json の「Windowsの一時フォルダ」に書けるか・プログラムの置き場に karimen\\render.ps1 があるかを確かめる',
                区分='異常',
                工程='起動',
                対象='',
                ev='render_missing',
                path=ps1,
                trace=''.join(traceback.format_exception(e))[-2000:],
            )
    import openvino_guard
    from ocr.reread import rec as reread_rec

    if openvino_guard.PROBLEM:
        rec.log(
            f'OpenVINO の利用状況の送信を止められなかった。理由: {openvino_guard.PROBLEM}。読み取りは続けるが、メモリが2倍になって落ちることがある。'
            '対処: ~/intel/openvino_telemetry に 0 を書けるか（場所と権限）を確かめる',
            区分='注意',
            工程='起動',
            対象='',
            ev='ovguard_fail',
            trace=openvino_guard.TRACE,
            why=openvino_guard.PROBLEM,
        )
    if reread_rec.DETOV_PROBLEM:
        rec.log(
            f'照合の読み直しで OpenVINO を使えない。理由: {reread_rec.DETOV_PROBLEM}。読み取りは続けるが、今の部品で読むので遅くなることがある。対処: 部品一式に openvino が入っているかを確かめる',
            区分='注意',
            工程='起動',
            対象='',
            ev='openvino_missing',
            trace=reread_rec.DETOV_TRACE,
            why=reread_rec.DETOV_PROBLEM,
        )
    from judge.ai.check import AiChecker

    ai = AiChecker.setup(settings.raw, cfg.book_dir, settings.ai_key_file, roster)
    rec.log(
        'AIでの読み直し: ' + ('使う（' + ai.cfg.model + f'・1日{ai.cfg.cap_yen:g}円まで）' if ai.enabled else '使わない（設定で止めている／キーが無い）'),
        工程='起動',
        対象='',
        ev='ai_setup',
        ai=ai.enabled,
    )
    # AIの確かめの部品が起動のときに見つけた問題（AI使用量.json が読めない等）を、1件ずつ「異常」で起動の記録に出す（2026-10-10。無ければ何も出さない）
    for ev_, msg_ in ai.problems:
        rec.log(msg_, 区分='異常', 工程='起動', 対象='', ev=ev_)
    rec.log(f'読み取りの準備ができた（{time.time() - t0:.1f}秒）。PDFを待っている', 工程='起動', 対象='', ev='ready', sec=round(time.time() - t0, 1))
    return PdfProcessor(cfg, pages, header, judge, ai, rec)
