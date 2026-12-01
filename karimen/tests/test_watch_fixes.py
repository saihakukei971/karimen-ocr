"""見張り・名簿の直し（2026-10-10 開発の基準との照合の直し）の試験。直した動きを1つずつ通す。DB には本当につながない。
・A7 開催場マスタが無い・列が足りない・0件なら止める。起動の記録に場の数とFAXの番号の数。前回が起動の確かめで止まったときの起動の記録
・A9 設定.json にフォルダの項目が無いときは、足りない項目と直し方を出して止まる。C3 待ちと回数の既定の値は WatchConfig の欄の1か所
・Q2 台帳に書けないときは貯めて次に書き足す。見張りの毎回の繰り返しで台帳の書き足しと結果の置き直しを呼ぶ
・起動の記録に AI の確かめの部品が見つけた問題を出す
・A10 名簿づくりは DB につないだらまず READ ONLY にする（身代わりの接続で送った文を見る）。Q7 DB名・取り出し文は設定.json から。
  B2 名簿づくりの失敗は注意・異常の細かさで道筋付き
ほかの直しの試験は、それぞれの試験のファイルにある：A4・Q3（1本の秒・メモリ）は test_intake.py、A6 は test_cleanup.py、
C1・C2・B6 は test_settings.py、B3・B4・D1・D3・D4 は test_entry_stops.py、B5（「がが」）は test_watch_checks.py"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import csv
import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from common import config  # noqa: E402
from data import make_roster, venues  # noqa: E402
from watch import loop, startup  # noqa: E402
from watch.base import ledger as wledger  # noqa: E402
from watch.base.config import WatchConfig  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402
from test_settings import keep_env, write_conf  # noqa: E402
from test_entry_stops import Logs  # noqa: E402


# ===== A7 開催場マスタ


def master(path: Path, head: str, rows: list[str]) -> str:
    """開催場マスタ.csv を書いて場所を返す"""
    path.write_text('\n'.join([head] + rows) + '\n', encoding='utf-8-sig')
    return str(path)


HEAD = '場コード,正式名,別の書き方（;で区切る）,FAXの送り元の番号（;で区切る）,メールで届く,メモ'


@pytest.mark.parametrize(
    'kind,text',
    [('無い', '開催場マスタが無い'), ('列', '開催場マスタに列が無い: FAXの送り元の番号（;で区切る）'), ('0件', '場が1つも無い（0件）')],
)
def test_a7_venue_master_stops(tmp_path: Path, kind: str, text: str) -> None:
    """開催場マスタが無い・列が足りない・場が0件なら、理由と対処の付いた VenueMasterError になる（内蔵の一覧に黙って切り替わらない）ことを確かめる"""
    p = str(tmp_path / '開催場マスタ.csv')
    if kind == '列':
        master(tmp_path / '開催場マスタ.csv', '場コード,正式名,別の書き方（;で区切る）', ['11,函館,'])
    elif kind == '0件':
        master(tmp_path / '開催場マスタ.csv', HEAD, ['11,,,,,'])
    with pytest.raises(venues.VenueMasterError, match=text + '.*対処: 設定.json の「開催場マスタ」'):
        venues.VenueMaster(p)
    assert not hasattr(venues, 'PLACES')


def test_a7_venue_master_counts_same_table(tmp_path: Path) -> None:
    """試験の開催場マスタを読むと、場の数とFAXの番号の数が CSV を数え直した数と同じで、書き方の表も前と同じ作り方であることを確かめる"""
    p = testcfg.get('開催場マスタ')
    vm = venues.VenueMaster(p)
    rows = list(csv.DictReader(open(p, encoding='utf-8-sig')))
    names = {r['正式名'].strip() for r in rows if r['正式名'].strip()}
    fax = {''.join(ch for ch in f if ch.isdigit()) for r in rows for f in r['FAXの送り元の番号（;で区切る）'].split(';')} - {''}
    assert vm.n_places == len(names) and set(vm.faxmap) == fax and len(fax) > 0
    assert vm.find_places('いわき平競輪') == {'いわき平'} and vm.alias['いわき'] == 'いわき平'


def test_a7_check_venues_logs_counts_and_stops(tmp_path: Path) -> None:
    """起動の確かめ：使えるマスタなら起動の記録に場の数・FAXの番号の数を出し、FAXの番号が0なら「注意」、使えなければ「異常」を出して終了コード1で止めることを確かめる"""
    s = config.Settings(path='', roster_file='', venue_master=testcfg.get('開催場マスタ'), tesseract='', win_tmp='', ai_key_file='', work_db='')
    rec = Said()
    vm = startup.check_venues(s, rec)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('venue_loaded')
    assert kubun == '正常' and f'（{vm.n_places}場・FAXの番号{len(vm.faxmap)}個）' in msg and (kw['places'], kw['fax']) == (vm.n_places, len(vm.faxmap))
    s2 = config.Settings(path='', roster_file='', venue_master=master(tmp_path / 'm.csv', HEAD, ['11,函館,,,,']), tesseract='', win_tmp='', ai_key_file='', work_db='')
    rec2 = Said()
    startup.check_venues(s2, rec2)  # type: ignore[arg-type]
    msg, kubun, _, _ = rec2.one('venue_loaded')
    assert kubun == '注意' and 'FAXの番号が1つも無い' in msg
    s3 = config.Settings(path='', roster_file='', venue_master=str(tmp_path / '無い.csv'), tesseract='', win_tmp='', ai_key_file='', work_db='')
    rec3 = Said()
    with pytest.raises(SystemExit) as e:
        startup.check_venues(s3, rec3)  # type: ignore[arg-type]
    assert e.value.code == 1
    msg, kubun, _, _ = rec3.one('venue_bad')
    assert kubun == '異常' and '見張りを止める' in msg and '開催場マスタが無い' in msg


def test_a7_prev_stop_after_venue_bad(tmp_path: Path) -> None:
    """前回が開催場マスタの確かめで止まったときは、次の起動の記録に「起動の確かめで止めた」と出る（「記録を残さずに止まった」と誤って出さない）ことを確かめる"""
    cfg = make_cfg(tmp_path)
    os.makedirs(cfg.book_dir)
    open(os.path.join(cfg.book_dir, '生存.txt'), 'w', encoding='utf-8').write('2026-10-10 12:00:00')
    open(os.path.join(cfg.book_dir, '記録_20261010.jsonl'), 'w', encoding='ascii').write('{"ev": "venue_bad"}\n')
    rec = Said()
    startup.log_start(cfg, rec)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('prev_stop')
    assert kubun == '注意' and '前回は起動の確かめで止めた' in msg and kw['how'] == '起動の確かめで止めた'


# ===== A9・C3・Q3 見張りの設定


def settings_of(raw: dict[str, Any]) -> config.Settings:
    """設定.json の中身 raw を持つ Settings を作る（場所の項目は空）"""
    return config.Settings(path='', roster_file='/x/名簿.csv', venue_master='', tesseract='', win_tmp='', ai_key_file='', work_db='', raw=raw)


def test_a9_missing_folder_keys_stop() -> None:
    """設定.json にフォルダの項目が無いときは KeyError でなく、足りない項目を並べ、直し方を出して止まることを確かめる"""
    with pytest.raises(SystemExit, match='項目が無い: 読取結果フォルダ・台帳フォルダ。対処: 設定.json に足す.*「設定.json の全項目」'):
        WatchConfig.from_settings(settings_of({'未分類フォルダ': '/i', '受付控えフォルダ': '/r'}), '/h', '/c.json')


DIRS = {'未分類フォルダ': '/i', '読取結果フォルダ': '/o', '受付控えフォルダ': '/r', '台帳フォルダ': '/b'}


def test_c3_defaults_come_from_fields_once() -> None:
    """待ちと回数の項目を書かなければ WatchConfig の欄の既定の値（前と同じ値）、書けば同じ形（秒は小数・回数は整数）で入ることを確かめる"""
    c = WatchConfig.from_settings(settings_of(dict(DIRS)), '/h', '/c.json')
    assert (c.write_wait_sec, c.eof_tries, c.fail_tries, c.after_read_sec, c.roster_retry_sec, c.roster_old_days) == (3.0, 3, 3, 1.0, 60.0, 3.0)
    # 2026-11-04 見張りの起動し直し_MB（recycle_mb）を足した
    assert (c.mem_warn_mb, c.slow_pdf_sec, c.interval, c.roster_time, c.recycle_mb) == (3600.0, 300.0, 5.0, '05:00', 2048.0)
    raw = dict(DIRS, 見張りの書き込み待ち_秒=2, 見張りの読み直し_回数=5.0, 見張りのメモリの注意_MB=3000, 見張りの起動し直し_MB=1024, **{'1本の時間の注意_秒': 120})
    c2 = WatchConfig.from_settings(settings_of(raw), '/h', '/c.json')
    assert (c2.write_wait_sec, c2.fail_tries, c2.mem_warn_mb, c2.slow_pdf_sec, c2.recycle_mb) == (2.0, 5, 3000.0, 120.0, 1024.0)
    assert isinstance(c2.write_wait_sec, float) and isinstance(c2.fail_tries, int)


# ===== Q2 台帳に書けないとき


def test_q2_ledger_busy_keeps_rows_and_writes_later(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """台帳.csv に書けない間は行をメモリに貯め、「注意」は1回だけ。書けるようになったら前の行から順に書き足し、行の順も形も変わらないことを確かめる"""
    monkeypatch.setattr(wledger.time, 'sleep', lambda s: None)
    rec = Said()
    lg = wledger.Ledger(str(tmp_path / '台帳.csv'), rec)  # type: ignore[arg-type]
    real = lg._write
    busy = {'on': False, 'tries': 0}

    def write(rows: list[dict[str, object]]) -> None:
        """書けない間は PermissionError（Excel で開いている）"""
        if busy['on']:
            busy['tries'] += 1
            raise PermissionError(13, '開いている')
        real(rows)

    monkeypatch.setattr(lg, '_write', write)
    lg.add(元のファイル='1.pdf', 状態='読取済')
    busy['on'] = True
    lg.add(元のファイル='2.pdf', 状態='読取済')
    assert busy['tries'] == wledger.WRITE_TRIES  # 3回までやり直した
    lg.add(元のファイル='3.pdf', 状態='読取済')
    lg.flush_pending()  # 見張りの毎回の呼び出し：まだ書けない
    assert [r['元のファイル'] for r in lg.pending] == ['2.pdf', '3.pdf']
    msg, kubun, _, kw = rec.one('ledger_busy')
    assert kubun == '注意' and kw['工程'] == '結果' and '台帳.csv に書けなかった（ほかのソフトで開いている）。閉じれば次の回に書き足す' in msg
    busy['on'] = False
    lg.flush_pending()
    assert lg.pending == [] and rec.one('ledger_flushed')
    assert [r['元のファイル'] for r in lg.load()] == ['1.pdf', '2.pdf', '3.pdf']
    # 書ける間の形は前と同じ：BOM 付きの見出し＋1行ずつ（DictWriter の既定の改行）
    want = tmp_path / '見本.csv'
    with open(want, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=wledger.COLS)
        w.writeheader()
        for n in ('1', '2', '3'):
            w.writerow({k: {'元のファイル': f'{n}.pdf', '状態': '読取済'}.get(k, '') for k in wledger.COLS})
    assert (tmp_path / '台帳.csv').read_bytes() == want.read_bytes()


def test_q2_loop_retries_each_round(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """見張りの毎回の繰り返しで、未分類を見る前に、台帳の書き足し（flush_pending）と結果の置き直し（retry_pending）を呼ぶことを確かめる（部品は身代わり）"""
    calls: list[str] = []
    rec = Said()
    rec.cleanup = lambda: []  # type: ignore[attr-defined]
    monkeypatch.setattr(loop.Recorder, 'setup', classmethod(lambda cls, *a: rec))
    for name in ('install_handlers', 'take_lock', 'log_start', 'check_venues', 'prepare_roster'):
        monkeypatch.setattr(loop.startup, name, lambda *a: None)
    proc = types.SimpleNamespace(judge=None, process=None, retry_pending=lambda: calls.append('結果の置き直し'), pending_out={}, pending_fails={})  # 置けていない結果は無い（2026-10-20）
    monkeypatch.setattr(loop.startup, 'prepare_parts', lambda *a: proc)

    class Daily:
        """名簿の毎日の作り直しの身代わり"""

        def __init__(self, *a: Any) -> None:
            """何もしない"""
            self.job = self.sched = None

        def start(self) -> None:
            """名簿づくりを始めない"""

        def tick(self, *a: Any) -> None:
            """名簿を確かめたことだけ残す"""
            calls.append('名簿')

    class Book:
        """台帳の身代わり"""

        def __init__(self, *a: Any) -> None:
            """書けていない行は無い（2026-10-20 見張りを止めるときに見る）"""
            self.pending: list[Any] = []
            self.fails = 0

        def flush_pending(self) -> None:
            """書き足したことだけ残す"""
            calls.append('台帳の書き足し')

    class Look:
        """未分類を見る処理の身代わり：2回目に手で止めたことにする"""

        def __init__(self, *a: Any) -> None:
            """回数を0にする。読込済へ移せていない・開けなかったPDFは無い（2026-10-20 見張りを止めるときに見る）"""
            self.did, self.n = False, 0
            self.to_move: dict[str, str] = {}
            self.unopened: dict[str, list[Any]] = {}

        def scan_once(self) -> None:
            """見たことを残し、2回目は止める"""
            calls.append('未分類を見る')
            self.n += 1
            if self.n == 2:
                raise KeyboardInterrupt

    monkeypatch.setattr(loop, 'RosterDaily', Daily)
    monkeypatch.setattr(loop, 'Ledger', Book)
    monkeypatch.setattr(loop, 'Intake', Look)
    monkeypatch.setattr(loop.time, 'sleep', lambda s: None)
    loop.Watcher(None, make_cfg(tmp_path)).run()  # type: ignore[arg-type]
    assert calls == ['名簿', '台帳の書き足し', '結果の置き直し', '未分類を見る'] * 2
    assert rec.evs()[-1] == 'watch_stop'


# ===== 起動の記録：AI の確かめの部品が見つけた問題


def test_start_records_ai_problems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AIの確かめの部品の problems（(ev, 文)）が、1件ずつ区分「異常」・工程「起動」で起動の記録に出て、空なら何も出ないことを確かめる"""
    import openvino_guard
    from ocr import pages, header_race
    from ocr.reread import reader as reread, rec as reread_rec
    from judge import result
    from judge.ai import check as ai_check
    from test_watch_checks import _Fake

    for mod, name in ((pages, 'PageReader'), (header_race, 'HeaderReader'), (reread, 'Rereader'), (result, 'Judge')):
        monkeypatch.setattr(mod, name, _Fake)
    monkeypatch.setattr(startup, 'tess_problem', lambda p, tb=None: None)  # 道筋の受け皿 tb（2026-10-19）も受ける
    monkeypatch.setattr(openvino_guard, 'PROBLEM', '')
    monkeypatch.setattr(reread_rec, 'DETOV_PROBLEM', '')
    probs = [('ai_usage_bad', 'AI使用量.json が読めない。対処: 開発者に渡す'), ('ai_price_unknown', '料金の単価が分からない')]
    monkeypatch.setattr(ai_check.AiChecker, 'setup', classmethod(lambda cls, *a: types.SimpleNamespace(enabled=False, problems=probs)))
    (tmp_path / 'render.ps1').write_text('# 試し')
    s = config.Settings(path='', roster_file='', venue_master='', tesseract='', win_tmp=str(tmp_path), ai_key_file='', work_db='')
    rec = Said()
    startup.prepare_parts(make_cfg(tmp_path), s, types.SimpleNamespace(everyone=set()), _Fake(), rec)  # type: ignore[arg-type]
    got = [(m, k, e, kw['工程']) for m, k, e, kw in rec.lines if e in ('ai_usage_bad', 'ai_price_unknown')]
    assert got == [(probs[0][1], '異常', 'ai_usage_bad', '起動'), (probs[1][1], '異常', 'ai_price_unknown', '起動')]
    assert rec.evs().index('ai_setup') < rec.evs().index('ai_usage_bad') < rec.evs().index('ready')


