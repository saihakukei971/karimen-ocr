"""見張りの起動の確かめと名簿づくりの記録の試験（2026-10-10 に足した動きを通す）。
・起動のとき、書くフォルダに書けるか（WatchConfig.make_dirs）：書ける・未分類フォルダが無い・書けないフォルダがある・確かめのファイルが残らない
・二重起動を記録にも残す（watch_dup）・前回の記録が読めないときの起動の記録（prev_stop の「記録が読めない」。2026-10-10「がが」を直した）
・起動の記録の OpenVINO の注意（ovguard_fail・openvino_missing）。読み取りの部品は身代わりにする（本物は立ち上げない）
・名簿が読めないときの作り直しの文が、設定の秒を使う（roster_bad）
・名簿づくりの終わりの記録に人数と秒（roster_made・roster_same・roster_fail）・名簿のファイルが消えた（roster_gone、1日1回）・名簿が古い（roster_old、設定の日数）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import contextlib
import datetime
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch import startup  # noqa: E402
from watch.base import log as wlog  # noqa: E402
from watch.base.config import WatchConfig  # noqa: E402
from watch.base.roster_daily import RosterDaily, count  # noqa: E402
from data.mediation import Mediation  # noqa: E402
from data.schedule import Schedule  # noqa: E402

NO_MED = type('J', (), dict(mediation=Mediation(''), schedule=Schedule('')))()  # 名簿の確かめに渡す照合の入口の身代わり（2026-10-22 足した。2026-10-26 予定表も。期待は変えていない）


def make_cfg(tmp_path: Path, **kw: Any) -> WatchConfig:
    """tmp_path の中のフォルダを使う見張りの設定を作る（kw で項目を差し替える）"""
    t = str(tmp_path)
    base: dict[str, Any] = dict(
        here=HERE,
        conf_path=t + '/設定.json',
        in_dir=t + '/in',
        out_dir=t + '/out',
        recv_dir=t + '/recv',
        book_dir=t + '/book',
        done_dir=t + '/done',
        cache_dir=t + '/cache',
        ledger_file=t + '/book/台帳.csv',
        interval=5.0,
        roster_file=t + '/名簿.csv',
        roster_time='05:00',
    )
    base.update(kw)
    return WatchConfig(**base)


class Said:
    """記録の身代わり：書いた記録を (文, 区分, ev, ほかの値) の一覧に残す（ファイルには書かない）"""

    def __init__(self) -> None:
        """書いた記録の一覧を空にする"""
        self.lines: list[tuple[str, str, str, dict[str, Any]]] = []
        self.where = dict(file='', page='', stage='')

    def log(self, msg: object, 区分: str = '正常', ev: str = '', **kw: Any) -> None:
        """記録を1件残す"""
        self.lines.append((str(msg), 区分, ev, kw))

    def evs(self) -> list[str]:
        """残した記録の出来事（ev）の一覧"""
        return [e for _, _, e, _ in self.lines]

    def one(self, ev: str) -> tuple[str, str, str, dict[str, Any]]:
        """出来事 ev の記録がちょうど1件あることを確かめて、それを返す"""
        hit = [x for x in self.lines if x[2] == ev]
        assert len(hit) == 1, (ev, self.evs())
        return hit[0]


def test_make_dirs_ok_and_probe_removed(tmp_path: Path) -> None:
    """書けるフォルダなら止まらず、無いフォルダ（未分類以外）は作り、確かめのファイルはどのフォルダにも残らないことを確かめる"""
    (tmp_path / 'in').mkdir()
    cfg = make_cfg(tmp_path)
    cfg.make_dirs()
    for d in ('in', 'out', 'recv', 'book', 'done', 'cache'):
        assert (tmp_path / d).is_dir()
        assert [f for f in os.listdir(tmp_path / d) if f.startswith('.書けるかの確かめ')] == []


def test_make_dirs_stops_without_in_dir(tmp_path: Path) -> None:
    """未分類フォルダが無いときは作らずに、場所と対処を出して止まることを確かめる"""
    cfg = make_cfg(tmp_path)
    with pytest.raises(SystemExit, match='未分類フォルダが無い.*設定.json の「未分類フォルダ」'):
        cfg.make_dirs()
    assert not (tmp_path / 'in').exists()


@pytest.mark.parametrize('key,name', [('out_dir', '読取結果フォルダ'), ('book_dir', '台帳フォルダ'), ('done_dir', '読込済フォルダ'), ('in_dir', '未分類フォルダ')])
def test_make_dirs_stops_when_not_writable(tmp_path: Path, key: str, name: str) -> None:
    """書けないフォルダがあると、どのフォルダか・理由（PermissionError）・直す設定の項目を出して止まることを確かめる（読み取り専用のフォルダで試す）"""
    if os.geteuid() == 0:
        pytest.skip('管理者では読み取り専用でも書けてしまう')
    (tmp_path / 'in').mkdir()
    ro = tmp_path / 'ro'
    ro.mkdir()
    ro.chmod(0o555)
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに書けるフォルダへ戻す
        done.callback(ro.chmod, 0o755)
        cfg = make_cfg(tmp_path, **{key: str(ro)})
        with pytest.raises(SystemExit, match=f'{name}に書けない.*PermissionError.*「{name}」を直す'):
            cfg.make_dirs()


def test_take_lock_records_duplicate(tmp_path: Path) -> None:
    """見張りが動いている（鍵を持っている）ところへ2つ目を起動すると、記録に「注意」で残して終了コード1で終わることを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)
    first = Said()
    lockf = startup.take_lock(cfg, first)  # noqa: F841  # pyright: ignore[reportArgumentType]  1つ目が鍵を持ったまま。記録は身代わり（Said）
    second = Said()
    with pytest.raises(SystemExit) as e:
        startup.take_lock(cfg, second)  # pyright: ignore[reportArgumentType]  記録は身代わり（Said）
    assert e.value.code == 1
    msg, kubun, _, _ = second.one('watch_dup')
    assert kubun == '注意' and 'すでに見張りが動いています' in msg
    assert first.lines == []


