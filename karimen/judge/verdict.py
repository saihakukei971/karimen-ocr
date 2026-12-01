"""照合の後半3：重なり・期の検算・名前の読み直しのうえで、確定か要確認かを決め、抜けた人数と読み取れなかったページの行を足す
（2026-10-08 構成の作り直しで照合（extract.py）から分けた。中身は1文字も変えていない。2026-10-10 開発の基準との照合で、式の中の数に名前を付けた。値は前と同じ）"""

import re
import collections
from loguru import logger
from data.names import AGE_MISREAD_PROOF, check_name, name_reasons, rival_reasons, twin, without_proof
from match.page_context import ROSTER_COUNT_UNKNOWN
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.job import PdfJob
    from data.roster import Roster
    from ocr.reread.reader import Rereader

KI_REG_STEP = 25
KI_MARGIN = 5
SEIRI_MAX = 200
RIDERS_MIN = 5
RIDERS_MAX = 9


def _ki_from_roster(r: 'dict[str, Any]', roster: 'Roster') -> bool:
    """名前・級班・年齢が全部名簿と合い、名簿にほかに同じ帯の字で合う選手がいない行なら、期を名簿の値にして True を返す。合わなければ何も変えず False。
    年齢は才の読み違いの字で合った物（AGE_MISREAD_PROOF）も数える（2026-10-24）"""
    m3 = roster.active.get(int(r['登録番号'])) if r['登録番号'].isdigit() else None
    ura = r['裏付け'].split(',')
    if m3 and m3.get('ki') and '名前' in ura and '級班' in ura and ('年齢' in ura or AGE_MISREAD_PROOF in ura):
        # 2026-10-24 登録番号を2字読み違えた別の選手でも名前・級班・年齢が合い、期を相手の値に書き替えて確定へ進んだ。
        # 帯の字でほかに合う選手がいれば救わない（帯の字が無い行も救わない）
        tw = twin(r['_band'], m3, roster.active, r['登録番号'], r.get('_reg0', '')) if '_band' in r else -1
        if tw is not None:
            why = '帯の字が無い' if tw == -1 else f'名簿にほかに名前・級班・年齢が合う選手（{tw}）がいる'
            logger.info(f"期を名簿の期で救わない（{r['場']} {r['R']}R {r['車番']}番車 登録番号{r['登録番号']} {m3['name']}）：{why}ので、AI か人が確かめる")
            return False
        r['期'] = str(m3['ki'])
        return True
    return False


