"""AIの確かめの小道具：結果の CSV と行の箱を読む・答えの控え（ai_cache.json）の読み書き・R番号の確かめ待ちの行・確定の印と重なりの戻し・結果の書き戻し。
2026-10-10 開発の基準との照合で judge/ai/check.py から分けた（行数の決まり 350行を超えたため。中身は変えていない）。どれも共有の状態を持たない"""

import os
import json
import csv
import hashlib
from loguru import logger
from common.catch import catch
from judge.ai.parts import normalize_ai_text, _crop, _eligible, _settle_race_row  # 共有の状態を持たない小道具（2026-10-09 parts.py へ移した。_settle_race_row は 2026-10-22）
from common.fileio import write_then_replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from concurrent.futures import Future
    from typing import Any
    from common.job import PdfJob

from judge.ai.settings import RACE_PENDING_REASONS, RACE_WAIT_RNONE, RACE_AI_NG, CACHE_NAME, AiNote  # noqa: F401

RACE_AI_MS_NG = 'R番号がAIと予定表で食い違う(AI'  # 2026-10-26 AI の答えが予定表の R と違うときの理由の頭（R を空けて人へ）
from match.page_race import RACE_WAIT_SPLIT  # 確認待ち(割れ)の理由（2026-10-22）
from judge.ai.race_split import _apply_split  # 手がかりが割れたページに AI の答えを当てる決め方（2026-10-22 race_split.py へ分けた）
from judge.ai.usage import QUOTA_REASON

if TYPE_CHECKING:
    from judge.ai.usage import AiUsage


def _noans(job: 'PdfJob', futs: 'dict[Future[dict[str, Any] | None], str]', done: 'Iterable[Future[dict[str, Any] | None]]') -> None:
    """返事は来たが答えが無かった問い合わせを、このPDFの間だけ覚える"""
    for f in done:
        if f.result() is None:
            job.ai_noans.add(futs[f])


def _race_why(rneed: 'dict[str, bytes]', cache: 'dict[str, Any]', job: 'PdfJob', kinds: str, stopped: str | None, wait_sec: float) -> 'dict[str, str]':
    """送ったレース番号の問い合わせのうち、答えの無かった物の記録の言葉（指紋 → 言葉）。返事が来て答えが無い（ai_noans）→ 送れなかった種類、
    残高切れの試しが断られて送らなかった → どの上限か、どちらでもない → 待ち時間切れ（次の照合でもう一度送る）。2026-10-17"""
    return {
        h: f'AIが答えなかった（{kinds}）' if h in job.ai_noans else (f'AIに送らなかった（1日の上限：{stopped}）' if stopped else f'AIが答えなかった（{wait_sec:g}秒の待ち時間切れ）')
        for h in rneed
        if h not in cache
    }


def _limit_notes(usage: 'AiUsage', job: 'PdfJob', unsent: bool, resumed: bool) -> 'list[AiNote]':
    """上限と残高切れの記録の行（2026-10-17）。送りを再開した（正常）・上限に入った（その日の最初の1回）・残高切れで止めている間に
    この紙の要確認の行を送れなかった（紙ごとに1行。上限に入った行を出した紙では出さない）"""
    notes = [AiNote('  AIの送り先がまた答えるようになった（残高が戻った）ので、止めていたAIへの送りを再開した', '正常')] if resumed else []
    note = usage.limit_note() if usage.over() else None
    if note or job.ai_stop_noted or not unsent or usage.stopped_today() != QUOTA_REASON:
        job.ai_stop_noted = job.ai_stop_noted or bool(note)
        return notes + ([AiNote('  ' + note, '注意')] if note else [])
    job.ai_stop_noted = True
    text = '  AIの残高切れのため、この紙ではAIに送っていない（紙ごとに1回だけ試しに送り、断られた）。要確認の行は人に回る。'
    return notes + [AiNote(text + '残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）', '注意')]


