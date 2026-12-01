"""照合の後半1の後：R番号の確かめ待ちのページを、紙の発走時刻で予定表（data/schedule.py）と照らす（2026-10-26）。
R番号は「処理（並び・発走時刻の並び）→ 予定表 → AI → 予定表 → 人」の順で決める。この段は処理（judge/file_race.py）で決まらなかったページだけを見る。
・予定表で、紙の場・紙の日付・紙の発走時刻に当たるレースが1つだけで、その車立てがページの選手の数と同じなら、そのレースの R を「予定表の R」とする
・予定表の R が機械の R の読み（確かめ待ちの R。R が空のページは弱い手がかりの読み）と同じなら、R を決める（決め方「予定表の発走時刻と合う」）。
  紙の R の欄と発走時刻の欄は紙の別の所の2つの手がかりなので、機械の読み1つだけで決めることにはならない
・食い違う・予定表に無い・2つ以上に当たる・車立てが合わない・場か日付か発走時刻が読めないページは、何も変えない（今と同じく AI の確かめへ）。
  どのページも、決めた・食い違った・確かめなかった（訳）を記録に1行出す（黙って飛ばさない）。予定表のファイルが無い・読めないときは、起動の1行で知らせ、ページごとには書かない
・1〜12 の外の読みと字のかたまりの読みが分かれたページと、頭の1の組に割れたページは、ここでは決めず _ms だけを書く（2026-10-31）
・予定表の R が引けたページは、行に _ms（予定表の R）を書く。AI の答えが予定表の R と食い違えば人へ回す（judge/ai/rows.py）
・何日目は使わない（紙の「何日目」は空のページが多い）。予定表の側で レースの日＝初日＋何日目−1 を作り、紙の日付で引く"""

import datetime
from typing import TYPE_CHECKING
from loguru import logger
from judge.file_race import PEND
from judge.race_group import group_pages
from judge.mediation_check import paper_day
from common.text import RACE_MAX
from match.page_race import RACE_WAIT_SPLIT
from match.race_cands import head1_drop

if TYPE_CHECKING:
    from typing import Any
    from data.schedule import Schedule

SCHEDULE_HOW = '予定表の発走時刻と合う'  # この段で決めた行の R番号の決め方
WEAK_WHY = 'R番号が読めない'  # 弱い手がかりだけで R が空のページの理由（match/page_race.py の _date_and_flags）
NO_TIME_WHY = 'その発走時刻のレースが予定表に無い'  # data/schedule.py の race_at の答え
MS_NO_TIME = '無し'  # 行の _ms に書く印：その日の予定表に紙の発走時刻のレースが無い（judge/ai/race_split.py は決めない）
MS_NEAR_LOW = '低い番号と1字違い'  # 行の _ms に書く印：紙の発走時刻が同じ日の低い番号のレースの時刻と1字違い（judge/ai/race_split.py は決めない。2026-10-31）


def _page_date(rows: 'list[dict[str, Any]]', r: 'dict[str, Any]') -> str:
    """行 r のページの紙の日付。空なら、同じPDF・同じ場のほかのページの日付が1つだけのとき、その日付（judge/mediation_check.py と同じ決め方）"""
    if r.get('日付'):
        return r['日付']
    ds = {x['日付'] for x in rows if x['元ファイル'] == r['元ファイル'] and x['場'] == r['場'] and x.get('日付')}
    return ds.pop() if len(ds) == 1 else ''


def _out_of_range_split(r0: 'dict[str, Any]', why: str) -> bool:
    """1〜12 の外の読みと字のかたまりの読みが分かれた確かめ待ちのページか（割れの2つ目の候補が 1〜12 の外）"""
    sp = r0.get('_split') or []
    return RACE_WAIT_SPLIT in why and len(sp) >= 2 and not (sp[1].isdigit() and 1 <= int(sp[1]) <= RACE_MAX)


def _head1_split(r0: 'dict[str, Any]', why: str) -> bool:
    """頭の1の組（1 と 11、2 と 12）に割れた確かめ待ちのページか（2026-10-31 弥彦 11/1 11R）"""
    sp = r0.get('_split') or []
    return RACE_WAIT_SPLIT in why and len(sp) >= 2 and head1_drop(sp[0], sp[1])


def _near_low_time(sched: 'Schedule', code: str, day: datetime.date, st: int, low: str) -> bool:
    """紙の発走時刻 st が、同じ場・同じ日の低い番号のレースの時刻と4桁（時2桁・分2桁）で1字だけ違うか（2026-10-31）。
    紙 1R・2R の時刻を 1字読み違えて 11R・12R の時刻に当たる形を止める。機械と AI が高い番号に誤っても、ここで人へ回る"""
    now = f'{st // 60:02d}{st % 60:02d}'
    return any(sum(a != b for a, b in zip(now, f'{m // 60:02d}{m % 60:02d}')) == 1 for m in sched.minutes_of(code, day, int(low)))


