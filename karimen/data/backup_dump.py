"""毎朝の DB のバックアップ（mariadb-dump の .sql）から、選手基本情報とあっせんの表を1回の読みで抜き出し、
名簿書き出し_DB側.bat と同じ形のタブ区切り（名簿_DB書き出し.tsv・あっせん_DB書き出し.tsv）に書く（2026-10-26）。
・名簿づくり（data/make_roster.py）が、DB へ直接つながないときの材料として呼ぶ。DB にはつながない。バックアップは読むだけ
・バックアップは設定.json の「名簿_DBの控えのファイル」（{DD} は日の2桁。どの日の分も見て、いちばん新しい1本を使う）
・書き終わっていないバックアップ（最後の行に Dump completed が無い）は使わない。05:02 から数分かけて書かれるため
・書き方は mariadb --batch と同じ（見出し1行・タブ区切り・NULL は NULL・タブ/改行/\\ は逃がす）。一時ファイルに書いてから置き換える
・あっせんは bat と同じく、終わりの日が今日の7日前の日以後の開催の分だけ（WHERE STR_TO_DATE(kedate, '%Y/%m/%d') >= CURDATE() - INTERVAL 7 DAY）
・2026-10-26 予定表（nvis_mediation_races）も同じ1回の読みで抜き出し、bat と同じ形（見出し yotei・1行に 場コード,初日YYYYMMDD,何日目,R,発走時刻hhmm,車立て の
  カンマ区切り）の 予定表_DB書き出し.csv に書く（初日が今日の7日前の日以後の開催の分。R番号を紙の発走時刻で確かめる data/schedule.py が読む）。
  バックアップに予定表が無い・0行のときは、予定表だけ前のまま（名簿・あっせんは書く）"""

import calendar
import datetime
import glob
import os
import re
from collections.abc import Callable, Iterator
from common.fileio import write_then_replace

