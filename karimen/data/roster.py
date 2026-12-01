"""選手名簿（名簿.csv）を読み、照合で使う形にして持つ部品（2026-10-03。2026-10-08 data フォルダへ移した。2026-10-10 Roster にまとめた）。
・名簿.csv は data/make_roster.py が作る。列：登録番号,選手名,生年月日,年齢,期,級班,現役
・場所は設定.json の「名簿ファイル」。入口が Roster(場所) で1回だけ作り、使う部品（読み取りの向きの判定・照合・判定・AIの確かめ）へ渡す
・読み込んだだけでは名簿を読まない（作ったときに読む）
・名簿が無い・壊れているときは、入れ物を空にせず前の中身のまま（ok() が False なら見張りは読み取りを始めない）
・読むたびに、古い字の表（settings/old_kanji.json）でそろえると別の名前の現役どうしが同じ名前になる組がないかを見て、あれば注意を出す（2026-10-28）"""

import csv
import os
import calendar
import datetime
import unicodedata
from loguru import logger
from common.catch import catch
from common.text import normalize_name
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

COLS = ['登録番号', '選手名', '生年月日', '年齢', '期', '級班', '現役']


def age_on(bdate: str | None, day: datetime.date) -> int | None:
    """生年月日（YYYYMMDD・YYYY/MM/DD・YYYY-MM-DD）から、その日の満年齢。読めなければ None"""
    # 2026-10-19 数字は 0〜9 だけを拾う（isdigit は「፩」(U+1369) なども真で、int() が ValueError になり名簿の読み込みが止まるため。前は try で None にしていた）
    d = ''.join(ch for ch in unicodedata.normalize('NFKC', bdate or '') if ch in '0123456789')
    if len(d) != 8:
        return None
    # 2026-10-19 try/except をなくす（精髄 04 I15）。datetime.date が ValueError にする日付（年0・月が1〜12の外・その月に無い日）を先に条件で分ける
    y, mo, dd = int(d[:4]), int(d[4:6]), int(d[6:])
    if not (y >= datetime.MINYEAR and 1 <= mo <= 12 and 1 <= dd <= calendar.monthrange(y, mo)[1]):
        return None
    b = datetime.date(y, mo, dd)
    return day.year - b.year - ((day.month, day.day) < (b.month, b.day))


def _today() -> datetime.date:
    """年齢を数える日（ふつうは今日）。試験では環境変数 KARIMEN_TODAY（YYYY-MM-DD）で固定する（2026-10-09。
    年齢は名簿の生年月日から数えるので、別の日に流すと誕生日を迎えた選手の年齢の列だけ変わり、見本と比べられなくなる）。本番では使わない"""
    t = os.environ.get('KARIMEN_TODAY')
    return datetime.date.fromisoformat(t) if t else datetime.date.today()


def read(path: str, day: datetime.date | None = None) -> 'tuple[dict[int, dict[str, Any]], set[int], dict[int, str]]':
    """名簿.csv を読んで (現役の選手の辞書, 全員の登録番号の集合, 名前の辞書) を返す（Roster の active・everyone・names になる）。おかしければ ValueError"""
    day = day or _today()
    m, ro, nm = {}, set(), {}
    bad_bdate: list[int] = []  # 生年月日が書いてあるのに日付として読めない現役の選手（2026-10-19 前は黙って年齢の列に回していた）
    with open(path, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f)
        miss = [c for c in COLS if c not in (r.fieldnames or [])]
        if miss:
            raise ValueError('名簿の列が足りない: ' + ','.join(miss))
        for x in r:
            s = (x['登録番号'] or '').strip()
            if not s.isdigit():
                continue
            sc = int(s)
            ro.add(sc)
            if (x['現役'] or '').strip() != '1':
                continue
            a = age_on(x['生年月日'], day)
            if a is None:
                if (x['生年月日'] or '').strip():
                    bad_bdate.append(sc)
                a = int(x['年齢']) if (x['年齢'] or '').strip().isdigit() else 0
            name = (x['選手名'] or '').strip()
            ki_ = (x['期'] or '').strip()
            m[sc] = dict(name=name.replace('　', ' '), age=a, cls=(x['級班'] or '').strip(), ki=int(ki_) if ki_.isdigit() else None)
            nm[sc] = name.replace('　', '').replace(' ', '')
    if not ro or not m:
        raise ValueError('名簿に選手がいない')
    if bad_bdate:  # 1人ずつではなく、読むたびに1行にまとめて出す（2026-10-19 握りつぶしをなくす）
        logger.warning(
            f'名簿の生年月日が日付として読めない現役の選手が{len(bad_bdate)}人いた。年齢は名簿の「年齢」の列を使った（照合は続ける）。'
            f'登録番号の例: {"・".join(map(str, bad_bdate[:5]))}。場所: {path}。対処: 名簿の元（DBの選手の表）の生年月日の書き方を見る'
        )
    same = merged_names(nm)
    if same:  # 2026-10-28 古い字の表に字を足して、別の選手を名前で見分けられなくなったとき（照合の別の選手の確かめで、どちらの行も人に回る）
        logger.warning(
            f'古い字の表でそろえると、名簿の別の名前の現役が同じ名前になる組が{len(same)}組あった（照合は続ける）。例: {"／".join(same[:3])}。対処: settings/old_kanji.json から、その字の組を外す'
        )
    return m, ro, nm


