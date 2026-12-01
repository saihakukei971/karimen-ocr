"""guard.sh の試験（2026-10-15）：譲ったあとのやり直し・終了コード・譲った理由を、偽の設定・偽の未分類フォルダ・偽の meminfo で確かめる（本番の未分類フォルダは使わない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import time

import pytest

from common.catch import catch, chained

HERE = os.path.dirname(os.path.abspath(__file__))  # karimen/tests
sys.path.insert(0, HERE)
import testcfg  # noqa: E402

GUARD = os.path.join(HERE, 'guard.sh')
MEM_OK = 'MemAvailable:    4000000 kB\n'
MEM_LOW = 'MemAvailable:     300000 kB\n'

CMD = r'''
n=$(( $(cat "$W/count" 2>/dev/null || echo 0) + 1 )); echo $n > "$W/count"
if [ -n "$OUT" ] && [ -e "$OUT" ]; then echo "出力のフォルダがもうある: $OUT" >&2; exit 3; fi
[ -n "$OUT" ] && mkdir -p "$OUT"
if [ $n = 1 ] && [ "$HOLD" = 1 ]; then
  [ -n "$OUT" ] && echo 途中 > "$OUT/途中.txt"
  if [ "$GRAND" = 1 ]; then ( sleep 300 & echo $! > "$W/grand.pid"; wait ) & fi
  touch "$W/started"; i=0; while [ ! -e "$W/release" ] && [ $i -lt 600 ]; do sleep 0.2; i=$((i+1)); done
fi
[ -n "$OUT" ] && echo 済 > "$OUT/済.txt"
exit ${RC2:-0}
'''


class Guard:
    """偽の設定・偽の未分類フォルダ・偽の meminfo を一時フォルダに用意して、guard.sh を別の処理で動かす"""

    def __init__(self, tmp_path: Path, hold: bool, out: str = '', rc2: int = 0, grand: bool = False) -> None:
        """一時フォルダに偽の設定一式を作り、guard.sh を偽の命令で動かし始める"""
        self.w = tmp_path
        self.inbox = tmp_path / '未分類'
        self.inbox.mkdir()
        site = tmp_path / '設定.json'
        site.write_text(json.dumps({'未分類フォルダ': str(self.inbox)}, ensure_ascii=False), encoding='utf-8')
        conf = tmp_path / 'test_config.json'
        conf.write_text(json.dumps({'部品のpython': testcfg.get('部品のpython'), '現場の設定': str(site)}, ensure_ascii=False), encoding='utf-8')
        self.mem = tmp_path / 'meminfo'
        self.mem.write_text(MEM_OK)
        (tmp_path / 'cmd.sh').write_text(CMD, encoding='utf-8')
        self.err = tmp_path / 'guard.err'
        env = dict(
            os.environ, KARIMEN_TEST_CONFIG=str(conf), GUARD_MEMINFO=str(self.mem), GUARD_WAIT='1', W=str(tmp_path), OUT=out, HOLD='1' if hold else '0', RC2=str(rc2), GRAND='1' if grand else '0'
        )
        if out:
            env['GUARD_OUT'] = out
        self.p = subprocess.Popen(['bash', GUARD, 'bash', str(tmp_path / 'cmd.sh')], env=env, stdout=subprocess.DEVNULL, stderr=open(self.err, 'w'), start_new_session=True)

    def wait_for(self, cond, sec: float) -> bool:
        """cond() が真になるまで最大 sec 秒待つ。なったら True"""
        end = time.time() + sec
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.2)
        return False

    def errtext(self) -> str:
        """guard.sh が標準エラーに出した文"""
        return self.err.read_text(encoding='utf-8') if self.err.exists() else ''

    def yielded(self) -> bool:
        """譲った文が出たか"""
        return '譲った' in self.errtext()

    def finish(self, sec: float = 120) -> int:
        """guard.sh が終わるのを待って終了コードを返す。時間切れのときは処理の組ごと止めて試験を落とす"""
        # 2026-10-19 try/except をなくす（精髄 04 I15）。時間切れは catch（logger.catch）で受けて試験を落とし、残った処理は with を出るときに止める（前の finally と同じ）
        with contextlib.ExitStack() as done:
            done.callback(self.close)
            caught: list[BaseException] = []
            with catch(subprocess.TimeoutExpired, caught.append):
                return self.p.wait(timeout=sec)
            with chained(caught[0]):  # 試験の落ちの道筋に、時間切れをつなぐ
                pytest.fail(f'guard.sh が {sec} 秒で終わらなかった。出した文: {self.errtext()}')

    def __enter__(self) -> 'Guard':
        """with の中で譲らせる（with を出るときに、中で落ちても finish で終わるのを待つ。2026-10-19 前の try/finally の代わり）"""
        return self

    def __exit__(self, *exc: object) -> None:
        """guard.sh が終わるのを待ち、終了コードを rc に残す（中の失敗はそのまま外へ上げる）"""
        self.rc = self.finish()

    def close(self) -> None:
        """残った処理を組ごと止める（試験が途中で落ちたときの後片付け）"""
        if self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGKILL)
            self.p.wait()


def yield_once(g: Guard, why: str) -> None:
    """1回目の命令が始まったら、why（pdf か mem）で譲らせ、譲った文が出たら元に戻す"""
    assert g.wait_for(lambda: (g.w / 'started').exists(), 120), f'1回目の命令が始まらなかった: {g.errtext()}'
    if why == 'pdf':
        (g.inbox / '試験.pdf').write_bytes(b'%PDF-1.4\n')
    else:
        g.mem.write_text(MEM_LOW)
    ok = g.wait_for(g.yielded, 15)
    if why == 'pdf':
        (g.inbox / '試験.pdf').unlink()
    else:
        g.mem.write_text(MEM_OK)
    (g.w / 'release').touch()
    assert ok, f'15秒たっても譲らなかった: {g.errtext()}'


def test_retry_moves_partial_output(tmp_path: Path) -> None:
    """不具合1：譲ったあとのやり直しで、途中の出力を消さずに「元の名前_譲った_時分秒」へ移し、やり直しが最後まで通ることを確かめる"""
    out = str(tmp_path / 'e2e')
    with Guard(tmp_path, hold=True, out=out) as g:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに finish
        yield_once(g, 'pdf')
    rc = g.rc
    assert rc == 0, g.errtext()
    assert (tmp_path / 'count').read_text().strip() == '2'
    assert (tmp_path / 'e2e' / '済.txt').exists(), f'やり直しが最後まで通っていない: {g.errtext()}'
    moved = [d for d in os.listdir(tmp_path) if re.fullmatch(r'e2e_譲った_\d{6}', d)]
    assert len(moved) == 1, os.listdir(tmp_path)
    assert (tmp_path / moved[0] / '途中.txt').read_text(encoding='utf-8').strip() == '途中'
    assert not (tmp_path / moved[0] / '済.txt').exists()


def test_retry_without_guard_out_moves_nothing(tmp_path: Path) -> None:
    """不具合1：GUARD_OUT を渡さないときは、今までどおり何も移さない（譲ってやり直して通る）"""
    with Guard(tmp_path, hold=True) as g:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに finish
        yield_once(g, 'pdf')
    rc = g.rc
    assert rc == 0, g.errtext()
    assert (tmp_path / 'count').read_text().strip() == '2'
    assert not [d for d in os.listdir(tmp_path) if '譲った' in d]


@pytest.mark.parametrize('rc2', [0, 7])
def test_returns_command_exit_code(tmp_path: Path, rc2: int) -> None:
    """不具合2：命令の終了コードをそのまま返す（失敗を成功として返さない）"""
    g = Guard(tmp_path, hold=False, rc2=rc2)
    assert g.finish() == rc2, g.errtext()


def test_returns_exit_code_after_retry(tmp_path: Path) -> None:
    """不具合2：譲ってやり直したあとの命令が失敗したときも、その終了コードを返す"""
    with Guard(tmp_path, hold=True, rc2=5) as g:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに finish
        yield_once(g, 'pdf')
    rc = g.rc
    assert rc == 5, g.errtext()


@pytest.mark.parametrize('why', ['pdf', 'mem'])
def test_yield_message_says_reason(tmp_path: Path, why: str) -> None:
    """不具合3：譲った文に理由（本番の未分類フォルダにPDFがある／空きメモリ ○MB）をそのまま書く"""
    with Guard(tmp_path, hold=True) as g:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに finish
        yield_once(g, why)
    line = [s for s in g.errtext().splitlines() if '譲った' in s][0]
    if why == 'pdf':
        assert '本番の未分類フォルダにPDFがある' in line and str(g.inbox) in line, line
    else:
        assert '空きメモリが292MB' in line and 'PDF' not in line and '本番が動いた' not in line, line


def test_yield_kills_grandchildren(tmp_path: Path) -> None:
    """譲るときに、命令の子だけでなく孫の処理も止めることを確かめる（前は子を先に止めたので、孫が親を失って残った）"""
    with Guard(tmp_path, hold=True, grand=True) as g:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに finish
        assert g.wait_for(lambda: (tmp_path / 'grand.pid').exists() and (tmp_path / 'grand.pid').read_text().strip() != '', 120), g.errtext()
        pid = int((tmp_path / 'grand.pid').read_text())
        yield_once(g, 'pdf')
    rc = g.rc
    assert rc == 0, g.errtext()
    assert g.wait_for(lambda: not os.path.exists(f'/proc/{pid}') or open(f'/proc/{pid}/stat').read().split()[2] == 'Z', 5), f'孫の処理 {pid} が残っている'