ROSTER_TABLE = 'nvis_player_basic_information'
ROSTER_COLS = ('scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg')  # 名簿書き出し_DB側.bat の名簿の SELECT と同じ並び
MEDIATION_TABLE = 'nvis_mediation_players'
MEDIATION_COLS = ('kplacecd', 'ksdate', 'kedate', 'sserino', 'scode', 'akcode', 'akname')  # bat のあっせんの SELECT と同じ並び
DAYS_BACK = 7  # あっせんは終わりの日がこの日数前の日以後の開催（bat の CURDATE() - INTERVAL 7 DAY）
MIN_PLAYERS = 1000  # 選手がこれより少なければ書き出さない（名簿づくりの下限 data/make_roster.py の MIN_ALL と同じ。良い書き出しを壊れた中身で上書きしない）
SCHEDULE_TABLE = 'nvis_mediation_races'
SCHEDULE_COLS = ('kplacecd', 'ksdate', 'rdayno', 'rraceno', 'rhtime', 'rsno')  # 名簿書き出し_DB側.bat の予定表の SELECT と同じ並び（karimen-ocr-desktop。2026-10-26）
MIN_MEDIATION = 1  # 残したあっせんの行がこれより少なければ書き出さない（良い表を空の表で置き換えて、照合を全部飛ばさない）
DONE_MARK = b'-- Dump completed'  # 書き終わったバックアップの最後の行
TAIL_BYTES = 4096  # 書き終わりの印を探す最後の大きさ
ESC = {'0': '\0', "'": "'", '"': '"', 'b': '\b', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a', '\\': '\\'}  # SQL の文字の逃がし


def newest(pattern: str) -> str | None:
    """「名簿_DBの控えのファイル」の {DD} をどの日にも当てて、更新時刻のいちばん新しい1本を返す。1本も無ければ None"""
    files = glob.glob(pattern.replace('{DD}', '[0-3][0-9]'))
    return max(files, key=os.path.getmtime) if files else None


def finished(path: str) -> bool:
    """バックアップが書き終わっているか（最後の4KBに Dump completed の行があるか）"""
    with open(path, 'rb') as f:
        f.seek(max(0, os.path.getsize(path) - TAIL_BYTES))
        return DONE_MARK in f.read()


def values(line: str) -> Iterator[list[str | None]]:
    """INSERT INTO `表` VALUES (...),(...); の1行から、行ごとの値の並びを順に返す。NULL は None"""
    s = line[line.index(' VALUES ') + 8 :]
    i, n = 0, len(s)
    while i < n:
        if s[i] != '(':
            i += 1
            continue
        i += 1
        row: list[str | None] = []
        while True:
            if s[i] == "'":
                i += 1
                buf = []
                while s[i] != "'":
                    if s[i] == '\\':
                        buf.append(ESC.get(s[i + 1], s[i + 1]))
                        i += 2
                    else:
                        buf.append(s[i])
                        i += 1
                i += 1
                row.append(''.join(buf))
            else:
                j = i
                while s[j] not in ',)':
                    j += 1
                v = s[i:j]
                row.append(None if v == 'NULL' else v)
                i = j
            i += 1
            if s[i - 1] == ')':
                break
        yield row


Keep = Callable[[list[str | None]], bool] | None  # 残す行か（要る列だけの並びで呼ぶ）。None なら全部残す


def read(path: str, specs: dict[str, tuple[tuple[str, ...], Keep]]) -> dict[str, tuple[list[str], list[list[str | None]], int]]:
    """バックアップを頭から1回読み、specs の表ごとに、要る列（specs の並び）だけの行のうち keep で残した物を集める。
    表ごとに (表の列の名前の並び, 残した行, 読んだ行の数) を返す。バックアップに無い表は返さない。
    読みながら列と行を絞る（2026-10-26。あっせんの表の約71万行を全部抱えてから絞る作りでは、本物のバックアップで
    Cannot allocate memory になった）。要る列が無い・値の数が列の数と違う行があれば ValueError"""
    out: dict[str, tuple[list[str], list[list[str | None]], int]] = {}
    ix: dict[str, list[int]] = {}
    heads = {t: f'CREATE TABLE `{t}` ('.encode() for t in specs}
    inserts = {t: f'INSERT INTO `{t}` VALUES '.encode() for t in specs}
    in_create = ''
    with open(path, 'rb') as f:
        for b in f:
            if in_create:
                m = re.match(rb'\s+`([^`]+)`\s', b)
                if m:
                    out[in_create][0].append(m.group(1).decode())
                elif b.startswith(b')'):
                    cols, want = out[in_create][0], specs[in_create][0]
                    miss = [c for c in want if c not in cols]
                    if miss:
                        raise ValueError(f'バックアップの表 {in_create} に要る列が無い: {",".join(miss)}')
                    ix[in_create] = [cols.index(c) for c in want]
                    in_create = ''
                continue
            if not b.startswith((b'CREATE TABLE `', b'INSERT INTO `')):
                continue
            for t in specs:
                if b.startswith(heads[t]):
                    in_create = t
                    out[t] = ([], [], 0)
                elif b.startswith(inserts[t]) and t in ix:
                    cols, kept, n = out[t]
                    keep = specs[t][1]
                    for r in values(b.decode('utf-8').rstrip('\r\n')):
                        n += 1
                        if len(r) != len(cols):
                            raise ValueError(f'バックアップの表 {t} の {n} 行目の値の数 {len(r)} が列の数 {len(cols)} と違う')
                        p = [r[i] for i in ix[t]]
                        if keep is None or keep(p):
                            kept.append(p)
                    out[t] = (cols, kept, n)
    return out


def strdate(text: str | None) -> datetime.date | None:
    """MariaDB の STR_TO_DATE(x, '%Y/%m/%d') と同じく、YYYY/MM/DD で暦にある日だけ日にする（ほかは None）"""
    m = re.fullmatch(r'(\d{1,4})/(\d{1,2})/(\d{1,2})', (text or '').strip())
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    if not (1 <= y and 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1]):
        return None
    return datetime.date(y, mo, d)


def batch_text(v: str | None) -> str:
    """mariadb --batch の書き方：NULL は NULL、\\・タブ・改行・NUL は逃がす"""
    if v is None:
        return 'NULL'
    return v.replace('\\', '\\\\').replace('\t', '\\t').replace('\n', '\\n').replace('\0', '\\0')


def recent(today: datetime.date) -> Callable[[list[str | None]], bool]:
    """あっせんの行（MEDIATION_COLS の並び）を、終わりの日が today の DAYS_BACK 日前の日以後なら残す、という確かめを返す"""
    edge = today - datetime.timedelta(days=DAYS_BACK)
    k = MEDIATION_COLS.index('kedate')
    return lambda r: (d := strdate(r[k])) is not None and d >= edge


def recent_start(today: datetime.date) -> Callable[[list[str | None]], bool]:
    """予定表の行（SCHEDULE_COLS の並び）を、初日が today の DAYS_BACK 日前の日以後なら残す、という確かめを返す（bat の STR_TO_DATE(ksdate, ...) >= CURDATE() - INTERVAL 7 DAY）"""
    edge = today - datetime.timedelta(days=DAYS_BACK)
    k = SCHEDULE_COLS.index('ksdate')
    return lambda r: (d := strdate(r[k])) is not None and d >= edge


