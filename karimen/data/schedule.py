"""予定表（基幹DBの nvis_mediation_races を DB 側で書き出したファイル）を読み、(場コード, レースの日, 発走時刻) → その R番号と車立て を引く部品（2026-10-26）。
・照合の後半1（judge/file_race.py）で決まらなかった R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らす（judge/schedule_check.py）。AI の答えも照らす（judge/ai/rows.py）
・ファイルはカンマ区切りで、1行に 場コード・初日（YYYYMMDD）・何日目・R・発走時刻（hhmm）・車立て の6列（1行目が列名でも読める）。DB には読むだけ
・場所は設定.json の「予定表_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv（common/config.py の SCHEDULE_FILE_NAME・schedule_path）
・ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）"""

import csv
import datetime
import os
from loguru import logger
from common.catch import catch
from data.mediation import real_day

COLS = 6  # 1行の列の数（場コード・初日・何日目・R・発走時刻・車立て）


def read(path: str) -> 'tuple[dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]], dict[str, int]]':
    """書き出したファイルを読み、((場コード, レースの日) → {発走時刻（0時からの分）: [(R, 何日目, 車立て)]}, 数) を返す。
    数：行・使った行・読めない行（列が足りない・数字でない・日付や時刻が崩れた行）。レースの日は 初日＋(何日目−1) 日"""
    table: dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]] = {}
    n = dict(行=0, 使った行=0, 読めない行=0)
    with open(path, encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            if not row or not row[0].strip().isdigit():
                continue  # 空の行・列名の行
            n['行'] += 1
            v = [x.strip() for x in row[:COLS]]
            if len(v) < COLS or not all(x.isdigit() for x in v) or len(v[1]) != 8:
                n['読めない行'] += 1
                continue
            first = real_day(int(v[1][:4]), int(v[1][4:6]), int(v[1][6:]))
            day_no, race, hm, cars = int(v[2]), int(v[3]), int(v[4]), int(v[5])
            if first is None or not 1 <= day_no <= 7 or hm % 100 > 59 or hm // 100 > 23:
                n['読めない行'] += 1
                continue
            day = first + datetime.timedelta(days=day_no - 1)
            table.setdefault((v[0].zfill(2), day), {}).setdefault(hm // 100 * 60 + hm % 100, []).append((race, day_no, cars))
            n['使った行'] += 1
    return table, n


class Schedule:
    """予定表の入れ物。path が空・ファイルが無い・読めないときは空（照らさない）。
    ・table：(場コード, レースの日) → {発走時刻（分）: [(R, 何日目, 車立て)]}
    ・state：読めた（loaded）・ファイルが無い（missing）・読めない（bad）・場所が無い（off）。記録に出す
    ・counts：行・使った行・読めない行"""

    def __init__(self, path: str) -> None:
        """path の予定表を読む（無ければ空のまま）"""
        self.path = path
        self.table: dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]] = {}
        self.counts: dict[str, int] = {}
        self.state = 'off'
        self.why = ''
        self.newest: datetime.date | None = None  # 表のいちばん新しいレースの日（起動の1行で、書き出しが古くないかを知らせる。2026-10-26）
        self.mtime: datetime.datetime | None = None  # ファイルの更新日時
        self.tried = 0.0
        if not path:
            return
        if not os.path.exists(path):
            self.state = 'missing'
            return
        self.tried = os.path.getmtime(path)  # 読もうとしたファイルの更新時刻（読めなくても覚える。changed で置き換わりを見る。2026-10-26）
        caught: list[BaseException] = []
        with catch((OSError, ValueError, csv.Error, UnicodeDecodeError), caught.append):
            self.table, self.counts = read(path)
        if caught:
            self.table, self.counts = {}, {}
            self.state, self.why = 'bad', f'{type(caught[0]).__name__}: {caught[0]}'
            logger.warning(f'予定表が読めないので、予定表との照らしは飛ばす。置き場: {path}・理由: {self.why}')
            return
        self.state = 'loaded'
        self.newest = max((d for _, d in self.table), default=None)
        self.mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path))

    def changed(self) -> bool:
        """ファイルが置き換わったか（前に読もうとした時と更新時刻が違う・無かったのにできた）。場所が無い・今もファイルが無いなら False"""
        return bool(self.path) and os.path.exists(self.path) and os.path.getmtime(self.path) != self.tried

    def race_at(self, code: str, day: datetime.date, minute: int) -> 'tuple[tuple[int, int, int] | None, str]':
        """場コード code・レースの日 day・発走時刻 minute（0時からの分）の ((R, 何日目, 車立て), '')。引けなければ (None, 訳)：
        その場・その日のレースが予定表に無い／その時刻のレースが無い／その時刻のレースが2つ以上"""
        races = self.table.get((code.zfill(2), day))
        if not races:
            return None, 'その場・その日のレースが予定表に無い'
        got = races.get(minute, [])
        if not got:
            return None, 'その発走時刻のレースが予定表に無い'
        return (got[0], '') if len(got) == 1 else (None, 'その発走時刻のレースが予定表に2つ以上ある')

    def minutes_of(self, code: str, day: datetime.date, race: int) -> 'list[int]':
        """場コード code・レースの日 day の R番号 race の発走時刻（0時からの分）の一覧。無ければ空（2026-10-31）"""
        return [m for m, got in self.table.get((code.zfill(2), day), {}).items() if any(x[0] == race for x in got)]
