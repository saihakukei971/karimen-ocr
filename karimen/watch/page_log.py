"""ページごとの記録を書く（1ページの結果の行・人が確かめる行・後ろのページの照合で変わったページの行。文は watch/check_text.py が作る）。
2026-10-19 watch/process_pdf.py の PdfProcessor から、中身を変えずに関数として移した（try/except をなくして記録を足すと、process_pdf.py が350行を超えるため）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from watch.base.log import Recorder

import traceback
from common.catch import chained
from watch.base.log import winpath
from watch import check_text  # 人が確かめる文（紙のどこ・何と読んだか・なぜ・紙の何を見るか。2026-10-17）
from watch.check_text import race_no_note  # R番号の決まり方の文（2026-10-17 check_text.py へ移した。中身は前のまま）
from watch import mediation_log  # 整理番号をマスタ（あっせんの表）と照らした数の文（2026-10-22）
from judge.ai.parts import _eligible as ai_target  # AI に送る行の決まり（AI は最後のページで1回なので、途中のページでは確かめ待ちに数える。2026-10-28）


def _ai_later(r: dict[str, str]) -> bool:
    """最後のページの AI の確かめに送る行か。R番号・場名の確かめ待ちの理由が付いていても、それが決まれば送る行なら True（2026-10-28）"""
    rs = [x for x in check_text.reasons(r) if not check_text.race_or_venue_wait(x)]
    return bool(rs) and ai_target(dict(r, R=r.get('R') or '0', 理由=';'.join(rs)))


def page_report(
    rec: 'Recorder',
    k: int,
    N: int,
    name: str,
    rows: list[dict[str, str]],
    cdir: str,
    sec: float,
    parts: dict[str, float] | None = None,
    seen: 'dict[str, Any] | None' = None,
    md: 'dict[str, Any] | None' = None,
    ai_wait: bool = False,
) -> None:
    """1ページ読むごとに、そのページの結果を1行（＋ページの理由の文＋人が確かめる行ごとに1行）記録に出す。seen：このPDFで出したページの確定の数（settle_report が使う）。
    md：このページを整理番号のマスタと照らした数（judge/mediation_check.py。照らす段が無ければ None。2026-10-22）
    ai_wait：AI の確かめを使う（最後のページでまとめて確かめるので、途中のページでは AI に送る行も確かめ待ちに数える。2026-10-28）"""
    pr = [r for r in rows if r.get('ページ') == name]
    real = [r for r in pr if r.get('車番')]
    if not pr:
        rec.log(f'選手の行が無いページ（結果には何も置かない）・{sec:.1f}秒', 工程='読取', ページ=f'{k}/{N}', ev='page_none', sec=round(sec, 2))
        return
    if not real:
        # 結果のCSVには「このページの選手を読み取れない（人が紙を見て打つ）」の行が1行入る（2026-10-06 奈良の成績表で、記録に「何もしない」と出して結果と食い違った）
        rec.log(f'このページの選手を読み取れないので、結果に「人が紙を見て打つ」の行を1行置いた・{sec:.1f}秒', 区分='注意', 工程='読取', ページ=f'{k}/{N}', ev='page_unread', sec=round(sec, 2))
        return
    miss = [r for r in pr if check_text.missed(r)]  # 車番の決まらなかった読み落としの行も人が打つので、人が確かめるに数える（2026-10-20）
    ok = sum(1 for r in real if r['判定'].startswith('確定'))
    ng = len(real) - ok + len(miss)
    places = '・'.join(sorted({r['場'] for r in real if r.get('場')})) or '場名なし'
    Rs = sorted({r['R'] for r in real if r.get('R')}, key=lambda x: int(x)) or ['']
    rtxt = '・'.join(f'{x}R' for x in Rs if x) or 'R不明'
    how = '・'.join(sorted({r['R番号の決め方'] for r in real if r.get('R番号の決め方')}))
    errs: list[BaseException] = []  # 確かめ読みの控えが読めなかった例外（2026-10-19 前は文に型の名前だけ書き、理由と道筋は残らなかった）
    note = race_no_note(cdir, name, Rs[0] if len(Rs) == 1 else '', errs) + (f'（{how}）' if how else '')
    pt = ('（' + '・'.join(f'{k_}{v_:.1f}秒' for k_, v_ in parts.items()) + '）') if parts else ''  # 工程ごとの秒（どこで時間がかかったか分かるように 2026-10-08）
    # R番号か場名の確かめ待ちだけの行は、後ろのページの照合で決まりうるので、最後のページまでは「人が確かめる」に数えず、確かめ待ちと書く（2026-10-17。場名は2026-10-20）
    # AI に送る行（R番号・場名が決まれば送る行も）も、AI は最後のページで1回なので、最後のページまでは確かめ待ち（2026-10-28）
    wait = [r for r in real if not r['判定'].startswith('確定') and (check_text.waiting(r) or ai_wait and _ai_later(r))] if k < N else []
    nerrs: list[BaseException] = []
    raw: list[dict[str, Any]] = []  # 行の場所の控えの一覧（読み落としの行が紙の何番目かを書くため。2026-10-20）
    note_, bad_ = check_text.notes(cdir, nerrs, raw)
    rec.log(
        f'{places} {rtxt} {len(real) + len(miss)}人 → {check_text.counts(ok, ng, len(wait), check_text.wait_what(wait))}／{note}／{sec:.1f}秒{pt}',
        区分='注意' if ng - len(wait) else '正常',  # 確かめ待ちだけのページは、まだ人が確かめる行が無いので正常（2026-10-17）
        工程='読取',
        ページ=f'{k}/{N}',
        ev='page',
        place=places,
        race=rtxt,
        rows=len(real) + len(miss),
        ok=ok,
        check=ng,
        wait=len(wait),
        missed=len(miss),
        sec=round(sec, 2),
        secs={k_: round(v_, 2) for k_, v_ in (parts or {}).items()},
    )
    if miss:  # ページの行の直後に、読み落とした行の場所と紙の何を見るかを1行（2026-10-20）
        rec.log(check_text.missed_line(real, miss, raw, k), 区分='注意', 工程='照合', ページ=f'{k}/{N}', ev='page_missed', missed=len(miss))
    for e in errs:
        with chained(e):
            rec.log(
                f'このページの確かめ読みの控え（{name}.json）が読めないので、R番号の決まり方の文は確かめ読みなしで書いた（読み取り・照合は続ける）。理由: {type(e).__name__}: {e}。'
                f'対処: 続くときは作業フォルダ {winpath(cdir)} を開発者に渡す',
                区分='注意',
                工程='読取',
                ページ=f'{k}/{N}',
                ev='race_note_bad',
                trace=''.join(traceback.format_exception(e))[-2000:],
            )
    if seen is not None:
        seen[name] = dict(k=k, ok=ok, waited={check_text.key(r)[1] for r in wait}, place='' if places == '場名なし' else places)  # 確かめ待ちの車番・場名（最後のページの後に決まらなければ出す）
        seen[name]['aiw'] = {check_text.key(r)[1] for r in wait if not check_text.waiting(r)}  # そのうち AI の確かめ待ちの車番（2026-10-28）
    if bad_ and seen is not None:
        seen['_note_bad'] = seen.get('_note_bad', 0) + 1  # 読めなかったページの数（2回目からは数えて、PDF の終わりに note_bad_total が1行で出す。2026-10-19）
    if bad_ and seen is not None and seen['_note_bad'] == 1:  # 詳しい行は PDF1本の中で1回だけ出す
        with chained(nerrs[0]):  # 2026-10-19 道筋も詳しい方の記録に残す
            rec.log(
                f'行の場所の控え（result.csv.rows.json）が読めないので、人が確かめる文を中身なしで書く（読み取りは続ける）。理由: {bad_}。対処: 続くときは作業フォルダ {winpath(cdir)} を開発者に渡す',
                区分='注意',
                工程='照合',
                ページ=f'{k}/{N}',
                ev='note_bad',
                trace=''.join(traceback.format_exception(nerrs[0]))[-2000:],
            )
    for 区分, t_ in check_text.page_lines(real, note_, k):
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k}/{N}', ev='page_check')
    for 区分, t_ in mediation_log.page_lines(md):  # 整理番号をマスタと照らした数・表に載っていない選手（2026-10-22）
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k}/{N}', ev='page_mediation')
    for r in real:
        if not r['判定'].startswith('確定') and r not in wait:
            row_check(rec, r, real, k, N)


def note_bad_total(rec: 'Recorder', seen: 'dict[str, Any]', N: int) -> None:
    """PDF の終わりに、行の場所の控えが読めなかったページが2ページ以上あれば、その数を1行出す（2026-10-19。前は2ページ目から黙っていた）"""
    n = seen.get('_note_bad', 0)
    if n > 1:
        rec.log(
            f'このPDFで行の場所の控え（result.csv.rows.json）が読めなかったのは{N}ページのうち{n}ページ。そのページの人が確かめる文は中身なしで書いた（最初のページの理由・道筋・対処は前の行）',
            区分='注意',
            工程='照合',
            ev='note_bad_total',
            pages=n,
        )


def row_check(rec: 'Recorder', r: dict[str, str], real: list[dict[str, str]], k: int, N: int) -> None:
    """人が確かめる行を1行記録に出す（文は watch/check_text.py の row_text）"""
    rec.log(
        check_text.row_text(r, real),
        区分='注意',
        工程='照合',
        ページ=f'{k}/{N}',
        ev='row_check',
        race=r.get('R', ''),
        car=r.get('車番', ''),
        seiri=r.get('整理番号', ''),
        reg=r.get('登録番号', ''),
        reason=r.get('理由', ''),
    )


def settle_report(rec: 'Recorder', k: int, N: int, rows: list[dict[str, str]], seen: 'dict[str, Any]') -> None:
    """前に出したページの確定の数が後ろのページの照合で変わったら1行、最後のページの後は決まらなかった確かめ待ちを出す（文は check_text.settle）"""
    for 区分, t_, k_, ev_, left, real in check_text.settle(rows, seen, k, N):
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k_}/{N}', ev=ev_)
        for r in left:
            row_check(rec, r, real, k_, N)