# ===== A10・Q7・B2・C2 名簿づくり


def fake_pymysql(monkeypatch: pytest.MonkeyPatch, sent: list[str], kw: dict[str, Any], fail: bool = False) -> None:
    """pymysql の身代わりを入れる。送った文を sent に、つなぐときの引数を kw に残す。fail ならつなぐときに例外"""

    class Cur:
        """カーソルの身代わり"""

        def __enter__(self) -> 'Cur':
            """with で使う"""
            return self

        def __exit__(self, *a: object) -> None:
            """何もしない"""

        def execute(self, q: str) -> None:
            """送った文を残す"""
            sent.append(q)

        def fetchall(self) -> list[tuple[str, ...]]:
            """選手1人分の行を返す"""
            return [('10001', '選手', '1990/01/01', '100', 'S1', '0')]

    def connect(**k: Any) -> Any:
        """つなぐ身代わり"""
        if fail:
            raise ConnectionError('つなげない')
        kw.update(k)
        return types.SimpleNamespace(cursor=Cur, close=lambda: sent.append('閉じた'))

    monkeypatch.setitem(sys.modules, 'pymysql', types.SimpleNamespace(connect=connect))


def test_a10_q7_db_is_read_only_and_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """DB につないだら、取り出しの文より先に READ ONLY の文を送り、DB名・取り出し文は設定.json の値を使うことを確かめる（身代わりの接続）"""
    sent: list[str] = []
    kw: dict[str, Any] = {}
    fake_pymysql(monkeypatch, sent, kw)
    C = {'名簿_DBの接続先': 'db.example', '名簿_DB名': '試しのDB', '名簿_DBの取り出し文': 'SELECT a, b, c, d, e, f FROM 試しの表'}
    rows = make_roster.from_db(C, lambda m: None)
    assert sent == ['SET SESSION TRANSACTION READ ONLY', 'SELECT a, b, c, d, e, f FROM 試しの表', '閉じた']
    assert kw['database'] == '試しのDB' and rows and rows[0]['登録番号'] == '10001'
    src = open(make_roster.__file__, encoding='utf-8').read()
    assert 'nextvis' not in src and 'nvis_player' not in src