def _hm(st: int) -> str:
    """0時からの分を「H時MM分」にする"""
    return f'{st // 60}時{st % 60:02d}分'


def _clash(rows: 'list[dict[str, Any]]', pages: 'dict[tuple[str, str], list[dict[str, Any]]]', cand: 'dict[tuple[str, str], tuple[str, str]]', f: str, pg: str, ms: str) -> str:
    """予定表で決めようとするページ（R＝ms）が、同じ送り（同じファイル・場・送り元の番号）のほかのページと合わない訳。合えば空。
    ほかのページ：確かめ待ちでなく R の決まったページと、予定表で決めようとするほかのページ。
    R が同じページがある／すぐ前・すぐ後の R の決まったページがあるのに、どちらとも R の差がページの差とぴったり合わない（前後のどちらも無い送りは照らさない）。
    R の読み違いと発走時刻の読み違いが、同じ別のレースにそろう形を止める（崩した紙の乱数5,000通りで、この照らしの無い版 f97aa94 は後だけの誤確定が Rなしの印なし8・あり4 ページ。2026-10-26）"""
    r0 = pages[(f, pg)][0]
    order = group_pages(rows, f, r0['場'], r0.get('送り元FAX', ''))
    known: dict[str, int] = {}
    for q in order:
        if q == pg:
            continue
        if (f, q) in cand:
            known[q] = int(cand[(f, q)][0])
            continue
        qs = pages.get((f, q), [])
        if qs and len({x['R'] for x in qs}) == 1 and qs[0]['R'] and not any(y in (qs[0].get('理由') or '') for y in PEND):
            known[q] = int(qs[0]['R'])
    v = int(ms)
    same = [q for q, x in known.items() if x == v]
    if same:
        return f'同じ FAX の {same[0]} も{v}R'
    i = order.index(pg) if pg in order else -1
    prev_ = [q for q in order[:i] if q in known][-1:]
    next_ = [q for q in order[i + 1 :] if q in known][:1]
    # すぐ前・すぐ後の R の決まったページのどちらかと、R の差がページの差とぴったり合うこと（前後に R の決まったページが無い送りは、この照らしをしない）
    ok_ = any(known[q] - v == order.index(q) - i for q in prev_ + next_)
    if (prev_ or next_) and not ok_:
        near = '・'.join(f'{q} {known[q]}R' for q in prev_ + next_)
        return f'同じ FAX のすぐ前・すぐ後の R の決まったページ（{near}）と続き番号にならない'
    return ''


