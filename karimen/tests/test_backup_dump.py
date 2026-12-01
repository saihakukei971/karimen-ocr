"""毎朝の DB のバックアップから名簿とあっせんの書き出しを作る試験（2026-10-26）。足した動きを1つずつ通す。直す前の版 ffa67cb では data/backup_dump.py が無く、読み込みから落ちる。
・バックアップの読み：CRLF の行・表の作りの列・SQL の文字の逃がし（\\' \\\\ \\n）・NULL・同じ表の INSERT が2行・関係の無い表を読まない
・書き出し：bat と同じ形（見出し・タブ・NULL の字）・あっせんは終わりの日が7日前の日以後だけ（崩れた日付・年0 は入れない）・名簿づくりとあっせんの部品で読める
・作らないとき：書き出しのほうが新しい・書き終わっていない・バックアップが無い（記録に1行）・表が無い（例外）
・名簿づくりの入口：設定にバックアップの場所があれば作って名簿まで作り直す・無ければ今と同じ・壊れたバックアップでも置き場のファイルで続ける
・知らせ：あっせんの表が無い・古いと「注意」で1行、新しければ出さない。見張りの頭では1日1回、名簿づくりが終わってから"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
import pytest  # noqa: E402
from common import config  # noqa: E402
from data import backup_dump as bd  # noqa: E402
from data import make_roster  # noqa: E402
from data.mediation import Mediation, read as read_mediation  # noqa: E402
from data.schedule import Schedule  # noqa: E402
from watch import mediation_log  # noqa: E402
from watch.base.config import WatchConfig  # noqa: E402
from watch.base.roster_daily import RosterDaily  # noqa: E402

TODAY = datetime.date(2026, 10, 26)
PLAYER_COLS = ['scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg', 'kana']  # バックアップの表は bat の SELECT より列が多い
MED_COLS = ['kplacecd', 'kplacenm', 'ksdate', 'kedate', 'kdays', 'sserino', 'scode', 'sname', 'akcode', 'akname']


def create(table: str, cols: 'list[str]') -> str:
    """mariadb-dump の表の作りの節（列・鍵・ENGINE の行）"""
    body = ''.join(f'  `{c}` varchar(20) DEFAULT NULL,\r\n' for c in cols)
    return f'CREATE TABLE `{table}` (\r\n{body}  PRIMARY KEY (`{cols[0]}`),\r\n  KEY `{cols[0]};x` (`{cols[0]}`)\r\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\r\n'


def players(n: int) -> 'list[str]':
    """選手の行の値の並び（n 人。1人目は名前に \\' と \\\\ を含み、2人目は削除の印が NULL）"""
    out = ["('011001','O\\'Neil\\\\太郎','1980/01/01','080','S1','0','ア')", "('011002','引退\\n次郎','1970/02/02','060','A3',NULL,'イ')"]
    out += [f"('{12000 + i:06d}','選手{i}','1990/01/01','100','A1','0','ウ')" for i in range(n - 2)]
    return out


MED_ROWS = [
    "('23','取手','2026/10/20','2026/10/22','3','005','012001','甲','100','正あっせん')",  # 終わりの日 10/22 > 7日前（10/19）
    "('23','取手','2026/10/17','2026/10/19','3','006','012002','乙','100','正あっせん')",  # ちょうど7日前の日：入る
    "('23','取手','2026/10/16','2026/10/18','3','007','012003','丙','100','正あっせん')",  # 8日前：入らない
    "('23','取手','2026/10/20','204/10/10','3','008','012004','丁','100','正あっせん')",  # 崩れた日付：入らない
    "('23','取手','2026/10/20','0000/10/30','3','009','012005','戊','100','正あっせん')",  # 年0：入らない
    "('23','取手','2026/10/20','2026/10/22','3',NULL,'012006','己','420','補充(2日目から)')",  # 整理番号 NULL
]