def _read_result(csv_path: str) -> 'tuple[list[dict[str, Any]], list[str], dict[Any, dict[str, Any]]]':
    """結果のCSVの行・列の並び・行の場所（.rows.json。行の番号 → 画像と箱）を読む"""
    rows = list(csv.DictReader(open(csv_path, encoding='utf-8-sig')))
    cols = list(rows[0].keys()) if rows else []
    boxes = {b['行']: b for b in json.load(open(csv_path + '.rows.json'))} if os.path.exists(csv_path + '.rows.json') else {}
    return rows, cols, boxes


def _load_cache(cf: str, log: 'Callable[[str], None]') -> 'dict[str, Any]':
    """AIの答えの控え（ai_cache.json）を読む。無ければ空。壊れていて読めないときは「注意」を出して空の控えから始める
    （2026-10-10 開発の基準との照合で直した。前は読めないと例外になり、PDF1本ごと読み取りに失敗した）"""
    if not os.path.exists(cf):
        return {}
    # 2026-10-19 try/except をなくす（精髄 04 I15）。読めない（OSError・ValueError）は catch（logger.catch）で受け、辞書でない中身は先に形で分ける（理由の文は前と同じ）
    caught: list[BaseException] = []
    cache: 'Any' = None
    with catch((OSError, ValueError), caught.append):
        with open(cf, encoding='utf-8') as f:
            cache = json.load(f)
    why = f'{type(caught[0]).__name__}: {caught[0]}' if caught else '' if isinstance(cache, dict) else 'ValueError: 中身の形が違う（問い合わせの指紋 → 答えの辞書でない）'
    if caught:  # 「注意」（下）に場所・理由・続け方・対処を出す。道筋は詳しい記録（DEBUG）に残す（2026-10-19）
        logger.opt(exception=caught[0]).debug(f'AIの答えの控えが読めない（空の控えから続ける）: {cf}。理由: {why}')
    if why:
        log(
            AiNote(
                f'  AIの答えの控えが読めないので、空の控えから始める（読み取りは続ける。前にAIに聞いた行も、もう一度送ることがある）。'
                f'場所: {cf}。理由: {why}。対処: 続くときは、作業フォルダのディスクの空きと、ほかの道具がこのファイルを書き換えていないかを確かめる',
                '注意',
                'ai_cache_bad',
            )
        )
        return {}
    return {k: v for k, v in cache.items() if v is not None}  # 前の作りで覚えた「答えなし」は、覚えていない扱いにしてもう一度送る


def _save_cache(cf: str, cache: 'dict[str, Any]') -> None:
    """AIの答えの控えを書く（一時ファイルに書いてから置き替える。2026-10-10 開発の基準との照合で直した。前は直接書き、途中で止まると壊れた控えが残った）"""
    with write_then_replace(cf) as tmp, open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False)


def _race_pending(rows: 'list[dict[str, Any]]', boxes: 'dict[Any, dict[str, Any]]') -> 'dict[tuple[str, str, str], list[Any]]':
    """レース番号をAIにも読ませるページを集める。(元ファイル, ページ, R) → [行の場所, 行の番号の一覧, 理由]"""
    pend = {}
    for i, r in enumerate(rows):
        b = boxes.get(i)
        rf_ = next((x for x in RACE_PENDING_REASONS if x in (r.get('理由') or '')), None)
        # 後ろのページの並びで決まることが多いので、最後のページを読むまで聞かない（きれいな紙の1枚5秒を守る。2026-10-16。割れも同じ 2026-10-22）
        if rf_ in (RACE_WAIT_RNONE, RACE_WAIT_SPLIT) and r.get('状態') != '完了':
            continue
        if rf_ and b and b.get('rbox'):
            pend.setdefault((r['元ファイル'], r['ページ'], r['R']), [b, [], rf_])[1].append(i)
    return pend


