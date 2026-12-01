"""照合の後半1：PDF全体で、場名とR番号を補い・確かめる（2026-10-08 構成の作り直しで照合（extract.py）から分けた。中身は1文字も変えていない）。
・場名が読めなかったページ・R番号の並び・発走時刻の並び・確かめ待ちのページ・前後のページから埋める・発走時刻から埋める
・2026-10-10 開発の基準との照合で、1つの長い関数（run）を、段ごとに名前を付けた関数に分けた（文の順と結果は変えていない）。
  1レースの発走の間隔の範囲（12〜50分）に名前を付け、2か所で同じ定数を使うようにした"""

import statistics
from loguru import logger
from common.text import RACE_MAX
from match.page_race import RACE_WAIT_RNONE
from judge.race_group import group_pages
from judge import two_tier
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

# 1レースの発走の間隔として認める範囲（分）。読めたページの組から求めた間隔（中央値）がこの外なら、発走時刻は使わない
# （防府20分・松山22〜28分・奈良28分。2026-10-10 開発の基準との照合で、2か所の直書きに名前を付けた。値は前と同じ）
RACE_INTERVAL_MIN = 12
RACE_INTERVAL_MAX = 50

# 確かめ待ちの理由。縦書きも、前後のページと並びが合えば決める（2026-10-17 高知10/05 15:10：①〜⑦の7ページがどれも縦書きだけの手がかりで、
# 1〜7の並びが合っていてもAI待ちで人に回った。並びの確かめは「3以上の番号を含む」ので、⑪⑫を1・2と読む誤りでは決まらない）
PEND = ('R番号の確認待ち(1か2)', 'R番号の確認待ち(手がかり1つ)', RACE_WAIT_RNONE, 'R番号の確認待ち(縦書き)')


def run(rows: 'list[dict[str, Any]]', more_place: 'Callable[[list[dict[str, Any]]], Any] | None' = None) -> None:
    """rows（選手の行）の場・R・理由・R番号の決め方を書き換える。more_place：同じ送りのページで場名を補った後に、場名の決め方を足す段
    （judge/roster_place.py の、選手の顔ぶれとあっせんの表で決める段。2026-11-03。R番号の並びの確かめより前に場名をそろえるため、ここで呼ぶ）"""
    # 1つのPDFに別々の開催場の紙が混ざってもよいように、補う・確かめるのは「同じファイル・同じ開催場」の中だけで行う
    _fill_place(rows)
    if more_place is not None:
        more_place(rows)
    for f, plc, sfx in {(r['元ファイル'], r['場'], r.get('送り元FAX', '')) for r in rows if r['場']}:
        _check_group(rows, f, plc, sfx)
    _fill_from_neighbors(rows)
    two_tier.run(rows, _sure_races)  # 2026-11-06 2段に刷られた送り元の番号で1枚だけの組になったページを、すぐ隣のページから埋める（judge/two_tier.py）
    _dayno_agree(rows)  # 2026-10-27 同じ紙のページで日目が割れたら、その紙の日目を全部空にする
    _fill_from_start_time(rows)


# 2026-10-27 別府 10/27 の直し（見出しの下の「第N日」も日目に読む）の照らしで、日目の数字を読み違えると（1→2 など）、仮メン入力が日目で
# 別の日のレースに入れる道があると分かった。同じファイル・同じ開催場のページの日目が2つ以上の数に割れたら、その紙の日目を全部空にする
# （場名を同じ送りのページで補うのと同じく、同じ送りのページを2つ目の読みとして使う。1つの紙に同じ場の別の日が入っていても空になるだけで、人が打つ側）
def _dayno_agree(rows: 'list[dict[str, Any]]') -> None:
    """同じファイル・同じ開催場で、空でない日目が2つ以上の数に割れたら、その組の行の日目を全部空にし、詳しい記録に1行出す"""
    grp: dict[tuple[str, str], set[str]] = {}
    for r in rows:
        if r.get('日目'):
            grp.setdefault((r['元ファイル'], r['場']), set()).add(r['日目'])
    for (f, plc), days in grp.items():
        if len(days) < 2:
            continue
        mine = [r for r in rows if r['元ファイル'] == f and r['場'] == plc]
        pages = sorted({r['ページ'] for r in mine if r.get('日目')})
        logger.info(f'日目が同じ紙のページで割れたので、この紙（{plc or "場名なし"}）の日目を全部空にした {f[-40:]} 日目{sorted(days)} ページ{pages}')
        for r in mine:
            r['日目'] = ''


