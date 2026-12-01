"""AIの使用量と1日の上限（2026-10-10 judge/ai/check.py から分けた。中身は変えていない）。
・使った回数と額は、台帳フォルダの AI使用量.json に日付ごとに残す（見張りを起動し直しても、その日の分は続きから数える）
・送る前に take() で、使った額・送っている途中の見込み・この1回の見込みを足しても上限を超えないかを確かめる（2026-10-09。
  前は送る前に使った額だけを見ていたので、同時に送っていた分（最大で同時に送る数）だけ上限を超えることがあった）
・problem() で、AI使用量.json が読めるか（壊れていないか）を確かめる。見張りの起動で AiChecker.setup が呼び、読めなければAIを止める
  （2026-10-10 開発の基準との照合で足した。前は壊れていると、送る前の確かめで例外になり、全部のPDFが読み取りに失敗した）
・stop() で、送り先が断った日（前払いの残高切れ）を1日の上限に入った扱いにし、その日は take()・over() が送らない側を返す。日付が変わるか、
  見張りを起動し直す（AiUsage を作り直す）と、また送る。limit_note() は、上限に入った記録の文をその日の最初の1回だけ返す（2026-10-17。前は残高切れの後も
  PDFごと・ページごとに送っては断られて待ち、記録_日付.txt には断られた理由が出なかった）
・止めている間も、allow_probe() で次の紙（PDF）ごとに1回だけ試しに送らせ、通れば resume() で止めを解く。残高を足せば、見張りを起動し直さずに
  次の紙から戻る（2026-10-17。1ページごとには試さない。断られる試しは約1秒で料金はかからない）"""

import os
import json
import time
import threading
from loguru import logger
from common.catch import catch
from common.fileio import write_then_replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

USAGE_KEYS = ('回数', '円', '送った行', '確定にした行')
CAP_REASON = '設定の上限に達した'  # 上限に入った理由（設定.json の「AIの1日の上限_円」「AIの1日の上限_回数」）
QUOTA_REASON = 'AIの前払いの残高が切れた'  # 送り先が 402 で断ったときの、上限に入った理由（2026-10-17）


