"""見張り以外の入口（一括の入口・python -m で動かす各段・名簿づくり・道具）の表示を、loguru で出す用意（2026-10-10）。"""

import codecs
import contextlib
import datetime
import importlib.util
import json
import logging
import os
import re
import sys
from collections.abc import Iterator
from types import TracebackType
from typing import NoReturn
from loguru import logger

# 2026-10-19 試験の道具（tests/testlog.py）はこのファイルを場所で直に読み、sys.path の頭には試すコード（前の版を含む）が入るので、隣の catch.py も場所で読む
_CATCH_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'catch.py')
if not os.path.isfile(_CATCH_PY):
    raise ImportError(f'例外の受け止めの共通の形 {_CATCH_PY} が無い。対処: karimen/common/catch.py を、このファイルと同じ版で置く')
_catch_spec = importlib.util.spec_from_file_location('_karimen_common_catch', _CATCH_PY)
assert _catch_spec is not None and _catch_spec.loader is not None
_catch_mod = importlib.util.module_from_spec(_catch_spec)
_catch_spec.loader.exec_module(_catch_mod)
catch, chained = _catch_mod.catch, _catch_mod.chained

SETTINGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'settings', 'logging.json')
LIB_LOGGERS = ('RapidOCR',)
_ASIDE = logger.bind(aside=True)  # 画面の別の流れ（標準エラー）に出す注意（詳しい記録の用意の注意。setup_tool が分ける。2026-10-19）
DETAIL_NAME = re.compile(r'詳しい記録_(\d{8})\.log')  # 古くなったら消す詳しい記録の名前（見張りの OLD_LOGS の詳しい記録と同じ形）


class InterceptHandler(logging.Handler):
    """標準の logging の1件を、loguru の同じ細かさで出し直す（出した場所は、部品の中の元の場所を指す）"""

    def emit(self, record: logging.LogRecord) -> None:
        """標準の logging の1件を受け取り、loguru で出し直す（細かさの名前が loguru に無ければ数のまま。出した場所は元の部品の名前・関数・行にする）"""
        caught: list[BaseException] = []
        level: str | int = record.levelno
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            level = logger.level(record.levelname).name
        logger.patch(lambda r: r.update(name=record.name, function=record.funcName, line=record.lineno)).opt(exception=record.exc_info).log(level, record.getMessage())


def route_std_logging(handler: logging.Handler) -> None:
    """標準の logging の行き先を handler だけにする（root と、上に伝えない部品のロガーの両方）。"""
    logging.basicConfig(handlers=[handler], level=logging.WARNING, force=True)
    for name in LIB_LOGGERS:
        lg = logging.getLogger(name)
        lg.handlers = [handler]
        lg.propagate = False


def stop(msg: str) -> NoReturn:
    """止まる理由（入口の使い方の誤りなど）を loguru で出して、終了コード1で止める"""
    logger.critical(msg)
    raise SystemExit(1)


@contextlib.contextmanager
def stop_reasons() -> Iterator[None]:
    """中で SystemExit に文を渡して止まったとき（設定.json が無い・項目が無い・フォルダに書けない等）、その文を loguru で出して終了コード1で止める"""
    with catch(SystemExit, _stop_on_text, reraise=True):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        yield


def _stop_on_text(e: BaseException) -> None:
    """stop_reasons で受け止めた SystemExit に文が渡されていれば、その文を loguru で出して終了コード1で止める（数のときは何もせず、元の SystemExit のまま外へ上がる）"""
    if isinstance(e, SystemExit) and isinstance(e.code, str):
        logger.critical(e.code)
        raise SystemExit(1) from None


def _stop_without_setting(msg: str) -> NoReturn:
    """表示の設定が使えないときの止まり方：設定に頼らない loguru の既定の形で、画面のエラー出力に理由を出し、終了コード1で止める"""
    logger.remove()
    logger.add(sys.stderr, level='INFO', colorize=False)
    logger.critical(msg)
    raise SystemExit(1)


