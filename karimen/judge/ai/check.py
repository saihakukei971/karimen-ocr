"""要確認の行だけを AI（設定の「AIの送り先」。Gemini か Anthropic）に読ませ、機械の読みと一致した行を「確定」にする（見張りから呼ぶ。2026-10-08 judge フォルダへ移した）。
決まり（間違いを入れないため）
・送るのは、要確認の理由が「整理番号が怪しい／名前・級班・年齢が名簿と合わない／期が読めない・期が近い選手と合わない」だけの行。
  R番号・車番・選手数など、行の画像だけでは確かめられない理由がある行は送らない
・機械の整理番号・登録番号が空の行は送らない（AIと照らし合わせられず、確定にできないため。お金のむだ）
・確定にするのは「機械とAIの整理番号・登録番号が一致」かつ「AIが読んだ名前が名簿の名前と一致」のときだけ
・確定にした後、同じ場・同じレースで整理番号が重なったら、その行はすべて要確認に戻す
・AIには画像だけを渡す（機械の答えも名簿も見せない：独立した2人目の読み手にするため）
・1行は1回だけ送る（通信の失敗だけ2回までやり直す）。1ページの待ちは30秒まで。過ぎたら人に回し、裏でのやり直しもやめる（送り中の1回だけは返事を待って料金を数える）
・1日の上限（円・回数）を超えたら、その日は送らない。使った量は台帳フォルダの AI使用量.json に残す
・一度読ませた行は覚えておき、同じ行を2回送らない（ページを読むたびに照合をやり直すため）。
  答えが返らなかった行（通信の失敗・時間切れ・上限）は覚えず、「送った行」にも数えない。次に照合するときにもう一度送る
  （前は答え「なし」のまま覚え、その行は二度と聞き直さずにずっと人に回っていた）
・ただし、同じPDFを読んでいる間は、答えが返らなかった問い合わせを覚えておき、次のページの照合では聞き直さない
  （AIがすぐ失敗する障害のとき、ページごとに待ちと料金の回数が増えないように。覚えるのは PDF1本の入れ物（PdfJob.ai_noans）なので、新しいPDFでは忘れる）
2026-10-10 開発の基準との照合で直したこと
・答えの控え ai_cache.json は一時ファイルに書いてから置き替える。壊れていて読めないときは「注意」を出して空の控えから始める（前は直接書き、読めないと例外）
・料金の単価と為替は設定.json から読む（既定の単価は、その単価を決めたモデルのときだけ使う）。単価が分からないモデルは1回ごとに見込みの額で数える
・起動のとき（setup）に、AI使用量.json が読めるか・料金の単価が分かるかを確かめ、問題を problems に残す（記録に出すのは見張りの起動）
・記録の区分（正常・注意）は、文の言葉でなく値（AiNote）で見張りに渡す
・run を段ごとに名前を付けた関数に分けた（文の順と結果は変えていない）
2026-10-17
・送り先が 402（前払いの残高切れ）で断ったら、その日の AI を1日の上限に入った扱いにし、その日はもう送らない（選手の行もレース番号も）。
  記録には、上限に入った理由・今日の使用・設定の上限・現場ですること・戻し方を、その日の最初の1回だけ出す（設定の上限に達したときも同じ形）。
  前は残高切れの後も PDF ごと・ページごとに送っては断られて待ち、記録_日付.txt には断られた理由が出ず、上限の文はページごとに出ていた
・止めている間も、次の紙（PDF）ごとに1回だけ試しに送り、通れば止めを解いて送りを再開する（残高を足せば、見張りの起動し直しも設定の書き換えも要らない）。
  断られたら止めたままにし、その紙では「残高切れのため送っていない」を1行出す。日付が変わったら試さずに送る"""

import os
import contextlib
from loguru import logger
from common.catch import catch, chained
import json
import time
import threading
import concurrent.futures
import collections
import hashlib
from judge.ai.parts import normalize_ai_text, _crop, _kind, _keep, machine_seiri, one_char_notes  # 共有の状態を持たない小道具（2026-10-09 parts.py へ移した）
from judge.ai.send import make as make_sender  # 送り先ごとに違う所（送り口。2026-10-19 send へ分けた）
from judge.ai.prompt import PROMPT, SCHEMA, RPROMPT, RSCHEMA  # AIへの指示文と答えの形（2026-10-09 prompt.py へ移した）
from judge.ai.usage import AiUsage, CAP_REASON, QUOTA_REASON  # 使用量と1日の上限（2026-10-10 usage.py へ分けた）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from common.job import PdfJob
    from data.roster import Roster
    from judge.ai.send import Sender

