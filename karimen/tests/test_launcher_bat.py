"""現場の起動.bat を本物の cmd.exe で動かす試験（2026-10-10）：見張りが異常で終わったときだけ pause で止まり、手で止めたとき（止める合図）は止まらずに閉じる。
・起動.bat は現場の物（test_config.json の「現場の設定」と同じフォルダ）の写しを使い、本番の置き場（~/ocr_prod/karimen）を試すコードに、設定.json の場所を試験の物に替える
・写しの bat は Windows の一時フォルダ（test_config.json）の下に置き、終わったら試験の場所へ移す。見張りのフォルダ・鍵・記録は試験の場所の中（本番とぶつからない）
・画面は開かない（cmd.exe /c で、この処理の中で動かす）。pause のキー待ちは、入力を空にしてすぐ抜ける"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from collections.abc import Iterator
    from pathlib import Path

import contextlib
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time

import pytest
from loguru import logger

from common.catch import catch

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from test_entry_stops import conf  # noqa: E402

PAUSE = '続行するには何かキーを押してください'  # 日本語の Windows の pause の文
pytestmark = pytest.mark.skipif(not shutil.which('cmd.exe') or not shutil.which('wsl.exe'), reason='Windows の cmd.exe・wsl.exe が無い')


def make_bat(tmp_path: Path, conf_path: str) -> tuple[str, str]:
    """現場の起動.bat を写し、本番の置き場を試すコードに替えて Windows の一時フォルダの下に置く。(bat の Windows の書き方の場所, 見張りに渡る設定.json の場所) を返す。
    bat の置き場は、環境変数 KARIMEN_SITE_BAT_DIR があればそこ（マージ前の bat を試すとき）、無ければ現場のフォルダ。
    設定.json の渡し方は2通りに合わせる：前の書き方（bat に設定.json の場所を直書き）は場所を conf_path に替える。
    今の書き方（bat と同じフォルダの設定.json。2026-10-10 から）は、conf_path があれば bat の写しと同じフォルダへ写す（無ければ置かない）"""
    site = os.environ.get('KARIMEN_SITE_BAT_DIR') or os.path.dirname(testcfg.get('現場の設定'))
    text = open(os.path.join(site, '起動.bat'), 'rb').read().decode('cp932')
    real_conf = testcfg.get('現場の設定')
    assert '~/ocr_prod/karimen' in text and text.rstrip().endswith('if errorlevel 1 pause')
    d = os.path.join(testcfg.get('Windowsの一時フォルダ'), 'bat_test', tmp_path.name)
    os.makedirs(d, exist_ok=True)
    text = text.replace('~/ocr_prod/karimen', HERE)
    if real_conf in text:
        text, used = text.replace(real_conf, conf_path), conf_path
    else:
        assert '%~dp0' in text and 'WSLENV=CONF/p' in text
        used = os.path.join(d, '設定.json')
        if os.path.exists(conf_path):
            shutil.copy(conf_path, used)
    p = os.path.join(d, '起動_試験.bat')
    open(p, 'wb').write(text.encode('cp932'))
    return subprocess.run(['wslpath', '-w', p], capture_output=True, text=True).stdout.strip(), used


def bat_watchers(tmp_path: Path) -> list[int]:
    """この試験の bat が立てた見張り（watcher.py に渡る設定.json が Windows の一時フォルダの bat_test/<試験の名前>/ の下）の番号を返す。本番の見張りは入らない"""
    root = os.path.join(testcfg.get('Windowsの一時フォルダ'), 'bat_test', tmp_path.name).lower() + '/'
    found = []
    for f in glob.glob('/proc/[0-9]*/cmdline'):
        # 2026-10-19 try/except をなくす（精髄 04 I15）。読めない（OSError）は catch（logger.catch）で受けて飛ばす
        caught: list[BaseException] = []
        args: list[str] = []
        with catch(OSError, caught.append):
            args = [a.decode('utf-8', errors='replace') for a in open(f, 'rb').read().split(b'\0') if a]
        if caught:  # 調べている間に終わった処理
            logger.debug(f'処理 {f.split("/")[2]} の起動の引数が読めないので、見張りの数から外す（調べている間に終わった処理）。理由: {type(caught[0]).__name__}: {caught[0]}')
            continue
        if any(a.endswith('watcher.py') for a in args) and any(a.lower().startswith(root) for a in args):
            found.append(int(f.split('/')[2]))
    return found


def stop_bat_watchers(tmp_path: Path) -> list[int]:
    """この試験の見張りを止めて、止めた番号を返す（止める合図で10秒待ち、残れば強制で止める）。
    見張りは systemd-run の scope で動き cmd.exe・wsl.exe の子ではないので、cmd.exe を止めても残る（2026-10-16）"""
    first = bat_watchers(tmp_path)
    for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        for pid in bat_watchers(tmp_path):
            gone: list[BaseException] = []
            with catch(ProcessLookupError, gone.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。もう終わった処理は飛ばす
                os.kill(pid, sig)
            if gone:
                logger.debug(f'見張り {pid} はもう終わっていたので、止める合図（{sig.name}）を送らなかった。理由: {gone[0]}')
        t0 = time.time()
        while bat_watchers(tmp_path) and time.time() - t0 < wait:
            time.sleep(0.2)
    return first


@pytest.fixture(autouse=True)
def no_left_watcher(tmp_path: Path) -> Iterator[None]:
    """試験の前後で、この試験の見張りが残っていれば止める。後に残っていたら試験を落とす（試験が失敗・途中で落ちたときも止める）。
    2026-10-16 ノートで試験の見張りが試験の後も残り（2回、1.2〜3.3GB）端末が固まったため。前の回が途中で落ちて残した物も、始める前に止める"""
    stop_bat_watchers(tmp_path)
    yield
    left = stop_bat_watchers(tmp_path)
    assert not bat_watchers(tmp_path), f'見張りが止まらない：{bat_watchers(tmp_path)}'
    assert not left, f'試験の後に見張りが残っていた（止めた）：{left}'


def stop_if_running(proc: subprocess.Popen[bytes], tmp_path: Path) -> None:
    """試験が落ちて cmd.exe が残っていれば、見張りを先に止めてから cmd.exe を止める（見張りを先に止めないと cmd.exe を止めても残る。2026-10-19 前の finally から分けた）"""
    if proc.poll() is None:
        stop_bat_watchers(tmp_path)
        proc.kill()


def put_away(tmp_path: Path) -> None:
    """Windows の一時フォルダの下に置いた写しの bat を、試験の場所へ移す（消さない）"""
    d = os.path.join(testcfg.get('Windowsの一時フォルダ'), 'bat_test', tmp_path.name)
    if os.path.isdir(d):
        shutil.move(d, str(tmp_path / 'bat'))


def test_bat_pauses_when_watcher_fails(tmp_path: Path) -> None:
    """見張りが異常で終わる（設定.json が無い）と、起動.bat は理由の行を出したあと pause に入ることを確かめる"""
    bat, _ = make_bat(tmp_path, str(tmp_path / '無い設定.json'))
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに写しの bat を移す
        done.callback(put_away, tmp_path)
        r = subprocess.run(['cmd.exe', '/c', bat], stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    out = r.stdout.decode('cp932', errors='replace') + r.stdout.decode('utf-8', errors='replace')
    assert 'CRITICAL' in out and '設定.json が見つからない' in out
    assert PAUSE in out


def test_bat_closes_when_stopped_by_hand(tmp_path: Path) -> None:
    """見張りが起動して PDF を待っているところへ止める合図（画面を閉じる・Ctrl+C と同じ扱い）を送ると、記録に「見張りを止めた」が出て、
    起動.bat は pause に入らずに終わることを確かめる（本物の見張りを試験のフォルダで起動する）"""
    avail = int(next(ln.split()[1] for ln in open('/proc/meminfo') if ln.startswith('MemAvailable'))) // 1024
    if avail < 2500:
        pytest.skip(f'空きメモリ {avail}MB。本番の見張りを優先し、見張りをもう1つ起動しない')
    for d in ('in', 'wintmp'):
        (tmp_path / d).mkdir()
    shutil.copy(testcfg.get('名簿'), tmp_path / '名簿.csv')  # 名簿づくりが書いても試験の固定データを変えないよう写しを使う
    cp = conf(tmp_path, 名簿ファイル=str(tmp_path / '名簿.csv'))
    bat, _ = make_bat(tmp_path, cp)
    proc = subprocess.Popen(['cmd.exe', '/c', bat], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに、落ちていれば見張りと cmd.exe を止め、写しの bat を移す（前の finally と同じ順）
    with contextlib.ExitStack() as done:
        done.callback(put_away, tmp_path)
        done.callback(stop_if_running, proc, tmp_path)
        t0 = time.time()
        ready = False
        while time.time() - t0 < 180 and proc.poll() is None:
            logs = glob.glob(str(tmp_path / 'book' / '記録_*.jsonl'))
            if logs and any(json.loads(ln).get('ev') == 'ready' for ln in open(logs[0], encoding='ascii') if ln.strip()):
                ready = True
                break
            time.sleep(1)
        assert ready, '見張りが「PDFを待っている」にならなかった'
        pids = bat_watchers(tmp_path)
        assert len(pids) == 1, pids
        os.kill(pids[0], signal.SIGTERM)
        out_b, _ = proc.communicate(timeout=60)
    out = out_b.decode('cp932', errors='replace') + out_b.decode('utf-8', errors='replace')
    evs = [json.loads(ln)['ev'] for ln in open(glob.glob(str(tmp_path / 'book' / '記録_*.jsonl'))[0], encoding='ascii') if ln.strip()]
    assert evs[-1] == 'watch_stop' and '見張りを止めた（画面を閉じた・止める合図）' in out
    assert proc.returncode == 0 and PAUSE not in out
