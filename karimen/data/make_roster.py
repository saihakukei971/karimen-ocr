"""選手名簿（名簿.csv）を作る（2026-10-03。2026-10-08 data フォルダへ移した）。見張りが起動時と毎日1回、別の処理として呼ぶ。名簿更新.bat からも呼べる。
使い方: python -m data.make_roster 設定.json [--workdb]   （karimen の中で動かす。設定.json の場所は必ず渡す）
材料の順番
 1. 設定.json に「名簿_DBの接続先」が書いてあれば、DBに読むだけ（READ ONLY）でつなぎ、「名簿_DBの取り出し文」を1回流す
    （そのときは「名簿_DB名」「名簿_DBの取り出し文」も必須。無ければ理由と対処を出して失敗。2026-10-10 DB の名前と取り出し文をコードから設定.json へ出した）
 2. 1 が未記入・失敗のときは「名簿_置き場のファイル」（DB側で 名簿書き出し_DB側.bat が書いたもの）が
    今の名簿.csv より新しければ、それを使う
    （2026-10-26 設定.json に「名簿_DBの控えのファイル」があれば、その前に、毎朝の DB のバックアップが書き出しより新しいとき、
    名簿とあっせんの書き出しを bat と同じ形で作り直す（data/backup_dump.py）。バックアップが無い・読めないときは置き場のファイルのまま）
 （--workdb：検証用。手元の控え work.db の出走記録から今までと同じ名簿を作る）
検査：選手1000人以上・現役500人以上・登録番号が数字・名前あり。外れたら名簿.csv は変えない
書き方：一時ファイルに書いてから置き換える（書きかけを読ませない）。前の名簿は 名簿_前回.csv に残す
終了コード：0=作り直した／3=新しい材料が無い（前のまま）／1=失敗（前のまま）
DBには書かない。パスワードは「名簿_DBのパスワードのファイル」の1行目から読む（ソースや設定.json には書かない）"""

from loguru import logger
from common.catch import catch
from common.logsetup import add_detail, setup_tool, stop_reasons
from common import config  # 端末ごとに変わる場所（設定.json）
import sys
import os
import csv
import shutil
import datetime
import contextlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from typing import Any

from data.roster import COLS
from data import backup_dump
from common.fileio import write_then_replace

MIN_ALL, MIN_ACTIVE = 1000, 500
DB_NEEDED = ('名簿_DB名', '名簿_DBの取り出し文')


def conf_path(argv: 'list[str]') -> str:
    """引数の中から設定.json の場所（.json で終わる物）を返す。無ければ使い方を出して止める（SystemExit）"""
    for a in argv:
        if a.endswith('.json'):
            return a
    raise SystemExit('設定.json の場所が渡されていない。使い方: python -m data.make_roster 設定.json [--workdb]（名簿更新.bat・見張りは場所を渡す）')


def db_problem(C: 'dict[str, Any]') -> str | None:
    """「名簿_DBの接続先」が書いてあるのに、DB名・取り出し文が無いときは、その理由と対処を返す。問題が無ければ None（接続先が空なら DB を使わないので None）"""
    if not (C.get('名簿_DBの接続先') or '').strip():
        return None
    miss = [k for k in DB_NEEDED if not (C.get(k) or '').strip()]
    if not miss:
        return None
    return (
        f'設定.json に「名簿_DBの接続先」があるのに、{"・".join(miss)} が無い。対処: 設定.json に足す（取り出し文は 名簿書き出し_DB側.bat と同じ SELECT。項目の説明は README の「設定.json の全項目」）'
    )


def active(flag: object) -> bool:
    """削除フラグが空・0 なら現役"""
    return (str(flag) if flag is not None else '').strip() in ('', '0')


