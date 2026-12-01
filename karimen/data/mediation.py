"""あっせん（基幹DBの nvis_mediation_players を DB 側で書き出したファイル）を読み、(開催, 登録番号) → その選手の整理番号 を引く部品（2026-10-22）。
・ファイルは 名簿書き出し_DB側.bat が名簿と同じ1回の実行で書く「あっせん_DB書き出し.tsv」（タブ区切り・1行目は列名。DB には読むだけ）
・場所は設定.json の「あっせん_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv（common/config.py の MEDIATION_FILE_NAME・mediation_path）
・照らすのは正あっせん（akcode 100）と正追加（110）で、整理番号が空でも 999 でもない選手だけ（110 は 2026-11-02 に足した。手入力の全359,147行で食い違いは1行で、
  照らさないと2回とも同じ読み違いの行がそのまま確定する）。予備を正に変更（130）は、仮メンの紙の番号が予備のときの番号のままのことがある（同じ照らしで12行が
  表と食い違った）ので照らさない。補充・予備繰上・流用は表の整理番号が空、配分欠場（500）は同じ開催で同じ整理番号（999）が何人にも付く
・開催は (場コード, 開催の初日)。紙の日付か、その翌日を含む開催を引く（前の日に届く紙があるため。手元の写しの手入力の4,896の（場・開催・日）で、
  全部1つに決まり、全部正しかった）。2つ以上に当たれば決まらない
・ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）。読み込んだだけではファイルを読まない（作ったときに読む）"""

import calendar
import csv
import datetime
import os
import re
from loguru import logger
from common.catch import catch

COLS = ('kplacecd', 'ksdate', 'kedate', 'sserino', 'scode', 'akcode')  # 書き出したファイルに無いと読めない列（名簿書き出し_DB側.bat の SELECT と同じ並び）
COL_KIND = 'akname'  # あっせんの区分の名前（補充(2日目から) など）。無い書き出しでも読める（2026-10-22 記録の文で「表に無い」と「区分が違う」を分けるため）
CHECK_KINDS = ('100', '110')  # 照らすあっせんの区分（正あっせん・正追加）
NO_SEIRI = '999'  # 配分欠場などに付く、整理番号でない番号
NEXT_DAYS = 1  # 紙の日付の何日後までを含む開催を引くか（前の日に届く紙のため）
DATE = re.compile(r'(\d{4})/(\d{2})/(\d{2})')  # 開催の日付の形（YYYY/MM/DD。崩れた日付の行は読まない：手元の写しに kedate が「204/10/10」の行が36行あった）


def day_of(text: str) -> datetime.date | None:
    """YYYY/MM/DD の日付を日にする。形が違う・その月に無い日なら None"""
    m = DATE.fullmatch((text or '').strip())
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    return real_day(y, mo, d)


def real_day(y: int, mo: int, d: int) -> datetime.date | None:
    """年・月・日が暦にある日なら日にする。年が0・月が1〜12でない・その月に無い日なら None（2026-10-24 day_of と照らしの paper_day の月の日数の表を1つにした。
    同じ日に、年が0000の行で datetime.date が ValueError を出し、表全体が読めない扱いになっていたので、年0もほかの崩れた日付と同じく None にした）"""
    if not (1 <= y and 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1]):
        return None
    return datetime.date(y, mo, d)


def md_text(ymd: str) -> str:
    """YYYY/MM/DD を記録に出す M/D にする（読めなければそのまま）"""
    d = day_of(ymd)
    return f'{d.month}/{d.day}' if d else ymd


def read(path: str) -> 'tuple[dict[tuple[str, str], dict[int, str]], dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]], dict[tuple[str, str], dict[int, str]], dict[str, int]]':
    """書き出したファイルを読み、(開催 → {登録番号: 整理番号}, 場コード → [(初日, 最終日, 開催)], 開催 → {登録番号: 照らさない区分}, 数) を返す。列が足りなければ ValueError。
    照らさない区分：表に居るが照らす選手でない人の区分の名前（無い書き出しは「区分{akcode}」）。数：行・照らす行・開催・日付の崩れた行・同じ開催で同じ選手に整理番号が2つ以上ある組（その選手は照らさない）"""
    table: dict[tuple[str, str], dict[int, str]] = {}
    spans: dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]] = {}
    others: dict[tuple[str, str], dict[int, str]] = {}
    seen: set[tuple[str, str]] = set()
    n = dict(行=0, 照らす行=0, 開催=0, 日付の崩れ=0, 整理番号が2つ=0)
    twice: set[tuple[tuple[str, str], int]] = set()
    with open(path, encoding='utf-8-sig', newline='') as f:
        rd = csv.DictReader(f, delimiter='\t')
        if rd.fieldnames is None:  # 2026-10-22 空のファイル：mariadb --batch は0行のとき見出しも書かない。列が足りないのではなく、照らす選手が0人の表として読む
            return table, spans, others, n
        miss = [c for c in COLS if c not in (rd.fieldnames or [])]
        if miss:
            raise ValueError('あっせんのファイルの列が足りない: ' + ','.join(miss))
        for x in rd:
            n['行'] += 1
            code, ks = (x['kplacecd'] or '').strip(), (x['ksdate'] or '').strip()
            d0, d1 = day_of(ks), day_of(x['kedate'])
            if not code or d0 is None or d1 is None or d1 < d0:
                n['日付の崩れ'] += 1
                continue
            key = (code, ks)
            if key not in seen:
                seen.add(key)
                spans.setdefault(code, []).append((d0, d1, key))
            se, reg, ak = (x['sserino'] or '').strip().lstrip('0'), (x['scode'] or '').strip(), (x['akcode'] or '').strip()
            if not reg.isdigit():
                continue
            if ak not in CHECK_KINDS or not se.isdigit() or se == NO_SEIRI:
                # 2026-10-22 表に居るが照らさない選手の区分を覚える（記録で「表に無い」と分けて、紙の言葉でうそにしない）
                kind = (x.get(COL_KIND) or '').strip() or f'区分{ak}'
                others.setdefault(key, {})[int(reg)] = kind + ('（整理番号が空）' if ak in CHECK_KINDS else '')
                continue
            m = table.setdefault(key, {})
            r = int(reg)
            if r in m and m[r] != se:
                twice.add((key, r))
            m[r] = se
            n['照らす行'] += 1
    for key, r in twice:  # 同じ開催で同じ選手に違う整理番号が2つ以上：表で決まらないので、その選手は照らさない（今と同じ）
        table[key].pop(r, None)
        others.setdefault(key, {})[r] = '整理番号が2つ'
    n['開催'], n['整理番号が2つ'] = len(seen), len(twice)
    return table, spans, others, n