def _fill_place(rows: 'list[dict[str, Any]]') -> None:
    """場名が読めなかったページ：ファイルの中の場名が1種類だけのとき、または前後のページが同じ場名のときだけ補う"""
    for f in {r['元ファイル'] for r in rows}:
        pages = sorted({r['ページ'] for r in rows if r['元ファイル'] == f})
        pl = {pg: next((r['場'] for r in rows if r['元ファイル'] == f and r['ページ'] == pg and r['場']), '') for pg in pages}
        kinds = {v for v in pl.values() if v}
        fx = {pg: next((r.get('送り元FAX', '') for r in rows if r['元ファイル'] == f and r['ページ'] == pg), '') for pg in pages}
        for i, pg in enumerate(pages):
            if pl[pg]:
                continue
            fill = ''
            # 前後のページの場名では埋めない（混ぜたPDFで、場名のない松山のページを隣の佐世保で埋め、4人を誤って確定した 2026-10-03）
            same = {pl[q] for q in pages if pl[q] and fx[pg] and fx[q] and set(fx[q].split(';')) & set(fx[pg].split(';'))}
            if len(same) == 1:
                fill = same.pop()  # 同じ送り元の番号のページの場名
            elif not any(fx.values()) and len(kinds) == 1:
                fill = list(kinds)[0]  # FAXの印字が1つもないファイル（メールで届いた1つの場のPDF）
            for r in rows:
                if r['元ファイル'] == f and r['ページ'] == pg:
                    if fill:
                        r['場'] = fill
                    else:
                        r['理由'] = (r['理由'] + ';場名が読めない').strip(';')


def _left_pend(rows: 'list[dict[str, Any]]', f: str, pages: 'list[str]') -> 'set[str]':
    """箱を控えた「Rの左」の手がかりだけで確かめ待ちになり、まだ確かめ待ちのページ（行の印 _leftbox。match/page_rows.py。2026-10-26）"""
    return {pg for pg in pages if any(r['元ファイル'] == f and r['ページ'] == pg and r.get('_leftbox') and any(x in r['理由'] for x in PEND) for r in rows)}


def _known_races(rows: 'list[dict[str, Any]]', f: str, pages: 'list[str]') -> 'dict[str, int]':
    """ページ → そのページのR番号（ページの行のRが1種類だけで、空でないページだけ）"""
    known = {}
    for pg in pages:
        rs = {r['R'] for r in rows if r['元ファイル'] == f and r['ページ'] == pg}
        if len(rs) == 1 and list(rs)[0]:
            known[pg] = int(list(rs)[0])
    return known


def _sure_races(rows: 'list[dict[str, Any]]', f: str, pages: 'list[str]') -> 'dict[str, int]':
    """ページ → R番号（「Rの左」の手がかりだけの確かめ待ちのページを除く。_fill_from_neighbors が埋める元に使うのと同じ物。2026-11-06 judge/two_tier.py に渡す）"""
    left_ = _left_pend(rows, f, pages)
    return {q: v for q, v in _known_races(rows, f, pages).items() if q not in left_}


def tfit(known: 'dict[str, int]', tm: 'dict[str, Any]', p_: str, q_: str, iv: float) -> bool:
    """ページ p_ と q_ のR番号の差と発走時刻の差が、1レースの間隔 iv で合うか（同じ向きに進み、ずれが間隔の3割＋時刻の差の1割まで）。
    2026-10-22 AI の確かめの割れの決め方（judge/ai/race_split.py）も使うので、名前の頭の _ を外した（中身は同じ）"""
    dr, dt = known[q_] - known[p_], tm[q_] - tm[p_]  # pyright: ignore[reportOptionalOperand]  tk は発走時刻のあるページだけ
    return dr != 0 and dt * dr > 0 and abs(dt - dr * iv) <= 0.3 * iv + 0.1 * abs(dt)