def schedule_line(r: list[str | None]) -> str:
    """予定表の1行を bat の CONCAT_WS(',', kplacecd, REPLACE(ksdate,'/',''), rdayno, rraceno, REPLACE(rhtime,':',''), rsno) と同じ文字にする（NULL は CONCAT_WS と同じく飛ばす）"""
    k, t = SCHEDULE_COLS.index('ksdate'), SCHEDULE_COLS.index('rhtime')
    return ','.join(x.replace('/', '') if i == k else x.replace(':', '') if i == t else x for i, x in enumerate(r) if x is not None)


def write_schedule(path: str, rows: list[list[str | None]]) -> None:
    """予定表を bat と同じ形（見出し yotei・カンマ区切り）で書く。一時ファイルに書いてから置き換える"""
    with write_then_replace(path) as tmp:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write('yotei\n')
            f.writelines(schedule_line(r) + '\n' for r in rows)


def write(path: str, want: tuple[str, ...], rows: list[list[str | None]]) -> None:
    """mariadb --batch と同じ形で書く。一時ファイルに書いてから置き換える（書きかけを読ませない）。0行なら bat と同じく空のファイル"""
    with write_then_replace(path) as tmp:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            if rows:
                f.write('\t'.join(want) + '\n')
                f.writelines('\t'.join(batch_text(v) for v in r) + '\n' for r in rows)


def export(pattern: str, roster_tsv: str, mediation_tsv: str, log: 'Callable[[str], None]', warn: 'Callable[[str], None]', today: datetime.date, schedule_csv: str = '') -> bool:
    """いちばん新しいバックアップが書き出しより新しければ、表を抜き出して書き出しを作り直す。作り直したら True。schedule_csv があれば予定表も（2026-10-26）。
    バックアップが無い・書き終わっていない・書き出しより新しくないときは何もせず False（理由は log か warn に1行）。読めない・形が違うときは例外"""
    src = newest(pattern)
    if src is None:
        warn(f'DB のバックアップが見つからないので、書き出しは前のまま（O:\\ が WSL につながっていない恐れ）: {pattern}')
        return False
    mt = os.path.getmtime(src)
    made = f'{datetime.datetime.fromtimestamp(mt):%Y-%m-%d %H:%M}'
    if all(os.path.exists(p) and os.path.getmtime(p) >= mt for p in (roster_tsv, mediation_tsv, schedule_csv) if p):
        log(f'DB のバックアップ（{made}）は書き出しより新しくない（前のまま）: {src}')
        return False
    if not finished(src):
        warn(f'DB のバックアップ（{made}）はまだ書き終わっていないので、書き出しは前のまま。次の名簿づくりで読む: {src}')
        return False
    t0 = datetime.datetime.now()
    specs = {ROSTER_TABLE: (ROSTER_COLS, None), MEDIATION_TABLE: (MEDIATION_COLS, recent(today))}
    if schedule_csv:
        specs[SCHEDULE_TABLE] = (SCHEDULE_COLS, recent_start(today))
    got = read(src, specs)
    miss = [t for t in (ROSTER_TABLE, MEDIATION_TABLE) if t not in got]
    if miss:
        raise ValueError(f'DB のバックアップに表が無い: {",".join(miss)}（{src}）')
    players, med, med_all = got[ROSTER_TABLE][1], got[MEDIATION_TABLE][1], got[MEDIATION_TABLE][2]
    # 2026-10-26 書く前に数を確かめる。少なければどちらも書かず、前の書き出しのまま（名簿.csv だけでなく材料の良い書き出しも守る）
    if len(players) < MIN_PLAYERS or len(med) < MIN_MEDIATION:
        raise ValueError(f'バックアップの中身が少なすぎるので書き出さない（選手 {len(players)}行・下限 {MIN_PLAYERS}／あっせん {len(med)}行・下限 {MIN_MEDIATION}）: {src}')
    write(roster_tsv, ROSTER_COLS, players)
    write(mediation_tsv, MEDIATION_COLS, med)
    sch = got.get(SCHEDULE_TABLE, ([], [], 0))[1]
    if schedule_csv and sch:
        write_schedule(schedule_csv, sch)
    elif schedule_csv:
        warn(f'DB のバックアップに予定表（{SCHEDULE_TABLE}）が無いか、初日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の開催が0行なので、予定表は前のまま: {src}')
    sec = (datetime.datetime.now() - t0).total_seconds()
    log(
        f'DB のバックアップ（{made}）から書き出しを作り直した（{sec:.1f}秒）: 選手 {len(players)}行 → {roster_tsv}／'
        f'あっせん {med_all}行のうち終わりの日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の {len(med)}行 → {mediation_tsv}'
        + (f'／予定表 初日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の {len(sch)}レース → {schedule_csv}' if schedule_csv and sch else '')
    )
    return True
