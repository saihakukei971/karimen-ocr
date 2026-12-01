"""照合の後半4：あっせん（data/mediation.py）で、読んだ登録番号の選手のその開催の整理番号と、読んだ整理番号を照らす（2026-10-22）。止めるだけの段。
・合わない行は要確認に下げ、理由「あっせんの表と整理番号が違う（…）」を足す。合っても判定は上げない・整理番号を差し替えない
  （今のあっせん表の道 judge/verdict.py の AS は通らない。あの道は場だけで引き、違えば登録番号で確定にする）
・理由の頭は「整理番号」にしない（AI の確かめ judge/ai/parts.py の _eligible は、理由が「整理番号」で始まる行を、機械と AI の読みの一致で確定にする。
  紙の読み違いと同じ番号を AI が読むと、表と違う番号で確定してしまう）
・ただし、読みは表と違っても、機械の別の読み（欄だけの読み直し・桁落ちの疑いの長いほう）が表の番号と同じ要確認の行は、今の AI の確かめの道に残す
  （前の版では「機械の別の読み＝AI の答え」で確定になりえた行。一律に人へ回すと、前に確定していた正しい行が人へ回る。AI の答えが表の番号のときだけ確定）
・照らせない行（あっせんの表が無い・その開催がまだ取り込まれていない・場や日付が読めない・照らす選手でない・整理番号が読めない）は何もしない（今と同じ）
・照らせた選手の、表の整理番号を行の _md に入れる（judge/result.py が行の場所に書き、AI の確かめはその番号でしか確定にしない）
・返り値はページごとの数と、照らせなかった訳（記録の文は watch/mediation_log.py が作る）"""

import datetime
import re
from data.mediation import md_text, real_day
from data.roster import _today
from judge.ai.parts import machine_seiri
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from data.mediation import Mediation

REASON_NG = 'あっせんの表と整理番号が違う'  # 合わない行に足す理由の頭（後ろに「（読み12・表では21）」。記録の文は watch/check_text.py の row_text が紙面の言葉にする）
REASON_ROSTER_OFF = '場名を選手の顔ぶれで決めた行で、あっせんの表と照らせない'  # 2026-11-03 judge/roster_place.py で場を決めた行のうち、表で照らせない行に足す理由の頭
REASON_ALT = '整理番号は表では'  # 機械の別の読みが表と同じ行に足す理由の頭（後ろに「21（機械の別の読みと同じ）」。「整理番号」で始め、AI の確かめの道に残す）
# 結果の CSV の「整理番号照合」の欄に書く言葉（今のあっせん表の言葉「あっせん表と一致」などと並べて分かるように頭に「DBの」。欄が「あっせん表なし」の行だけ書き替える）
COL_OK = 'DBのあっせん表と一致'
COL_NG = 'DBのあっせん表と違う(表では{s}。整理番号の読み違いか選手変更)'
COL_ALT = 'DBのあっせん表では{s}(機械の別の読みと同じ)'
COL_OFF = 'DBのあっせん表に載っていない選手（照らせない）'
COL_KIND = 'DBのあっせん表では{k}（照らせない）'
SKIP_NO_FILE = 'あっせんの表がまだ無い（取り込みを始める前）'
SKIP_BAD_FILE = 'あっせんの表が読めない'
SKIP_NO_PLACE = '場が読めない（または開催場マスタに場コードが無い）'
SKIP_NO_DATE = '日付が読めない'
SKIP_NO_KAISAI = 'その開催の表がまだ取り込まれていない'
SKIP_NO_RIDER = '照らす選手でない（補充・予備・配分欠場・表の整理番号が空・表に無い）'
SKIP_NO_SEIRI = '整理番号が読めない'
NOT_LISTED = '表にこの登録番号が無い'  # 照らす選手でない訳のうち、開催の表にその登録番号の行が1つも無いとき（載っていない選手の記録の文）
# 2026-10-27 別府 10/27 10:03 の仮メン：紙に日付が無く（かすれた「第1日」だけ）、照合を飛ばしていた。日付が無く日目が読めた行は、紙の届いた日
# （FAX の PDF の名前）から DAYS_BEFORE 日以内に始まる、その場の開催がちょうど1つのときだけ、その開催の 初日＋日目−1 の日で照らす
# （仮メン入力の DaysBefore と同じ3日）。届いた日が名前に無い（スキャン・付け替えた名前）・開催が0か2つ以上・日目が開催の日数を超えるときは今までどおり飛ばす
DAYS_BEFORE = 3
ARRIVED_DAY = re.compile(r'_(\d{4})_(\d{2})_(\d{2})_\d{2}_\d{2}_\d{2}_')  # FAX の PDF の名前の届いた日（watch/check_text.py の ARRIVED と同じ形）
# 2026-10-27 青森 10/27 15:45 の仮メン：紙に日付も「第N日」も無く、日目が空で仮メン入力が1人も使えなかった。同じ紙・同じ場の行がみな日付も日目も空のときだけ、
# 届いた日にその場の開催が無く（開催中に届いた紙は次の日の分かもしれない）、届いた日の後 DAYS_BEFORE 日以内に始まる開催がちょうど1つで、
# 同じ紙に同じ R のページが2つ無く（R の読めないページも無く）、その開催の表と読んだ整理番号が合う選手が過半のときだけ、その開催の1日目として 日目 に 1 を入れる。
# 日付の欄は空のまま（紙に無い日付を書くと紙の読みと見分けられなくなる）。どれかが欠ければ今までどおり日目は空で、照らしも飛ばす
DAY1_HOW = '紙に日付も日目も無いので、届いた日{a}と {s} 初日の開催の表（読んだ整理番号が{m}人中{k}人と合う）から1日目とした'