def _check_group(rows: 'list[dict[str, Any]]', f: str, plc: str, sfx: str) -> None:
    """同じファイル・同じ場・同じ送り元の中で、R番号の並び・発走時刻の並びと合わないページのRを空け、確かめ待ちのページを並びで確かめる"""
    pages = group_pages(rows, f, plc, sfx)
    # 箱を控えた「Rの左」の手がかりだけの確かめ待ちのページ（2026-10-26）は、ほかのページの並び・時刻の確かめに使わない（下で自分だけを確かめる）。
    # 読みが正しくても、ページの順が入れ替わった送り・同じRが2ページある送りで、隣のページのRを空けさせ、前後のページから誤って埋めさせた（乱数5,000通りで 31・47ページ）
    left_ = _left_pend(rows, f, pages)
    known = {pg: v for pg, v in _known_races(rows, f, pages).items() if pg not in left_}
    kp = [pg for pg in pages if pg in known]
    bad = _stop_out_of_order(rows, f, known, kp)
    kp = [pg for pg in kp if pg in known]
    tm = {pg: next((r.get('_stime') for r in rows if r['元ファイル'] == f and r['ページ'] == pg), None) for pg in pages}
    tk = [pg for pg in kp if tm.get(pg) is not None]
    I_ = _time_interval(known, tm, tk)
    tbad = set()
    if I_:
        tbad = _stop_time_mismatch(rows, f, known, tm, tk, I_)
        kp = [pg for pg in kp if pg in known]
        tk = [pg for pg in tk if pg in known]
    _confirm_pending(rows, f, pages, known, kp, tm, tk, I_, {pg for _, pg, _ in bad} | tbad)
    _confirm_left(rows, f, pages, known, tm, tk, I_, left_)


def _confirm_left(rows: 'list[dict[str, Any]]', f: str, pages: 'list[str]', known: 'dict[str, int]', tm: 'dict[str, Any]', tk: 'list[str]', I_: 'float | None', left_: 'set[str]') -> None:
    """箱を控えた「Rの左」の手がかりだけの確かめ待ちのページ（2026-10-26）：確かめ待ちでない読めたページと、Rの差がページの差とぴったり合えば並びで、
    発走時刻の読めた確かめ待ちでないページ（2つ以上）の全部と合えば時刻で決める。合わなければ Rも理由もそのまま、確かめ待ちで AI に回す
    （機械と AI が同じ番号のときだけ決まり、食い違えば人へ）。並びと食い違っても Rを空けて前後のページから埋めることはしない"""
    sure = [pg for pg in pages if pg in known and not any(r['元ファイル'] == f and r['ページ'] == pg and any(x in r['理由'] for x in PEND) for r in rows)]
    idx_ = {pg: i for i, pg in enumerate(pages)}
    for pg in sorted(left_):
        v = int(next(r['R'] for r in rows if r['元ファイル'] == f and r['ページ'] == pg))
        prev_, next_ = [q for q in sure if idx_[q] < idx_[pg]], [q for q in sure if idx_[q] > idx_[pg]]  # sure はページの順
        near = prev_[-1:] + next_[:1]  # すぐ前とすぐ後の、確かめ待ちでない読めたページ
        seq_ok = bool(near) and all(known[q_] - v == idx_[q_] - idx_[pg] for q_ in near)
        st_ = [q_ for q_ in tk if q_ in sure]
        time_ok = bool(I_) and tm.get(pg) is not None and len(st_) >= 2 and all(tfit({**known, pg: v}, tm, pg, q_, I_) for q_ in st_)  # pyright: ignore[reportArgumentType]  I_ は上で真を確かめた
        if not (seq_ok or time_ok):
            continue
        for r in rows:
            if r['元ファイル'] == f and r['ページ'] == pg:
                r['理由'] = ';'.join(x for x in r['理由'].split(';') if x and x not in PEND)
                r['R番号の決め方'] = '前後のページと並びが合う' if seq_ok else '発走時刻の並びと合う'