def merged_names(nm: 'dict[int, str]') -> 'list[str]':
    """現役の名前（登録番号 → 名前）を古い字の表でそろえたとき、元の名前は違うのに同じ名前になる組の文（「佐藤慎太郎 13162・佐藤愼太郎 13533」の形）。無ければ空（2026-10-28）"""
    g: dict[str, list[tuple[str, int]]] = {}
    for sc, name in sorted(nm.items()):
        g.setdefault(normalize_name(name), []).append((name, sc))
    return ['・'.join(f'{n} {s}' for n, s in v) for v in g.values() if len({n for n, _ in v}) > 1]


class Roster:
    """選手名簿。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使い、名簿.csv が置き換わったら reload で中身だけ入れ替える）
    ・active：登録番号 → dict(name, age, cls, ki)。現役だけ（照合・確定に使う）
    ・everyone：名簿にある登録番号すべて（引退を含む）。向きの判定に使う
    ・names：登録番号 → 空白を除いた名前。現役だけ（AIの読みの確認に使う）
    ・loaded_path・mtime・rows・n_active：最後に読めた名簿の場所・更新時刻・選手の数・現役の数。error：最後に読めなかった理由
    読み直しでは、入れ物（active・everyone・names）はそのままで中身だけ入れ替える（渡した先の部品が同じ入れ物を見続けるため）"""

    def __init__(self, path: str) -> None:
        """名簿.csv の場所を覚え、空の入れ物を作ってから1回読む（読めなくても止まらない。理由は error）"""
        self.path = path  # 既定で読む名簿.csv の場所（設定.json の「名簿ファイル」）
        self.active: dict[int, dict[str, Any]] = {}
        self.everyone: set[int] = set()
        self.names: dict[int, str] = {}
        self.loaded_path = ''
        self.mtime = 0.0
        self.rows = 0
        self.n_active = 0
        self.error = ''
        self.mtime_error = ''  # 最後に出した「更新時刻が取れない」理由（同じ理由をくり返し出さない。2026-10-19）
        self.reload()

    def reload(self, path: str | None = None) -> bool:
        """名簿.csv を読み直す。読めたら True。読めなければ前の中身のまま False（理由は error）"""
        path = path or self.path
        # 2026-10-19 try/except をなくす（精髄 04 I15）。無い・読めない・形が違う名簿（OSError・ValueError・csv.Error）は catch（logger.catch）で受け、理由は前と同じく error に残す
        caught: list[BaseException] = []
        with catch((OSError, ValueError, csv.Error), caught.append):
            mt = os.path.getmtime(path)
            m, ro, nm = read(path)
        if caught:  # 呼び元（起動・名簿の入れ替え）が error を「注意」で出す。ここでは道筋を詳しい記録（DEBUG）に残す（2026-10-19）
            self.error = f'{type(caught[0]).__name__}: {caught[0]}'
            logger.opt(exception=caught[0]).debug(f'名簿.csv が読めないので、前の名簿のまま使う: {path}。理由: {self.error}')
            return False
        self.active.clear()
        self.active.update(m)
        self.everyone.clear()
        self.everyone.update(ro)
        self.names.clear()
        self.names.update(nm)
        self.loaded_path, self.mtime, self.rows, self.n_active, self.error = path, mt, len(ro), len(m), ''
        return True

    def changed(self, path: str | None = None) -> bool:
        """名簿.csv が前に読んだ後で置き換わったか"""
        # 2026-10-19 try/except をなくす（精髄 04 I15）。更新時刻が取れない（OSError）ときは catch（logger.catch）で受け、前と同じく「置き換わっていない」。
        # 前は理由を黙って捨てていたので、理由が変わったときだけ「注意」を1回出す（数秒ごとに呼ばれるので、同じ理由はくり返さない）
        p = path or self.path
        caught: list[BaseException] = []
        mt = 0.0
        with catch(OSError, caught.append):
            mt = os.path.getmtime(p)
        if not caught:
            self.mtime_error = ''
            return mt != self.mtime
        why = f'{type(caught[0]).__name__}: {caught[0]}'
        if why != self.mtime_error:
            self.mtime_error = why
            logger.warning(f'名簿.csv の更新時刻が取れないので、置き換わっていない扱いで前の名簿のまま使う（同じ理由は1回だけ）: {p}。理由: {why}。対処: 名簿のフォルダの共有と権限を見る')
        return False

    def ok(self) -> bool:
        """照合に使える名簿を持っているか（現役が1人以上）"""
        return bool(self.active)