def first_day(rows: 'list[dict[str, Any]]', med: 'Mediation', codes: 'dict[str, str]') -> 'dict[tuple[str, str], str]':
    """日付も日目も無い紙（元ファイル, 場）ごとに、開催の1日目と決められれば行の 日目 に 1 を入れ、_day1 に決め方の文を書く（2026-10-27）。
    決めた・決められなかった紙の (元ファイル, 場) → 文 を返す（決められなかった紙の文は 日付が読めない（…） の形で、記録の照らせなかった訳に出す）"""
    grp: dict[tuple[str, str], list[dict[str, Any]]] = {}
    dated = {r['元ファイル'] for r in rows if not r.get('_nonrace') and (r.get('日付') or r.get('日目'))}  # 場の読めないページも含め、どこかに日付か日目がある紙
    for r in rows:
        if not r.get('_nonrace'):  # 出走表ではないページ（先頭誘導選手通報書など。match/page_loop.py の TSUHOU）の行は数えず、日目も入れない（結果の CSV から外れる）
            grp.setdefault((r['元ファイル'], r.get('場') or ''), []).append(r)  # 読み取れなかった行の控えには場の欄が無いことがある
    out: dict[tuple[str, str], str] = {}
    for (f, plc), rs in grp.items():
        code = codes.get(plc)
        m = ARRIVED_DAY.search(f or '')
        if not code or not m or f in dated:
            continue
        got = real_day(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if got is None:
            continue
        spans = med.spans.get(code, [])
        hit = [(d0, k) for d0, _, k in spans if got < d0 <= got + datetime.timedelta(days=DAYS_BEFORE)]
        busy = [d0 for d0, d1, _ in spans if d0 <= got <= d1]
        pages = {(r['ページ'], r.get('R') or '') for r in rs if r.get('車番')}
        dup = len(pages) != len({R for _, R in pages}) or any(not R for _, R in pages)  # R の読めないページがあれば、同じ R かを確かめられない
        riders: dict[str, list[dict[str, Any]]] = {}  # 登録番号 → その選手の行（同じ選手を2行に読んでも1人に数える）
        for r in rs:
            if r.get('車番') and (r.get('登録番号') or '').isdigit():
                riders.setdefault(r['登録番号'], []).append(r)
        tbl = med.table.get(hit[0][1], {}) if len(hit) == 1 else {}
        # 同じ選手の行がすべて表の整理番号と合うときだけ合うと数える（行の並びで数が変わらないように）
        k = sum(1 for g, xs in riders.items() if all(x['整理番号'] and tbl.get(int(g)) == x['整理番号'].lstrip('0') for x in xs))
        a = f'{got.month}/{got.day}'
        why = ''
        if busy:
            why = f'届いた日{a}はこの場の開催中'
        elif len(hit) != 1:
            why = f'届いた日{a}の後{DAYS_BEFORE}日以内に始まる開催が表に{len(hit)}つ'
        elif dup:
            why = '同じ紙に同じ R のページが2つあるか、R の読めないページがある'
        elif k * 2 <= len(riders):
            why = f'{hit[0][0].month}/{hit[0][0].day} 初日の開催の表と合う選手が{len(riders)}人中{k}人で過半でない'
        if why:
            out[(f, plc)] = f'{SKIP_NO_DATE}（紙に日付も日目も無く、{why}）'
            for r in rs:
                r['_day1_no'] = out[(f, plc)]
            continue
        d0 = hit[0][0]
        out[(f, plc)] = DAY1_HOW.format(a=a, s=f'{d0.month}/{d0.day}', m=len(riders), k=k)
        for r in rs:
            r['日目'] = '1'
            r['_day1'] = out[(f, plc)]
    return out


def paper_day(md: str, today: datetime.date) -> datetime.date | None:
    """紙の日付（月/日）を、今日にいちばん近い年の日にする（年をまたぐ12月・1月の紙のため）。読めなければ None"""
    p = (md or '').split('/')
    if len(p) != 2 or not all(x.isdigit() for x in p):
        return None
    days = []
    for y in (today.year - 1, today.year, today.year + 1):
        d = real_day(y, int(p[0]), int(p[1]))
        if d:
            days.append(d)
    return min(days, key=lambda d: abs((d - today).days)) if days else None


def dayno_day(r: 'dict[str, Any]', med: 'Mediation', code: str) -> 'tuple[datetime.date | None, str]':
    """日付が無い行 r の、日目と紙の届いた日から決めた開催の日（初日＋日目−1）と訳。決まれば (日, 決め方の文)、決まらなければ (None, 飛ばした訳)（2026-10-27）"""
    m = ARRIVED_DAY.search(r.get('元ファイル') or '')
    dn = r.get('日目') or ''
    if not dn.isdigit():
        return None, r.get('_day1_no') or SKIP_NO_DATE  # 2026-10-27 日目も無く first_day で1日目と決めなかった紙は、決めなかった訳
    got = real_day(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    if got is None:
        return None, f'{SKIP_NO_DATE}（日目{dn}は読めたが、紙の届いた日がファイルの名前に無い）'
    hit = [(d0, d1) for d0, d1, _ in med.spans.get(code, []) if got <= d0 <= got + datetime.timedelta(days=DAYS_BEFORE)]
    if len(hit) != 1:
        return None, f'{SKIP_NO_DATE}（日目{dn}は読めたが、届いた日{got.month}/{got.day}から{DAYS_BEFORE}日以内に始まる開催が表に{len(hit)}つ）'
    d0, d1 = hit[0]
    day = d0 + datetime.timedelta(days=int(dn) - 1)
    if day > d1:
        return None, f'{SKIP_NO_DATE}（日目{dn}が、届いた日{got.month}/{got.day}の後に始まる開催 {d0.month}/{d0.day} 初日の日数を超える）'
    if r.get('_day1'):
        return day, r['_day1']  # 2026-10-27 日目も紙に無く first_day で1日目と決めた行は、その決め方の文
    return day, f'紙に日付が無いので、日目{dn}と届いた日{got.month}/{got.day}から {d0.month}/{d0.day} 初日の開催の{day.month}/{day.day}として照らした'


def _lookup(r: 'dict[str, Any]', ds: str, med: 'Mediation', codes: 'dict[str, str]', today: datetime.date) -> 'tuple[str, str | None, str]':
    """行 r（紙の日付 ds）の選手の、その開催の表の整理番号を引く。(照らせなかった訳, 表の整理番号, 照らす選手でない訳の中身)。
    照らせれば訳は空、照らせなければ番号は None。中身は照らす選手でないときだけ（表の区分の名前か NOT_LISTED）。
    ds が空なら、日目と紙の届いた日で開催の日を決める（dayno_day。2026-10-27）"""
    if not med.ok():
        return (SKIP_BAD_FILE + f'（{med.error}）' if med.error and med.error != 'ファイルが無い' else SKIP_NO_FILE), None, ''
    code = codes.get(r['場'])
    if not code:
        return SKIP_NO_PLACE, None, ''
    day, why = (paper_day(ds, today), SKIP_NO_DATE) if ds else dayno_day(r, med, code)
    if day is None:
        return why, None, ''
    key = med.kaisai(code, day)
    if key is None:
        return SKIP_NO_KAISAI + f'（表の最新は {med.made()} に取り込んだ分で、いちばん新しい開催は {md_text(med.last)} 初日）', None, ''
    s = med.table[key].get(int(r['登録番号']))
    return ('', s, '') if s else (SKIP_NO_RIDER, None, med.others.get(key, {}).get(int(r['登録番号']), NOT_LISTED))


def run(rows: 'list[dict[str, Any]]', med: 'Mediation', codes: 'dict[str, str]') -> 'dict[tuple[str, str], dict[str, Any]]':
    """選手の行の整理番号をあっせんで照らし、合わない行を要確認に下げる。(元ファイル, ページ) → dict(場, 日付, 照らした, 一致, 違う, 別の読み, 照らせない, 訳, 載っていない) を返す。
    違う：人へ回した行。別の読み：機械の別の読みが表と同じで AI の確かめに残した行。載っていない：開催は表にあるが、読んだ登録番号の選手が照らす選手でない行の
    (R, 車番, 登録番号, 中身)。日付の読めないページは、同じPDF・同じ場のほかのページの日付が1つだけなら、その日付を使う。
    それも無ければ、日目と紙の届いた日で開催の日を決め（dayno_day）、決まったページは 日付 にその日、決め方 に文を入れる（2026-10-27）。
    日目も無い紙は、先に first_day で1日目と決められれば行の 日目 に 1 を入れる（結果の CSV に出て、仮メン入力が日目で使う。2026-10-27）"""
    dates: dict[tuple[str, str], set[str]] = {}
    for r in rows:
        if r.get('日付'):
            dates.setdefault((r['元ファイル'], r['場']), set()).add(r['日付'])
    today = _today()
    if med.ok():
        first_day(rows, med, codes)  # 2026-10-27 日付も日目も無い紙を、届いた日と開催の表で1日目と決められれば 日目 に 1 を入れる
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        if not r.get('車番') or not (r.get('登録番号') or '').isdigit():
            continue
        ds = r.get('日付') or (min(dates[(r['元ファイル'], r['場'])]) if len(dates.get((r['元ファイル'], r['場']), ())) == 1 else '')
        # 2026-10-27 日付が無く日目と届いた日で開催の日を決めたページは、記録に決めた日と決め方を出す（watch/mediation_log.py の page_lines）
        dd, how = dayno_day(r, med, codes[r['場']]) if not ds and med.ok() and codes.get(r['場']) else (None, '')
        shown = ds or (f'{dd.month}/{dd.day}' if dd else '')
        pg = out.setdefault(
            (r['元ファイル'], r['ページ']), dict(場=r['場'], 日付=shown, 照らした=0, 一致=0, 違う=0, 別の読み=0, 照らせない=0, 訳='', 載っていない=[], **({'決め方': how} if dd else {}))
        )
        why, s, kind = _lookup(r, ds, med, codes, today)
        free = r.get('整理番号照合') == 'あっせん表なし'  # 今のあっせん表（--assen）で照らした行の欄は書き替えない
        if why == SKIP_NO_RIDER:
            pg['載っていない'].append((r.get('R', ''), r['車番'], r['登録番号'], kind))
            r['整理番号照合'] = (COL_OFF if kind == NOT_LISTED else COL_KIND.format(k=kind)) if free else r['整理番号照合']
        cands = {x.lstrip('0') for x in machine_seiri(r)}  # 機械の候補（_md を入れる前に取る。入れた後は表の番号だけに絞られる）
        if s is not None:
            r['_md'] = s  # 整理番号が読めない行も、AI の確かめは表の番号でしか確定にしない
        if s is None or not r['整理番号']:
            pg['照らせない'] += 1
            pg['訳'] = pg['訳'] or why or SKIP_NO_SEIRI
            # 2026-11-06 その開催の表に載っていて整理番号だけが空の選手（正追加・補充など）は、場の裏付けがあるので、場名が刷られた紙と同じく何もしない
            # （四日市 11/05 20:49・21:16：朝の表の作り直しで正追加（整理番号が空）になった9人が、字のきれいな紙で人に回った）
            if r.get('_place_roster') and s is None and not (why == SKIP_NO_RIDER and kind != NOT_LISTED):
                # 2026-11-03 場を選手の顔ぶれで決めた行（judge/roster_place.py）は、表で整理番号を照らせたときだけ確定にできる。
                # 照らせない行（今朝の表にいない選手・開催の日が決まらない）は人へ回し、理由の頭を AI の確かめに回す言葉にしない
                r['判定'] = '要確認'
                r['入力に使う番号'] = ''
                r['理由'] = ';'.join([x for x in r['理由'].split(';') if x] + [f'{REASON_ROSTER_OFF}（{why or SKIP_NO_SEIRI}）'])
            continue
        pg['照らした'] += 1
        if r['整理番号'].lstrip('0') == s:
            pg['一致'] += 1
            r['整理番号照合'] = COL_OK if free else r['整理番号照合']
            continue
        if s in cands and r['判定'] == '要確認':
            # 2026-10-22 読みは表と違うが、機械の別の読みが表と同じ：今の AI の確かめの道に残す（AI の答えが表の番号のときだけ確定。judge/ai/parts.py の machine_seiri）
            pg['別の読み'] += 1
            r['整理番号照合'] = COL_ALT.format(s=s) if free else r['整理番号照合']
            r['理由'] = ';'.join([x for x in r['理由'].split(';') if x] + [f'{REASON_ALT}{s}（機械の別の読みと同じ）'])
            continue
        pg['違う'] += 1
        r['整理番号照合'] = COL_NG.format(s=s) if free else r['整理番号照合']
        r['判定'] = '要確認'
        r['入力に使う番号'] = ''
        r['理由'] = ';'.join([x for x in r['理由'].split(';') if x] + [f'{REASON_NG}（読み{r["整理番号"]}・表では{s}）'])
    return out