def dump(tmp: 'Path', name: str = 'backup_nextvis_26.sql', done: bool = True, n_players: int = 1100, tables: bool = True) -> str:
    """mariadb-dump と同じ形のバックアップを書き、場所を返す（CRLF・関係の無い表を前に置く・同じ表の INSERT を2行に分ける）"""
    p = tmp / name
    parts = ['-- MariaDB dump\r\n', create('nvis_other', ['scode', 'sname']), "INSERT INTO `nvis_other` VALUES ('099999','読まない');\r\n"]
    if tables:
        pl = players(n_players)
        parts += [create(bd.ROSTER_TABLE, PLAYER_COLS), f"INSERT INTO `{bd.ROSTER_TABLE}` VALUES {','.join(pl[:600])};\r\n", f"INSERT INTO `{bd.ROSTER_TABLE}` VALUES {','.join(pl[600:])};\r\n"]
        parts += [create(bd.MEDIATION_TABLE, MED_COLS), f"INSERT INTO `{bd.MEDIATION_TABLE}` VALUES {','.join(MED_ROWS)};\r\n"]
    if done:
        parts.append('-- Dump completed on 2026-10-26  5:06:11\r\n')
    p.write_bytes(''.join(parts).encode('utf-8'))
    return str(p)


class Lines:
    """記録の身代わり：log と warn に出した文を分けて残す"""

    def __init__(self) -> None:
        """出した文の一覧を空にする"""
        self.info: list[str] = []
        self.warn: list[str] = []


def run_export(tmp: 'Path', src_pattern: str) -> 'tuple[bool, Lines]':
    """書き出しを tmp の 名簿_DB書き出し.tsv と あっせん_DB書き出し.tsv に作る。(作り直したか, 記録) を返す"""
    L = Lines()
    ok = bd.export(src_pattern, str(tmp / '名簿_DB書き出し.tsv'), str(tmp / 'あっせん_DB書き出し.tsv'), L.info.append, L.warn.append, TODAY)
    return ok, L


def test_read_crlf_escapes_null_two_inserts(tmp_path: 'Path') -> None:
    """CRLF の行・文字の逃がし・NULL・2行に分かれた INSERT を読み、要る列だけを並べ、残す確かめに合う行だけを残し、関係の無い表と鍵の行は読まないことを確かめる"""
    got = bd.read(dump(tmp_path), {bd.ROSTER_TABLE: (bd.ROSTER_COLS, None), bd.MEDIATION_TABLE: (bd.MEDIATION_COLS, bd.recent(TODAY))})
    cols, rows, n = got[bd.ROSTER_TABLE]
    assert cols == PLAYER_COLS and len(rows) == n == 1100
    assert rows[0][:2] == ['011001', "O'Neil\\太郎"] and rows[1][1] == '引退\n次郎' and rows[1][5] is None and len(rows[0]) == len(bd.ROSTER_COLS)
    assert got[bd.MEDIATION_TABLE][0] == MED_COLS and len(got[bd.MEDIATION_TABLE][1]) == 3 and got[bd.MEDIATION_TABLE][2] == len(MED_ROWS)
    assert 'nvis_other' not in got


def test_read_bad_row_or_missing_column_raises(tmp_path: 'Path') -> None:
    """要る列が表に無いとき・値の数が列の数と違う行があるときは、表の名前と行を書いた例外で止まることを確かめる"""
    with pytest.raises(ValueError, match='要る列が無い: nope'):
        bd.read(dump(tmp_path), {bd.ROSTER_TABLE: (('scode', 'nope'), None)})
    p = tmp_path / 'bad.sql'
    p.write_bytes((create(bd.ROSTER_TABLE, ['scode', 'sname']) + f"INSERT INTO `{bd.ROSTER_TABLE}` VALUES ('1','a'),('2');\r\n").encode())
    with pytest.raises(ValueError, match='2 行目の値の数 1 が列の数 2 と違う'):
        bd.read(str(p), {bd.ROSTER_TABLE: (('scode',), None)})