from judge.ai.settings import (
    DEFAULT_MODEL,
    DEFAULT_PRICE_IN_USD,
    DEFAULT_PRICE_OUT_USD,
    DEFAULT_YEN_PER_USD,
    PRICE_UNIT_TOKENS,
    RACE_PENDING_REASONS,
    CACHE_NAME,
    AiNote,
    _as_is,
    CONF_KEYS,
    STOP_EVS,
    AiSettings,
)  # 設定と料金の既定・記録の1行（2026-10-10 settings.py へ分けた。前と同じ名前で check.py から読める）
from judge.ai.rows import (
    _noans,
    _read_result,
    _load_cache,
    _save_cache,
    _race_pending,
    _apply_race_numbers,
    _row_targets,
    _mark_confirmed,
    _undo_duplicates,
    _write_result,
    _race_why,
    _limit_notes,
)  # 結果の CSV と控えの小道具（2026-10-10 rows.py へ分けた。前と同じ名前で check.py から読める）


__all__ = [
    'AiChecker',
    'DEFAULT_MODEL',
    'DEFAULT_PRICE_IN_USD',
    'DEFAULT_PRICE_OUT_USD',
    'DEFAULT_YEN_PER_USD',
    'PRICE_UNIT_TOKENS',
    'RACE_PENDING_REASONS',
    'CACHE_NAME',
    'AiNote',
    '_as_is',
    'CONF_KEYS',
    'AiSettings',
    '_noans',
    '_read_result',
    '_load_cache',
    '_save_cache',
    '_race_pending',
    '_apply_race_numbers',
    '_row_targets',
    '_mark_confirmed',
    '_undo_duplicates',
    '_write_result',
]