def run(rows: 'list[dict[str, Any]]', unread: 'list[dict[str, Any]]', AS: 'dict[str, dict[str, str]]', roster: 'Roster', reader: 'Rereader', job: 'PdfJob') -> None:
    """rows（選手の行）に判定・理由などを書き、unread（読み取れなかったページ・見落とし）の行を rows に足す。AS：あっせん表"""

    # 重なり確認（同じファイル・同じ場の中で、同じ選手・同じ整理番号は1回だけ）。日付・何日目は読めないページがあるので使わない
    # （同じ場の別の日の紙が1つのPDFに入ると、正しい行も要確認になる。人に回るだけで誤りは出ない側）
    def gk(r: 'dict[str, Any]') -> 'tuple[str, str]':
        """重なりを数える組の鍵（元ファイル, 場）"""
        return (r['元ファイル'], r['場'])

    c = collections.Counter(gk(r) + (r['登録番号'],) for r in rows)
    for r in rows:
        if c[gk(r) + (r['登録番号'],)] > 1:
            r['理由'] = (r['理由'] + ';登録番号が重複').strip(';')

    # 重なりは「読みが割れていない行」どうしで数える。2回の読みが違って人に回る行の読み（松阪12R5番「1」を「7」）で、
    # 正しく読めた別の行（8R1番「7」）まで人に回さない（2026-10-04）。読みが割れた行は、もともと人に回る
    def solid(r: 'dict[str, Any]') -> str | bool:
        """読みが割れていない行か（整理番号があり、整理番号の注意に「2回の読みが違う」「位置がほかの行とずれる」が無い）。整理番号が空なら空文字を返す"""
        return r['整理番号'] and not any('2回の読みが違う' in x or '位置がほかの行とずれる' in x for x in r['_swhy'])

    c = collections.Counter(gk(r) + (r['整理番号'],) for r in rows if solid(r))
    for r in rows:
        if r['整理番号'] and c[gk(r) + (r['整理番号'],)] - (1 if solid(r) else 0) >= 1:
            r['_swhy'].append('整理番号が重複')
    # 期の検算：登録番号が近い選手どうしは期も近い（登録番号25ごとに期が1つ以上離れることはない、＋5の余裕。KI_REG_STEP・KI_MARGIN）。
    # 登録番号の近い3人のうち2人以上と食い違えば、期の読み違いとして要確認
    pairs = [(int(r['登録番号']), int(r['期'])) for r in rows if r['期'].isdigit()]
    for r in rows:
        if not r['期'].isdigit():
            # 期が読めなくても、名前・級班・年齢が全部名簿と合えば、期は名簿の値を入れる（2026-10-04 大宮：「84期」の箱が目印に付かず、きれいな紙の2人が人に回った）
            if not _ki_from_roster(r, roster):
                r['理由'] = (r['理由'] + ';期が読めない').strip(';')
                continue
        a, k = int(r['登録番号']), int(r['期'])
        near = sorted([(abs(b - a), kb) for b, kb in pairs if b != a])[:3]
        bad = sum(1 for d_, kb in near if abs(k - kb) > d_ / KI_REG_STEP + KI_MARGIN)
        # 期を読み違えた行も、名前・級班・年齢が全部名簿と合えば名簿の期にする（2026-10-19 大宮 10/01 12:31 2R 6番車：かすれた68期を「08」と読み、きれいな紙で人に回った）
        if bad >= 2 and not _ki_from_roster(r, roster):
            r['理由'] = (r['理由'] + f';期{k}が登録番号の近い選手と合わない').strip(';')
        # 2026-10-24 期の検算を通っても、読んだ期が名簿の期と違う行は確定にせず AI へ回す。登録番号を3字以上読み違えて（別の選手を探す範囲の2字違いの外）、期の近い別の選手になった行が、
        # その選手のまま確定する道を塞ぐ（名簿の総当たり。期の救いを通った行は期を名簿の値にしてあるので当たらない）
        elif bad < 2 and (m4 := roster.active.get(a)) and m4.get('ki') and int(m4['ki']) != k:
            r['理由'] = (r['理由'] + f";期{k}が名簿の期{m4['ki']}と違う").strip(';')
    for r in rows:
        ctx = r.get('_namectx')
        reasons = [x for x in r['理由'].split(';') if x]
        if not ctx or not reasons or r['_swhy'] or not r['整理番号']:
            continue
        # R番号の確かめ待ち（あとで並び・AIで決まる）は、名前の読み直しを止める理由にしない
        if not all(x.startswith('名前が名簿と合わない') or x.startswith('級班・年齢とも合わない') or x.startswith('R番号の確認待ち') for x in reasons):
            continue
        if not any(x.startswith('名前が名簿と合わない') or x.startswith('級班・年齢とも合わない') for x in reasons):
            continue
        # 先頭の行の抜けの疑いを4段目で外した行は、前と同じく読み直さない（2026-10-17 青森 10/17 18:00：外した行の読み直しが4回増え、
        # 1本が約7秒延びた。前の版は疑いの理由があるので、ここで飛ばしていた。秒を前の版と同じにし、読み直しの分は人が確かめる）
        if r.get('_headoff'):
            continue
        texts, bx, img, m_ = ctx
        ok, hit = check_name(texts, m_)
        for more in reader.band(job, img, bx):
            texts = texts + more
            ok2, hit2 = check_name(texts, m_)
            if '名前' in ok2 and len(without_proof(ok2)) >= 2:
                break
        if len(without_proof(ok2)) > len(without_proof(ok)) or hit2 > hit:  # pyright: ignore[reportPossiblyUnboundVariable]  reader.band は必ず3回返す
            ok, hit = ok2 + ['読み直し'], hit2  # pyright: ignore[reportOperatorIssue, reportPossiblyUnboundVariable]  reader.band は必ず3回返す
        # 読み直しで名前が合っても、名簿の別の選手も同じ帯の字で通れば人に回す（2026-10-20 照合の前半 match/page_rows.py と同じ確かめ）
        r['理由'] = ';'.join([x for x in reasons if x.startswith('R番号の確認待ち')] + name_reasons(ok, hit) + rival_reasons(roster.active, r['登録番号'], texts, r['期'], ok, hit, r.get('_reg0', '')))
        r['裏付け'] = ','.join(ok)  # 確かめ待ちの印は残す
    for r in rows:
        if not r['整理番号']:
            r['_swhy'].append('整理番号が読めない')
        elif not re.fullmatch(r'[1-9]\d{0,2}', r['整理番号']) or int(r['整理番号']) > SEIRI_MAX:  # どの決め方で決まっても、最後に範囲を確かめる
            r['_swhy'].append(f"整理番号{r['整理番号']}が範囲外")
        a = AS.get(r['場'], {}).get(r['整理番号']) if r['整理番号'] else None
        a2 = AS.get(r['場'], {}).get(r['_seiri2']) if r['_seiri2'] else None
        if a != r['登録番号'] and a2 == r['登録番号']:  # 2回目の読みのほうがあっせん表で同じ選手を指す
            r['整理番号'], a = r['_seiri2'], a2
            r['_swhy'] = [x for x in r['_swhy'] if '2回の読み' not in x and '重複' not in x]
        if not AS.get(r['場']):
            r['整理番号照合'] = 'あっせん表なし'
        elif a is None:
            r['整理番号照合'] = 'あっせん表で読めない番号'
        elif a == r['登録番号'] and not r['_swhy']:
            r['整理番号照合'] = 'あっせん表と一致'
        elif a == r['登録番号']:
            r['整理番号照合'] = 'あっせん表と一致(読みは怪しい)'
        else:
            r['整理番号照合'] = f'あっせん表と違う(表では{a}。選手変更か整理番号の誤読)'
        # 枠の読み直し（2通りが一致）の値を残す：最初の読みが空・食い違いで人に回る行を、AIの読みと突き合わせる候補にする（judge/ai/check.py）
        # （2026-10-04 松阪正メン12R：1番車は最初の読みが空、5番車は最初「7」・枠「1」で、AIの「1」と枠の「1」が一致していたのに使えなかった）
        cell_joined, cell_each = r.get('_cell', ('', ''))
        if r['_swhy'] and cell_joined and cell_joined == cell_each and cell_joined != r['整理番号'] and re.fullmatch(r'[1-9]\d{0,2}', cell_joined):
            r['_swhy'].append(f'整理番号の枠の読み直し({cell_joined})')
        r['整理番号の注意'] = ';'.join(r['_swhy'])
        # 要件：現場が打っている整理番号を正確に出す
        if r['理由']:
            r['判定'] = '要確認'
            r['入力に使う番号'] = ''
        elif r['整理番号照合'] == 'あっせん表と一致':
            r['判定'] = '確定'
            r['入力に使う番号'] = '整理番号'
        elif r['整理番号照合'].startswith('あっせん表と違う'):
            r['判定'] = '確定（選手変更の可能性）'
            r['入力に使う番号'] = '登録番号（5桁）'
        elif r['整理番号'] and not r['_swhy']:
            r['判定'] = '確定'
            r['入力に使う番号'] = '整理番号'  # あっせん表なし：2回の読みが一致・重複なし・範囲内
        else:
            r['判定'] = '要確認'
            r['入力に使う番号'] = ''
            r['理由'] = '整理番号が怪しい（' + ';'.join(r['_swhy']) + '）'
        # 確定にした行の期の欄は、名前が名簿と合えば名簿の値で出す。判定を決めた後なので、確定・要確認は変わらない
        # （2026-10-19 大宮 10/01 12:31 2R 6番車：68期を「88」と読み、近い選手とも合ったため、期の誤ったまま確定で出ていた）
        # 2026-10-24 案Cの後は、読んだ期と名簿の期が数として同じで文字だけ違う時（頭の0）だけ通る。今の現役には当たらないが、念のための守りとして残す
        m_ = roster.active.get(int(r['登録番号'])) if r['判定'].startswith('確定') and r['登録番号'].isdigit() else None
        if m_ and m_.get('ki') and '名前' in r['裏付け'].split(',') and r['期'] != str(m_['ki']):
            r['期'] = str(m_['ki'])
    # 抜けた人数の警告（2026-10-06）：「選手数」「行の抜けの疑い」が付いたページで、選手の行と「読み取れなかった」の行を足しても、
    # 同じPDFのほかのページの人数（いちばん多い人数）に届かないときは、足りない人数だけ「読み取れなかった（人が打つ）」の行を足す。
    # 車番は、紙で読めた車番から足りない番号が人数ぶんぴったり分かるときだけ入れる（2026-10-05 大垣p08・p09：ページの警告だけで、何番車が抜けたか出なかった）
    for f in {r['元ファイル'] for r in rows}:
        pgs = sorted({r['ページ'] for r in rows if r['元ファイル'] == f and r.get('車番')})
        cnt = {pg: sum(1 for r in rows if r['元ファイル'] == f and r['ページ'] == pg) + sum(1 for u in unread if u.get('見落とし') and u['元ファイル'] == f and u['ページ'] == pg) for pg in pgs}
        good = [n_ for n_ in cnt.values() if RIDERS_MIN <= n_ <= RIDERS_MAX]
        if not good:
            continue
        N_ = collections.Counter(good).most_common(1)[0][0]
        for pg in pgs:
            P_ = [r for r in rows if r['元ファイル'] == f and r['ページ'] == pg]
            if cnt[pg] >= N_ or not any(re.search(r'選手数|行の抜けの疑い', r['理由']) for r in P_):
                continue
            have = {r['_carread'] for r in P_ if r.get('_carread')} | {u['車番'] for u in unread if u.get('見落とし') and u['元ファイル'] == f and u['ページ'] == pg and u['車番']}
            miss = sorted({str(k) for k in range(1, N_ + 1)} - have, key=int)
            need = N_ - cnt[pg]
            for j_ in range(need):
                unread.append(
                    dict(
                        元ファイル=f,
                        ページ=pg,
                        見落とし=True,
                        場=P_[0]['場'],
                        R=P_[0]['R'],
                        車番=(miss[j_] if len(miss) == need else ''),
                        名簿の番号の数=ROSTER_COUNT_UNKNOWN,
                        _img=P_[0]['_img'],
                        _box=[],
                    )
                )
    # 「読み取れなかった」の行のR番号・場は、照合の後半（並び・発走時刻で埋める）のあとの、同じページの選手の行の値にそろえる
    # （2026-10-06 大垣p08：選手の行は発走時刻から8Rに決まったのに、警告の5行はRが空のままだった。何Rの何番車を打てばよいか分かるように）
    pgv = collections.defaultdict(set)
    for r in rows:
        pgv[(r['元ファイル'], r['ページ'])].add((r['場'], r['R']))
    for u in unread:
        v = pgv.get((u['元ファイル'], u['ページ']), set())
        if u.get('見落とし') and len(v) == 1:
            u['場'], u['R'] = next(iter(v))
    for u in unread:
        if u.get('見落とし'):
            rows.append(
                dict(
                    元ファイル=u['元ファイル'],
                    ページ=u['ページ'],
                    場=u['場'],
                    R=u['R'],
                    車番=u['車番'],
                    判定='要確認',
                    入力に使う番号='',
                    理由=f"選手の行を読み取れなかった（{u['車番'] + '番車・' if u['車番'] else ''}人が紙を見て打つ）",
                    _img=u['_img'],
                    _box=u['_box'],
                )
            )
            continue
        # ページごと読めなかったページは、名簿の番号が2つ以上あるときだけ人が打つ行を置く（2026-10-21 同じPDFに選手の行があるだけで置いていたので、
        # 売上・手書きのメモ・欠場の知らせのページにも行が出ていた。名簿の番号が0〜1個のページは記録の「登録番号が見つからないページ」の1行だけにする）
        if u['名簿の番号の数'] >= 2:
            rows.append(dict(元ファイル=u['元ファイル'], ページ=u['ページ'], 判定='要確認', 入力に使う番号='', 理由='このページの選手を読み取れない（人が紙を見て打つ）', _img='', _box=[]))