class AiUsage:
    """AIの使用量と1日の上限。寿命：起動から終わりまで
    ・path：AI使用量.json の場所
    ・cap_yen・cap_count：1日の上限（円・回数。設定.json の「AIの1日の上限_円」「AIの1日の上限_回数」）
    ・est_yen：送る前に取っておく1回分の見込みの額（設定.json の「AIの1回の見込み_円」）
    ・pending：送っている途中の問い合わせの見込み（上限の確かめに足す）
    ・lock：使用量のファイルと見込みを、同時に送っている問い合わせどうしで食い違わずに書き換えるための鍵
    ・stopped：送り先が断ってその日の AI を止めた (日付, 理由)。無ければ None（2026-10-17）
    ・noted_day：上限に入った記録の文を出した日（その日の2回目からは出さない。2026-10-17）
    ・probe_left：止めている間に、試しに送ってよい残りの回数（0か1。allow_probe で1にし、take で使う。2026-10-17）"""

    def __init__(self, path: str, cap_yen: float, cap_count: int, est_yen: float) -> None:
        """使用量のファイルの場所と1日の上限・1回の見込みを覚え、送っている途中の見込みを0にする（ファイルはまだ読まない）"""
        self.path = path
        self.cap_yen = cap_yen
        self.cap_count = cap_count
        self.est_yen = est_yen
        self.pending = {'円': 0.0, '回数': 0}
        self.lock = threading.Lock()
        self.stopped: tuple[str, str] | None = None
        self.noted_day: str | None = None
        self.probe_left = 0

    def _read(self) -> 'Any':
        """使用量.json の中身（無ければ空の辞書）"""
        return json.load(open(self.path, encoding='utf-8')) if os.path.exists(self.path) else {}

    @staticmethod
    def _day(d: 'dict[str, Any]') -> 'dict[str, Any]':
        """使用量.json の中身から今日の分を返す。今日の分が無ければ0で作る（ファイルにはまだ書かない）"""
        return d.setdefault(time.strftime('%Y-%m-%d'), dict(回数=0, 円=0.0, 送った行=0, 確定にした行=0))

    def today(self) -> 'tuple[dict[str, Any], dict[str, Any]]':
        """(使用量.json の中身, 今日の分) を返す。今日の分が無ければ0で作る（ファイルにはまだ書かない）"""
        d = self._read()
        return d, self._day(d)

    def problem(self) -> str | None:
        """AI使用量.json が読めて、今日の分の回数・額が数になっているかを確かめる。読めなければ理由の文（種類と中身）を、問題が無ければ None を返す。"""
        # 2026-10-19 try/except をなくす（精髄 04 I15）。読めない（OSError・ValueError）は catch（logger.catch）で受けて理由の文にし、日付ごとの辞書でない中身は先に形で分ける
        caught: list[BaseException] = []
        d: 'Any' = None
        with catch((OSError, ValueError), caught.append):
            d = self._read()
        if caught:  # 呼び元（AiChecker.setup）が場所・理由・対処を「注意」で出してAIを止める。ここでは道筋を詳しい記録（DEBUG）に残す
            e = caught[0]
            logger.opt(exception=e).debug(f'AI使用量.json が読めない（今日の使用量を読もうとした。AIを止める理由として返す）: {self.path}。理由: {type(e).__name__}: {e}')
            return f'{type(e).__name__}: {e}'
        if not isinstance(d, dict):
            return '中身の形が違う（日付ごとの辞書でない）'
        u = self._day(d)
        if not isinstance(u, dict):
            return '今日の分の形が違う（回数・額などの辞書でない）'
        bad = [k for k in USAGE_KEYS if not isinstance(u.get(k), (int, float))]
        if bad:
            return '今日の分の項目が無いか数でない: ' + '・'.join(bad)
        return None

    def add(self, **kw: float) -> None:
        """今日の分に足して書く（一時ファイル→名前の付け替えで、書きかけを残さない）"""
        with self.lock:
            d, u = self.today()
            for k, v in kw.items():
                u[k] = round(u[k] + v, 3)
            with write_then_replace(self.path) as tmp, open(tmp, 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False, indent=1)

    def stop(self, reason: str) -> None:
        """今日の AI を、1日の上限に入った扱いにする（送り先が断ったとき。理由は記録の文に入れる。2026-10-17）"""
        with self.lock:
            self.stopped = (time.strftime('%Y-%m-%d'), reason)

    def allow_probe(self) -> None:
        """残高切れで止めている日なら、試しに1回だけ送らせる（次の紙を読むときに呼ぶ。2026-10-17）"""
        with self.lock:
            if self.stopped_today() == QUOTA_REASON:
                self.probe_left = 1

    def probing(self) -> bool:
        """止めている日で、試しの1回がまだ残っているか"""
        return self.stopped_today() is not None and self.probe_left > 0

    def resume(self) -> None:
        """送り先が答えた（残高が戻った）ので止めを解く。上限に入った記録の文も、また止めたときにもう一度出す（2026-10-17）"""
        with self.lock:
            self.stopped = None
            self.probe_left = 0
            self.noted_day = None

    def stopped_today(self) -> str | None:
        """今日止めていれば、その理由を返す（日付が変われば止めは外れて None）"""
        s = self.stopped
        return s[1] if s is not None and s[0] == time.strftime('%Y-%m-%d') else None

    def over(self) -> bool:
        """今日の分が上限に達したか（送り先が断って今日を止めたときも、上限に達した扱い。ただし試しの1回が残っている間は送る。2026-10-17）"""
        if self.stopped_today() is not None:
            return self.probe_left == 0
        _, u = self.today()
        return u['円'] >= self.cap_yen or u['回数'] >= self.cap_count

    def limit_note(self) -> str | None:
        """上限に入った記録の文を、その日の最初の1回だけ返す（2回目からは None）。理由・今日の使用・設定の上限・現場ですること・戻し方を入れる（2026-10-17）"""
        day = time.strftime('%Y-%m-%d')
        with self.lock:
            if self.noted_day == day:
                return None
            self.noted_day = day
        reason = self.stopped_today() or CAP_REASON
        _, u = self.today()
        # 設定の上限のときは、残高を足しても起動し直しても今日の使用が残って送らないので、戻し方は上限の上げ方にする
        back = (
            '上限を上げるときは、設定.json の「AIの1日の上限_円」を書き換えて、見張りを起動し直すとすぐ送り始める'
            if reason == CAP_REASON
            else '残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）'
        )
        return (
            f'AIの1日の上限に入ったので、今日はこれ以上AIに送らない（理由：{reason}。今日の使用{u["円"]:.2f}円・設定の上限{self.cap_yen:g}円）。'
            f'要確認の行は人に回る。きれいな紙だけを流すか、部長に上限を上げるか聞く。{back}'
        )

    def take(self) -> bool:
        """送る前に、使った額・送っている途中の見込み・この1回の見込みを足しても上限を超えないかを確かめ、超えなければ見込みを取っておく"""
        with self.lock:
            if self.stopped_today() is not None:  # 送り先が断った日は送らない。試しの1回が残っていれば、それだけ送る（2026-10-17）
                if self.probe_left <= 0:
                    return False
                self.probe_left -= 1
            _, u = self.today()
            est = self.est_yen
            if u['円'] + self.pending['円'] + est > self.cap_yen or u['回数'] + self.pending['回数'] + 1 > self.cap_count:
                return False
            self.pending['円'] += est
            self.pending['回数'] += 1
            return True

    def release(self) -> None:
        """送り終わったら、取っておいた見込みを戻す（実際の額は add で足す）"""
        with self.lock:
            self.pending['円'] -= self.est_yen
            self.pending['回数'] -= 1