def test_export_writes_bat_shape_and_recent_only(tmp_path: 'Path') -> None:
    """書き出しが bat と同じ形（見出し・タブ・NULL の字・逃がし）で、あっせんは終わりの日が7日前の日以後だけになることを確かめる"""
    ok, L = run_export(tmp_path, dump(tmp_path))
    assert ok and not L.warn and '選手 1100行' in L.info[-1] and 'あっせん 6行のうち終わりの日が 2026-10-19 以後の 3行' in L.info[-1]
    ro = (tmp_path / '名簿_DB書き出し.tsv').read_text(encoding='utf-8').split('\n')
    assert ro[0] == 'scode\tsname\tbdate\tgki\tclass1\tdelete_flg'
    assert ro[1] == "011001\tO'Neil\\\\太郎\t1980/01/01\t080\tS1\t0" and ro[2] == '011002\t引退\\n次郎\t1970/02/02\t060\tA3\tNULL'
    med = (tmp_path / 'あっせん_DB書き出し.tsv').read_text(encoding='utf-8').splitlines()
    assert med[0] == '\t'.join(bd.MEDIATION_COLS)
    assert [x.split('\t')[4] for x in med[1:]] == ['012001', '012002', '012006'] and med[3].split('\t')[3] == 'NULL'


def test_export_readable_by_roster_and_mediation(tmp_path: 'Path') -> None:
    """作った書き出しが、名簿づくりの置き場のファイルの読み方とあっせんの部品の読み方で、そのまま読めることを確かめる"""
    run_export(tmp_path, dump(tmp_path))
    rows = make_roster.from_file({'名簿_置き場のファイル': str(tmp_path / '名簿_DB書き出し.tsv')}, str(tmp_path / '名簿.csv'), lambda m: None)
    assert rows is not None and len(rows) == 1100 and rows[1]['現役'] == '1' and rows[0]['選手名'] == "O'Neil\\\\太郎"
    table, spans, others, n = read_mediation(str(tmp_path / 'あっせん_DB書き出し.tsv'))
    assert n['照らす行'] == 2 and table[('23', '2026/10/20')] == {12001: '5'} and others[('23', '2026/10/20')][12006].startswith('補充')


def test_export_skips_when_not_newer_unfinished_or_missing(tmp_path: 'Path') -> None:
    """書き出しのほうが新しい・バックアップが書き終わっていない・無いときは作らず、記録に理由を1行出すことを確かめる"""
    src = dump(tmp_path)
    assert run_export(tmp_path, src)[0]
    ok, L = run_export(tmp_path, src)
    assert not ok and '書き出しより新しくない' in L.info[-1]
    later = time.time() + 60
    os.utime(dump(tmp_path, done=False), (later, later))
    ok, L = run_export(tmp_path, src)
    assert not ok and 'まだ書き終わっていない' in L.warn[-1]
    ok, L = run_export(tmp_path, str(tmp_path / 'no' / 'backup_nextvis_{DD}.sql'))
    assert not ok and 'DB のバックアップが見つからない' in L.warn[-1]


def test_newest_takes_latest_day(tmp_path: 'Path') -> None:
    """{DD} をどの日にも当て、更新時刻のいちばん新しい1本を選ぶことを確かめる"""
    a, b = dump(tmp_path, 'backup_nextvis_25.sql'), dump(tmp_path, 'backup_nextvis_26.sql')
    t = time.time() - 86400
    os.utime(a, (t, t))
    assert bd.newest(str(tmp_path / 'backup_nextvis_{DD}.sql')) == b


def test_export_missing_table_raises(tmp_path: 'Path') -> None:
    """バックアップに表が無ければ、どの表かを書いた例外で止まり、書き出しは作らないことを確かめる"""
    with pytest.raises(ValueError, match=bd.ROSTER_TABLE):
        run_export(tmp_path, dump(tmp_path, tables=False))
    assert not (tmp_path / '名簿_DB書き出し.tsv').exists()


def conf(tmp: 'Path', **kw: 'Any') -> str:
    """名簿づくりの設定.json を tmp に書き、場所を返す（kw で項目を足す）"""
    c: 'dict[str, Any]' = {k: str(tmp / f'x{i}') for i, k in enumerate(config.NEEDED)}
    c.update(名簿ファイル=str(tmp / '名簿.csv'), 台帳フォルダ=str(tmp / 'book'), **kw)
    p = tmp / '設定.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    return str(p)