def run(rows: 'list[dict[str, Any]]', sched: 'Schedule', codes: 'dict[str, str]', today: datetime.date | None = None) -> 'tuple[dict[str, int], dict[tuple[str, str], tuple[str, str]]]':
    """確かめ待ちのページを予定表と照らし、合えば R を決める。(数, ページごとの記録) を返す。
    数：照らしたページ・決めたページ・決めた人数・食い違ったページ・確かめなかったページ。
    ページごとの記録：(元ファイル, ページ) → (区分, 現場の人が読む文)。見張りが紙1本の終わりに出す（watch/mediation_log.py の schedule_pages）"""
    n = dict(照らしたページ=0, 決めたページ=0, 決めた人数=0, 食い違ったページ=0, 確かめなかったページ=0, 並びと合わないページ=0)
    cand: dict[tuple[str, str], tuple[str, str]] = {}  # 予定表と機械の読みが同じページ → (R, 予定表の場所の文)。同じ送りの並びと照らしてから決める
    notes: dict[tuple[str, str], tuple[str, str]] = {}
    if sched.state != 'loaded':
        return n, notes  # 予定表が無い・読めないときは、起動の1行（watch/mediation_log.py の schedule_loaded）で知らせ、ページごとには書かない（2026-10-26）
    today = today or datetime.date.today()
    pages: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in rows:
        pages.setdefault((r['元ファイル'], r['ページ']), []).append(r)
    for (f, pg), rs in pages.items():
        r0 = rs[0]
        why = r0.get('理由') or ''
        wait = bool(r0['R']) and any(x in why for x in PEND)
        weak = not r0['R'] and bool(r0.get('_weakR')) and WEAK_WHY in why
        if not r0['R'] and not r0.get('_weakR') and WEAK_WHY in why:
            # 2026-10-31 機械の読みが無いページは照らさない（発走時刻の読み1つだけで決めないため）。黙って飛ばさず記録に出す。件数の n は今までどおり数えない
            notes[(f, pg)] = ('注意', f'{pg}：紙の見出しの番号を機械が読めていないので、DB の予定表と照らさなかった（発走時刻だけでは決めない）。AI にも聞かない。紙の見出しの何Rを見て打つ')
        head1 = _head1_split(r0, why)  # 2026-10-31 頭の1の組：機械の読みは高い番号で比べる
        out_split = _out_of_range_split(r0, why) or head1  # 2026-10-31 R は決めず、AI の答えと比べる予定表の R だけを控える
        if not (wait or weak or out_split) or len({x['R'] for x in rs}) != 1:
            continue
        n['照らしたページ'] += 0 if out_split else 1  # 決めないページは数えない
        read = (r0['_split'][1 if head1 else 0] if out_split else r0['R'] if wait else r0['_weakR']).lstrip('0')
        ds = _page_date(rows, r0)
        day = paper_day(ds, today)
        code = codes.get(r0.get('場') or '', '')
        st = r0.get('_stime')
        hit, skip = None, ''
        if not code:
            skip = '場名が読めない（または開催場マスタに場コードが無い）'
        elif day is None:
            skip = '紙の日付が読めない'
        elif st is None:
            skip = '紙の発走時刻が読めない'
        else:
            hit, skip = sched.race_at(code, day, st)
            if hit is not None and hit[2] != len(rs):
                skip, hit = f'予定表の車立て{hit[2]}車とページの選手{len(rs)}人が合わない', None
        if hit is None:
            n['確かめなかったページ'] += 0 if out_split else 1
            if out_split and skip == NO_TIME_WHY:  # 2026-10-31 その日の予定表があるのに紙の時刻のレースが無い：時刻の読み違いか予定表の古さなので、この形のページは決めない
                for x in rs:
                    x['_ms'] = MS_NO_TIME
                notes[(f, pg)] = ('注意', f'{pg}（紙の見出しの読み{read}R）：{skip}。発走時刻の読み違いか予定表の古さなので、AI の答えが何でも決めず人へ。紙の見出しの何Rを見て打つ')
                continue
            notes[(f, pg)] = ('正常', f'{pg}（紙の見出しの読み{read}R）：DB の予定表で確かめられなかった（{skip}）。AI に確かめさせる')
            continue
        ms = str(hit[0])
        if head1 and st is not None and day is not None and _near_low_time(sched, code, day, st, r0['_split'][0]):  # 2026-10-31 紙の時刻が低い番号の時刻と1字違いなら決めない
            for x in rs:
                x['_ms'] = MS_NEAR_LOW
            near = f'紙の発走時刻{_hm(st)}は DB の予定表の{r0["_split"][0]}Rの時刻と1字違いなので、読み違いの恐れがあり決めず人へ'
            notes[(f, pg)] = ('注意', f'{pg}（紙の見出しの読み{read}R）：{near}。紙の見出しの何Rを見て打つ')
            continue
        for x in rs:
            x['_ms'] = ms
        at = f'{r0.get("場")} {ds} 発走{_hm(st) if st is not None else ""}'  # st は引けたときは必ずある（上の elif で確かめた）
        if out_split:
            notes[(f, pg)] = ('正常', f'{pg}：紙の見出しの読み{read}R、紙の発走時刻（{at}）は DB の予定表では{ms}R。ここでは決めず、AI の答えと比べる')
            continue
        if read != ms:
            n['食い違ったページ'] += 1
            notes[(f, pg)] = ('注意', f'{pg}：紙の発走時刻（{at}）は DB の予定表では{ms}R、紙の見出しの読みは{read}R で食い違う。AI に確かめさせ、AI の答えが予定表と違えば人へ')
            continue
        cand[(f, pg)] = (ms, at)
    for (f, pg), (ms, at) in cand.items():
        rs = pages[(f, pg)]
        clash = _clash(rows, pages, cand, f, pg, ms)
        if clash:
            n['並びと合わないページ'] += 1
            notes[(f, pg)] = ('注意', f'{pg}：紙の見出しの読み{ms}R と紙の発走時刻（{at}。DB の予定表でも{ms}R）は合うが、{clash}ので決めない。AI に確かめさせる')
            continue
        for x in rs:
            x['R'] = ms
            x['理由'] = ';'.join(y for y in (x.get('理由') or '').split(';') if y and y not in PEND and y != WEAK_WHY)
            x['R番号の決め方'] = SCHEDULE_HOW
        n['決めたページ'] += 1
        n['決めた人数'] += len(rs)
        notes[(f, pg)] = ('正常', f'{pg}・{ms}R：紙の見出しの読みと、紙の発走時刻（{at}）の DB の予定表のレースが同じ {ms}R なので決めた → {len(rs)}人')
    for (f, pg), (lv, t) in notes.items():
        logger.info(f'{f} {t}')
    return n, notes
