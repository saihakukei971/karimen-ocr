"""試験の道具の表示を loguru で出す用意（2026-10-10。前は print と、print をまねて標準出力に書く小道具だった）。
・人が読む表示：settings/logging.json の「道具の画面」の形（時刻・細かさ・部品:関数:行・本文）で標準出力へ
・ほかの道具がそのまま読む出力（照合の試験の summary.txt・わざと壊す試験が照合の試験へ渡す結果の行・testcfg.py が bash へ渡す値）：
  「ほかの道具が読む出力」の形（本文だけ）。見本と1文字ずつ比べる・値として読むので、頭を付けない
・照合の途中の表示（本体の logger.info など）を、画面に出さずに集める capture()（前の redirect_stdout の代わり）
・標準の logging（RapidOCR など）も loguru へ流し、受け止めなかった例外も loguru で出す（common/logsetup.py の仕掛けを使う）
・設定と仕掛けは、試験の道具と同じ karimen の物を場所で読む（試すコード KARIMEN_CODE の版に左右されないように）"""

import contextlib
import importlib.util
import json
import os
import sys
from collections.abc import Iterator
from typing import Any, NoReturn
from loguru import logger

KARIMEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 試験の道具のある karimen（tests の1つ上）
SETTINGS = os.path.join(KARIMEN, 'settings', 'logging.json')
_spec = importlib.util.spec_from_file_location('_karimen_logsetup', os.path.join(KARIMEN, 'common', 'logsetup.py'))
assert _spec is not None and _spec.loader is not None
logsetup = importlib.util.module_from_spec(_spec)  # 試験の道具と同じ karimen の common/logsetup.py（標準の logging を流す仕掛けと、受け止めなかった例外の出し方）
_spec.loader.exec_module(logsetup)
# 2026-10-19 try/except をなくす（精髄 04 I15）。試験の道具が使う受け止めの形（common/catch.py）も、試験の道具と同じ karimen の物を場所で読む
# （試すコード（KARIMEN_CODE・CODE）の前の版には catch.py が無く、そちらから読むと前の版を試せない）。無ければ先に場所を出して止める
_CATCH = os.path.join(KARIMEN, 'common', 'catch.py')
assert os.path.exists(_CATCH), f'試験の道具の受け止めの形が無い: {_CATCH}'
_spec_c = importlib.util.spec_from_file_location('_karimen_catch', _CATCH)
assert _spec_c is not None and _spec_c.loader is not None
_catch_mod = importlib.util.module_from_spec(_spec_c)
_spec_c.loader.exec_module(_catch_mod)
catch = _catch_mod.catch  # 使い方は common/catch.py と同じ（with catch(今の except と同じ型, caught.append):）
chained = _catch_mod.chained  # if caught: の中で起きた例外に、受け止めた最初の例外をつなぐ（common/catch.py と同じ）

_capturing: list[list[str]] = []  # capture() の中で集めている本文の一覧（入れ子にできるように積む）


def _collect(m: Any) -> None:
    """capture() の中で出た表示の本文を、行ごとに集める（画面には出さない）"""
    _capturing[-1].extend(m.record['message'].splitlines())


def conf(key: str) -> dict[str, Any]:
    """settings/logging.json の1項目（「道具の画面」か「ほかの道具が読む出力」）を読む"""
    return json.load(open(SETTINGS, encoding='utf-8'))[key]


def setup(values: bool = False) -> None:
    """表示の出し先を用意する（試験の道具の最初に1回呼ぶ）。
    values=False：表示は全部、標準出力へ「道具の画面」の形で。
    values=True（ほかの道具が標準出力を値として読むとき）：value() で出した値だけを標準出力へ「ほかの道具が読む出力」の形（本文だけ）で。
    それ以外の表示（部品の表示・止まる理由など）は、値に混ざらないよう標準エラー出力へ「道具の画面」の形で"""
    tool, val = conf('道具の画面'), conf('ほかの道具が読む出力')
    logger.remove()
    # 例外の詳しい表示（diagnose・backtrace）は使わない（Python 3.14 で表示が崩れる不具合 loguru#1435 を避ける。本体の記録と同じ）
    if values:
        logger.add(sys.stdout, level=val['細かさ'], format=val['形式'], colorize=False, backtrace=False, diagnose=False, filter=lambda r: not _capturing and r['extra'].get('value', False))
        logger.add(sys.stderr, level=tool['細かさ'], format=tool['形式'], colorize=False, backtrace=False, diagnose=False, filter=lambda r: not _capturing and not r['extra'].get('value', False))
    else:
        logger.add(sys.stdout, level=tool['細かさ'], format=tool['形式'], colorize=False, backtrace=False, diagnose=False, filter=lambda r: not _capturing)
    logger.add(_collect, level=tool['細かさ'], format='{message}', filter=lambda r: bool(_capturing))
    logsetup.route_std_logging(logsetup.InterceptHandler())
    sys.excepthook = logsetup.log_uncaught


def value(text: str) -> None:
    """ほかの道具が読む値を出す（setup(values=True) のとき、標準出力へ本文だけで出る）"""
    logger.bind(value=True).info(text)


def to_file(path: str) -> None:
    """ほかの道具が読むファイル（summary.txt など）を、「ほかの道具が読む出力」の形で作り直して用意する。
    書くときは logger.bind(file=path).info(文)。画面にも同じ文が出る"""
    c = conf('ほかの道具が読む出力')
    logger.add(path, mode='w', encoding='utf-8', buffering=1, level=c['細かさ'], format=c['形式'], filter=lambda r: r['extra'].get('file') == path)


@contextlib.contextmanager
def capture() -> Iterator[list[str]]:
    """中で出た表示（照合の途中の logger.info など）を画面に出さず、本文の行の一覧に集める"""
    got: list[str] = []
    _capturing.append(got)
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。中で落ちても with を出るときに集めるのをやめる
        done.callback(_capturing.pop)
        yield got


def stop(msg: str) -> NoReturn:
    """止まる理由を loguru で出して、終了コード1で止める"""
    logger.critical(msg)
    raise SystemExit(1)