def test_make_roster_from_backup_end_to_end(tmp_path: 'Path', monkeypatch: pytest.MonkeyPatch) -> None:
    """設定にバックアップの場所があれば、名簿づくりが2つの書き出しを作り、名簿.csv まで作り直す（終了コード0）ことを確かめる。
    2026-10-31 今日を TODAY に固定する。本物の今日のままだと、試験のあっせんの行（終わりの日が 10/22 まで）が 10/30 から7日より古くなり、0行で落ちていた"""
    os.makedirs(tmp_path / 'book')
    dump(tmp_path)
    export = bd.export
    monkeypatch.setattr(bd, 'export', lambda pat, roster, med, log, warn, today, sched='': export(pat, roster, med, log, warn, TODAY, sched))
    rc = make_roster.main([conf(tmp_path, 名簿_DBの控えのファイル=str(tmp_path / 'backup_nextvis_{DD}.sql'))], lambda m: None)
    assert rc == 0 and (tmp_path / '名簿.csv').exists() and (tmp_path / 'あっせん_DB書き出し.tsv').exists()


def test_make_roster_without_setting_is_unchanged(tmp_path: 'Path') -> None:
    """設定にバックアップの場所が無ければ、バックアップがあっても読まず、今と同じく「新しい材料が無い」（終了コード3）になることを確かめる"""
    os.makedirs(tmp_path / 'book')
    dump(tmp_path)
    assert make_roster.main([conf(tmp_path)], lambda m: None) == 3
    assert not (tmp_path / '名簿_DB書き出し.tsv').exists()


def test_make_roster_broken_backup_keeps_file_route(tmp_path: 'Path') -> None:
    """表の無いバックアップでも名簿づくりは止まらず、置き場のファイルから名簿を作る（終了コード0）ことを確かめる"""
    os.makedirs(tmp_path / 'book')
    run_export(tmp_path, dump(tmp_path, 'good.sql'))
    os.remove(tmp_path / 'good.sql')
    later = time.time() + 60
    os.utime(dump(tmp_path, tables=False), (later, later))
    assert make_roster.main([conf(tmp_path, 名簿_DBの控えのファイル=str(tmp_path / 'backup_nextvis_{DD}.sql'))], lambda m: None) == 0


class Said:
    """見張りの記録の身代わり：(文, 区分, ev) を残す"""

    def __init__(self) -> None:
        """残した記録を空にする"""
        self.lines: list[tuple[str, str, str]] = []

    def log(self, msg: object, 区分: str = '正常', ev: str = '', **kw: 'Any') -> None:
        """記録を1件残す"""
        self.lines.append((str(msg), 区分, ev))

    def old(self) -> 'list[tuple[str, str, str]]':
        """あっせんの表が無い・古いの記録だけ"""
        return [x for x in self.lines if x[2] == 'mediation_old']


@pytest.mark.parametrize('kind,age_days,expect', [('none', 0, '無いので'), ('file', 4.0, '3日以上古い'), ('file', 1.0, '')])
def test_stale_notice(tmp_path: 'Path', kind: str, age_days: float, expect: str) -> None:
    """あっせんの表が無い・3日より古いと「注意」で1行、新しければ何も出さないことを確かめる"""
    p = tmp_path / 'あっせん_DB書き出し.tsv'
    if kind == 'file':
        run_export(tmp_path, dump(tmp_path))
        t = time.time() - age_days * 86400
        os.utime(p, (t, t))
    rec = Said()
    mediation_log.stale(rec, Mediation(str(p)), 3.0, time.time())  # type: ignore[arg-type]
    if expect:
        assert len(rec.old()) == 1 and rec.old()[0][1] == '注意' and expect in rec.old()[0][0]
    else:
        assert rec.old() == []