def test_prev_stop_unreadable_is_reported(tmp_path: Path) -> None:
    """前回の記録が読めないとき（ASCII でない文字の入った jsonl）、止まり方は「記録が読めない（理由）」になり、起動の記録に「注意」と対処が出ることを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)
    open(os.path.join(cfg.book_dir, '生存.txt'), 'w', encoding='utf-8').write('2026-10-10 12:00:00')
    open(os.path.join(cfg.book_dir, '記録_20261010.jsonl'), 'wb').write('{"ev": "壊れた"}\n'.encode('utf-8'))
    ps = wlog.prev_stop(cfg.book_dir)
    # 2026-10-19 理由に例外の文と読んだファイルの名前を足した（前は型の名前だけ）
    assert ps is not None and ps[0].startswith('記録が読めない（UnicodeDecodeError: ') and '生存.txt・記録_20261010.jsonl）' in ps[0] and ps[1] == ''
    rec = Said()
    startup.log_start(cfg, rec)  # pyright: ignore[reportArgumentType]  記録は身代わり（Said）
    msg, kubun, _, kw = [x for x in rec.lines if x[2] == 'prev_stop'][0]
    assert kubun == '注意' and '前回の止まり方が分からない' in msg and 'UnicodeDecodeError' in msg and '生存.txt を開けるか' in msg
    assert '前回の記録か生存.txt が読めない（UnicodeDecodeError: ' in msg and 'がが' not in msg  # B5（2026-10-10。前は「生存.txt がが読めない」）
    assert kw['how'].startswith('記録が読めない')


class _Fake:
    """読み取りの部品の身代わり（何もしない。本物は立ち上げに時間とメモリがかかる）"""

    def __init__(self, *a: Any, **k: Any) -> None:
        """引数は使わない"""
        self.engine = self
        self.mediation, self.mediation_pages = Mediation(''), {}  # 照合の入口として使われるときの空の表（2026-10-22 足した。期待は変えていない）
        self.schedule, self.schedule_pages = Schedule(''), {}  # 予定表も同じく空（2026-10-26 足した。期待は変えていない）

    def get(self) -> Any:
        """立ち上げの1回目の身代わり（呼ばれた物を返すだけ）"""
        return lambda *a, **k: None

    def warm(self) -> None:
        """照合の部品の立ち上げの身代わり"""


@pytest.mark.parametrize(
    'ov,detov,ps1', [('PermissionError: 書けない', '', 'same'), ('', 'ImportError: openvino が無い', 'same'), ('', '', 'same'), ('', '', 'missing'), ('', '', 'old'), ('', '', 'unwritable')]
)
def test_prepare_parts_reports_openvino_problems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ov: str, detov: str, ps1: str) -> None:
    """OpenVINO の送信を止められなかった・照合の読み直しで使えないとき、起動の記録に「注意」と理由と対処が出て、無ければ何も出ないことを確かめる。
    PDF を描き直す台本（render.ps1）は起動のときに用意する（ps1）：同じ物があれば何も出さない／無い・古いときは写して「注意」／
    一時フォルダに書けず用意できないときは「異常」と対処を出す"""
    import openvino_guard
    from common.config import Settings
    from ocr import pages, header_race
    from ocr.reread import reader as reread, rec as reread_rec
    from judge import result
    from judge.ai import check as ai_check

    for mod, name in ((pages, 'PageReader'), (header_race, 'HeaderReader'), (reread, 'Rereader'), (result, 'Judge')):  # 開催場マスタは起動の確かめ（check_venues）で読む物を渡す
        monkeypatch.setattr(mod, name, _Fake)
    monkeypatch.setattr(startup, 'tess_problem', lambda p, tb=None: None)  # 道筋の受け皿 tb（2026-10-19）も受ける
    monkeypatch.setattr(openvino_guard, 'PROBLEM', ov)
    monkeypatch.setattr(reread_rec, 'DETOV_PROBLEM', detov)
    monkeypatch.setattr(ai_check.AiChecker, 'setup', classmethod(lambda cls, *a: type('A', (), dict(enabled=False, problems=[]))()))
    cfg = make_cfg(tmp_path)
    win = tmp_path / 'win'
    win.mkdir()
    if ps1 == 'same':
        (win / 'render.ps1').write_bytes(open(pages.SCRIPT_SRC, 'rb').read())
    elif ps1 == 'old':
        (win / 'render.ps1').write_text('# 古い台本')
    elif ps1 == 'unwritable':
        if os.geteuid() == 0:
            pytest.skip('管理者では読み取り専用でも書けてしまう')
        win.chmod(0o555)
    s = Settings(path='', roster_file='', venue_master='', tesseract='', win_tmp=str(win), ai_key_file='', work_db='')
    rec = Said()
    startup.prepare_parts(cfg, s, type('R', (), dict(everyone=set()))(), _Fake(), rec)  # type: ignore[arg-type]
    if ov:
        msg, kubun, _, kw = rec.one('ovguard_fail')
        assert kubun == '注意' and ov in msg and '~/intel/openvino_telemetry' in msg and kw['why'] == ov
    else:
        assert 'ovguard_fail' not in rec.evs()
    if detov:
        msg, kubun, _, kw = rec.one('openvino_missing')
        assert kubun == '注意' and detov in msg and 'openvino が入っているか' in msg and kw['why'] == detov
    else:
        assert 'openvino_missing' not in rec.evs()
    if ps1 == 'unwritable':
        win.chmod(0o755)
    if ps1 == 'same':
        assert 'render_missing' not in rec.evs() and 'render_copied' not in rec.evs()
    elif ps1 in ('missing', 'old'):
        msg, kubun, _, kw = rec.one('render_copied')
        assert kubun == '注意' and 'プログラムの置き場から写した' in msg and kw['path'] == str(win / 'render.ps1')
        assert kw['why'] == ('無い' if ps1 == 'missing' else '中身が違う') and f'台本（render.ps1）が{kw["why"]}ので' in msg  # 写した訳（2026-10-19）
        assert (win / 'render.ps1').read_bytes() == open(pages.SCRIPT_SRC, 'rb').read()
        assert 'render_missing' not in rec.evs()
    else:
        msg, kubun, _, kw = rec.one('render_missing')
        assert kubun == '異常' and '用意できない' in msg and '「Windowsの一時フォルダ」に書けるか' in msg and kw['path'] == str(win / 'render.ps1')
    assert rec.evs()[-1] == 'ready'


def test_prepare_roster_retry_message_uses_setting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """名簿が読めないとき「読み取りを止めている」の文と待つ秒が、設定の「名簿が読めないときの作り直しの間隔_秒」になることを確かめる"""
    from data import roster as roster_mod

    open(tmp_path / '名簿.csv', 'w').write('x')

    class R:
        """名簿の身代わり：1回目は読めず、作り直したあとに読める"""

        def __init__(self, path: str) -> None:
            """読めない名簿として作る"""
            self.good, self.error, self.loaded_path, self.rows = False, 'ValueError: 壊れた', path, 3

        def ok(self) -> bool:
            """読めたか"""
            return self.good

        def reload(self, path: str) -> bool:
            """作り直した名簿を読む（読めたことにする）"""
            self.good = path.endswith('名簿.csv')
            return self.good

    slept: list[float] = []
    monkeypatch.setattr(roster_mod, 'Roster', R)
    monkeypatch.setattr(startup.time, 'sleep', slept.append)
    daily = type('D', (), dict(start=lambda self: (type('P', (), dict(wait=lambda self: 0))(), None), finish=lambda self, j: None, note=staticmethod(lambda r: '選手3人')))()
    cfg = make_cfg(tmp_path, roster_retry_sec=12.5)
    rec = Said()
    startup.prepare_roster(cfg, daily, rec)  # type: ignore[arg-type]
    msg, kubun, _, _ = rec.one('roster_bad')
    assert kubun == '異常' and '（12.5秒ごとに作り直す）' in msg
    assert slept == [12.5]


class _Job:
    """名簿づくりの処理と記録ファイルの身代わり（終了コードだけ持つ）"""

    def __init__(self, rc: int) -> None:
        """終了コード rc の終わった処理として作る"""
        self.returncode = rc

    def close(self) -> None:
        """記録ファイルを閉じる身代わり"""


def _roster(path: Path, active: list[str]) -> None:
    """名簿.csv を書く（現役の欄に active の値を並べる）"""
    lines = ['登録番号,選手名,生年月日,年齢,期,級班,現役'] + [f'{10000 + i},選手{i},,,,,{a}' for i, a in enumerate(active)]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig')


@pytest.mark.parametrize('rc,ev,kubun', [(0, 'roster_made', '正常'), (3, 'roster_same', '正常'), (1, 'roster_fail', '異常')])
def test_finish_logs_counts_and_seconds(tmp_path: Path, rc: int, ev: str, kubun: str) -> None:
    """名簿づくりが終わったとき、記録に秒（どの終わり方でも）と人数（作り直したとき）が出ることを確かめる"""
    _roster(tmp_path / '名簿.csv', ['1', '0', ' 1', '1'])
    cfg = make_cfg(tmp_path)
    rec = Said()
    d = RosterDaily(cfg, rec)  # type: ignore[arg-type]
    d.started = time.time() - 12.34
    d.finish((_Job(rc), _Job(rc)))  # type: ignore[arg-type]
    msg, k, _, kw = rec.one(ev)
    assert k == kubun and kw['sec'] == pytest.approx(12.3, abs=0.2) and '12.3秒' in msg
    if rc == 0:
        assert '選手4人・現役3人' in msg and (kw['rows'], kw['active']) == (4, 3)


def test_finish_when_roster_cannot_be_counted(tmp_path: Path) -> None:
    """作り直したはずの名簿.csv が無いときも止まらず、「人数は数えられなかった（理由）」と書くことを確かめる"""
    rec = Said()
    d = RosterDaily(make_cfg(tmp_path), rec)  # type: ignore[arg-type]
    d.started = time.time()
    d.finish((_Job(0), _Job(0)))  # type: ignore[arg-type]
    msg, _, _, kw = rec.one('roster_made')
    assert '人数は数えられなかった: FileNotFoundError' in msg and (kw['rows'], kw['active']) == (0, 0)
    assert count(str(tmp_path / '無い.csv'))[2] is not None


class _Roster:
    """読み込んだ名簿の身代わり（作成日時を変えられる）"""

    def __init__(self, mtime: float) -> None:
        """作成日時 mtime の名簿として作る"""
        self.mtime, self.rows, self.n_active = mtime, 4, 3

    def changed(self, path: str) -> bool:
        """名簿.csv が置き換わったか（置き換わっていないことにする）"""
        return False


def test_tick_reports_gone_roster_once_a_day(tmp_path: Path) -> None:
    """名簿のファイルが消えたら、1日1回だけ「注意」を出す（同じ日の2回目は出さない）ことを確かめる"""
    cfg = make_cfg(tmp_path, roster_time='23:59')
    rec = Said()
    d = RosterDaily(cfg, rec)  # type: ignore[arg-type]
    d.sched = datetime.date.today()  # 今日の定時の名簿づくりは済み（始めない）
    r = _Roster(time.time())
    d.tick(r, NO_MED)  # type: ignore[arg-type]
    d.tick(r, NO_MED)  # type: ignore[arg-type]
    msg, kubun, _, _ = rec.one('roster_gone')
    assert kubun == '注意' and '名簿のファイルが見つからない' in msg and '名簿.csv' in msg


@pytest.mark.parametrize('days,age_days,expect', [(3.0, 2.0, False), (3.0, 4.0, True), (1.0, 2.0, True)])
def test_tick_old_roster_uses_setting(tmp_path: Path, days: float, age_days: float, expect: bool) -> None:
    """名簿が古いという「注意」は、設定の「名簿が古いと知らせる日数」より古いときだけ、その日数の文で出ることを確かめる"""
    _roster(tmp_path / '名簿.csv', ['1'])
    cfg = make_cfg(tmp_path, roster_time='23:59', roster_old_days=days)
    rec = Said()
    d = RosterDaily(cfg, rec)  # type: ignore[arg-type]
    d.sched = datetime.date.today()
    d.tick(_Roster(time.time() - age_days * 86400), NO_MED)  # type: ignore[arg-type]
    if expect:
        msg, _, _, _ = rec.one('roster_old')
        assert f'名簿が{days:g}日以上古い' in msg
    else:
        assert 'roster_old' not in rec.evs()