def _stop_out_of_order(rows: 'list[dict[str, Any]]', f: str, known: 'dict[str, int]', kp: 'list[str]') -> 'list[tuple[str, str, str]]':
    """R番号の並び：同じファイル・同じ場・同じ送り元の中では、Rは下のページほど増える（FAXは若い番号から順に送る。仮メンのあと正メンが続くと1Rに戻る）。
    前と後のページのRが読めていて「前＜後」（同じ並びの途中）なのに、このページのRが前と後の間に入らなければ読み違い
    （2026-10-05 奈良：6R・?・8Rの真ん中の「7R」を縮小読みで1と読み、7人を1Rで確定した）。Rを空けて下の「前後のページから」に回す。"""
    bad = [(kp[i - 1], pg, kp[i + 1]) for i, pg in enumerate(kp) if 0 < i < len(kp) - 1 and known[kp[i - 1]] < known[kp[i + 1]] and not known[kp[i - 1]] < known[pg] < known[kp[i + 1]]]
    for a, pg, b in bad:
        for r in rows:
            if r['元ファイル'] == f and r['ページ'] == pg:
                r['理由'] = ';'.join([x for x in r['理由'].split(';') if x and not x.startswith('R番号')] + [f'R番号が前後のページと合わない(前{known[a]}・読み{known[pg]}・後{known[b]})'])
                r['R'] = ''
    for a, pg, b in bad:
        known.pop(pg, None)
    return bad


def _time_interval(known: 'dict[str, int]', tm: 'dict[str, Any]', tk: 'list[str]') -> 'float | None':
    """発走時刻の並び（2026-10-06）：同じ送りの中では、Rが大きいほど発走が遅く、1レースの間隔はほぼ一定（防府20分・松山22〜28分・奈良28分）。"""
    I_ = None
    if len(tk) >= 3 and len({tm[p_] for p_ in tk}) == len(tk):
        iv = [(tm[q_] - tm[p_]) / (known[q_] - known[p_]) for n_, p_ in enumerate(tk) for q_ in tk[n_ + 1 :] if known[q_] != known[p_]]  # pyright: ignore[reportOptionalOperand]  tk は発走時刻のあるページだけ
        iv = [v for v in iv if v > 0]
        I_ = statistics.median(iv) if iv else None
        if I_ and not RACE_INTERVAL_MIN <= I_ <= RACE_INTERVAL_MAX:
            I_ = None
    return I_


def _stop_time_mismatch(rows: 'list[dict[str, Any]]', f: str, known: 'dict[str, int]', tm: 'dict[str, Any]', tk: 'list[str]', I_: float) -> 'set[str]':
    """時刻とRの読めたほかのページの過半数と、発走時刻の並びが合わないページは読み違いとして止める（前後のページの並びでは止められない先頭・最後のページも止まる）。"""
    tbad = set()
    for pg in tk:
        ng = sum(1 for q_ in tk if q_ != pg and not tfit(known, tm, pg, q_, I_))
        if ng * 2 > len(tk) - 1:
            tbad.add(pg)
    for pg in tbad:
        for r in rows:
            if r['元ファイル'] == f and r['ページ'] == pg:
                r['理由'] = ';'.join(
                    [x for x in r['理由'].split(';') if x and not x.startswith('R番号')] + [f'R番号が発走時刻の並びと合わない(読み{known[pg]}・発走{tm[pg] // 60}時{tm[pg] % 60:02d}分)']  # pyright: ignore[reportOptionalOperand]  tk は発走時刻のあるページだけ
                )
                r['R'] = ''
        known.pop(pg, None)
    return tbad