def test_tick_notice_once_a_day_after_job(tmp_path: 'Path') -> None:
    """見張りの頭では、名簿づくりが動いている間は知らせず、終わった後に1日1回だけ知らせることを確かめる"""
    t = str(tmp_path)
    cfg = WatchConfig(
        here=HERE,
        conf_path=t + '/設定.json',
        in_dir=t,
        out_dir=t,
        recv_dir=t,
        book_dir=t,
        done_dir=t,
        cache_dir=t,
        ledger_file=t + '/台帳.csv',
        interval=5.0,
        roster_file=t + '/名簿.csv',
        roster_time='23:59',
    )
    rec = Said()
    d = RosterDaily(cfg, rec)  # type: ignore[arg-type]
    d.sched = datetime.date.today()
    roster = type('R', (), dict(mtime=time.time(), rows=1, n_active=1, changed=lambda self, p: False))()
    judge = type('J', (), dict(mediation=Mediation(str(tmp_path / '無い.tsv')), schedule=Schedule('')))()  # 2026-10-26 予定表も（期待は変えていない）
    d.job = (type('P', (), dict(poll=lambda self: None))(), None)  # type: ignore[assignment]
    d.tick(roster, judge)  # type: ignore[arg-type]
    assert rec.old() == []
    d.job = None
    d.tick(roster, judge)  # type: ignore[arg-type]
    d.tick(roster, judge)  # type: ignore[arg-type]
    assert len(rec.old()) == 1


SCH_COLS = ['ksdate', 'kplacecd', 'kplacenm', 'rdayno', 'rraceno', 'rraceevent', 'rsno', 'rhtime', 'hcnt']  # バックアップの表は bat の SELECT と列の並びも数も違う
SCH_ROWS = [
    "('2026/10/26','55','和歌山','2','07','S一般','7','10:35','01')",  # 初日 10/26：入る
    "('2026/10/19','55','和歌山','1','01','A予選','9','08:40','01')",  # ちょうど7日前の日：入る（車立て9）
    "('2026/10/18','55','和歌山','1','01','A予選','7','08:40','01')",  # 8日前：入らない
]


def test_export_writes_schedule_readable(tmp_path: 'Path') -> None:
    """予定表も同じ1回の読みで、bat と同じ形（見出し yotei・場コード,初日YYYYMMDD,何日目,R,発走時刻hhmm,車立て）に書き、data/schedule.py で読める（2026-10-26）。
    予定表の表がバックアップに無いときは、予定表だけ前のまま（名簿・あっせんは書く）"""
    from data.schedule import Schedule

    src = dump(tmp_path)
    p = tmp_path / src
    p.write_bytes(
        p.read_bytes().replace(b'-- Dump completed', (create(bd.SCHEDULE_TABLE, SCH_COLS) + f"INSERT INTO `{bd.SCHEDULE_TABLE}` VALUES {','.join(SCH_ROWS)};\r\n").encode() + b'-- Dump completed')
    )
    L = Lines()
    out = tmp_path / '予定表_DB書き出し.csv'
    assert bd.export(src, str(tmp_path / '名簿_DB書き出し.tsv'), str(tmp_path / 'あっせん_DB書き出し.tsv'), L.info.append, L.warn.append, TODAY, str(out))
    assert out.read_text(encoding='utf-8') == 'yotei\n55,20261026,2,07,1035,7\n55,20261019,1,01,0840,9\n'
    s = Schedule(str(out))
    assert s.state == 'loaded' and s.race_at('55', datetime.date(2026, 10, 27), 10 * 60 + 35) == ((7, 2, 7), '')
    assert '予定表 初日が 2026-10-19 以後の 2レース' in L.info[-1]
    L = Lines()
    out2 = tmp_path / 'b' / '予定表_DB書き出し.csv'
    out2.parent.mkdir()
    assert bd.export(dump(tmp_path / 'b', 'backup_nextvis_26.sql'), str(tmp_path / 'b' / '名簿.tsv'), str(tmp_path / 'b' / 'あっせん.tsv'), L.info.append, L.warn.append, TODAY, str(out2))
    assert not out2.exists() and any('予定表は前のまま' in w for w in L.warn)
