"""AIの確かめの小道具：R番号の手がかりが割れたページ（確認待ち(割れ)）に、AI のレース番号の答えを当てる決め方（2026-10-22）。
2026-10-22 judge/ai/rows.py から分けたうえで、R の入った確かめ待ちのページの守りを足した（守りを足すと rows.py が 350行の決まりを超えるため）。どれも共有の状態を持たない。
・_apply_split：AI の答えを当て、決めた・決めなかった訳を行と記録に書く
・_split_order：決まったページと並び・発走時刻がそろうか。R の入った確かめ待ちのページは、合わないと言うためにだけ使う
・_split_possible：並び（途中のページの抜けを含む）と発走時刻で、そのページの番号として起こりうる番号の集まり（AI の答えがただ1つのときだけ決める。2026-10-22）"""

import hashlib
import statistics
from typing import TYPE_CHECKING

from common.text import RACE_MAX
from judge.ai.parts import normalize_ai_text, _settle_race_row
from judge.ai.settings import RACE_PENDING_REASONS, RACE_AI_NG, AiNote, SPLIT_ONE_PARTNER_INTERVAL_MIN, SPLIT_ONE_PARTNER_INTERVAL_MAX
from judge.file_race import RACE_INTERVAL_MIN, RACE_INTERVAL_MAX, tfit
from judge.race_group import group_rows  # 1レースの発走の間隔として認める範囲・組の行・時刻の並びの確かめ（使い回す）
from judge.schedule_check import MS_NEAR_LOW, MS_NO_TIME
from match.page_race import SPLIT_FROM
from match.race_cands import head1_drop

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from common.job import PdfJob

# 割れたページの並び・発走時刻の確かめ（_split_order）の答え（2026-10-22）
ORDER_NG = '合わない'
ORDER_ALONE = '決まったページが無い'
ORDER_SEQ = '並びだけ合う（決まったページ2つ以上とそろい、時刻は照らせない）'
ORDER_SEQ_ONE = '並びだけ合う（決まったページ1つとだけ。時刻は照らせない）'
ORDER_SEQ_TIME = '並びも時刻も合う'
ORDER_SEQ_TIME_FAR = '並びも時刻も合うが、片側だけの相手が隣のページでない'
ORDER_SEQ_MIN_KNOWN = 2  # 時刻を照らせなくても並びだけで (a) を決めてよい決まったページの数（相手1つでは降順の途中の入れ替わりを見分けられない）。これより少ないと片側1枚の幅で時刻を見る
ORDER_PENDING_NG = '確かめ待ちのページの読みと並びが合わない'  # 決まったページとはそろうが、R の入った確かめ待ちのページの読みと並びが合わない（2026-10-22）
HEAD1_HOW = '頭の1の組に割れ、字の形の読み・AI・予定表が一致'  # 頭の1の組のページの R番号の決め方（2026-10-31）
# 決めなかった訳（記録の文に書く。2026-10-22 誤確定の穴を塞いだ守り）
WHY_ORDER = {
    ORDER_NG: '同じ送りの決まったページと、並びか発走時刻が合わない',
    ORDER_ALONE: '同じ送りに決まったページが無い',
    ORDER_SEQ_ONE: '照らせる決まったページが1つだけで、発走時刻も照らせない',
    ORDER_SEQ: '発走時刻が両方読めていない（前後のページの並びだけでは決めない）',
    ORDER_SEQ_TIME_FAR: '片側だけの決まったページが隣のページでない',
    ORDER_PENDING_NG: '同じ送りの確かめ待ちのページの読みと並びが合わない（どれかの読み違いの疑い）',
}