def from_master(rows: 'Iterable[tuple[Any, ...]]') -> 'list[dict[str, str]]':
    """選手基本情報の行（scode, sname, bdate, gki, class1, delete_flg）→ 名簿の行"""
    out = []
    for sc, nm, bd, ki, cl, df in rows:
        out.append(
            {
                '登録番号': str(sc or '').strip(),
                '選手名': (nm or '').strip(),
                '生年月日': (bd or '').strip(),
                '年齢': '',
                '期': str(ki or '').strip(),
                '級班': (cl or '').strip(),
                '現役': '1' if active(df) else '0',
            }
        )
    return out


def from_db(C: 'dict[str, Any]', log: 'Callable[[str], None]') -> 'list[dict[str, str]] | None':
    """設定.json に「名簿_DBの接続先」があれば、DBに読むだけでつないで「名簿_DBの取り出し文」を1回流し、名簿の行にして返す。"""
    host = (C.get('名簿_DBの接続先') or '').strip()
    if not host:
        return None
    import pymysql

    pf = C.get('名簿_DBのパスワードのファイル') or ''
    pw = open(pf, encoding='utf-8-sig').readline().strip() if pf and os.path.exists(pf) else ''
    con = pymysql.connect(
        host=host,
        port=int(C.get('名簿_DBのポート') or 3306),
        user=C.get('名簿_DBのユーザー') or '',
        password=pw,
        database=C['名簿_DB名'],
        charset='utf8mb4',
        connect_timeout=10,
        read_timeout=120,
        write_timeout=10,
    )
    # 2026-10-19 try/finally をなくす（精髄 04 I15）。読み終えたら（途中で失敗しても）with を出るときに接続を閉じる（前の finally と同じ）
    with contextlib.closing(con), con.cursor() as cur:
        # つないだら、まず読むだけの接続にする（2026-10-10。前は SELECT しか送らない約束だけで、書けてしまう接続だった。
        # この後に書く文を送っても DB が断る）
        cur.execute('SET SESSION TRANSACTION READ ONLY')
        cur.execute(C['名簿_DBの取り出し文'])
        rows = cur.fetchall()
    log(f'DBから読んだ: {len(rows)}行（{host}）')
    return from_master(rows)


def readable(path: str) -> bool:
    """今の名簿.csv が読み取り側で読めるか（壊れた名簿は無いものとして扱う）。ファイルはあるのに読めないときは、理由と道筋を「注意」で出す
    （2026-10-10。前は理由を捨てていて、名簿が作り直され続ける訳が記録から分からなかった）"""
    if not os.path.exists(path):
        return False
    from data import roster  # 読み取り側と同じ名簿の部品（2026-10-08 data フォルダへ移した）

    # 2026-10-19 try/except をなくす（精髄 04 I15）。読めない名簿は catch（logger.catch）で受け、前と同じ「注意」と道筋を出す
    caught: list[BaseException] = []
    with catch(Exception, caught.append):
        roster.read(path)
        return True
    e = caught[0]
    logger.opt(exception=e).warning(f'今の名簿が読めないので、無いものとして扱う: {path}。理由: {type(e).__name__}: {e}')
    return False


def from_backup(C: 'dict[str, Any]', out: str, mediation_file: str, log: 'Callable[[str], None]', schedule_file: str = '') -> None:
    """設定.json に「名簿_DBの控えのファイル」があれば、毎朝の DB のバックアップから名簿とあっせんの書き出しを作り直す（2026-10-26。
    前は DB 側の端末で bat を手で動かすしかなく、名簿は 10/3、あっせんの表は一度も作られず、整理番号の照合が黙って飛んでいた）。
    作れなかったときは理由と道筋を「注意」で出し、置き場のファイルのまま続ける（DB から読めなかったときと同じ）"""
    pat = (C.get('名簿_DBの控えのファイル') or '').strip()
    if not pat:
        return
    roster_tsv = C.get('名簿_置き場のファイル') or os.path.join(os.path.dirname(out), '名簿_DB書き出し.tsv')
    caught: list[BaseException] = []
    with catch(Exception, caught.append):
        backup_dump.export(pat, roster_tsv, mediation_file, log, logger.warning, datetime.date.today(), schedule_file)  # 2026-10-26 予定表も同じ1回の読みで
    if caught:
        e = caught[0]
        logger.opt(exception=e).warning(f'DB のバックアップから書き出しを作れなかった（置き場のファイルのまま）: {type(e).__name__}: {str(e)[:200]}')