def log_uncaught(t: type[BaseException], v: BaseException, tb: TracebackType | None) -> None:
    """入口で受け止めなかった例外を、どこで起きたか（呼び出しの道筋）まで loguru で出す"""
    if issubclass(t, KeyboardInterrupt):
        logger.warning('手で止めた（Ctrl+C）')
        return
    logger.opt(exception=(t, v, tb)).critical(f'思わぬ例外で止まった: {t.__name__}: {v}')


# 2026-10-10：「道具の画面」（細かさ・形式）が無い・読めないときは、理由と直し方の1行で止める（前は KeyError などの例外の流れで止まった）
def setup_tool(path: str = SETTINGS) -> None:
    """画面に出す出し先を、settings/logging.json の「道具の画面」のとおりに用意する（入口の最初に1回呼ぶ）。設定が使えなければ止まる理由を出して終了コード1"""
    caught: list[BaseException] = []
    with catch((OSError, ValueError, KeyError, TypeError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        c = json.load(open(path, encoding='utf-8'))['道具の画面']
        level, fmt = c['細かさ'], c['形式']
        if not isinstance(level, str) or not isinstance(fmt, str):
            raise TypeError(f'「細かさ」「形式」は文字で書く（細かさ {level!r}・形式 {fmt!r}）')
        logger.level(level)  # 細かさの名前が loguru に無ければ ValueError
    if caught:
        e = caught[0]
        with chained(e):
            _stop_without_setting(
                f'表示の設定 {path} の「道具の画面」が使えない: {type(e).__name__}: {e}。'
                '対処: settings/logging.json に「道具の画面」を書き、その中に「細かさ」（INFO など）と「形式」（loguru の書き方）を書く'
            )
    logger.remove()
    # 2026-10-19 詳しい記録の用意（add_detail）の注意は、画面の別の流れ（標準エラー）へ分ける。一括の入口は照合の段の
    # 標準出力の1行目を自分の表示に使うので、ここに注意が入ると一括の入口の表示が前と変わる（extra の aside で見分ける）
    logger.add(sys.stdout, level=level, format=fmt, colorize=False, backtrace=False, diagnose=False, filter=lambda r: not r['extra'].get('aside'))
    logger.add(sys.stderr, level=level, format=fmt, colorize=False, backtrace=False, diagnose=False, filter=lambda r: bool(r['extra'].get('aside')))
    route_std_logging(InterceptHandler())
    sys.excepthook = log_uncaught


def add_detail(book_dir: str, path: str = SETTINGS) -> bool:
    """見張りと同じ「詳しい記録_日付.log」を台帳フォルダに足す（2026-10-19。見張り以外の入口も、部品の表示と受け止めた失敗の理由・
    例外の道筋を DEBUG から残し、障害を記録で切り分けられるようにする）。setup_tool の後、設定.json を読んだ後に1回呼ぶ。
    画面の出方は変えない（出し先を足すだけ）。古い詳しい記録は「残す日数」を過ぎた物を消す。足せないときは理由を出して続け（読み取りは止めない）、False を返す。
    一括の入口は照合の段の画面（標準出力）の1行目を読むので、注意は画面の別の流れ（標準エラー。_ASIDE）に出し、ふつうの分かれ道（古い物を消した）は画面に出ない DEBUG にする。
    設定.json に「台帳フォルダ」が無いときは何も出さない（失敗ではない。詳しい記録の出し先が無く、画面は INFO からなので、出してもどこにも残らない）"""
    if not book_dir:
        return False
    if not os.path.isdir(book_dir):
        _ASIDE.warning(f'台帳フォルダ {book_dir} が無いので、詳しい記録は書かずに続ける。対処: 設定.json の「台帳フォルダ」の場所を確かめる')
        return False
    caught: list[BaseException] = []
    days = 0
    # 2026-10-19 try/except を書かない（精髄 04 I15）。設定の項目の取り出しと出し先を足すところまでを受け止め、どの項目でも足せなければ理由を出して続ける
    with catch((OSError, ValueError, KeyError, TypeError, LookupError), caught.append):
        with open(path, encoding='utf-8') as f:
            c = json.load(f)
        dt, days = c['詳しい記録'], c['残す日数']
        if not isinstance(days, int) or isinstance(days, bool) or days < 1:
            raise ValueError(f'「残す日数」は1以上の整数（{days!r}）')
        codecs.lookup(dt['文字コード'])  # 書き出しは最初の1行まで遅らせるので、文字コードと改行は先に確かめる（知らない文字コードは LookupError）
        if dt['改行'] not in ('', '\n', '\r', '\r\n'):
            raise ValueError(f'「改行」は "\\r\\n"・"\\n"・"\\r"・"" のどれか（{dt["改行"]!r}）')
        logger.add(
            os.path.join(book_dir, dt['ファイル']),
            level=dt['細かさ'],  # 細かさの名前が loguru に無ければ ValueError
            format=dt['形式'],
            filter=lambda r: r['extra'].get('kind', '') == '',  # 見張りの詳しい記録と同じ：区分の付いた記録（人が読む記録など）の行は入れない
            encoding=dt['文字コード'],
            newline=dt['改行'],
            rotation=dt['切り替え'],  # 切り替えの書き方が違えば ValueError
            delay=True,
            backtrace=False,
            diagnose=False,
        )
    if caught:
        e = caught[0]
        with chained(e):
            _ASIDE.opt(exception=e).warning(
                f'表示の設定 {path} の「詳しい記録」「残す日数」が使えないので、詳しい記録は書かずに続ける: {type(e).__name__}: {e}。'
                '対処: settings/logging.json を見張りの記録の設定と同じ形に直す（見張りは同じ書き間違いで起動のときに止まる）'
            )
            return False
    _drop_old_detail(book_dir, days)
    return True


def _drop_old_detail(book_dir: str, days: int) -> None:
    """台帳フォルダの古い詳しい記録（名前の日付が「今日 − 残す日数」より前の物）を消す。見張りの古い記録の消し方と同じ決まり（更新日時は使わない）。
    消した物は DEBUG、消せなかった物は理由をまとめて注意の1行で出し、次に呼ばれたときにもう一度消す。
    名前の形なのに日付として読めない物は、消す対象か決められないので消さずに残し、別の注意の1行で出す（見張りの古い記録の消し方と同じ。2026-10-19）。
    台帳フォルダの一覧が取れないときは、理由を注意で出して消さずに続ける（詳しい記録の用意は入口を止めない）。注意は画面の別の流れ（_ASIDE）に出す"""
    limit = datetime.date.today() - datetime.timedelta(days=days)
    names: list[str] = []
    caught: list[BaseException] = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
        names = sorted(os.listdir(book_dir))
    if caught:
        e = caught[0]
        with chained(e):
            _ASIDE.opt(exception=e).warning(
                f'台帳フォルダ {book_dir} の一覧が取れないので、古い詳しい記録は消さずに続ける: {type(e).__name__}: {e}。'
                '次の起動でもう一度消す。対処: 台帳フォルダを開けるか（場所・権限・ネットワークのドライブのつながり）を確かめる'
            )
            return
    gone, ng, odd = [], [], []
    first: BaseException | None = None
    for name in names:
        m = DETAIL_NAME.fullmatch(name)
        if not m:
            continue
        caught = []
        with catch(ValueError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
            d = datetime.datetime.strptime(m.group(1), '%Y%m%d').date()
        if caught:
            odd.append(f'{name}（{caught[0]}）')  # 消す対象か決められないので消さない。下で別の注意の1行にまとめる
            continue
        if d >= limit:
            continue
        with catch(OSError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
            os.remove(os.path.join(book_dir, name))
        if not caught:
            gone.append(name)
        elif isinstance(caught[0], FileNotFoundError):
            logger.debug(f'古い詳しい記録 {name} は、ほかの処理（見張りなど）がもう消していた')
        else:
            ng.append(f'{name}（{type(caught[0]).__name__}: {caught[0]}）')
            first = first or caught[0]
    if gone:
        logger.debug(f'古い詳しい記録を消した（{days}日より前）: {"、".join(gone)}')
    if ng:
        _ASIDE.opt(exception=first).warning(f'古い詳しい記録を消せなかったので残した: {"、".join(ng)}。次の起動でもう一度消す。対処: 開いているなら閉じる')
    if odd:
        _ASIDE.warning(f'古い詳しい記録の名前の日付が読めないので、消さずに残した: {"、".join(odd)}。対処: 手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す')
