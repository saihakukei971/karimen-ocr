"""表示とログの決まりの試験（2026-10-10）：print を使わず、表示は全部 loguru。標準の logging も loguru へ流す。出し方は settings/logging.json。
loguru は1つの処理の中で出し先を共有するので、出し先を作り替える試験は別の処理（python -c）で動かして、画面の出力とファイルを見る。
・コードに print も print のまね（標準出力・標準エラー出力へ直接書く）も無い（karimen と tools の全部の .py）
・道具の画面：「時刻.ミリ秒 | 細かさ | 部品:関数:行 | 本文」。標準の logging（RapidOCR など）も同じ形。httpx の INFO は出さない（前と同じく WARNING 以上）
・止まる理由（stop・stop_reasons）と受け止めなかった例外（log_uncaught）は loguru で出て、終了コード1
・見張りの記録（Recorder.setup）：部品の表示と標準の logging は画面にだけ道具の画面の形で出て、記録のファイルには入らない。記録の行の形は前と同じ
・見張りが例外で止まったとき：記録に trace、画面に loguru で呼び出しの道筋
・logging.json の書き間違い（道具の画面・ほかの道具が読む出力）を起動のときに止める
・見張り以外の入口の用意（setup_tool）も、「道具の画面」が無い・使えないときは理由と直し方の1行で止める（2026-10-10）
・試験の道具（tests/testlog.py・testcfg.py）：値だけを標準出力へ、ほかは標準エラー出力へ。途中の表示は集めて画面に出さない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import ast
import glob
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
ROOT = os.path.dirname(HERE)  # リポジトリの直下
TESTS = os.path.join(HERE, 'tests')
sys.path.insert(0, HERE)
TOOL_LINE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3} \| (INFO|WARNING|ERROR|CRITICAL) +\| [\w.<>]+:[\w<>]+:\d+ \| ')  # 道具の画面の1行目の形


def py(code: str, cwd: str = HERE, env: dict[str, str] | None = None, args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    """部品の python で code を別の処理として動かし、終わりを待って返す（標準出力・標準エラー出力・終了コード）"""
    return subprocess.run([sys.executable, '-c', code] + (args or []), cwd=cwd, capture_output=True, text=True, env=dict(os.environ, **(env or {})), timeout=120)


def test_no_print_anywhere() -> None:
    """karimen と tools の全部の .py に、print の呼び出しも、標準出力・標準エラー出力へ直接書く呼び出し（print のまね）も無いことを確かめる（コメントと文字の中は数えない）"""
    bad = []
    files = glob.glob(os.path.join(HERE, '**', '*.py'), recursive=True) + glob.glob(os.path.join(ROOT, 'tools', '*.py'))
    for f in files:
        for n in ast.walk(ast.parse(open(f, encoding='utf-8').read())):
            if isinstance(n, ast.Call):
                fn = n.func
                if isinstance(fn, ast.Name) and fn.id in ('print', 'pprint'):
                    bad.append(f'{f}:{n.lineno} print')
                if isinstance(fn, ast.Attribute) and fn.attr in ('write', 'writelines') and isinstance(fn.value, ast.Attribute) and fn.value.attr in ('stdout', 'stderr', '__stdout__', '__stderr__'):
                    bad.append(f'{f}:{n.lineno} sys.{fn.value.attr}.{fn.attr}')
    assert len(files) > 60 and bad == []


@pytest.mark.parametrize('before', [True, False])
def test_tool_screen_format_and_std_logging(before: bool) -> None:
    """setup_tool のあと、logger の表示も標準の logging（RapidOCR の細かさ以上・ほかの部品の WARNING）も道具の画面の形で標準出力に出て、
    httpx の INFO は出ないことを確かめる。RapidOCR は部品を作るときに設定の細かさを自分のロガーに入れる（このプログラムは ocr/engine.py で warning。
    ここでは INFO にして INFO も流れることを見る）。それが setup_tool の前（before）でも後でも同じ"""
    imp = "logging.getLogger('RapidOCR').setLevel('INFO')\n"
    r = py(
        'import logging\n' + (imp if before else '') + 'from common.logsetup import setup_tool\n'
        'from loguru import logger\n'
        'setup_tool()\n' + ('' if before else imp) + "logger.info('本体の表示')\n"
        "logging.getLogger('RapidOCR').info('部品の INFO')\n"
        "logging.getLogger('RapidOCR').warning('部品の WARNING')\n"
        "logging.getLogger('httpx').info('通信の INFO')\n"
        "logging.getLogger('ほか').warning('ほかの WARNING')\n"
    )
    out = r.stdout.splitlines()
    assert r.returncode == 0 and r.stderr == ''
    assert [ln.split(' | ')[-1] for ln in out] == ['本体の表示', '部品の INFO', '部品の WARNING', 'ほかの WARNING']
    assert all(TOOL_LINE.match(ln) for ln in out), out
    assert ' | RapidOCR:<module>:' in out[1]


@pytest.mark.parametrize(
    'code,msg',
    [
        ("from common.logsetup import setup_tool, stop\nsetup_tool()\nstop('使い方が違う')", '使い方が違う'),
        ("from common.logsetup import setup_tool, stop_reasons\nsetup_tool()\nwith stop_reasons():\n    raise SystemExit('設定.json が無い')", '設定.json が無い'),
        ("from common.logsetup import setup_tool\nsetup_tool()\nraise ValueError('思わぬ失敗')", '思わぬ例外で止まった: ValueError: 思わぬ失敗'),
    ],
)
def test_stop_reasons_and_uncaught_go_through_loguru(code: str, msg: str) -> None:
    """止まる理由と受け止めなかった例外が、道具の画面の形の CRITICAL で出て、終了コード1になることを確かめる（受け止めなかった例外は呼び出しの道筋も出る）"""
    r = py(code)
    first = r.stdout.splitlines()[0]
    assert r.returncode == 1 and TOOL_LINE.match(first) and ' | CRITICAL | ' in first and first.endswith(msg)
    if 'ValueError' in msg:
        assert 'Traceback (most recent call last)' in r.stdout and 'ValueError: 思わぬ失敗' in r.stdout
    assert r.stderr == ''


def test_stop_reasons_passes_numeric_exit() -> None:
    """終了コードの数だけで止まったとき（sys.exit(3) など）は、何も足さずにその終了コードで止まることを確かめる"""
    r = py('import sys\nfrom common.logsetup import setup_tool, stop_reasons\nsetup_tool()\nwith stop_reasons():\n    sys.exit(3)')
    assert r.returncode == 3 and r.stdout == '' and r.stderr == ''


def test_recorder_routes_parts_to_screen_only(tmp_path: Path) -> None:
    """見張りの記録の用意のあと、記録の行は画面・txt・jsonl に前と同じ形で出て、
    部品の表示（logger・標準の logging の WARNING）は画面にだけ道具の画面の形で出る（記録のファイルに入らない）ことを確かめる"""
    r = py(
        'import sys, logging\n'
        'from watch.base.log import Recorder\n'
        'from loguru import logger\n'
        'rec = Recorder.setup(sys.argv[1])\n'
        "rec.log('記録の行', 工程='起動', 対象='', ev='test')\n"
        "logger.warning('部品の注意')\n"
        "logging.getLogger('RapidOCR').warning('RapidOCR の注意')\n"
        "logging.getLogger('httpx').info('通信の INFO')\n",
        args=[str(tmp_path)],
    )
    out = r.stdout.splitlines()
    assert r.returncode == 0 and len(out) == 3, r.stdout + r.stderr
    assert re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| 正常 \| 起動 \| - \| 記録の行', out[0])
    assert TOOL_LINE.match(out[1]) and out[1].endswith('部品の注意') and ' | WARNING  | ' in out[1]
    assert TOOL_LINE.match(out[2]) and out[2].endswith('RapidOCR の注意')
    txt = glob.glob(str(tmp_path / '記録_*.txt'))[0]
    jl = glob.glob(str(tmp_path / '記録_*.jsonl'))[0]
    assert open(txt, 'rb').read().startswith(b'\xef\xbb\xbf') and open(txt, encoding='utf-8-sig').read() == out[0] + '\n'
    rows = [json.loads(ln) for ln in open(jl, encoding='ascii')]
    assert [x['ev'] for x in rows] == ['test'] and rows[0]['msg'] == '記録の行'


def test_watch_crash_records_trace_and_shows_it(tmp_path: Path) -> None:
    """見張りが受け止めなかった例外で止まると、記録に「異常」と trace（呼び出しの道筋）が入り、画面にも loguru の CRITICAL と道筋が出ることを確かめる"""
    r = py(
        'import sys\n'
        'from watch.base.log import Recorder\n'
        'from watch import startup\n'
        'from watch.base.config import WatchConfig\n'
        'rec = Recorder.setup(sys.argv[1])\n'
        'd = sys.argv[1]\n'
        "cfg = WatchConfig(here='.', conf_path='x', in_dir=d, out_dir=d, recv_dir=d, book_dir=d, done_dir='', cache_dir=d, ledger_file='x', interval=5, roster_file='x', roster_time='05:00')\n"
        "w = type('W', (), dict(cfg=cfg, stop_why='手で止めた'))()\n"
        'startup.install_handlers(w, rec)\n'
        "def boom():\n    raise ZeroDivisionError('試しの止まり方')\n"
        'boom()\n',
        args=[str(tmp_path)],
    )
    assert r.returncode == 1
    assert '| 異常 | 終了 | - | 見張りが例外で止まった。エラー: ZeroDivisionError: 試しの止まり方' in r.stdout
    assert ' | CRITICAL | ' in r.stdout and '見張りが例外で止まった（呼び出しの道筋）' in r.stdout and 'in boom' in r.stdout
    rows = [json.loads(ln) for ln in open(glob.glob(str(tmp_path / '記録_*.jsonl'))[0], encoding='ascii')]
    crash = [x for x in rows if x['ev'] == 'watch_crash']
    assert len(crash) == 1 and 'in boom' in crash[0]['trace'] and 'ZeroDivisionError' in crash[0]['trace']


@pytest.mark.parametrize('sec,key', [('道具の画面', '細かさ'), ('道具の画面', '形式'), ('ほかの道具が読む出力', '形式')])
def test_logging_json_check_new_sections(sec: str, key: str) -> None:
    """logging.json の「道具の画面」「ほかの道具が読む出力」の細かさ・形式が無い・文字でないときは、起動のときに理由を出して止まることを確かめる"""
    from watch.base import log as wlog

    c = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    wlog._check(c, 'x')
    c[sec] = {k: v for k, v in c[sec].items() if k != key}
    with pytest.raises(SystemExit, match=f'{sec} の「{key}」は文字'):
        wlog._check(c, 'x')
    c2 = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    del c2[sec]
    with pytest.raises(SystemExit, match=f'項目「{sec}」が無い'):
        wlog._check(c2, 'x')


@pytest.mark.parametrize(
    'kind,why',
    [
        ('節が無い', "KeyError: '道具の画面'"),
        ('細かさが無い', "KeyError: '細かさ'"),
        ('形式が無い', "KeyError: '形式'"),
        ('細かさの名前違い', 'ValueError: '),
        ('形式が数', 'TypeError: '),
        ('ファイルが無い', 'FileNotFoundError: '),
    ],
)
def test_setup_tool_stops_with_reason(tmp_path: Path, kind: str, why: str) -> None:
    """logging.json の「道具の画面」（細かさ・形式）が無い・使えないとき、setup_tool は例外の流れでなく、loguru の既定の形の CRITICAL の1行（理由と直し方）を
    画面のエラー出力に出して終了コード1で止まることを確かめる（2026-10-10。前は KeyError の例外の流れで止まった）"""
    c = json.load(open(os.path.join(HERE, 'settings', 'logging.json'), encoding='utf-8'))
    if kind == '節が無い':
        del c['道具の画面']
    elif kind == '細かさが無い':
        del c['道具の画面']['細かさ']
    elif kind == '形式が無い':
        del c['道具の画面']['形式']
    elif kind == '細かさの名前違い':
        c['道具の画面']['細かさ'] = 'INFOO'
    elif kind == '形式が数':
        c['道具の画面']['形式'] = 1
    p = tmp_path / 'logging.json'
    if kind != 'ファイルが無い':
        p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
    r = py('import sys\nfrom common.logsetup import setup_tool\nsetup_tool(sys.argv[1])', args=[str(p)])
    lines = [ln for ln in r.stderr.splitlines() if ln.strip()]
    assert r.returncode == 1 and r.stdout == '' and len(lines) == 1, r.stderr
    assert ' | CRITICAL | ' in lines[0] and f'「道具の画面」が使えない: {why}' in lines[0] and '対処: settings/logging.json に「道具の画面」を書き' in lines[0]
    assert 'Traceback' not in r.stderr


def test_testlog_values_and_capture(tmp_path: Path) -> None:
    """試験の道具の表示：value() の値だけが標準出力に本文だけで出て、ほかの表示は標準エラー出力へ道具の画面の形で出る。
    capture() の中の表示は画面に出ず集まる。to_file() のファイルは本文だけになることを確かめる"""
    r = py(
        'import sys\n'
        'import testlog\n'
        'from loguru import logger\n'
        'testlog.setup(values=True)\n'
        "logger.info('途中の表示')\n"
        "testlog.value('値1\\n値2')\n"
        'with testlog.capture() as got:\n'
        "    logger.info('集める表示')\n"
        "    testlog.value('集める値')\n"
        "testlog.to_file(sys.argv[1])\n"
        "logger.bind(file=sys.argv[1]).info('ファイルの行')\n"
        "logger.info('集めた: ' + '|'.join(got))\n",
        cwd=TESTS,
        args=[str(tmp_path / 'summary.txt')],
    )
    assert r.returncode == 0 and r.stdout == '値1\n値2\n'
    err = r.stderr.splitlines()
    assert [ln.split(' | ')[-1] for ln in err] == ['途中の表示', 'ファイルの行', '集めた: 集める表示|集める値'] and all(TOOL_LINE.match(ln) for ln in err)
    assert open(tmp_path / 'summary.txt', encoding='utf-8').read() == 'ファイルの行\n'


def test_testcfg_cli_prints_same_values() -> None:
    """testcfg.py を部品の python で動かすと、値だけ（リストは1行に1つ・空は空の1行）が前の print と同じ文字で出て、現場の設定の項目も読めることを確かめる"""
    import testcfg

    def cli(*a: str) -> str:
        """testcfg.py を引数 a で動かし、標準出力を返す（標準エラー出力が空であることも確かめる）"""
        r = subprocess.run([sys.executable, os.path.join(TESTS, 'testcfg.py'), *a], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0 and r.stderr == '', r.stderr
        return r.stdout

    assert cli('通しの試験のPDF') == '\n'.join(testcfg.get('通しの試験のPDF')) + '\n'
    assert cli('部品のpython') == testcfg.get('部品のpython') + '\n'
    assert cli('--現場の設定', '未分類フォルダ') == testcfg.site('未分類フォルダ') + '\n'
    r = subprocess.run([sys.executable, os.path.join(TESTS, 'testcfg.py'), '無い項目'], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and r.stdout == '' and '思わぬ例外で止まった: KeyError' in r.stderr