def from_file(C: 'dict[str, Any]', out: str, log: 'Callable[[str], None]') -> 'list[dict[str, str]] | None':
    """置き場のファイル（「名簿_置き場のファイル」。未記入なら名簿.csv と同じフォルダの 名簿_DB書き出し.tsv）が、今の名簿.csv より新しければ読み、名簿の行にして返す。"""
    src = C.get('名簿_置き場のファイル') or os.path.join(os.path.dirname(out), '名簿_DB書き出し.tsv')
    if not os.path.exists(src):
        return None
    if readable(out) and os.path.getmtime(src) <= os.path.getmtime(out):
        log(f'置き場のファイルは名簿より新しくない（前のまま）: {src}')
        return None
    raw = open(src, 'rb').read()
    txt = ''
    for enc in ('utf-8-sig', 'cp932'):
        # 2026-10-19 try/except をなくす（精髄 04 I15）。その文字コードで読めない（UnicodeDecodeError）ときは catch（logger.catch）で受け、前と同じく次の文字コードを試す
        caught: list[BaseException] = []
        with catch(UnicodeDecodeError, caught.append):
            txt = raw.decode(enc)
        if not caught:
            break
        logger.opt(exception=caught[0]).debug(f'置き場のファイルを {enc} では読めない（次の文字コードを試す）: {src}。理由: {caught[0]}')
    else:
        raise ValueError('置き場のファイルの文字コードが読めない') from caught[0]  # 最後に試した文字コードの何バイト目で読めなかったかをつなぐ
    lines = txt.splitlines()
    head = lines[0] if lines else ''
    sep = '\t' if '\t' in head else ','
    r = list(csv.reader(lines, delimiter=sep))
    h = [c.strip().lower() for c in r[0]]
    need = ['scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg']
    if not all(c in h for c in need):
        raise ValueError('置き場のファイルの見出しが違う: ' + ','.join(r[0]))
    ix = [h.index(c) for c in need]
    rows = [tuple((x[i] if i < len(x) else '') for i in ix) for x in r[1:] if x]
    rows = [tuple('' if v == 'NULL' else v for v in t) for t in rows]  # mariadb --batch は NULL を文字で書く
    log(f'置き場のファイルから読んだ: {len(rows)}行（{src}）')
    return from_master(rows)


def from_workdb(since: str, log: 'Callable[[str], None]') -> 'list[dict[str, str]]':
    """検証用（--workdb）：手元の控え work.db の出走記録から名簿の行を作って返す。since（YYYY/MM/DD）以降に出走した選手を現役にする
    （since は設定.json の「名簿_現役とみなす出走日」。既定は common/config.py の ACTIVE_SINCE。2026-10-10 コードの直書きから出した）"""
    import sqlite3

    db = sqlite3.connect(f"file:{config.need('OCR_WORKDB')}?mode=ro", uri=True)  # 設定.json の「名簿_手元のDB」
    act = {int(sc): (nm, age, cls) for sc, nm, age, cls, dt in db.execute('select scode,sname,sage,sclass,max(rdate) from nvis_race_entry_players where rdate>=? group by scode', (since,))}
    allsc = {int(r[0]) for r in db.execute('select distinct scode from nvis_race_entry_players')}
    out = []
    for sc in sorted(allsc):
        nm, age, cls = act.get(sc, ('', '', ''))
        out.append({'登録番号': str(sc), '選手名': nm or '', '生年月日': '', '年齢': str(age or ''), '期': '', '級班': cls or '', '現役': '1' if sc in act else '0'})
    log(f'控え(work.db)から作った: {len(out)}人')
    return out