def _known(rows: 'list[dict[str, Any]]', r0: 'dict[str, Any]') -> 'tuple[list[str], dict[str, int], dict[str, int]]':
    """行 r0 と同じPDF・同じ場・同じ送り元の (並べたページの一覧, ページ → 決まった R, ページ → 確かめ待ちのページの R)。
    決まったページ＝R が1つに決まり、確かめ待ちの理由が無いページ。確かめ待ちのページ＝R が1つに入っているが、確かめ待ちの理由があるページ（割れのページは R が空なので入らない）"""
    grp = group_rows(rows, r0['元ファイル'], r0['場'], r0.get('送り元FAX', ''))
    pages = sorted({r['ページ'] for r in grp})
    known, pending = {}, {}
    for q in pages:
        qs = [r for r in grp if r['ページ'] == q]
        rs = {r['R'] for r in qs}
        if len(rs) == 1 and list(rs)[0] and list(rs)[0].isdigit():
            (pending if any(x in (r.get('理由') or '') for r in qs for x in RACE_PENDING_REASONS) else known)[q] = int(list(rs)[0])
    return pages, known, pending


def _apply_split(
    rows: 'list[dict[str, Any]]',
    base_: 'list[dict[str, Any]]',
    where: 'tuple[str, str]',
    pend_: 'tuple[dict[str, Any], list[int], str]',
    png: bytes,
    cache: 'dict[str, Any]',
    log: 'Callable[[str], None]',
    job: 'PdfJob',
    why_none: 'dict[str, str]',
) -> bool:
    """確認待ち(割れ)のページに AI のレース番号の答えを当てる（2026-10-22 四日市 10/21 20:53 の7R：Rの左「7」・縮小読み「1」に割れ、2枚の FAX で人に回った）。
    AI の答えが割れた候補の片方と同じで、さらに (a) 番号の箱の2通りの読み直し（match/page_race.py の _split_cands）がその番号に当たっている か
    (b) 2通りの読み直しが当たっておらず、同じPDF・同じ場・同じ送り元の決まったページ（確かめ待ちでない）と、並びも発走時刻も合う ときだけ決める。
    (a)(b) とも、決まったページが1つも無い・全部が「Rの差＝ページの差」でそろわない（番号が重なる・抜け・降順・入れ替わり・別の送りの疑い）・時刻が読めていて合わない
    なら決めない。(a) は、時刻も合うか、時刻を照らせなくても決まったページ2つ以上とそろうときだけ（相手1つの並びだけでは、降順の途中の入れ替わりを見分けられない）。
    (b) は、決まったページが片側にしか無いとき、いちばん近いそのページが隣のページ（間に人へのページを挟まない）のときだけ
    （_split_order。2026-10-22 割れの場面の乱数5,000通りで、片側1枚の並び・2通りの読み直しと AI の同じ誤り・1枚だけの送りで26ページを誤って決めた）。
    さらに (a)(b) とも、同じ組の R の入った確かめ待ちのページ（今の4つ）の読みと並びが合わなければ決めない（2026-10-22 穴の組の並び3412：決まったページが
    読み違いの6Rで、割れたページを5Rに誤って決めた。3枚目の確かめ待ちのページの読みと並びが合わない）。確かめ待ちのページは決める相手には使わない。
    さらに (a)(b) とも、並び（途中のページの抜けを含む）と発走時刻で起こりうる番号が AI の答えただ1つでなければ決めない（_split_possible。2026-10-22
    2枚だけの送りで途中のレースが抜け、相手1枚との時刻の差が1レースとも2レース以上とも見られる形で、誤って決めた）。
    2通りの読み直しが AI と別の番号に当たったときも決めない。AI の答えだけでは決めない（ノートで、上の切れた7Rを AI が1と読んだ。割れた向きと同じ誤り）。
    決まらなければ今の4つと同じく R を空けて人に回し、記録の文に決めなかった訳を書く（2026-10-22）。
    base_：AI の段に入る前の行の写し（並びは、この段で先に決まったページを使わない。並べる順で答えを変えない）。
    pend_：(行の場所, 行の番号の一覧, 理由)。行を書き換えたかを返す（決めても決めなくても書き換える）。記録の行の出し方は今の4つと同じ（job.race_logged）"""
    f_, pg_ = where
    b, ix, RF = pend_
    h = 'R:' + hashlib.sha1(png).hexdigest()
    a = cache.get(h)
    av = normalize_ai_text(a.get('数字')).lstrip('0') if a else ''
    c1, c2, hit = (list(b.get('split') or []) + ['', '', ''])[:3]
    times = b.get('stimes') or {}
    how, why = '', ''
    if av and av in (c1, c2):
        fit = _split_order(base_, ix[0], av, times)
        if head1_drop(c1, c2):  # 2026-10-31 頭の1の組は、字の形の読み・AI・予定表の3つが同じ高い番号のときだけ決める（1枚だけの FAX も）
            why = _head1_why(base_, ix[0], av, (c2, hit), (b.get('ms') or '').lstrip('0'), fit)
            how = '' if why else HEAD1_HOW
        elif not (c2.isdigit() and 1 <= int(c2) <= RACE_MAX) and _same_cue_page(base_, ix[0], av):  # 2026-10-31 1〜12 の外の読みのページだけ
            why = f'同じ送りの別のページも{av}Rの候補'
        elif not (c2.isdigit() and 1 <= int(c2) <= RACE_MAX) and (ms_ := (b.get('ms') or '').lstrip('0')) and ms_ != av:  # 2026-10-31 AI の答えと予定表が違えば決めない
            why = 'DB の予定表に紙の発走時刻のレースが無い' if ms_ == MS_NO_TIME else f'DB の予定表は{ms_}R'
        elif hit and av != hit:  # 2通りの読み直しが AI と別の番号に当たったら決めない
            why = f'2通りの読み直しは{hit}Rを指した'
        elif (av == hit and fit in (ORDER_SEQ, ORDER_SEQ_TIME, ORDER_SEQ_TIME_FAR) or not hit and fit == ORDER_SEQ_TIME) and (poss := _split_possible(base_, ix[0], times)) != {int(av)}:
            why = '並び（途中のページの抜けを含む）と発走時刻では、' + '・'.join(f'{x}R' for x in sorted(poss)) + 'のどれもありうる'  # 起こりうる番号が AI の答えだけでない
        elif av == hit and fit in (ORDER_SEQ, ORDER_SEQ_TIME, ORDER_SEQ_TIME_FAR):
            how = '手がかりが割れ、2通りの読み直しとAIが一致'
        elif not hit and fit == ORDER_SEQ_TIME:
            how = '手がかりが割れ、前後のページの並び・発走時刻とAIが一致'
        else:
            why = WHY_ORDER.get(fit, '')
    for i in ix:
        r = rows[i]
        rs = [x for x in r['理由'].split(';') if x and x != RF and not x.startswith(SPLIT_FROM)]
        if not how:  # 決められない：今の4つと同じく、レース番号の欄を空にして人に回す（何と何に割れたかを理由に残す）
            r['理由'] = ';'.join(rs + [f'{RACE_AI_NG}{c1}か{c2}/{av or "読めない"})'])
            r['R'] = ''
            continue
        r['R'] = av
        r['R番号の決め方'] = how
        _settle_race_row(r, rs)
    ai_ = f'AI{av}' if av else (why_none.get(h, 'AIが答えなかった') if a is None else 'AIは数字を読めなかった')
    no_ = f'決められない（レース番号を空けて要確認。{why}）' if why else '決められない（レース番号を空けて要確認）'
    text = f'  レース番号の確認 {pg_} 機械{c1}Rか{c2}R（手がかりが割れた）・{ai_} → ' + (f'{av}Rに決定（{how}）' if how else no_)
    if job.race_logged.get((f_, pg_)) != text:
        job.race_logged[(f_, pg_)] = text
        log(AiNote(text, '正常' if how else '注意'))
    return True


