"""入口を本物の処理として動かす試験（2026-10-10）：止まる理由は loguru の道具の画面の形の CRITICAL で出て、終了コード1。
・見張り（watcher.py）：設定.json の場所が無い・設定.json が無い・未分類フォルダが無い・書けないフォルダがある
・一括の入口（run.py）・名簿づくり（python -m data.make_roster）・あっせん表の道具（assen_ocr.py）・照合の段（python -m judge.result）
・一括の入口で段が失敗したとき、段の表示（loguru で標準出力に出る）の末尾が、一括の入口の「失敗」の行に入る（前は標準エラー出力だけを見ていた）。
  そのときは最後にまとめの行が出て、終了コードは1
2026-10-10 足した：B3 一括の入口のまとめの行と終了コード（各段は身代わり）・B4 ast_same.py の終了コード・D1 再テストの準備は設定.json のフォルダを使う・
D3 run_all.sh は前の出力を消さずに止まる・D4 tests の .sh・.json が Git の規則で入る・
一括の入口は照合の段の表示が空でも落ちない・あっせん表の道具が失敗した理由（標準出力）を出して照合なしで続ける"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import contextlib
import importlib.util
import json
import os
import subprocess
import sys
import types

import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from test_logging_all import TOOL_LINE  # noqa: E402
from test_settings import keep_env, write_conf  # noqa: E402

ROOT = os.path.dirname(HERE)  # リポジトリの直下

ENV_KEYS = ('OCR_CONF', 'OCR_ROSTER', 'OCR_MASTER', 'OCR_TESS', 'OCR_WINTMP', 'OCR_AIKEY', 'OCR_WORKDB', 'OCR_TESS_TIMEOUT')


def run(args: list[str], cwd: str = HERE, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    """部品の python で入口を動かす（場所の環境変数は外し、設定.json から読む形で試す）"""
    env = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    return subprocess.run([sys.executable] + args, cwd=cwd, capture_output=True, text=True, env=env, timeout=timeout)


def critical(r: subprocess.CompletedProcess[str], text: str) -> None:
    """終了コード1で、標準出力に道具の画面の形の CRITICAL の行があり、その本文に text が入っていることを確かめる"""
    lines = [ln for ln in r.stdout.splitlines() if ' | CRITICAL | ' in ln]
    assert r.returncode == 1, (r.returncode, r.stdout[-500:], r.stderr[-500:])
    assert lines and TOOL_LINE.match(lines[0]) and text in lines[0], r.stdout[-800:]
    assert 'Traceback' not in r.stderr


def conf(tmp_path: Path, **kw: str) -> str:
    """試験の場所で設定.json を書いて場所を返す（名簿・マスタ・Tesseract は試験の固定データ。フォルダは tmp_path の中。kw で項目を差し替える）"""
    t = str(tmp_path)
    c = {
        '未分類フォルダ': t + '/in',
        '読取結果フォルダ': t + '/out',
        '受付控えフォルダ': t + '/recv',
        '台帳フォルダ': t + '/book',
        '作業フォルダ': t + '/cache',
        '名簿ファイル': testcfg.get('名簿'),
        '開催場マスタ': testcfg.get('開催場マスタ'),
        'Tesseractの場所': testcfg.get('Tesseractの場所'),
        'Windowsの一時フォルダ': t + '/wintmp',
        'AIのキーのファイル': t + '/無いキー',
        'AIで読み直す': False,
    }
    c.update(kw)
    p = tmp_path / '設定.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    return str(p)


def test_watcher_without_conf_arg() -> None:
    """見張りに設定.json の場所を渡さないと、使い方を出して止まることを確かめる"""
    critical(run(['watcher.py']), '設定.json の場所が渡されていない')


def test_watcher_conf_missing(tmp_path: Path) -> None:
    """見張りに無い設定.json を渡すと、場所と対処を出して止まることを確かめる"""
    critical(run(['watcher.py', str(tmp_path / '無い.json')]), '設定.json が見つからない')


def test_watcher_in_dir_missing(tmp_path: Path) -> None:
    """未分類フォルダが無いと、見張りは記録を始める前に止まり、未分類フォルダを作らないことを確かめる"""
    critical(run(['watcher.py', conf(tmp_path)]), '未分類フォルダが無い')
    assert not (tmp_path / 'in').exists() and not (tmp_path / 'book').exists()


def test_watcher_unwritable_folder(tmp_path: Path) -> None:
    """書けないフォルダ（読み取り専用の台帳フォルダ）があると、見張りはどのフォルダかと対処を出して止まることを確かめる"""
    if os.geteuid() == 0:
        pytest.skip('管理者では読み取り専用でも書けてしまう')
    (tmp_path / 'in').mkdir()
    ro = tmp_path / 'book'
    ro.mkdir()
    ro.chmod(0o555)
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに書けるフォルダへ戻す
        done.callback(ro.chmod, 0o755)
        critical(run(['watcher.py', conf(tmp_path)]), '台帳フォルダに書けない')


def test_run_usage_and_conf() -> None:
    """一括の入口は、使い方が違うと使い方を出し、設定.json が無いと理由を出して止まることを確かめる"""
    critical(run(['run.py']), '使い方が違う')
    critical(run(['run.py', 'a', 'b', '--conf', '/無い/設定.json']), '設定.json が見つからない')


def test_make_roster_without_conf() -> None:
    """名簿づくりに設定.json の場所を渡さないと、理由を出して終了コード1（失敗）で止まることを確かめる"""
    critical(run(['-m', 'data.make_roster']), '設定.json の場所が渡されていない')


def test_assen_usage() -> None:
    """あっせん表の道具は、使い方が違うと使い方を出して止まることを確かめる"""
    critical(run(['assen_ocr.py']), '使い方が違う')


def test_judge_step_without_env() -> None:
    """照合の段を入口を通さずに動かす（場所の環境変数が無い）と、どの設定が無いかを出して止まることを確かめる"""
    critical(run(['-m', 'judge.result', '/無い']), '場所の設定 OCR_ROSTER')


def move_run_work(stem: str, tmp_path: Path) -> None:
    """一括の入口がプログラムの置き場に作った作業フォルダは、試験の場所へ移す（消さない。2026-10-19 前の finally から分けた）"""
    import shutil

    work = os.path.join(HERE, 'cache', stem)
    if os.path.isdir(work):
        shutil.move(work, str(tmp_path / 'cache_run'))


def test_run_shows_step_failure_output(tmp_path: Path) -> None:
    """一括の入口で、段（ページを読む段）が失敗したとき、段が loguru で出した失敗の理由が、一括の入口の「失敗」の行に入ることを確かめる。
    読めない PDF を置き、Windows の一時フォルダを試験のフォルダにする（描き直しの台本は写されるが、PDF が壊れているので、画面を開かずに失敗する）"""
    import shutil

    if not shutil.which('powershell.exe'):
        pytest.skip('Windows の部品（powershell.exe）が無い')
    stem = f'壊れた_{os.getpid()}_{tmp_path.name}'  # 一括の入口の作業フォルダ（karimen/cache/PDFの名前）が前の回の物とぶつからない名前
    inp = tmp_path / 'in'
    inp.mkdir()
    (inp / f'{stem}.pdf').write_bytes(b'not a pdf')
    (tmp_path / 'wintmp').mkdir()
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに作業フォルダを試験の場所へ移す
        done.callback(move_run_work, stem, tmp_path)
        r = run(['run.py', str(inp), str(tmp_path / 'out'), '--conf', conf(tmp_path)], timeout=600)
    err = [ln for ln in r.stdout.splitlines() if ' | ERROR    | ' in ln and f'失敗 {stem} ocr.pages' in ln]
    # 失敗が1本あると終了コード1で、最後にまとめの行が出る（2026-10-10。前は失敗があっても0だった）
    assert r.returncode == 1 and err, r.stdout[-1500:] + r.stderr[-500:]
    assert '一括の読み取りを終えた: 処理1本・成功0本・失敗1本・飛ばした0本・' in r.stdout
    assert 'RuntimeError: PDFを画像にできません（PowerShell の終了コード 0・できた画像0枚）' in r.stdout  # 段の表示の末尾（呼び出しの道筋の最後の行）
    # PowerShell の日本語の文が化けずに読めた（前は UnicodeDecodeError）。2026-10-10 から描き直しの台本は読み取りの段が写してから呼ぶので、
    # 台本が無いときの文（「は存在しません」）ではなく、壊れた PDF を開けないときの PowerShell の文（「例外が発生しました」）で確かめる
    assert '例外が発生しました' in r.stdout and '\ufffd' not in r.stdout
    assert not (tmp_path / 'out' / f'{stem}.csv').exists()


class Logs:
    """loguru に出た行を集める（with の間だけ）。records は (細かさの名前, 本文, 例外の有無)"""

    def __enter__(self) -> 'Logs':
        """集める出し先を足す"""
        self.records: list[tuple[str, str, bool]] = []
        self.hid = logger.add(lambda m: self.records.append((m.record['level'].name, m.record['message'], m.record['exception'] is not None)), level='DEBUG')
        return self

    def __exit__(self, *a: object) -> None:
        """集める出し先を外す"""
        logger.remove(self.hid)


# ===== B3 一括の入口


def load_file(name: str, path: str) -> Any:
    """ファイルを部品として読み込む（入口・道具は python -m で読めない場所にあるため）"""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize('bad', [False, True])
def test_b3_run_summary_and_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: bool) -> None:
    """一括の入口は最後に「処理N本・成功・失敗・飛ばした・秒」を出し、失敗が1本でもあれば1、無ければ0を返すことを確かめる（各段は身代わり）"""
    keep_env(monkeypatch)
    run = load_file('run_entry', os.path.join(HERE, 'run.py'))
    monkeypatch.setattr(run, 'setup_tool', lambda: None)  # 試験の処理の表示の出し先は変えない
    monkeypatch.setattr(run, 'HERE', str(tmp_path))  # 作業フォルダ（cache）は試験の場所に作る
    inp, out = tmp_path / 'in', tmp_path / 'out'
    inp.mkdir()
    out.mkdir()
    for n in ('a', 'b', 'c'):
        (inp / f'{n}.pdf').write_bytes(b'x')
    (out / 'c.csv').write_text('前の結果')  # 結果がもう有る：飛ばす

    def step(cmd: list[str], **k: Any) -> Any:
        """各段の身代わり：b.pdf のページを読む段だけ失敗（bad のとき）。照合の段は結果の CSV を書く"""
        if bad and cmd[2] == 'ocr.pages' and cmd[3].endswith('b.pdf'):
            return types.SimpleNamespace(returncode=1, stdout='', stderr='壊れた')
        if cmd[2] == 'judge.result':
            os.makedirs(os.path.dirname(cmd[5]), exist_ok=True)
            open(cmd[5], 'w').write('結果')
        return types.SimpleNamespace(returncode=0, stdout='読み終わった\n', stderr='')

    monkeypatch.setattr(run.subprocess, 'run', step)
    with Logs() as lg:
        rc = run.main([str(inp), str(out), '--conf', write_conf(tmp_path)])
    last = lg.records[-1]
    assert rc == (1 if bad else 0)
    assert lg.records[0][1].startswith('一括の読み取りを始める') and 'PDF 3本' in lg.records[0][1]
    if bad:
        assert last[0] == 'ERROR' and '処理2本・成功1本・失敗1本・飛ばした1本・' in last[1]
    else:
        assert last[0] == 'INFO' and '処理2本・成功2本・失敗0本・飛ばした1本・' in last[1]
    assert (out / 'c.csv').read_text() == '前の結果'


def test_run_empty_step_output_does_not_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """照合の段の表示が空でも、一括の入口は IndexError で落ちず、結果の CSV を置いて「表示が無い」と出し、成功に数えることを確かめる（2026-10-10。各段は身代わり）"""
    keep_env(monkeypatch)
    run = load_file('run_entry_empty', os.path.join(HERE, 'run.py'))
    monkeypatch.setattr(run, 'setup_tool', lambda: None)
    monkeypatch.setattr(run, 'HERE', str(tmp_path))
    inp, out = tmp_path / 'in', tmp_path / 'out'
    inp.mkdir()
    (inp / 'a.pdf').write_bytes(b'x')

    def step(cmd: list[str], **k: Any) -> Any:
        """各段の身代わり：照合の段は結果の CSV を書き、どの段も何も表示しない"""
        if cmd[2] == 'judge.result':
            os.makedirs(os.path.dirname(cmd[5]), exist_ok=True)
            open(cmd[5], 'w').write('結果')
        return types.SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(run.subprocess, 'run', step)
    with Logs() as lg:
        rc = run.main([str(inp), str(out), '--conf', write_conf(tmp_path)])
    assert rc == 0 and (out / 'a.csv').read_text() == '結果'
    assert any(m.startswith('a 照合の段の表示が無い（結果の CSV は置いた: ') for _, m, _ in lg.records)
    assert '処理1本・成功1本・失敗0本・飛ばした0本・' in lg.records[-1][1]


def test_run_assen_failure_shows_reason(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """あっせん表の道具が終了コード1で終わったとき、一括の入口は道具が標準出力に出した理由を「注意」の行に入れ、照合なし（空の引数）で続けることを確かめる（2026-10-10）"""
    run = load_file('run_entry_assen', os.path.join(HERE, 'run.py'))
    (tmp_path / 'あっせん表').mkdir()
    (tmp_path / 'あっせん表' / 'x.pdf').write_bytes(b'x')
    why = 'あっせん表の PDF 1本から、対応表の行を1行も作れなかった（終了コード1）'
    monkeypatch.setattr(run.subprocess, 'run', lambda *a, **k: types.SimpleNamespace(returncode=1, stdout=why + '\n', stderr=''))
    with Logs() as lg:
        assert run.read_assen_folder(str(tmp_path), 'c.json') == []
    assert any(lv == 'WARNING' and '整理番号の照合なしで続けます' in m and why in m for lv, m, _ in lg.records)


# ===== B4 ast_same.py


def test_b4_ast_same_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """ast_same.py は、書き方だけの違いなら0、意味が違えば1、使い方が違えば1を返すことを確かめる（git は身代わり）"""
    tool = load_file('ast_same_tool', os.path.join(ROOT, 'tools', 'ast_same.py'))
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'a.py').write_text('import os\nimport sys\nx = 1\n', encoding='utf-8')
    old = {'a.py': b'import os, sys\nx = 1\n'}

    def git(cmd: list[str], **k: Any) -> Any:
        """git show の身代わり（版Aの中身を返す）"""
        return types.SimpleNamespace(stdout=old[cmd[2].split(':', 1)[1]])

    monkeypatch.setattr(tool.subprocess, 'run', git)
    assert tool.main(['HEAD', 'a.py']) == 0
    old['a.py'] = b'import os, sys\nx = 2\n'
    assert tool.main(['HEAD', 'a.py']) == 1
    assert tool.main([]) == 1


# ===== D1・D3・D4 現場側と試験の道具


def test_d1_retest_prep_reads_folders_from_settings(tmp_path: Path) -> None:
    """再テストの準備は、設定.json の台帳フォルダ・読取結果フォルダの台帳と結果を控えへ移し（消さない）、設定.json が無いときは何も動かさずに止まることを確かめる"""
    book, res = tmp_path / '台帳', tmp_path / '結果'
    book.mkdir()
    res.mkdir()
    (book / '台帳.csv').write_text('台帳')
    (book / '記録_20261010.txt').write_text('記録')
    (res / 'a.csv').write_text('結果')
    (res / 'a.rows.json').write_text('{}')
    conf = tmp_path / '設定.json'
    conf.write_text(json.dumps({'台帳フォルダ': str(book), '読取結果フォルダ': str(res), '未分類フォルダ': str(tmp_path / '1_未分類')}, ensure_ascii=False), encoding='utf-8-sig')
    sh = os.path.join(HERE, 'retest_prep.sh')
    r = subprocess.run(['bash', sh, str(tmp_path / '無い.json')], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and '設定.json が見つからない' in r.stdout and (book / '台帳.csv').exists()
    r = subprocess.run(['bash', sh, str(conf)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and '台帳を 1 個、結果を 2 個、控えへ移しました。' in r.stdout and '1_未分類 に入れてください' in r.stdout
    k1 = [d for d in os.listdir(book) if d.startswith('控え_')]
    k2 = [d for d in os.listdir(res) if d.startswith('控え_')]
    assert len(k1) == 1 and os.listdir(book / k1[0]) == ['台帳.csv'] and (book / '記録_20261010.txt').exists()
    assert len(k2) == 1 and sorted(os.listdir(res / k2[0])) == ['a.csv', 'a.rows.json']
    assert os.access(sh, os.X_OK)  # 再テストの準備.bat は直接呼ぶので、動かせる印が要る


@pytest.mark.parametrize('quick,old', [(True, 'qtest'), (False, 'e2e'), (False, 'qtest')])
def test_d3_run_all_keeps_old_output(tmp_path: Path, quick: bool, old: str) -> None:
    """出力のまとめフォルダに前の試験の出力があるとき、run_all.sh は消さずに理由を出して止まり、何も流さないことを確かめる。
    万一止まらなかったときに重い試験が動かないよう、部品の python を「何もせず失敗する物」にした試験の場所の一覧を渡す"""
    root = tmp_path / 'out'
    (root / old).mkdir(parents=True)
    (root / old / '前の出力.txt').write_text('残す')
    cfg = tmp_path / 'test_config.json'
    cfg.write_text(json.dumps({'部品のpython': '/bin/false'}), encoding='utf-8')
    env = dict(os.environ, KARIMEN_TEST_CONFIG=str(cfg))
    args = ['bash', os.path.join(HERE, 'tests', 'run_all.sh')] + (['--quick'] if quick else []) + [HERE, str(root)]
    r = subprocess.run(args, capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 1 and '前の試験の出力がある' in r.stderr and '消さない' in r.stderr
    assert (root / old / '前の出力.txt').read_text() == '残す' and not (root / 'code.txt').exists()


def test_d4_gitignore_keeps_tests_sh_and_json() -> None:
    """tests の .sh・.json が Git の規則の上で入り（外れない）、ほかの物（画像など）は今までどおり外れることを確かめる"""

    def ignored(p: str) -> bool:
        """Git の規則で外れるか（記録済みかどうかに関係なく規則だけで見る）"""
        return subprocess.run(['git', 'check-ignore', '--no-index', '-q', p], cwd=ROOT).returncode == 0

    for p in ('karimen/tests/run_all.sh', 'karimen/tests/guard.sh', 'karimen/tests/test_config.json', 'karimen/tests/test_watch_fixes.py'):
        assert not ignored(p), p
    for p in ('karimen/tests/x.png', 'karimen/tests/out/a.csv', 'karimen/cache/a.json'):
        assert ignored(p), p