def check(rows: 'list[dict[str, str]]') -> 'list[dict[str, str]]':
    """名簿の行を確かめ、使える行（登録番号が数字で、現役なら名前がある）だけを返す。選手・現役の人数が下限より少なければ ValueError"""
    ok = [r for r in rows if r['登録番号'].isdigit()]  # 引退した選手は名前が無くても残す（向きの判定に使う）
    act = [r for r in ok if r['現役'] == '1' and r['選手名']]
    ok = [r for r in ok if r['現役'] != '1' or r['選手名']]  # 名前の無い現役は照合に使えないので外す
    if len(ok) < MIN_ALL or len(act) < MIN_ACTIVE:
        raise ValueError(f'名簿が少なすぎる（選手{len(ok)}人・現役{len(act)}人。下限{MIN_ALL}人・{MIN_ACTIVE}人）')
    return ok


def write(rows: 'list[dict[str, str]]', out: str, log: 'Callable[[str], None]') -> None:
    """名簿の行を名簿.csv に書く。一時ファイルに書いて読めることを確かめてから置き換え、前の名簿が読めれば 名簿_前回.csv に残す"""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    from data import roster  # 読み取り側と同じ名簿の部品（2026-10-08 data フォルダへ移した）

    with write_then_replace(out) as tmp:
        with open(tmp, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows)
        roster.read(tmp)  # 読み取り側と同じ読み方で読めることを確かめてから置き換える（読めなければ例外で、置き替えない）
        if readable(out):
            shutil.copy2(out, os.path.join(os.path.dirname(out), '名簿_前回.csv'))  # 壊れた名簿で良い控えを上書きしない
    log(f'名簿を作り直した: {out}（選手{len(rows)}人・現役{sum(r["現役"] == "1" for r in rows)}人）')


def main(argv: 'list[str]', log: 'Callable[[str], None]' = logger.info) -> int:
    """名簿を作り直す入口。材料は DB → 置き場のファイルの順（--workdb なら控えの work.db）。終了コード（0=作り直した／3=新しい材料が無い／1=失敗）を返す"""
    cf = conf_path(argv)
    s = config.Settings.load(cf)  # 場所の項目を確かめ、環境変数にも入れる（2026-10-09）
    add_detail(s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（見張りは名簿づくりを別の処理で動かすので、出し先は重ならない）
    C, out = s.raw, s.roster_file
    rows = None
    # 失敗は「注意」「異常」の細かさで、道筋を付けて出す（2026-10-10。前はふつうの表示と同じ INFO で、道筋が無かった）
    # 2026-10-19 try/except をなくす（精髄 04 I15）。DBの失敗（置き場のファイルへ続ける）と、それ以外の失敗（終了コード1）を catch（logger.catch）で受け、記録の文と終了コードは前と同じ
    caught: list[BaseException] = []
    with catch(Exception, caught.append):
        if '--workdb' in argv:
            rows = from_workdb(s.active_since, log)
        else:
            why = db_problem(C)
            if why:
                logger.error(f'名簿を作れなかった（前のまま）: {why}')
                return 1
            db_caught: list[BaseException] = []
            with catch(Exception, db_caught.append):
                rows = from_db(C, log)
            dberr = bool(db_caught)
            if db_caught:
                e = db_caught[0]
                logger.opt(exception=e).warning(f'DBから読めなかった（置き場のファイルを見る）: {type(e).__name__}: {str(e)[:200]}')
            if rows is None:
                from_backup(C, out, s.mediation_file, log, s.schedule_file)  # 2026-10-26 バックアップが新しければ、置き場のファイルを先に作り直す
                rows = from_file(C, out, log)
            if rows is None and dberr:
                logger.error('名簿を作れなかった（前のまま）。DBから読めず、置き場のファイルも新しくない')
                return 1
        if rows is None:
            log('新しい材料が無い。名簿は前のまま')
            return 3
        write(check(rows), out, log)
        return 0
    e = caught[0]
    logger.opt(exception=e).error(f'名簿を作れなかった（前のまま）: {type(e).__name__}: {str(e)[:300]}')
    return 1


if __name__ == '__main__':
    setup_tool()

    with stop_reasons():
        sys.exit(main(sys.argv[1:]))
