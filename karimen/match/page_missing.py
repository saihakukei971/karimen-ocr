"""選手の行の見落としを調べ、「人が紙を見て打つ」行を足す。照合のページごとの4段目（2026-10-08 構成の作り直しで照合から分けた。中身は1文字も変えていない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from match.page_context import PageContext
import re
import statistics
from common.text import normalize_text, box_center_y, box_center_x, box_left, box_right, box_height
from common.text import CLS  # 級班（2026-10-10 この中にあった同じ中身の写し CLS1 をやめ、1か所にまとめた物を使う）
from match.page_context import ROSTER_COUNT_UNKNOWN
from match.page_rows import read_cells_later
from match.page_race import HEAD_ROW_FLAG, RIDERS_MIN, RIDERS_MAX
from ocr.reread.reader import RMIN


def run(pc: PageContext) -> None:
    """4段目：どの選手の行にも使われていない手がかりから、読み落とした行を探して足す"""
    # 見落としの検査（2026-10-03 松阪6R9番車が警告なしで抜けた。最後の行の抜けは、行のすき間の検査にも人数の検査にも掛からない）
    # どの選手の行にも使われていない「車番の列の大きな1桁の数字」か「目印の列の5桁以上の数字」が表の範囲に残っていれば、
    # その高さに選手の行があったとみなし、「選手の行を読み取れなかった（人が打つ）」行を足す
    axm = statistics.median(box_left(a[0]) for a in pc.A)
    ays = [box_center_y(a[0]) for a in pc.A]
    ybot = ays[-1] + 1.6 * pc.pitch
    # 期の列（3つ以上が縦にそろった「NN期」）が最後の目印より下まで続くときは、そこまでを表の範囲に入れる
    # （2026-10-05 大垣p08：目印は上の2人だけで、下の5人の「98期」「79期」…が表の範囲の外として見られず、車番ごとの警告が出なかった）
    kcol = pc.kis if len(pc.kis) >= 3 else []
    if kcol:
        ybot = max(ybot, max(box_center_y(k) for k in kcol) + 0.6 * pc.pitch)
    left = []
    # 行の手がかりの列（2026-10-04）：「5桁＋期」が丸ごと読めず、車番も見つからない選手でも、整理番号・級班・年齢の3種類の
    # どれかは残る。列の位置はほかの選手の行から決め、どの選手の行にも入っていない高さに2種類以上そろえば、そこに選手がいたとみなす
    # （わざと壊す試験で、先頭・最後の選手の目印を消すと警告なしで消える例が52回中8回。1種類だけでは足さない＝空き枠や見出しで足しすぎない）
    AGE = re.compile(r'\d{2}\s*[才歳子オ]')

    def colmed(f: 'Callable[[dict[str, Any]], object]', key: 'Callable[[dict[str, Any]], float]') -> float | None:
        """目印の行と同じ高さにある箱のうち f に当たる物の、key（横の位置）の中央値を返す（その列の位置）。3つ未満なら None"""
        v = [key(i) for i in pc.its if f(i) and min(abs(box_center_y(i) - w) for w in ays) < 0.6 * pc.pitch]
        return statistics.median(v) if len(v) >= 3 else None

    agx = colmed(lambda i: AGE.search(normalize_text(i['n'])), box_center_x)
    clx = colmed(
        lambda i: CLS.match(normalize_text(i['n']).upper().replace(' ', '')) and axm - 8 * pc.ah < box_left(i) < axm + 3 * pc.ah, box_left
    )  # 級班は名前のすぐ左（右の成績欄の「1 A1」は使わない）
    sx = [r['_grp'][0] for r in pc.P if r.get('_grp')]
    sex = statistics.median(sx) if len(sx) >= 3 else None
    top2 = box_center_y(pc.A[0][0]) - 1.6 * pc.pitch  # 先頭の選手の行も見る（1行分上まで）
    ev = []
    for i in pc.its:
        y = box_center_y(i)
        t = normalize_text(i['n']).replace(' ', '')
        if not (top2 < y < ybot) or min(abs(y - v) for v in ays) < 0.6 * pc.pitch:
            continue
        if agx is not None and AGE.search(t) and abs(box_center_x(i) - agx) < 3 * pc.ah:
            ev.append((y, '年齢'))
        if clx is not None and CLS.match(t.upper()) and abs(box_left(i) - clx) < 2 * pc.ah:
            ev.append((y, '級班'))
        if sex is not None and re.fullmatch(r'\d{1,3}', t) and abs(box_right(i) - sex) < 1.5 * pc.ah and box_height(i) < 1.8 * pc.ah:
            ev.append((y, '整理番号'))
    ev.sort()
    cl_ = []
    for y, k in ev:
        if cl_ and y - cl_[-1][0] < 0.5 * pc.pitch:
            cl_[-1][1].add(k)
        else:
            cl_.append([y, {k}])
    left += [(y, '') for y, ks in cl_ if len(ks) >= 2]
    # 期の列の「NN期」で、どの選手の行にも入っていない高さ＝そこに選手の行がある（期は目印の一部で、選手の行にしか印刷されない）。
    # その高さの車番の大きな数字が読めれば、何番車かも出す（2026-10-05 大垣p08の5人・p09の2人が、車番ごとの警告なしで抜けた）
    for k in kcol:
        y = box_center_y(k)
        if not (pc.top < y < ybot) or min(abs(y - v) for v in ays) < 0.6 * pc.pitch:
            continue
        bg = sorted(
            [
                i
                for i in pc.its
                if box_height(i) > 2.2 * pc.ah and re.fullmatch(r'\d{1,2}', i['n'].replace(' ', '')) and box_right(i) < axm and i.get('score', 0) >= RMIN and abs(box_center_y(i) - y) < 0.4 * pc.pitch
            ],
            key=box_right,
        )
        c_ = bg[-1]['n'].replace(' ', '')[-1] if bg else ''
        left.append((y, c_ if c_ in '123456789' else ''))
    for i in pc.its:
        y = box_center_y(i)
        t = i['n'].replace(' ', '')
        if not (pc.top < y < ybot) or min(abs(y - v) for v in ays) < 0.6 * pc.pitch:
            continue
        if re.search(r'\d{5}', t) and abs(box_left(i) - axm) < 1.5 * pc.ah:
            left.append((y, ''))
        elif (
            pc.carcol
            and pc.carcol[0] <= box_center_x(i) <= pc.carcol[1]
            and box_height(i) > 2.2 * pc.ah
            and re.fullmatch(r'[1-9]', t)
            and i.get('score', 0) >= RMIN
            and any(
                abs(box_center_y(j) - y) < 0.6 * pc.pitch and ((re.search(r'\d{5}|期', j['n']) and abs(box_left(j) - axm) < 4 * pc.ah) or re.search(r'\d{2}\s*[才歳]', j['n']))
                for j in pc.its
                if j is not i
            )
        ):
            left.append((y, t))  # 車番だけで中身が無い行（7人立ての空き枠「8」「9」）は数えない。同じ行の登録番号の列の近くに5桁か「期」、または「NN才」があるときだけ
            # （松戸：空き枠の行の右端の順位「1141位」を中身と見なして誤って足した 2026-10-03）
    # 車番の読みが並び順より大きい行がある＝その手前で選手の行を読み落としている（2026-10-04 わざと壊す試験：武雄の汚い紙で先頭の選手の
    # 「5桁＋期」を消すと、級班も年齢も読めず警告なしで消えた。残った選手は全員「車番の読みが並び順より1大きい」）。差の人数だけ警告の行を足す
    prev_ = 0
    for idx_, r in enumerate(pc.P):
        m_ = re.search(r'車番の読み(\d)と並び順(\d+)が違う', r['理由'])
        if not m_:
            continue
        off_ = int(m_[1]) - int(m_[2])
        if off_ > prev_:
            y1_ = r['_ya']
            y0_ = pc.P[idx_ - 1]['_ya'] if idx_ > 0 else y1_ - (off_ - prev_ + 1) * pc.pitch
            for j_ in range(off_ - prev_):
                left.append((y1_ - (j_ + 1) * (y1_ - y0_) / (off_ - prev_ + 1), str(int(r['車番']) + prev_ + j_)))
        prev_ = max(prev_, off_)
    left.sort()
    groups_ = []
    for y, c in left:
        if groups_ and y - groups_[-1][0] < 0.5 * pc.pitch:
            groups_[-1][1] = groups_[-1][1] or c
        else:
            groups_.append([y, c])
    # 読み落とした行があると、その下の選手の車番（並び順で決めた番号）が1つずつずれる。車番を紙の数字で確かめられなかった行は確定にしない。
    # 先頭の選手の行を読み落としたときは、その行の「3-5R」等が見出しに混ざりRも誤る恐れがあるので、ページの全員を確定にしない
    # （2026-10-04 わざと壊す試験：松阪11Rの1番車の目印を消すと、残り8人をR5・車番1つずれで6人確定した。直す前の作りでも同じ）
    # 車の列に箱が無かった行のマスの読みは、ここ（読み落とし）と照合の後半（選手数・行の抜けの疑い）でだけ使うので、そのページだけ読む（2026-10-17）
    read_cells_later(pc, bool(groups_) or any(re.search(r'選手数|行の抜けの疑い', f) for f in pc.race_flags))
    # 先頭の行の抜けの疑いは、読み落とした行が無く、人数が5〜9人で、全部の行の車番が紙で並び順どおりに読めた（_carok）ページでは外す（2026-10-17
    # 高知 10/17 16:31 の10R：見出しの FAX の行の「15159」が名簿の番号と同じ。青森 10/17 18:00：見出しが大きな字だけで、1番の行まで1.6行分あいた。
    # どちらも車番は1〜7の順に読めていて、7人全員が人に回った）。1番の行を本当に読み落としたときは、残りの行の車番が2から読めて並び順と合わず、
    # _carok が偽になるので外れない。1番車の行が紙で読めたなら、見出しに選手の行は混ざっていない（下の「先頭の選手の行を読み落としたときはRも誤る
    # 恐れ」の守りも要らない）。R番号の確かめ待ちの理由は外さない
    if HEAD_ROW_FLAG in pc.race_flags and not groups_ and RIDERS_MIN <= len(pc.P) <= RIDERS_MAX and all(r.get('_carok') for r in pc.P):
        pc.race_flags = [f for f in pc.race_flags if f != HEAD_ROW_FLAG]
        for r in pc.P:
            r['理由'] = ';'.join(x for x in r['理由'].split(';') if x != HEAD_ROW_FLAG)
            r['_head'] = ''
            r['_headoff'] = f'車番1〜{len(pc.P)}を紙で並び順どおりに読めた'  # 記録に「疑いを外した」と出す（後で、なぜ確定したかを追えるように）
    if groups_:
        gy = min(y for y, _ in groups_)
        for r in pc.P:
            if gy < box_center_y(pc.A[0][0]):
                r['理由'] = (r['理由'] + ';先頭の選手の行を読み落とした恐れ（Rと車番がずれる）').strip(';')
            elif r['_ya'] > gy and not r.get('_carok'):
                r['理由'] = (r['理由'] + ';上の選手の行の読み落としで車番がずれた恐れ').strip(';')
    for y, c in groups_:
        pc.unread.append(
            dict(
                元ファイル=pc.pdf,
                ページ=pc.page,
                見落とし=True,
                場=pc.place,
                R=pc.R,
                車番=c,
                名簿の番号の数=ROSTER_COUNT_UNKNOWN,
                _img=pc.J['img'],
                _box=[0, int(y - 0.6 * pc.pitch), int(pc.J['shape'][1]), int(y + 0.3 * pc.pitch)],
            )
        )