def _head1_why(rows: 'list[dict[str, Any]]', i0: int, av: str, reads: 'tuple[str, str]', ms: str, fit: str) -> str:
    """頭の1の組（1 と 11、2 と 12）のページを AI の答え av に決めない訳。決めてよければ空（2026-10-31 弥彦 11/1 11R）。
    reads：(字の形を確かめた高い番号, 2通りの読み直しが当たった候補)。ms：予定表の R（引けなければ空。MS_NO_TIME は紙の時刻のレースが無い印）。fit：_split_order の答え。
    機械の読みと AI と紙の発走時刻の別の所の手がかりが同じ番号にそろうときだけ決める。同じ送りに決まったページがあれば、並び・時刻が合わないときは決めない"""
    high, hit = reads
    if av != high:
        return f'AI は{av}Rで、字の形の読みの{high}Rと違う'
    if hit and hit != av:
        return f'2通りの読み直しは{hit}Rを指した'
    if not ms:
        return 'DB の予定表で紙の発走時刻のレースを引けない'
    if ms == MS_NO_TIME:
        return 'DB の予定表に紙の発走時刻のレースが無い'
    if ms == MS_NEAR_LOW:
        return '紙の発走時刻が DB の予定表の低い番号のレースの時刻と1字違い'
    if ms != av:
        return f'DB の予定表は{ms}R'
    if _same_cue_page(rows, i0, av):
        return f'同じ送りの別のページも{av}Rの候補'
    return WHY_ORDER[fit] if fit in (ORDER_NG, ORDER_PENDING_NG) else ''