def _apply_race_numbers(
    rows: 'list[dict[str, Any]]',
    pend: 'dict[tuple[str, str, str], list[Any]]',
    rpng: 'dict[tuple[str, str, str], bytes | None]',
    cache: 'dict[str, Any]',
    log: 'Callable[[str], None]',
    job: 'PdfJob',
    why_none: 'dict[str, str]',
) -> bool:
    """AIのレース番号の答えを、機械の読みと照らして行に書く（一致すれば決め、食い違えばレース番号を空けて人に回す）。行を書き換えたかを返す。
    記録の行は、このPDFで1ページに1回だけ出し、中身が変わったときだけもう1回出す（job.race_logged。照合は1ページ読むごとに全ページをやり直すので、
    前は前のページの分も毎回出た。待ち時間切れの後に答えが来て決まった・並びで機械の読みが変わったときは、記録と結果が食い違わないように出し直す）。
    why_none：問い合わせの指紋 → AIの答えが無いときの言葉（上限で送らなかった／答えなかった（理由））。決まらないときは「決められない」と書く（2026-10-17。前は「AIなし」「食い違い」）"""
    changed = False
    base_ = [dict(r) for r in rows]  # 2026-10-22 割れの並びの確かめ（_split_order）は、この段で先に決まったページを使わない（並べる順で答えを変えない）
    for (f_, pg_, R_), (b, ix, RF) in pend.items():
        png = rpng[(f_, pg_, R_)]
        if png is None:
            continue
        if RF == RACE_WAIT_SPLIT:  # 2026-10-22 手がかりが割れたページは別の決まり（judge/ai/race_split.py）。今の4つの確認待ちの比べ方は、この下のまま
            changed = _apply_split(rows, base_, (f_, pg_), (b, ix, RF), png, cache, log, job, why_none) or changed
            continue
        h = 'R:' + hashlib.sha1(png).hexdigest()
        a = cache.get(h)
        av = normalize_ai_text(a.get('数字')).lstrip('0') if a else ''
        alt = (b.get('ralt') or '').lstrip('0')
        # 機械の読み（R）か、機械の広げた読み直し（alt）のどちらかとAIが一致したときだけ使う
        use = R_.lstrip('0') if av and av == R_.lstrip('0') else (av if av and alt and av == alt else '')
        ms_ = (b.get('ms') or '').lstrip('0')  # 予定表の R（紙の発走時刻で引けたページだけ。judge/schedule_check.py。2026-10-26）
        if use and ms_ and use != ms_:  # AI の後も予定表と照らす：食い違えば決めずに人へ（処理→予定表→AI→予定表→人の順）
            changed = True
            for i in ix:
                r = rows[i]
                r['理由'] = ';'.join([x for x in r['理由'].split(';') if x and x != RF] + [f'{RACE_AI_MS_NG}{use}/予定表{ms_})'])
                r['R'] = ''
            use = ''
        elif not use:  # 食い違い：レース番号の欄を空にして人に回す（間違った番号を残さない）
            changed = True
            for i in ix:
                r = rows[i]
                r['理由'] = ';'.join([x for x in r['理由'].split(';') if x and x != RF] + [f'{RACE_AI_NG}{R_}/{av or "読めない"})'])
                r['R'] = ''
        if use:
            changed = True
            for i in ix:
                r = rows[i]
                rs = [x for x in r['理由'].split(';') if x and x != RF]
                r['R'] = use
                head_ = '縦書きの' if '縦書き' in RF else 'Rの字が読めず、' if RF == RACE_WAIT_RNONE else ''
                r['R番号の決め方'] = head_ + ('レース番号を機械とAIが一致' if use == R_.lstrip('0') else 'レース番号を広げた読み直しとAIが一致')
                _settle_race_row(r, rs)
        ai_ = f'AI{av}' if av else (why_none.get(h, 'AIが答えなかった') if a is None else 'AIは数字を読めなかった')
        text = f'  レース番号の確認 {pg_} 機械{R_}R・広げた読み直し{alt or "なし"}・{ai_} → ' + (f'{use}Rに決定' if use else '決められない（レース番号を空けて要確認）')
        if job.race_logged.get((f_, pg_)) == text:
            continue
        job.race_logged[(f_, pg_)] = text
        log(AiNote(text, '正常' if use else '注意'))
    return changed