class Mediation:
    """あっせんの表。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使い、ファイルが置き換わったら reload で中身だけ入れ替える）
    ・table：(場コード, 開催の初日) → {登録番号: 整理番号（頭の0なし）}。照らす選手だけ
    ・spans：場コード → [(開催の初日, 最終日, 開催)]。others：開催 → {登録番号: 照らさない区分}
    ・loaded_path・mtime・counts：最後に読めたファイルの場所・更新時刻・数（read の数）。first・last：開催の初日のいちばん前と後。error：最後に読めなかった理由
    ・tried：最後に読もうとしたファイルの更新時刻（読めなくても覚える。同じ壊れたファイルを見張りの回ごとに読み直さないため）"""

    def __init__(self, path: str) -> None:
        """ファイルの場所を覚え、空の入れ物を作ってから、ファイルがあれば1回読む（無い・読めなくても止まらない。理由は error）"""
        self.path = path
        self.table: dict[tuple[str, str], dict[int, str]] = {}
        self.spans: dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]] = {}
        self.others: dict[tuple[str, str], dict[int, str]] = {}
        self.loaded_path = ''
        self.mtime = self.tried = 0.0
        self.counts: dict[str, int] = {}
        self.first = self.last = ''
        self.error = ''
        if os.path.exists(path):
            self.reload()
        else:
            self.error = 'ファイルが無い'

    def reload(self, path: str | None = None) -> bool:
        """ファイルを読み直す。読めたら True。読めなければ前の中身のまま False（理由は error。読もうとした更新時刻は tried）"""
        path = path or self.path
        caught: list[BaseException] = []
        mt = 0.0
        with catch((OSError, ValueError, csv.Error, UnicodeDecodeError), caught.append):
            mt = os.path.getmtime(path)
            table, spans, others, n = read(path)
        self.tried = mt
        if caught:  # 呼び元（起動・入れ替え。watch/mediation_log.py）が error を「注意」で出す。ここでは道筋を詳しい記録（DEBUG）に残す
            self.error = f'{type(caught[0]).__name__}: {caught[0]}'
            logger.opt(exception=caught[0]).debug(f'あっせんのファイルが読めないので、前の中身のまま使う: {path}。理由: {self.error}')
            return False
        self.table.clear()
        self.table.update(table)
        self.spans.clear()
        self.spans.update(spans)
        self.others.clear()
        self.others.update(others)
        starts = sorted(k for v in self.spans.values() for _, _, (_, k) in v)
        self.loaded_path, self.mtime, self.counts, self.error = path, mt, n, ''
        self.first, self.last = (starts[0], starts[-1]) if starts else ('', '')
        return True

    def changed(self, path: str | None = None) -> bool:
        """ファイルが前に読もうとした後で置き換わったか（無い・更新時刻が取れないときは、置き換わっていない扱い。無いのは取り込みを始める前の今と同じ形）"""
        p = path or self.path
        caught: list[BaseException] = []
        mt = 0.0
        with catch(OSError, caught.append):
            mt = os.path.getmtime(p)
        return not caught and mt != self.tried

    def ok(self) -> bool:
        """照らせる表を持っているか（照らす選手が1人以上）"""
        return bool(self.table)

    def kaisai(self, code: str, day: datetime.date) -> 'tuple[str, str] | None':
        """場コード code で、紙の日付 day か、その NEXT_DAYS 日後までを含む開催。ちょうど1つに当たらなければ None"""
        hit = {k for d0, d1, k in self.spans.get(code, []) if any(d0 <= day + datetime.timedelta(days=i) <= d1 for i in range(NEXT_DAYS + 1))}
        return hit.pop() if len(hit) == 1 else None

    def made(self) -> str:
        """読めたファイルの作られた日（M/D。読めていなければ「不明」）"""
        d = datetime.datetime.fromtimestamp(self.mtime) if self.mtime else None
        return f'{d.month}/{d.day}' if d else '不明'

    def note(self) -> str:
        """記録に出す要約（行数・照らす選手・開催の数・いちばん新しい開催の初日・作られた時刻）"""
        c = self.counts
        made = datetime.datetime.fromtimestamp(self.mtime).strftime('%Y-%m-%d %H:%M') if self.mtime else '不明'
        return (
            f'{c.get("行", 0)}行・照らす選手{c.get("照らす行", 0)}人・開催{c.get("開催", 0)}・いちばん新しい開催は {md_text(self.last)} 初日'
            f'（いちばん古い開催は {md_text(self.first)} 初日）・{made}に作成'
            + (f'・日付の崩れた行{c["日付の崩れ"]}（読まない）' if c.get('日付の崩れ') else '')
            + (f'・同じ選手に整理番号が2つある組{c["整理番号が2つ"]}（その選手は照らさない）' if c.get('整理番号が2つ') else '')
        )
