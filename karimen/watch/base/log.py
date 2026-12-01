"""見張りの記録（記録_日付.txt と 記録_日付.jsonl）を書く（2026-10-08 構成の作り直しで見張りから分けた）。
・書き出しは loguru（2026-10-08）。出し先・文字コード・改行・切り替えは settings/logging.json で決める
・記録の中身と形（1行1件「日時 | 区分 | 工程 | 対象 | 内容」、BOM付き・Windowsの改行、jsonl は英字と \\uXXXX）は前と同じ
・loguru の設定：例外の詳しい表示（diagnose・backtrace）は使わない（Python 3.14 で表示が崩れる不具合 loguru#1435 を避け、
  変数の中身が記録に漏れないようにするため）。出し先ごとの振り分けに使う extra の kind は、既定の値を入れておく（無いとその行が捨てられる）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any, TextIO

import os
import re
import sys
import json
import glob
import datetime
import faulthandler
import subprocess
import contextlib
import traceback
from loguru import logger
from common.catch import catch, chained
from common.logsetup import InterceptHandler, route_std_logging

SETTINGS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'settings', 'logging.json')  # karimen/settings（watch/base から2つ上）


SINK_KEYS = {'ファイル': str, '文字コード': str, '改行': str, '切り替え': str}
DETAIL_KEYS = {**SINK_KEYS, '細かさ': str, '形式': str}  # 2026-10-19 詳しい記録（ファイルの項目に、細かさと形式を足す）
# 古くなったら消す記録の名前（完全に一致する物だけ。2026-10-19 詳しい記録_日付.log を足した）
OLD_LOGS = re.compile(r'(記録_(\d{8})\.(txt|jsonl)|名簿づくり_(\d{8})\.txt|落ちたときの記録_(\d{8})\.txt|詳しい記録_(\d{8})\.log)')
# 2026-11-04 前回の止まり方の文（見張りが手の空いた回にメモリのために自分で終わった）。prev_stop が返し、watch/loop.py・watch/startup.py が比べる
RECYCLED = 'メモリが多いので起動し直した'


def _check(c: dict[str, Any], path: str) -> None:
    """設定ファイルの書き間違いを、起動のときに日本語の1行で止める（知らない項目・足りない項目・値の形の誤り）"""
    top = {'説明', '画面', '人が読む記録', 'プログラムが読む記録', '詳しい記録', '残す日数', '残す日数の説明', '道具の画面', 'ほかの道具が読む出力'}
    bad = [f'知らない項目「{k}」' for k in c if k not in top] + [f'項目「{k}」が無い' for k in top - {'説明', '残す日数の説明'} if k not in c]
    d_ = c.get('残す日数')
    if not isinstance(d_, int) or isinstance(d_, bool) or d_ < 1:
        bad.append(f'「残す日数」は1以上の整数（{d_!r}）')
    for key, keys in (('人が読む記録', SINK_KEYS), ('プログラムが読む記録', SINK_KEYS), ('詳しい記録', DETAIL_KEYS)):
        for k, v in (c.get(key) or {}).items():
            if k == '説明' and key == '詳しい記録':
                continue
            if k not in keys:
                bad.append(f'{key} に知らない項目「{k}」')
            elif not isinstance(v, keys[k]) or isinstance(v, bool):
                bad.append(f'{key} の「{k}」の値の形が違う（{v!r}）')
        bad += [f'{key} に項目「{k}」が無い' for k in keys if k not in (c.get(key) or {})]
    lv = (c.get('詳しい記録') or {}).get('細かさ')
    if isinstance(lv, str):  # 2026-10-19 細かさの名前が loguru に無ければ、起動のときに止める（出し先を作るときの例外にしない）
        caught: list[BaseException] = []
        with catch(ValueError, caught.append):
            logger.level(lv)
        if caught:
            bad.append(f'詳しい記録 の「細かさ」が loguru の細かさの名前でない（{lv!r}。例 "DEBUG"）')
    if not isinstance((c.get('画面') or {}).get('出す'), bool):
        bad.append('画面 の「出す」は true か false')
    for sec in ('道具の画面', 'ほかの道具が読む出力'):
        for k in ('細かさ', '形式'):
            if not isinstance((c.get(sec) or {}).get(k), str):
                bad.append(f'{sec} の「{k}」は文字（例 "INFO"）')
    if bad:
        raise SystemExit(f'記録の設定ファイルの書き間違い（{path}）: ' + '／'.join(bad))


def now() -> str:
    """今の日時を記録の形（YYYY-MM-DD HH:MM:SS、パソコンの時計＝日本時間）で返す"""
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


# 記録（2026-10-06：プログラムが読めて、文字化けせず、素人が見てもすぐ分かり、障害を切り分けられること）
# ・人が読む記録 記録_日付.txt：1行1件「日時 | 区分 | 工程 | 対象 | 内容」。区分は 正常／注意（人が確かめる・待つ・やり直す）／異常（失敗・止まった）。
#   異常のときは、内容に「何が起きたか・どうなったか（読み取りは続くか）・対処」を書く。
#   文字化け対策：UTF-8のBOM付き（Windowsのメモ帳・PowerShell・Excelでも読める）、改行はWindowsの形（CRLF）
# ・プログラムが読む記録 記録_日付.jsonl：同じ内容を1行1件のJSONで。名前は英字、日本語は \\uXXXX の形（どの道具で開いても化けない）。
#   time / level(ok・warn・error) / step / file / page / msg / ev（出来事の種類）と数値。失敗のときは詳しいエラー（trace）も入れる
LEVEL = {'正常': 'ok', '注意': 'warn', '異常': 'error'}
STEP = {'起動': 'start', '名簿': 'roster', '受付': 'receive', '読取': 'read', '照合': 'match', 'AI': 'ai', '結果': 'result', '移動': 'move', '完了': 'done', '見張り': 'watch', '終了': 'stop'}


def winpath(p: str) -> str:
    """WSLの場所（/mnt/c/...）を、Windowsの場所（C:\\...）に直す（素人がエクスプローラーで探せるように）"""
    p = str(p)
    if p.startswith('/mnt/') and len(p) > 6 and p[6:7] in ('/', ''):
        return p[5].upper() + ':\\' + p[7:].replace('/', '\\')
    return p


def _one(s: object) -> str:
    """記録の1行の欄に入れる文字にする（改行を「 ／ 」に、欄の区切りと同じ「 | 」を「 / 」に置き換え、1行1件の形を崩さない）"""
    return str(s).replace('\r', ' ').replace('\n', ' ／ ').replace(' | ', ' / ').strip()


class Recorder:
    """見張りの記録を書く。寿命：起動から終わりまで（見張りが1つ作り、記録を書く部品へ渡す）
    ・book_dir：台帳フォルダ（記録の置き場）。keep_days：記録を残す日数（settings/logging.json の「残す日数」）
    ・where：今どのPDFの何ページ目の、どの工程か（file・page・stage）。失敗したとき、どこで止まったかを記録に出すため。
      対象を書かない行は、ここの file（今読んでいるPDFの名前）を対象にする
    書き出し先（loguru）の用意は setup で1回だけ行う"""

    def __init__(self, book_dir: str, keep_days: int = 7) -> None:
        """記録の置き場と残す日数を覚える（出し先の用意は setup が行う）"""
        self.book_dir = book_dir
        self.keep_days = keep_days
        self.where = dict(file='', page='', stage='')
        self.crash_file: TextIO | None = None
        self.crash_path = ''

    @classmethod
    def setup(cls, book_dir: str, path: str = SETTINGS) -> 'Recorder':
        """記録の出し先を、settings/logging.json のとおりに用意する（見張りの起動の最初に1回呼ぶ）。
        画面：人が読む記録と同じ行を出す。人が読む記録・プログラムが読む記録：台帳フォルダ（book_dir）の日付ごとのファイル"""
        c = json.load(open(path, encoding='utf-8'))
        _check(c, path)
        common = dict(format='{message}', backtrace=False, diagnose=False)
        hs = []
        if c['画面']['出す']:
            hs.append(dict(sink=sys.stdout, colorize=False, filter=lambda r: r['extra']['kind'] == 'txt', **common))
        for kind, key in (('txt', '人が読む記録'), ('jsonl', 'プログラムが読む記録')):
            s_ = c[key]
            hs.append(
                dict(
                    sink=os.path.join(book_dir, s_['ファイル']),
                    filter=(lambda r, k=kind: r['extra']['kind'] == k),
                    encoding=s_['文字コード'],
                    newline=s_['改行'],
                    rotation=s_['切り替え'],
                    delay=True,
                    **common,
                )
            )  # 古い記録は loguru に消させない（0時の後の最初の1行でしか動かない・Windowsで消す途中に落ちる不具合がある）。下の cleanup が消す
        tool = c['道具の画面']
        hs.append(dict(sink=sys.stdout, level=tool['細かさ'], format=tool['形式'], colorize=False, filter=lambda r: r['extra']['kind'] == '', backtrace=False, diagnose=False))
        # 2026-10-19 詳しい記録：部品の表示と受け止めた失敗（kind が空の行）を、DEBUG から例外の道筋つきで台帳フォルダに書く（変数の中身は出さない）
        dt = c['詳しい記録']
        hs.append(
            dict(
                sink=os.path.join(book_dir, dt['ファイル']),
                level=dt['細かさ'],
                format=dt['形式'],
                filter=lambda r: r['extra']['kind'] == '',
                encoding=dt['文字コード'],
                newline=dt['改行'],
                rotation=dt['切り替え'],
                delay=True,
                backtrace=False,
                diagnose=False,
            )
        )
        logger.configure(handlers=hs, extra={'kind': ''})
        route_std_logging(InterceptHandler())
        return cls(book_dir, c['残す日数'])

    def log(self, msg: object, 区分: str = '正常', 工程: str = '見張り', 対象: str | None = None, ページ: str = '', ev: str = '', trace: str = '', **data: Any) -> None:
        """記録を1件書く。対象を省くと今読んでいるPDFの名前。ページは「3/12」の形"""
        t = now()
        対象 = self.where['file'] if 対象 is None else 対象
        where = _one(対象) + (f' {ページ}ページ' if ページ else '') if 対象 or ページ else '-'
        line = f'{t} | {区分} | {工程} | {where} | {_one(msg)}'
        logger.bind(kind='txt').info(line)  # 画面と人が読む記録（書けないときは loguru が画面のエラー出力に知らせ、読み取りは続く）
        rec = dict(time=t, level=LEVEL.get(区分, 区分), step=STEP.get(工程, 工程), file=対象 or '', page=ページ, msg=str(msg).strip(), ev=ev, **data)
        if trace:
            rec['trace'] = trace
        logger.bind(kind='jsonl').info(json.dumps(rec, ensure_ascii=True))  # プログラムが読む記録

    def sep(self) -> None:
        """PDF1本の処理が終わるたびに区切りの線を出す（2026-10-05：どこからどこまでが1回分か探さずに分かるように）。人が読む記録だけ"""
        logger.bind(kind='txt').info('─' * 100)

    def open_crash_file(self, today: datetime.date | None = None) -> None:
        """部品の中で落ちたとき（Python の例外にならない落ち方）の記録を、今日の日付の名前（落ちたときの記録_日付.txt）で開き直す。
        起動のときと、毎日の名簿の作り直しの時刻に呼ぶ（2026-10-10。前は起動した日の名前で1回開くだけで、長く動かすと
        「残す日数」を過ぎた開いたままのファイルを、古い記録を消す処理が消しにいっていた）。同じ日の名前がもう開いていれば何もしない。"""
        path = os.path.join(self.book_dir, f'落ちたときの記録_{today or datetime.date.today():%Y%m%d}.txt')
        if path == self.crash_path:
            return
        f = open(path, 'a', encoding='utf-8')
        faulthandler.enable(f)
        old, self.crash_file, self.crash_path = self.crash_file, f, path
        if old is not None:
            old.close()

    def cleanup(self, today: datetime.date | None = None) -> list[str]:
        """古い記録を消す（2026-10-08：記録は7日残す）。台帳フォルダの中で、名前が OLD_LOGS の形に完全に一致し、ファイル名の日付が
        「今日 − 残す日数」より前の物だけを消す（更新日時は使わない。今日の分は必ず残す）。台帳・結果・受付控え・AI使用量・生存.txt は消さない。
        いま開いている落ちたときの記録（crash_path）は消さない（2026-10-10）。
        消したら記録に1行、消せなかったら「注意」を1行出して次回に回す（見張りは止めない）。消した名前の一覧を返す"""
        book, days = self.book_dir, self.keep_days
        today = today or datetime.date.today()
        limit = today - datetime.timedelta(days=days)
        gone, ng, odd, traces = [], [], [], []
        for f in sorted(os.listdir(book)):
            m = OLD_LOGS.fullmatch(f)
            if not m:
                continue
            ds = next(g for g in (m.group(2), m.group(4), m.group(5), m.group(6)) if g)
            caught: list[BaseException] = []
            with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                d = datetime.datetime.strptime(ds, '%Y%m%d').date()
            if caught:
                odd.append(f'{f}（{caught[0]}）')  # 2026-10-19 前は黙って飛ばしていた。下で注意の1行にまとめる
                continue
            if d >= limit or d >= today:
                continue
            if os.path.join(book, f) == self.crash_path:
                continue
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                os.remove(os.path.join(book, f))
                gone.append(f)
            if caught:
                e = caught[0]
                with chained(e):
                    ng.append(f'{f}（{type(e).__name__}: {e}）')  # 2026-10-19 型の名前だけだったのを、理由の文まで出す
                    traces.append(''.join(traceback.format_exception(e)))
        if gone:
            self.log(f'古い記録を消した（{days}日より前の{len(gone)}件）: ' + '、'.join(gone), 工程='見張り', 対象='', ev='log_cleanup', files=gone)
        if ng:
            self.log(
                '古い記録を消せなかった（次回にもう一度消す）: ' + '、'.join(ng) + '。続くときの対処: そのファイルを開いているソフト（メモ帳・Excel など）を閉じる',
                区分='注意',
                工程='見張り',
                対象='',
                ev='log_cleanup_fail',
                files=ng,
                trace='\n'.join(traces),
            )
        if odd:  # 2026-10-19 記録の名前の形なのに日付として読めない物は、消す対象か決められないので消さずに残し、そのことを記録に出す
            self.log(
                '古い記録の名前の日付が読めないので、消さずに残した: ' + '、'.join(odd) + '。対処: 手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す',
                区分='注意',
                工程='見張り',
                対象='',
                ev='log_cleanup_odd',
                files=odd,
            )
        return gone


# ===== 障害の切り分けに使う、動いている環境の情報（2026-10-08 記録を詳しくするために足した）
# ・version：プログラムの版（Git の記録の番号の先頭7桁）。どの版で読んだかを記録に残す
# ・mem_avail_gb：パソコンの空きメモリ（GB）。mem_used_gb：見張りの処理が今使っているメモリ（GB）
# ・prev_stop：前回の見張りが、記録に「止めた」を残して止まったかどうか（画面を閉じた・止める合図のときは残る。落ちた・パソコンを落とした・メモリの上限で止められたときは残らない）
# Linux（WSL）の決まった場所から読む。読めないとき（Windows で直接動かす等）は None を返し、記録には「不明」と出す


def version(here: str) -> str | None:
    """プログラムの置き場の Git の記録の番号（先頭7桁）。分からなければ None"""
    caught: list[BaseException] = []
    r = None
    with catch((OSError, subprocess.SubprocessError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        r = subprocess.run(['git', '-C', here, 'rev-parse', '--short=7', 'HEAD'], capture_output=True, text=True, timeout=5)
    if r is not None and r.stdout.strip():
        return r.stdout.strip()
    # 2026-10-19 前は黙って「版 不明」にしていた（git が無い・待ちきれない・Git の置き場でない）。なぜ分からないかを画面に出し、WHY に覚える
    note = '記録の版は「不明」になる。読み取りは続ける。対処: 版を記録に残したいときは、プログラムの置き場を git の置き場のまま使う'
    if caught:
        e = caught[0]
        with chained(e):
            WHY['version'] = f'git で {here} の版を聞けなかった: {type(e).__name__}: {e}'
            logger.opt(exception=e).warning(f'プログラムの版が分からない（{WHY["version"]}）。{note}')
    elif r is not None:
        WHY['version'] = f'git が版を返さなかった（終了コード {r.returncode}: {r.stderr.strip()}）'
        logger.warning(f'プログラムの版が分からない（{WHY["version"]}）。{note}')
    return None


WHY: dict[str, str] = {}  # 2026-10-19 版（'version'）・メモリ（'MemAvailable'・'VmRSS'）が分からなかった最後の理由（呼ぶ側が記録に載せるため）
_MEM_TOLD: set[str] = set()  # 2026-10-19 読めなかったことを1回知らせた項目（PDF ごとに呼ばれるので、2回目からは出さない）


def _meminfo(key: str, path: str = '/proc/meminfo') -> float | None:
    """/proc/meminfo の1項目（MemAvailable など）を GB で返す。読めない・項目が無いときは None（記録には「不明」と出る）"""
    caught: list[BaseException] = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        for ln in open(path, encoding='ascii'):
            if ln.startswith(key + ':'):
                return int(ln.split()[1]) / 1024 / 1024  # kB → GB
    # 2026-10-19 前は黙って「不明」にしていた。理由を WHY に覚え、最初の1回だけ画面に出す（項目が無いときも同じ）
    WHY[key] = f'{path} を読めなかった: {type(caught[0]).__name__}: {caught[0]}' if caught else f'{path} に項目 {key} が無い'
    if key not in _MEM_TOLD:
        _MEM_TOLD.add(key)
        with chained(caught[0]) if caught else contextlib.nullcontext():
            logger.opt(exception=caught[0] if caught else None).warning(f'メモリの量（{key}）が分からない（{WHY[key]}）。記録のメモリは「不明」になる（このあとは知らせない）。読み取りは続ける')
    return None


def mem_avail_gb() -> float | None:
    """パソコンの空きメモリ（GB）"""
    return _meminfo('MemAvailable')


def mem_used_gb() -> float | None:
    """見張りの処理が今使っているメモリ（GB）"""
    return _meminfo('VmRSS', '/proc/self/status')


def gb(v: float | None) -> str:
    """記録に出す形（小数1桁のGB。分からなければ「不明」）"""
    return f'{v:.1f}GB' if v is not None else '不明'


def prev_stop(book: str) -> tuple[str, str] | None:
    """前回の止まり方。(止まり方, 最後に動いていた時刻) を返す。前回の記録が無ければ None
    止まり方：いちばん新しい記録_日付.jsonl の最後の出来事が「見張りを止めた」（Ctrl+C・画面を閉じる・止める合図）なら '手で止めた'、
    それ以外（記録を残さずに止まった：パソコンを落とした・メモリの上限で止められた等）なら '記録なし'、"""
    alive = os.path.join(book, '生存.txt')
    logs = sorted(glob.glob(os.path.join(book, '記録_*.jsonl')))
    if not os.path.exists(alive) or not logs:
        return None
    caught: list[BaseException] = []
    last_alive, ev = '', ''
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        last_alive = open(alive, encoding='utf-8').read().strip()
        tail = [ln for ln in open(logs[-1], encoding='ascii').read().splitlines() if ln.strip()]
        ev = json.loads(tail[-1]).get('ev') if tail else ''
    if caught:
        e = caught[0]
        # 2026-10-19 型の名前だけだったのを、理由の文とどのファイルかまで返す（起動の記録の「前回の止まり方」に出る）
        return f'記録が読めない（{type(e).__name__}: {e}。{os.path.basename(alive)}・{os.path.basename(logs[-1])}）', ''
    # 2026-11-04 見張りが自分で起動し直したとき（watch_recycle）も見分ける。足さないと「記録を残さずに止まった」と誤った注意が出る
    stops = {'watch_stop': '手で止めた', 'watch_crash': '例外で止まった', 'venue_bad': '起動の確かめで止めた', 'watch_recycle': RECYCLED}
    return stops.get(ev, '記録なし'), last_alive