def _row_targets(rows: 'list[dict[str, Any]]', boxes: 'dict[Any, dict[str, Any]]', job: 'PdfJob') -> 'dict[int, tuple[str, bytes]]':
    """AIに送る条件に合う行を集める。行の番号 → (切り抜きの指紋, 切り抜きの PNG)"""
    todo = {}
    for i, r in enumerate(rows):
        if not _eligible(r):
            continue
        if (boxes.get(i) or {}).get('md'):  # 整理番号のマスタで照らせた行：表の番号を覚える（AI の答えはこの番号でしか確定にしない。2026-10-22）
            r['_md'] = boxes[i]['md']
        png = _crop(boxes.get(i), job.images)
        if png is None:
            continue
        todo[i] = (hashlib.sha1(png).hexdigest(), png)
    return todo


def _mark_confirmed(rows: 'list[dict[str, Any]]', hit: 'list[int]', active: 'dict[int, dict[str, Any]]') -> None:
    """機械とAIが一致した行を確定にする。active：名簿（登録番号 → name・ki など。期の欄を名簿の値で出すのに使う）"""
    for i in hit:
        r = rows[i]
        # 2026-10-24 AIの名前が名簿と合った行なので、期の欄は名簿の値で出す（照合の後半 judge/verdict.py で確定にした行と同じ。期を読み違えたまま確定で出さない）
        ki = (active.get(int(r['登録番号'])) or {}).get('ki') if str(r.get('登録番号', '')).isdigit() else None
        if ki:
            r['期'] = str(ki)
        r['判定'] = '確定'
        r['入力に使う番号'] = '整理番号'
        r['整理番号の決め方'] = '枠の読み直しとAIが一致' if r.pop('_long', False) else '機械とAIが一致'
        r['裏付け'] = ','.join([x for x in (r.get('裏付け') or '').split(',') if x] + ['AI一致'])
        r['理由'] = ''


def _undo_duplicates(rows: 'list[dict[str, Any]]', hit: 'list[int]') -> 'tuple[int, int]':
    """確定にした後の重なりの検査：同じ場・レースで整理番号が重なる確定行は、すべて要確認に戻す。(戻した行の数, 確定にした数) を返す"""
    grp = {}
    for i, r in enumerate(rows):
        if r.get('判定', '').startswith('確定') and r.get('整理番号'):
            # 2026-10-25 日目は組に使わない（照合の後半 judge/verdict.py の重なりと同じ。日目は読めないページがあり、
            # 防府の「1日目」を読むようにすると、同じPDFで日目の読めたページと読めないページの重なりを見落とすため）
            grp.setdefault((r.get('場'), r.get('R'), r['整理番号']), []).append(i)
    back = 0
    for k, ix in grp.items():
        if len(ix) > 1 and any(i in hit for i in ix):
            for i in ix:
                r = rows[i]
                r['判定'] = '要確認'
                r['入力に使う番号'] = ''
                r['理由'] = (r.get('理由', '') + ';AI確定後に整理番号が重なった').strip(';')
                back += 1
    n = len(hit) - sum(1 for k, ix in grp.items() if len(ix) > 1 for i in ix if i in hit)
    return back, n


def _write_result(csv_path: str, cols: 'list[str]', rows: 'list[dict[str, Any]]') -> None:
    """書き換えた行で結果のCSVを書き直す（一時ファイルに書いてから置き替える）"""
    with write_then_replace(csv_path, '.ai.tmp') as tmp, open(tmp, 'w', encoding='utf-8-sig', newline='') as fo:
        w = csv.DictWriter(fo, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