def _confirm_pending(
    rows: 'list[dict[str, Any]]',
    f: str,
    pages: 'list[str]',
    known: 'dict[str, int]',
    kp: 'list[str]',
    tm: 'dict[str, Any]',
    tk: 'list[str]',
    I_: 'float | None',
    badp: 'set[str]',
) -> None:
    """確かめ待ちのページ（「1か2」・手がかり1つ・縦書き）：AIに聞かなくても、別に読めたページとRが1つずつ続いていれば並びで確かめられる。
    並びでも発走時刻でも決まらなければ AI の確かめに回す（2026-10-26 2通りの読み直しの一致だけで決める道をやめた）"""
    pend = {pg for pg in kp if any(r['元ファイル'] == f and r['ページ'] == pg and any(x in r['理由'] for x in PEND) for r in rows)}
    idx_ = {pg: i for i, pg in enumerate(pages)}
    seqok = set()
    timeok = set()
    for pg in pend - badp:
        good, partners = False, []
        for step in (1, -1):
            i = idx_[pg]
            while 0 <= i + step < len(pages):
                i += step
                nx = pages[i]
                # Rの空いたページは飛ばす。その先の読めたページとRの差がページの差とぴったり合えば並びが合う
                # （2026-10-06 松阪17:01着：6R・空・空・9R。空の2ページはあとで7R・8Rに埋まるのに、6Rが確かめられず人に回っていた）
                if nx not in known:
                    continue
                if nx in badp or known[nx] - known[pg] != i - idx_[pg]:
                    break
                if nx not in pend:
                    good = True
                    break
                partners.append(known[nx])
            if good:
                break
        # 確かめ待ちどうしでも、並びがぴったり合う相手がいて、3以上の番号を含めば決める
        # （1か2以外の番号の読み違いが、たまたま並びに合う番号になることはまずない。頭の1の読み落としは1・2しか作らない）
        if good or (partners and max(partners + [known[pg]]) >= 3):
            seqok.add(pg)
        # 発走時刻：確かめ待ちでないページ1つ以上と時刻の並びが合い、時刻の読めたほかのページの過半数とも合えば決める
        if pg not in seqok and I_ and pg in tk:
            oth = [q_ for q_ in tk if q_ != pg]
            if any(q_ not in pend and tfit(known, tm, pg, q_, I_) for q_ in oth) and sum(1 for q_ in oth if not tfit(known, tm, pg, q_, I_)) * 2 < len(oth):
                timeok.add(pg)
    # 並び・発走時刻で決まらなかったページは、確かめ待ちのまま AI に回す（機械と AI が同じ番号のときだけ決まり、食い違えば人へ）。
    # 2026-10-26 番号の箱を2通りに読み直して一致しただけで決める道（2026-10-17）をやめた。2つの読みが同じ誤りにそろう形（12R→2R の頭の1の
    # 読み落とし・7R→9 など）で AI を通らずに誤って確定し、乱数5,000通りで 44・62 ページが誤確定になったため（本物の紙290ページでは0）
    for r in rows:
        if r['元ファイル'] == f and r['ページ'] in seqok | timeok:
            rn_ = RACE_WAIT_RNONE in r['理由']  # 2026-10-16 Rの字が読めなかった手がかりは、決め方にそう書く
            r['理由'] = ';'.join(x for x in r['理由'].split(';') if x and x not in PEND)
            how_ = '前後のページと並びが合う' if r['ページ'] in seqok else '発走時刻の並びと合う'
            r['R番号の決め方'] = ('Rの字が読めず、' if rn_ else '') + how_