@pytest.mark.parametrize('miss', [('名簿_DB名',), ('名簿_DBの取り出し文',), ('名簿_DB名', '名簿_DBの取り出し文')])
def test_q7_db_settings_needed_when_host_set(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, miss: tuple[str, ...]) -> None:
    """接続先を書いたのに DB名・取り出し文が無いときは、DB につながず、理由と対処を「異常」で出して終了コード1になることを確かめる"""
    keep_env(monkeypatch)
    sent: list[str] = []
    fake_pymysql(monkeypatch, sent, {})
    c = {'名簿_DBの接続先': 'db.example', '名簿_DB名': 'x', '名簿_DBの取り出し文': 'SELECT 1'}
    for k in miss:
        del c[k]
    with Logs() as lg:
        rc = make_roster.main([write_conf(tmp_path, **c)])
    assert rc == 1 and sent == []
    err = [m for lv, m, _ in lg.records if lv == 'ERROR']
    assert err and all(k in err[0] for k in miss) and '対処: 設定.json に足す' in err[0]
    assert make_roster.db_problem({'名簿_DBの接続先': ''}) is None  # 今の現場（接続先が空）は今までどおり


def test_b2_failures_are_warning_error_with_trace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """DB から読めないときは「注意」（WARNING・道筋付き）で置き場のファイルへ回り、それも無ければ「異常」（ERROR）で終了コード1。
    今の名簿が壊れているときは、読めない理由を「注意」で出すことを確かめる"""
    keep_env(monkeypatch)
    fake_pymysql(monkeypatch, [], {}, fail=True)
    (tmp_path / '名簿.csv').write_text('壊れた名簿', encoding='utf-8')
    conf = write_conf(tmp_path, 名簿_DBの接続先='db.example', 名簿_DB名='x', 名簿_DBの取り出し文='SELECT 1', 名簿_置き場のファイル=str(tmp_path / '無い.tsv'))
    with Logs() as lg:
        assert make_roster.readable(str(tmp_path / '名簿.csv')) is False
        rc = make_roster.main([conf])
    assert rc == 1
    warn = [(m, ex) for lv, m, ex in lg.records if lv == 'WARNING']
    assert any('今の名簿が読めない' in m and ex for m, ex in warn)
    assert any('DBから読めなかった' in m and 'ConnectionError' in m and ex for m, ex in warn)
    assert any(lv == 'ERROR' and '名簿を作れなかった（前のまま）' in m for lv, m, _ in lg.records)