def _split_nos(r: 'dict[str, Any]') -> 'list[str]':
    """行の理由「R番号の手がかりが食い違う(候補,候補)」の候補の一覧"""
    return [v for x in (r.get('理由') or '').split(';') if x.startswith(SPLIT_FROM) for v in x[len(SPLIT_FROM) :].rstrip(')').split(',')]


def _same_cue_page(rows: 'list[dict[str, Any]]', i0: int, av: str) -> bool:
    """同じ送りの別の R の空いたページも、割れの候補に av があるか（同じレースは2枚来ないので、どちらかの読み違い）。
    2026-10-31 1〜12 の外の読みと字のかたまりの読みが分かれたページだけで使う。崩した紙で、紙 8R と 7R が入れ替わり字のかたまりがどちらも 7 の送りを 7R に決めた"""
    r0 = rows[i0]
    grp = group_rows(rows, r0['元ファイル'], r0['場'], r0.get('送り元FAX', ''))
    return any(r['ページ'] != r0['ページ'] and not r['R'] and av in _split_nos(r) for r in grp)


def _split_order(rows: 'list[dict[str, Any]]', i0: int, c: str, times: 'dict[str, int]') -> str:
    """割れたページ（rows[i0] のページ）を番号 c にしたとき、同じPDF・同じ場・同じ送り元の決まったページ（R が1つに決まり、確かめ待ちの理由が無いページ）と
    並び・発走時刻が合うかを返す（2026-10-22）。ORDER_NG：合わない／ORDER_ALONE：決まったページが無い／ORDER_SEQ：決まったページ2つ以上と並びは合い、時刻は照らせない／
    ORDER_SEQ_ONE：決まったページ1つとだけ並びが合い、時刻は照らせない／ORDER_SEQ_TIME：並びも時刻も合う／
    ORDER_SEQ_TIME_FAR：並びも時刻も合うが、決まったページが片側にしか無く、いちばん近いそのページが隣のページでない（間に人へのページを挟む）／
    ORDER_PENDING_NG：決まったページとはそろうが、R の入った確かめ待ちのページの読みと「Rの差＝ページの差」でそろわない（確かめ待ちのページは合わないと言うためにだけ使う）。
    並び：決まったページが全部「Rの差＝ページの差」でそろう（番号が重なる・抜け・降順・入れ替わり・別の送りの疑いでは合わない）。
    場が読めないページは合わない（judge/file_race.py と同じく、場の空のページどうしを同じ組にしない）。
    時刻：times（ページ → 発走時刻の分。judge/result.py の _split_times が行の場所に書く）で、このページと時刻の読めた決まったページの1レースあたりの間隔が、どれも
    RACE_INTERVAL_MIN〜MAX に入る。時刻の読めた決まったページが2つ以上なら、その間の間隔（中央値）でも judge/file_race.py の tfit で確かめる"""
    r0 = rows[i0]
    if not r0['場']:
        return ORDER_NG
    pages, known, pending = _known(rows, r0)
    if not known:
        return ORDER_ALONE
    i = pages.index(r0['ページ'])
    if any(known[q] - int(c) != pages.index(q) - i for q in known):
        return ORDER_NG
    if any(pending[q] - int(c) != pages.index(q) - i for q in pending):
        return ORDER_PENDING_NG
    t0 = times.get(r0['ページ'])
    tq = [q for q in known if times.get(q) is not None]
    if t0 is None or not tq:
        return ORDER_SEQ if len(known) >= ORDER_SEQ_MIN_KNOWN else ORDER_SEQ_ONE
    if not all(RACE_INTERVAL_MIN <= (times[q] - t0) / (known[q] - int(c)) <= RACE_INTERVAL_MAX for q in tq):
        return ORDER_NG
    iv = [v for n_, p_ in enumerate(tq) for q in tq[n_ + 1 :] if (v := (times[q] - times[p_]) / (known[q] - known[p_])) > 0]
    k2 = {**known, r0['ページ']: int(c)}
    if iv and not all(tfit(k2, times, r0['ページ'], q, statistics.median(iv)) for q in tq):
        return ORDER_NG
    near = {abs(pages.index(q) - i) for q in known} if all(pages.index(q) > i for q in known) or all(pages.index(q) < i for q in known) else {1}
    return ORDER_SEQ_TIME if min(near) == 1 else ORDER_SEQ_TIME_FAR