def _fill_from_neighbors(rows: 'list[dict[str, Any]]') -> None:
    """R番号が読めない・食い違うページ：同じファイル・同じ場の前後のページのRが読めていて、ページの間隔とRの差がぴったり合うときだけ埋める"""
    for f, plc, sfx in {(r['元ファイル'], r['場'], r.get('送り元FAX', '')) for r in rows if r['場']}:
        # 同じ場・同じ送り元の番号のページだけで並びを見る（混ぜたPDFで、別の送り元のページの並びを使わない）
        pages = group_pages(rows, f, plc, sfx)
        left_ = _left_pend(rows, f, pages)  # 2026-10-26 まだ確かめ待ちの、箱を控えた「Rの左」の手がかりだけのページは、埋める元に使わない（AI の確かめの前の機械の読み1つのため）
        known = {pg: v for pg, v in _known_races(rows, f, pages).items() if pg not in left_}
        idx = {pg: i for i, pg in enumerate(pages)}
        for pg in pages:
            if pg in known or pg in left_:  # 確かめ待ちの「Rの左」のページは埋める先にもしない（R はそのまま AI の確かめへ）
                continue
            before = [q for q in pages if q in known and idx[q] < idx[pg]]
            after = [q for q in pages if q in known and idx[q] > idx[pg]]
            guess = None
            if before and after:
                a, b = before[-1], after[0]
                if known[b] - known[a] == idx[b] - idx[a]:
                    guess = known[a] + idx[pg] - idx[a]
            elif after and idx[after[0]] - idx[pg] == 1:  # 前のページがない：次のページより1つ小さく、弱い手がかり（Rの左）もその番号のときだけ
                prs = [r for r in rows if r['元ファイル'] == f and r['ページ'] == pg]
                g = known[after[0]] - 1
                if g >= 1 and prs[0]['_weakR'] == str(g):
                    guess = g
            elif before and len(before) >= 2:  # 最後のページ：直前2ページが1つずつ増えていて、読んだ候補の中に続きの番号があるときだけ
                a, b = before[-2], before[-1]
                g = known[b] + idx[pg] - idx[b]
                prs = [r for r in rows if r['元ファイル'] == f and r['ページ'] == pg]
                if known[b] - known[a] == idx[b] - idx[a] and str(g) in prs[0]['_rc']:
                    guess = g
            if guess:
                for r in rows:
                    if r['元ファイル'] == f and r['ページ'] == pg:
                        r['R'] = str(guess)
                        r['理由'] = ';'.join(x for x in r['理由'].split(';') if not x.startswith('R番号')).strip(';')
                        r['R番号の決め方'] = '前後のページから'


def _fill_from_start_time(rows: 'list[dict[str, Any]]') -> None:
    """発走時刻から、R番号が空のページを埋める（2026-10-06）。"""
    for f, plc, sfx in {(r['元ファイル'], r['場'], r.get('送り元FAX', '')) for r in rows if r['場']}:
        pages = group_pages(rows, f, plc, sfx)
        tm, known = {}, {}
        left_ = _left_pend(rows, f, pages)  # 2026-10-26 前後のページから埋めるときと同じく、埋める元に使わない
        for pg in pages:
            rs = [r for r in rows if r['元ファイル'] == f and r['ページ'] == pg]
            if rs[0].get('_stime') is not None:
                tm[pg] = rs[0]['_stime']
            if len({r['R'] for r in rs}) == 1 and rs[0]['R'] and pg not in left_:
                known[pg] = int(rs[0]['R'])
        tk = [pg for pg in pages if pg in tm and pg in known]
        if len(tk) < 2 or len({tm[p_] for p_ in tm}) != len(tm):
            continue
        iv = [(tm[q_] - tm[p_]) / (known[q_] - known[p_]) for n_, p_ in enumerate(tk) for q_ in tk[n_ + 1 :] if known[q_] != known[p_]]
        iv = [v for v in iv if v > 0]
        if not iv:
            continue
        I_ = statistics.median(iv)
        if not RACE_INTERVAL_MIN <= I_ <= RACE_INTERVAL_MAX:
            continue
        for pg in [p_ for p_ in pages if p_ in tm and p_ not in known and p_ not in left_]:
            g = {known[q_] + round((tm[pg] - tm[q_]) / I_) for q_ in tk}
            if len(g) != 1:
                continue
            g = g.pop()
            if not 1 <= g <= RACE_MAX or g in known.values():
                continue
            if all(abs((tm[pg] - tm[q_]) - (g - known[q_]) * I_) <= 0.25 * I_ + 0.1 * abs(tm[pg] - tm[q_]) for q_ in tk):
                for r in rows:
                    if r['元ファイル'] == f and r['ページ'] == pg:
                        r['R'] = str(g)
                        r['理由'] = ';'.join(x for x in r['理由'].split(';') if x and not x.startswith('R番号')).strip(';')
                        r['R番号の決め方'] = '発走時刻から'