class AiChecker:
    """要確認の行だけを AI に読ませ、機械の読みと一致した行を確定にする。寿命：起動から終わりまで
    ・cfg：設定（AiSettings。モデル・待ち秒・同時に送る数・料金の単価など）
    ・roster：名簿（AIが読んだ名前を名簿の名前と照らす）
    ・usage：使用量と1日の上限（AiUsage）
    ・client：送り口（judge/ai/send の Sender。設定.json の「AIの送り先」で選ぶ。既定は Gemini）。
      AIを使わない設定・キーが無い・AI使用量.json が読めない・知らない送り先のときは None で、run は何もしない
    ・fails：送れなかった・答えが無かった問い合わせの種類と数（記録に出すため。2026-10-08。1回の確かめ（1ページ）ごとに数え直す）
    ・problems：起動のときに見つけた問題 (記録の種類 ev, 記録に出す文) の一覧。空なら問題なし。記録に出すのは見張りの起動（2026-10-10）"""

    def __init__(self, cfg: AiSettings, roster: 'Roster', client: 'Sender | None' = None) -> None:
        """設定・名簿・送り先を覚え、使用量（AI使用量.json）の部品と、空の送れなかった数・問題の一覧を作る。client が None なら送らない"""
        self.cfg = cfg
        self.roster = roster
        self.usage = AiUsage(cfg.usage_file, cfg.cap_yen, cfg.cap_count, cfg.est_yen)
        self.client = client
        self.fails: collections.Counter[str] = collections.Counter()
        self.fail_detail: dict[str, str] = {}
        self.problems: list[tuple[str, str]] = []
        self.token_price = cfg.token_yen()
        self.resumed = False  # 試しの1回が通って止めを解いた（記録に出したら戻す。2026-10-17）

    @classmethod
    def setup(cls, conf: 'dict[str, Any]', book_dir: str, key_file: str, roster: 'Roster') -> 'AiChecker':
        """見張りの起動時に1回呼ぶ。AIを使わない設定・送り先のキーが無いときは、送り先の無い（送らない）物を返す。
        AI使用量.json が読めないときも、AIを止めて（送り先の無い物を返して）読み取りは続け、problems に理由と対処を残す（2026-10-10）。
        設定のモデルの料金の単価が分からないときは、AIは使い、1回ごとに見込みの額で数え、problems に残す（2026-10-10）"""
        cfg = AiSettings.from_conf(conf, book_dir)
        key_file = cfg.pick_key_file(conf, key_file)  # 送り先ごとのキーのファイル（2026-10-19）
        checker = cls(cfg, roster)
        checker.problems += cfg.start_problems(key_file)  # 知らない送り先・キーが無い・キーの形が違う：AIを止めて読み取りは続ける（2026-10-19）
        if not cfg.use or not os.path.exists(key_file) or any(ev in STOP_EVS for ev, _ in checker.problems):
            return checker
        why = checker.usage.problem()
        if why is not None:
            checker.problems.append(
                (
                    'ai_usage_bad',
                    f'AIの使用量のファイルが読めないので、AIでの読み直しを止めた（読み取りは続ける。要確認の行はAIに送らず人に回す）。場所: {cfg.usage_file}。理由: {why}。'
                    '対処: ファイルを開いて中身を確かめ、直せないときは別の名前に変えてから見張りを起動し直す（その日の使用量は0から数え直す）',
                )
            )
            return checker
        if checker.token_price is None:
            checker.problems.append(
                (
                    'ai_price_unknown',
                    f'AIのモデル「{cfg.model}」の料金の単価が分からない（設定.json に「AIの単価_入力_100万トークン_ドル」「AIの単価_出力_100万トークン_ドル」が無い）。'
                    f'AIは使い、読み取りは続ける。料金は1回ごとに見込みの額（{cfg.est_yen:g}円）で数えるので、1日の上限の円は実際とずれることがある。'
                    '対処: 設定.json にそのモデルの単価（100万トークンあたりのドル）を2つとも書いて、見張りを起動し直す',
                )
            )
        checker.client = make_sender(cfg.sender, cfg.read_key(key_file), cfg.wait_sec)
        return checker

    @property
    def enabled(self) -> bool:
        """AIに送るか（送り先がある）"""
        return self.client is not None

    def ask(self, png: bytes, prompt: str | None = None, schema: 'dict[str, Any] | None' = None, stop: threading.Event | None = None) -> 'dict[str, Any] | None':
        """AIに読ませる。返り値：答え(dict) / None（読めない・通信の失敗・待つのをやめた）。
        stop：待つのをやめた合図（threading.Event）。合図の後は、やり直しも次の送りもしない（前は待つのをやめた後も裏で最大3回送り続け、料金が足された）"""
        prompt = prompt or PROMPT
        schema = schema or SCHEMA
        client = self.client
        if client is None:  # 送り口が無い（run の頭で戻るので、ふつうは来ない）
            return None
        for tries in range(self.cfg.tries):  # 通信の失敗だけやり直す（既定は3回送る＝2回までやり直す）
            if (stop is not None and stop.is_set()) or not self.usage.take():
                return None
            pause = self.cfg.retry_wait_sec
            with contextlib.ExitStack() as done:  # 2026-10-19 try/except をなくす（精髄 04 I15）。送りの失敗は catch で受け、数え方・やり直しの分かれ方は前と同じ。途中の見込みは with を出るときに外す
                done.callback(self.usage.release)
                caught: list[BaseException] = []
                with catch(Exception, caught.append):
                    r = client.send(self.cfg.model, png, prompt, schema)
                    if self.usage.stopped_today() is not None:  # 止めている間の試しの1回が通った：残高が戻ったので止めを解く（2026-10-17）
                        self.usage.resume()
                        self.resumed = True
                    # 使用量の無い答え（止められた答えなど）・単価が分からないモデル：料金は1回の見込み額で数える（2026-10-09・単価は 2026-10-10）
                    if r.tokens_in is None or r.tokens_out is None or self.token_price is None:
                        self.usage.add(回数=1, 円=self.usage.est_yen)
                    else:
                        pin, pout = self.token_price
                        self.usage.add(回数=1, 円=(r.tokens_in * pin + r.tokens_out * pout) * self.cfg.yen_per_usd)
                    if not r.text:  # 本文の無い答え：答えなしとして人に回す（送り直さない）
                        self.fails['答えが空'] += 1
                        self.fail_detail['答えが空'] = '本文の無い答え（使用量 ' + ('なし' if r.tokens_in is None else 'あり') + '）'
                        return None
                    return json.loads(r.text)
                with chained(e := caught[0]):  # 下で別の例外が起きても、道筋に送りの失敗をつなぐ
                    self.usage.add(回数=1)
                    if (k := _kind(e, client)) not in self.fail_detail:  # 確かめ（1ページ）ごと・種類ごとに最初の1件だけ、道筋を詳しい記録（DEBUG）に残す（2026-10-19）
                        logger.opt(exception=e).debug(f'AIへの送りが失敗した（{k}・{tries + 1}回目。理由は AI の記録の fail_detail に出る）: {type(e).__name__}: {str(e)[:200]}')
                    self.fails[k] += 1
                    self.fail_detail[k] = f'{type(e).__name__}: {str(e)[:200]}'
                    pause = max(pause, getattr(e, 'retry_after', 0.0))  # 送り先が待ち秒を示したら、それより短く送り直さない（Anthropic の 429。2026-10-19）
                    if client.quota_exhausted(e):  # 送り先がその日の分を使い切った：今日はもう送らない（同時に送っているほかの問い合わせも、次の take で止まる。2026-10-17）
                        self.usage.stop(QUOTA_REASON)
                        return None
                    if client.bad_request(e):  # 送り方の誤り：やり直しても同じ（記録に出す種類 _kind と同じ見分け方。2026-10-10）
                        return None
            if stop is not None:
                if stop.wait(pause):
                    return None  # 待っている間に、待つのをやめた合図が来た
            else:
                time.sleep(pause)
        return None

    def summary(self) -> str:
        """今日の使用量と、送れなかった問い合わせの種類（記録の行の末尾に付ける）"""
        _, u = self.usage.today()
        f = '・'.join(f'{k}{v}回' for k, v in sorted(self.fails.items()))
        # 記録の区分は AiNote の値で渡す（2026-10-10）。いつも付ける部分の文は前のまま（ふだんの記録の文を変えないため）
        return f'（今日の合計 {u["円"]:.1f}円・1日 {self.usage.cap_yen:g}円まで' + (f'・送れなかった問い合わせ {f}' if f else '') + '）'

    def _send(self, need: 'dict[str, bytes]', job: 'PdfJob', cache: 'dict[str, Any]', prompt: str | None, schema: 'dict[str, Any] | None') -> 'tuple[int, int, int, int]':
        """問い合わせをまとめて送る。(答えのあった数, 返事の来た数, 待ち時間切れの数, 送った数) を返す。
        残高切れで止めていて試しの1回が残っているときは、まず1つだけ送り、通ったら残りを送る。断られたら残りは送らない（2026-10-17）"""
        if self.usage.probing() and len(need) > 1:
            h = next(iter(need))
            got, ndone, nlate = self._send_now({h: need[h]}, job, cache, prompt, schema)
            if self.usage.stopped_today() is not None:
                return got, ndone, nlate, 1
            g2, d2, l2 = self._send_now({k: v for k, v in need.items() if k != h}, job, cache, prompt, schema)
            return got + g2, ndone + d2, nlate + l2, len(need)
        return (*self._send_now(need, job, cache, prompt, schema), len(need))

    def _send_now(self, need: 'dict[str, bytes]', job: 'PdfJob', cache: 'dict[str, Any]', prompt: str | None, schema: 'dict[str, Any] | None') -> 'tuple[int, int, int]':
        """問い合わせ（指紋 → 画像）をまとめて同時に送り、最長「待ち時間_秒」だけ待つ。答えは控えに入れ、答えの無かった物はこのPDFの間だけ覚える。"""
        ex = concurrent.futures.ThreadPoolExecutor(self.cfg.concurrency)
        stop = threading.Event()
        futs = {ex.submit(self.ask, png, prompt, schema, stop): h for h, png in need.items()}
        done, late = concurrent.futures.wait(futs, timeout=self.cfg.wait_sec)
        stop.set()  # 待つのをやめた：裏で送っている問い合わせに、やり直しをさせない
        got = _keep(cache, futs, done)
        _noans(job, futs, done)
        ex.shutdown(wait=False, cancel_futures=True)
        self.usage.add(送った行=got)
        return got, len(done), len(late)

    def _ask_race_numbers(self, pend: 'dict[tuple[str, str, str], list[Any]]', job: 'PdfJob', cache: 'dict[str, Any]') -> 'tuple[dict[tuple[str, str, str], bytes | None], dict[str, str]]':
        """レース番号の部分を切り抜き、控えに無い物をAIにまとめて同時に送る。((元ファイル, ページ, R) → 切り抜きの PNG, 問い合わせの指紋 → AIの答えが無いときの記録の言葉) を返す
        （答えが無いときの言葉は 2026-10-17：上限で送らなかった（どの上限か）／このPDFで前に答えが無かった／待ち時間切れ／送れなかった種類、を問い合わせごとに分ける。前は「AIなし」だけだった）
        （2026-10-06：手がかり1つのページもAIで確かめるようになり、別々のFAXを混ぜてスキャンしたPDFでは問い合わせが何ページ分も出る。
        1ページずつ順に待つと「ページ数×数秒」待つため。待ちは行の確かめと同じく最長「待ち時間_秒」）"""
        rpng = {k: _crop(v[0], job.images, 'rbox') for k, v in pend.items()}
        asked = {'R:' + hashlib.sha1(p_).hexdigest(): p_ for p_ in rpng.values() if p_ is not None}
        why = {h: 'AIが答えなかった（このPDFで前に答えが無かった）' for h in asked if h not in cache and h in job.ai_noans}
        rneed = {h: p_ for h, p_ in asked.items() if h not in cache and h not in job.ai_noans}
        if rneed and not self.usage.over():
            self._send(rneed, job, cache, RPROMPT, RSCHEMA)
            kinds = '・'.join(sorted(self.fails)) or '答えが空'
            # 返事が来て答えが無かった物は ai_noans に入る。どちらにも無い物は、待ち時間のうちに返事が来なかった物（次の照合でもう一度送る）
            why.update(_race_why(rneed, cache, job, kinds, self.usage.stopped_today(), self.cfg.wait_sec))
        elif rneed:
            why.update({h: f'AIに送らなかった（1日の上限：{self.usage.stopped_today() or CAP_REASON}）' for h in rneed})
        return rpng, why

    def _ask_rows(self, todo: 'dict[int, tuple[str, bytes]]', job: 'PdfJob', cache: 'dict[str, Any]', cf: str, log: 'Callable[[str], None]') -> 'dict[str, bytes]':
        """条件に合う行のうち、控えに無く、このPDFで前に答えが無かったのでもない行をAIに送り、送った結果を記録に出す。送ろうとした行（指紋 → 画像）を返す"""
        need = {h: png for h, png in todo.values() if h not in cache and h not in job.ai_noans}
        skip = len({h for h, _ in todo.values() if h not in cache and h in job.ai_noans})  # このPDFで前に答えが無かったので、聞き直さない行
        if need and not self.usage.over():
            t0 = time.time()
            got, ndone, nlate, sent = self._send(need, job, cache, None, None)
            noans = ndone - got  # 返事は来たが答えが無い（通信の失敗・上限）
            log(
                AiNote(
                    f'  AIに{sent}行を送った {time.time() - t0:.1f}秒'
                    + (f'（試しの1回が残高切れで断られたので、ほかの{len(need) - sent}行は送らず人に回す）' if sent < len(need) else '')
                    + (f'（{nlate}行は{self.cfg.wait_sec:g}秒で返事がなく人に回す）' if nlate else '')
                    + (f'（{noans}行は答えが無く人に回す）' if noans else '')
                    + (f'（このPDFで前に答えが無かった{skip}行は聞き直さず人に回す）' if skip else '')
                    + self.summary(),
                    '注意' if nlate or noans or skip or self.fails else '正常',
                )
            )
            _save_cache(cf, cache)
        elif need:
            pass  # 上限で送らない：記録は run の最後の limit_note で1日1回だけ出す（2026-10-17。前はページごとに「上限に達しているため送らない」を出した）
        elif skip:
            log(AiNote(f'  このPDFで前に答えが無かった{skip}行は、AIに聞き直さず人に回す' + self.summary(), '注意'))
        return need

    def _match_rows(self, rows: 'list[dict[str, Any]]', todo: 'dict[int, tuple[str, bytes]]', cache: 'dict[str, Any]') -> 'list[int]':
        """AIの答えを機械の読みと名簿に照らし、確定にしてよい行の番号を返す（枠の読み直しの番号と一致した行は、整理番号をその番号にする）"""
        hit = []
        for i, (h, _) in todo.items():
            a = cache.get(h)
            r = rows[i]
            if not a:
                continue
            se, reg = normalize_ai_text(a.get('整理番号')), normalize_ai_text(a.get('登録番号'))
            # 機械の候補（judge/ai/parts.py の machine_seiri。整理番号のマスタで照らせた行は表の番号だけ）。AIがどれかと一致したときだけ
            mach = machine_seiri(r)
            if se in mach and reg == r['登録番号'] and normalize_ai_text(a.get('姓名')) == normalize_ai_text(self.roster.names.get(int(reg), '#')):
                if se != r['整理番号']:
                    r['整理番号'] = se
                    r['_long'] = True
                hit.append(i)
        return hit

    def run(self, csv_path: str, cache_dir: str, job: 'PdfJob', log: 'Callable[[str], None]' = logger.info) -> int:
        """結果のCSV（照合の入口 Judge の出力）を読み、条件に合う要確認の行をAIで確かめて、確定にした行とレース番号を書き戻す。
        返り値：確定にした行の数。確定にした行が無くても、レース番号を書き換えた（決めた・空けた）ときは1、何も書き換えていなければ0
        （呼んだ側は、0でなければ結果のCSVを読み直す。2026-10-10 開発の基準との照合で、説明を動きに合わせた）。
        job：PDF1本の入れ物（行の画像・答えが返らなかった問い合わせ）。log：記録の出し先（AiNote を渡す。区分は AiNote の値）"""
        if self.client is None:
            return 0
        self.fails.clear()  # 送れなかった問い合わせは、1回の確かめ（1ページ）ごとに数え直す
        self.fail_detail.clear()
        if self.usage.stopped_today() == QUOTA_REASON and not job.ai_probed:  # 残高切れで止めている間も、紙ごとに1回だけ試しに送る（2026-10-17）
            job.ai_probed = True
            self.usage.allow_probe()
        rows, cols, boxes = _read_result(csv_path)
        cf = os.path.join(cache_dir, CACHE_NAME)
        cache = _load_cache(cf, log)
        # 縦書きのレース番号（「⑫」だけが手がかり）：番号の部分をAIにも読ませ、機械と一致したときだけ使う。一致しなければ要確認のまま
        pend = _race_pending(rows, boxes)
        rpng, why_none = self._ask_race_numbers(pend, job, cache)
        changed = _apply_race_numbers(rows, pend, rpng, cache, log, job, why_none)
        if pend:
            _save_cache(cf, cache)
        todo = _row_targets(rows, boxes, job)
        need = self._ask_rows(todo, job, cache, cf, log)
        hit = self._match_rows(rows, todo, cache)
        for note in one_char_notes(rows, todo, cache, hit, self.roster.names):  # 2026-10-28 名前だけ名簿と1字違いで確定にしなかった行を記録に出す
            log(AiNote(note, '注意'))
        _mark_confirmed(rows, hit, self.roster.active)
        back, n = _undo_duplicates(rows, hit)
        if hit or changed:
            _write_result(csv_path, cols, rows)
        if hit and need:
            self.usage.add(確定にした行=n)
        if back:
            log(AiNote(f'  AIで確定にした後、整理番号が重なったため{back}行を要確認に戻した', '注意'))
        for note in _limit_notes(self.usage, job, bool(need) or any(w.startswith('AIに送らなかった') for w in why_none.values()), self.resumed):
            log(note)  # 送りを再開した・上限に入った（その日の最初の1回）・残高切れで送っていない（紙ごとに1行）。2026-10-17
        self.resumed = False
        return n or (1 if changed else 0)