def _split_possible(rows: 'list[dict[str, Any]]', i0: int, times: 'dict[str, int]') -> 'set[int]':
    """割れたページ（rows[i0] のページ）の番号として、1〜12 のうち起こりうる番号の集まり（2026-10-22）。割れた候補の中だけでは考えない
    （正しい番号がどちらの候補にも無い形がある）。同じ組の決まったページそれぞれについて：
    並び：Rの差がページの差と同じ向きで、ページの差以上（間のレースのページが抜けていてもよい）。
    時刻：両方の時刻が読めていれば、時刻の差 ÷ Rの差（1レースあたりの間隔）が RACE_INTERVAL_MIN〜MAX に入る。決まったページが1つだけのときは、
    本物の紙の幅 SPLIT_ONE_PARTNER_INTERVAL_MIN〜MAX（20〜26分。2レース分は最小27分）に入る（12〜50分では、1レースとも2レースとも見られて決まらない。四日市 24分は7Rだけになる）。
    時刻の読めた決まったページが2つ以上なら、その間の間隔（中央値）で judge/file_race.py の tfit にも合う（間隔がそろう送りで、抜けたレースの数を見分ける）"""
    r0 = rows[i0]
    pages, known, _ = _known(rows, r0)
    i = pages.index(r0['ページ'])
    t0 = times.get(r0['ページ'])
    tq = [q for q in known if times.get(q) is not None] if t0 is not None else []
    iv = [v for n_, p_ in enumerate(tq) for q in tq[n_ + 1 :] if known[q] != known[p_] and (v := (times[q] - times[p_]) / (known[q] - known[p_])) > 0]
    lo, hi = (SPLIT_ONE_PARTNER_INTERVAL_MIN, SPLIT_ONE_PARTNER_INTERVAL_MAX) if len(known) < ORDER_SEQ_MIN_KNOWN else (RACE_INTERVAL_MIN, RACE_INTERVAL_MAX)
    out = set()
    for x in range(1, RACE_MAX + 1):
        if any((known[q] - x) * (pages.index(q) - i) <= 0 or abs(known[q] - x) < abs(pages.index(q) - i) for q in known):
            continue
        if t0 is not None and not all(lo <= (times[q] - t0) / (known[q] - x) <= hi for q in tq):
            continue
        if iv and not all(tfit({**known, r0['ページ']: x}, times, r0['ページ'], q, statistics.median(iv)) for q in tq):
            continue
        out.add(x)
    return out
