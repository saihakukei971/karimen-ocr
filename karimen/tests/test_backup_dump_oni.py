"""毎朝の DB のバックアップから書き出しを作る部品を、わざと壊して確かめる試験（2026-10-26）。
どの壊れ方でも、前の良い書き出し（名簿_DB書き出し.tsv・あっせん_DB書き出し.tsv）を1バイトも変えず、名簿づくりは止まらず、理由が記録に出ることを確かめる。
・書きかけのバックアップ・途中で切れた行・読みの途中で O:\\ が切れる・中身が少なすぎる（選手・あっせん）・書き出しの途中で止まる
・いちばん新しい1本が書きかけなら、古い1本に戻らない
・文字の中のかっこ・コンマ・逃がし・LF だけの行・年をまたぐ日付"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import builtins
import datetime
import hashlib
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import pytest  # noqa: E402
from data import backup_dump as bd  # noqa: E402
from data import make_roster  # noqa: E402
from test_backup_dump import MED_ROWS, TODAY, conf, create, dump, run_export  # noqa: E402

RT, MT = '名簿_DB書き出し.tsv', 'あっせん_DB書き出し.tsv'


def md5s(tmp: 'Path') -> 'dict[str, str]':
    """2つの書き出しの MD5（無ければ空）"""
    return {n: (hashlib.md5((tmp / n).read_bytes()).hexdigest() if (tmp / n).exists() else '') for n in (RT, MT)}


def good(tmp: 'Path') -> 'dict[str, str]':
    """良い書き出しを1回作って、そのあとに来る壊れたバックアップより古くし、MD5 を返す"""
    run_export(tmp, dump(tmp, 'good.sql'))
    os.remove(tmp / 'good.sql')
    old = time.time() - 3600
    for n in (RT, MT):
        os.utime(tmp / n, (old, old))
    return md5s(tmp)


def newer(path: str) -> str:
    """バックアップの更新時刻を今にして、書き出しより新しくする"""
    t = time.time()
    os.utime(path, (t, t))
    return path


def test_unfinished_backup_keeps_files(tmp_path: 'Path') -> None:
    """書きかけ（Dump completed が無い）のバックアップは読まず、前の書き出しのまま、記録に理由が出ることを確かめる"""
    before = good(tmp_path)
    ok, L = run_export(tmp_path, newer(dump(tmp_path, done=False)))
    assert not ok and 'まだ書き終わっていない' in L.warn[-1] and md5s(tmp_path) == before


def test_newest_unfinished_does_not_fall_back(tmp_path: 'Path') -> None:
    """いちばん新しい1本が書きかけなら、古い書き終わった1本に戻って読まない（前の日の中身で上書きしない）ことを確かめる"""
    before = good(tmp_path)
    old = dump(tmp_path, 'backup_nextvis_25.sql')
    os.utime(old, (time.time() - 60,) * 2)  # type: ignore[arg-type]
    newer(dump(tmp_path, 'backup_nextvis_26.sql', done=False))
    ok, _ = run_export(tmp_path, str(tmp_path / 'backup_nextvis_{DD}.sql'))
    assert not ok and md5s(tmp_path) == before


def test_cut_line_keeps_files(tmp_path: 'Path') -> None:
    """INSERT の行が途中で切れていても（最後に Dump completed はある）、例外で止まって書き出しは前のままになることを確かめる"""
    before = good(tmp_path)
    p = tmp_path / 'cut.sql'
    p.write_bytes((create(bd.ROSTER_TABLE, ['scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg']) + f"INSERT INTO `{bd.ROSTER_TABLE}` VALUES ('1','a',\r\n-- Dump completed\r\n").encode())
    with pytest.raises((ValueError, IndexError)):
        run_export(tmp_path, newer(str(p)))
    assert md5s(tmp_path) == before


def test_disconnect_mid_read_keeps_files(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """読みの途中でバックアップの置き場が切れても（OSError）、書き出しは前のまま、名簿づくりは注意を出して置き場のファイルで続けることを確かめる"""
    os.makedirs(tmp_path / 'book')
    before = good(tmp_path)
    src = newer(dump(tmp_path))
    real_open = builtins.open

    class Cut:
        """3行読んだら OSError を出すファイルの身代わり"""

        def __init__(self, f: 'object') -> None:
            """本物のファイルを包む"""
            self.f, self.n = f, 0

        def __enter__(self) -> 'Cut':
            """with に入る"""
            return self

        def __exit__(self, *a: object) -> None:
            """with を出るときに本物を閉じる"""
            self.f.close()  # type: ignore[attr-defined]

        def __iter__(self) -> 'Cut':
            """行を順に返す"""
            return self

        def __next__(self) -> bytes:
            """3行目の次で OSError（Errno 5 入出力エラー）"""
            self.n += 1
            if self.n > 3:
                raise OSError(5, 'Input/output error')
            return next(self.f)  # type: ignore[call-overload]

    monkeypatch.setattr(builtins, 'open', lambda p, *a, **k: Cut(real_open(p, *a, **k)) if str(p) == src and a[:1] == ('rb',) and not k else real_open(p, *a, **k))
    rc = make_roster.main([conf(tmp_path, 名簿_DBの控えのファイル=str(tmp_path / 'backup_nextvis_{DD}.sql'))], lambda m: None)
    monkeypatch.setattr(builtins, 'open', real_open)
    assert rc == 0 and md5s(tmp_path) == before  # 前の書き出しから名簿を作った


@pytest.mark.parametrize('n_players,tables', [(10, True), (1100, False)])
def test_too_small_keeps_files(tmp_path: 'Path', n_players: int, tables: bool) -> None:
    """選手が下限より少ない・残すあっせんが0行のバックアップでは、どちらの書き出しも書かず、前のままになることを確かめる"""
    before = good(tmp_path)
    src = dump(tmp_path, n_players=n_players)
    if not tables:  # 選手はいるが、あっせんの行が全部古い
        s = open(src, encoding='utf-8').read()
        for r in MED_ROWS:
            s = s.replace(r, r.replace("'2026/10/2", "'2025/10/2").replace("'2026/10/1", "'2025/10/1"))
        open(src, 'w', encoding='utf-8', newline='').write(s)
    with pytest.raises(ValueError, match='少なすぎるので書き出さない'):
        run_export(tmp_path, newer(src))
    assert md5s(tmp_path) == before


def test_write_interrupted_keeps_file(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """書き出しの途中で止まっても（ディスクがいっぱい等）、置き場のファイルは前のまま（書きかけを置き換えない）ことを確かめる"""
    before = good(tmp_path)

    def boom(path: str, want: object, rows: object) -> None:
        """一時ファイルに書き始めたところで止まる身代わり"""
        with bd.write_then_replace(path) as tmp:
            open(tmp, 'w').write('kplacecd\t')
            raise OSError(28, 'No space left on device')

    monkeypatch.setattr(bd, 'write', boom)
    with pytest.raises(OSError):
        run_export(tmp_path, newer(dump(tmp_path)))
    assert md5s(tmp_path) == before


def test_quotes_commas_parens_lf_only(tmp_path: 'Path') -> None:
    """文字の中のかっこ・コンマ・逃がした引用符と、LF だけの行のバックアップでも、値を崩さずに読むことを確かめる"""
    cols = ['scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg']
    p = tmp_path / 'lf.sql'
    p.write_bytes((create(bd.ROSTER_TABLE, cols).replace('\r\n', '\n') + f"INSERT INTO `{bd.ROSTER_TABLE}` VALUES ('1','a,b)(c\\'d','','','',NULL),('2','x','','','','1');\n").encode())
    got = bd.read(str(p), {bd.ROSTER_TABLE: (bd.ROSTER_COLS, None)})
    assert got[bd.ROSTER_TABLE][1] == [['1', "a,b)(c'd", '', '', '', None], ['2', 'x', '', '', '', '1']]


def test_year_boundary_dates() -> None:
    """年をまたいでも、終わりの日が7日前の日以後かを日の数で比べることを確かめる（1月3日なら前の年の12月27日から）"""
    keep = bd.recent(datetime.date(2027, 1, 3))
    k = bd.MEDIATION_COLS.index('kedate')
    row: 'list[str | None]' = ['23', '2026/12/20', '', '005', '012001', '100', '正あっせん']
    for d, want in (('2026/12/27', True), ('2026/12/26', False), ('2027/01/05', True), ('2026/02/30', False)):
        row[k] = d
        assert keep(list(row)) is want, d


def test_today_is_the_run_day() -> None:
    """あっせんの境の日は、渡した今日の7日前の日になる（試験の TODAY は 10/26 → 10/19）ことを確かめる"""
    keep = bd.recent(TODAY)
    k = bd.MEDIATION_COLS.index('kedate')
    row: 'list[str | None]' = [''] * len(bd.MEDIATION_COLS)
    row[k] = '2026/10/19'
    assert keep(row) is True
    row[k] = '2026/10/18'
    assert keep(row) is False
