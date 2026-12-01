"""記録（記録_日付.txt）の「人が確かめる」の文を作る（2026-10-17。前は行の理由の言葉を並べるだけで、紙のどこを見ればよいか分からなかった）。
・文には、紙のどこ（何時着の何ページ目・何R・何番車・どの欄）・機械が何と読んだか・なぜ人に回したか・人は紙の何を見ればよいか、を入れる
・途中の段階（R番号の確かめ待ち）の文には、まだ決まっていないこと・いつ決まるかを書く
・材料は結果の CSV の行と、行の場所（result.csv.rows.json）にある疑いの中身（head・headoff）。文を作るだけで、記録には書かない（書くのは watch/process_pdf.py）"""

import os
import re
import json
from typing import TYPE_CHECKING
from common.catch import catch

from match.page_race import HEAD_ROW_FLAG, HEAD_GAP, RACE_WAIT_SPLIT, SPLIT_FROM
from match.page_rows import CAR_ORDER_FLAG
from judge.ai.settings import RACE_AI_NG  # レース番号を AI で決められなかった行の理由の頭（2026-10-22 直書きをやめた）
from judge.ai.rows import RACE_AI_MS_NG  # AI の答えが予定表の R と違って R番号を空けた行の理由の頭（2026-10-28）
from judge.mediation_check import REASON_NG, REASON_ALT  # 整理番号がマスタ（あっせんの表）と合わない行・機械の別の読みが表と同じ行の理由の頭（2026-10-22）

if TYPE_CHECKING:
    from typing import Any

WAIT = 'R番号の確認待ち'  # R番号の確かめ待ちの理由の頭（judge/file_race.py の PEND・match/page_race.py の RACE_WAIT_RNONE と同じ頭）
VENUE_NG = '場名が読めない'  # judge/file_race.py の _fill_place が付ける理由。後ろのページで決まりうるので、R番号と同じく最後のページまで確かめ待ち（2026-10-20）
ONE_OR_TWO = WAIT + '(1か2)'  # 機械が R番号を1か2と読んだ確かめ待ち（match/page_race.py。紙が11R・12Rで頭の「1」を読み落とした恐れがある）
NO_RACE = 'R番号が読めない'  # match/page_race.py の理由（紙が10Rで頭の「1」が薄いと、残った「0」はレース番号に使わないのでここに入る）
PEN_ONE = '紙が10R・11R・12Rで頭の「1」が薄いときは、ペンで濃くしてからスキャンし直して入れ直す'  # 頭の「1」が薄い紙は現場がペンで濃くする（2026-10-19 決めた。場を問わない）
CAR_READ = re.compile(r'車番の読み(\d)と並び順(\d+)が違う')
SEIRI = re.compile(r'整理番号が怪しい（(.*?)）')  # 中の理由は「;」でつながる（judge/verdict.py）
MD_NG = re.compile(re.escape(REASON_NG) + r'（読み(\d*)・表では(\d+)）')  # 整理番号がマスタと合わない行の理由（judge/mediation_check.py。2026-10-22）
MD_ALT = re.compile(re.escape(REASON_ALT) + r'(\d+)（機械の別の読みと同じ）')  # 読みは表と違うが機械の別の読みが表と同じ行の理由（同上）
ARRIVED = re.compile(r'_\d{4}_\d{2}_\d{2}_(\d{2})_(\d{2})_\d{2}_')  # FAX の PDF の名前の届いた時刻
# 割れたページを AI でも決められなかった理由（judge/ai/race_split.py の _apply_split が付ける「R番号が機械とAIで食い違う(7か1/1)」の形。2026-10-22）
SPLIT_NG = re.compile(re.escape(RACE_AI_NG) + r'(\d+)か(\d+)/')
SEIRI_LOOK = '紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）'  # 整理番号の欄を見る文（seiri_text と整理番号のマスタの文で同じ。2026-10-22 名前を付けた。文は前のまま）
MISSED = '選手の行を読み取れなかった'  # judge/verdict.py が読み落とした選手の分だけ足す行の理由の頭（「…（人が紙を見て打つ）」）
AI_WAIT = 'AIで機械の読みを確かめる'  # AI の確かめ待ちの行が待っている物の文（AI は紙1本の最後のページで1回。2026-10-28）


def race_no_note(cdir: str, name: str, R: str, errs: 'list[BaseException] | None' = None) -> str:
    """そのページのR番号が、どう決まったかを素人の言葉で返す（確かめ読み＝ocr/header_race.py の HeaderReader の「Rの左」の読み直し）。
    控え（ページ名.json）が読めなかったときは、その例外を errs に足す（呼ぶ側が理由と道筋を記録に出す。2026-10-19 黙って文に型の名前だけ書いていた）"""
    caught: list[BaseException] = []
    rn = None
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。控えが無い・壊れているときは rn を None のまま
        rn = json.load(open(os.path.join(cdir, name + '.json'))).get('race_no', [])
    if caught:
        why = type(caught[0]).__name__
        if errs is not None:
            errs.append(caught[0])
    if not R:
        return 'R番号が決まらない（人が確かめる）'
    if rn is None:
        return f'R番号は見出しの読みで決めた（確かめ読みの控えが読めない: {why}）'  # pyright: ignore[reportPossiblyUnboundVariable]
    nos = {x['no'].lstrip('0') for x in rn}
    if R in nos and len(nos) == 1:
        return 'R番号は見出しの読みと確かめ読みが一致'
    if nos:
        return f'R番号は{R}Rに決めた（確かめ読みは{"・".join(sorted(nos))}）'
    return 'R番号は見出しの読みで決めた（確かめ読みでは数字が取れなかった）'


def notes(cdir: str, errs: 'list[BaseException] | None' = None, raw: 'list[dict[str, Any]] | None' = None) -> 'tuple[dict[tuple[str, str], dict[str, Any]], str]':
    """作業フォルダの result.csv.rows.json から、(ページ, 車番) → 疑いの中身（head・headoff）を読む。返り値：(表, 読めなかった訳)。
    読めなければ空の表と訳を返す（文は中身なしで作り、呼ぶ側が記録に「注意」を出す。2026-10-17 前は黙って空にしていた）。
    読めなかった例外は errs に足す（呼ぶ側が道筋を記録に残す。2026-10-19）。
    raw を渡すと、読んだ行の場所の一覧をそのまま足す（車番が空の読み落としの行は表の鍵が重なるので、紙の何番目の行かは一覧から見る。2026-10-20）。
    開き方は、書く側（judge/result.py）と AI の確かめ（judge/ai/rows.py）と同じく、文字コードを指定しない"""
    path = os.path.join(cdir, 'result.csv.rows.json')
    caught: list[BaseException] = []
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。読めなければ下へ抜ける
        with open(path) as f:
            bs = json.load(f)
            if raw is not None:
                raw.extend(bs)
            return {(b.get('page', ''), str(b.get('car', ''))): b for b in bs}, ''
    if errs is not None:
        errs.append(caught[0])
    return {}, f'{type(caught[0]).__name__}: {caught[0]}'


def key(r: 'dict[str, Any]') -> 'tuple[str, str]':
    """行の (ページ, 車番) を文字でそろえる。見張りに渡る行は照合が返した物そのままで車番が数、AI の確かめで結果を読み直した行は文字（2026-10-17
    数のまま引いて、控えの表に当たらず「疑いを外した」の1行が見張りの記録に出なかった）"""
    return r.get('ページ', ''), str(r.get('車番', ''))


def where(r: 'dict[str, Any]', k: int) -> str:
    """紙のどこか：「16:31着の5ページ目」（FAX の名前でなければ「5ページ目」）"""
    m = ARRIVED.search(r.get('元ファイル', ''))
    return (f'{m.group(1)}:{m.group(2)}着の' if m else '') + f'{k}ページ目'


def race(r: 'dict[str, Any]') -> str:
    """「10R」（R番号が決まっていなければ「R不明」）"""
    return f"{r['R']}R" if r.get('R') else 'R不明'


def reasons(r: 'dict[str, Any]') -> list[str]:
    """行の理由を1つずつに分ける（「整理番号が怪しい（…;…）」は中の「;」で割らない）"""
    t = r.get('理由', '')
    m = SEIRI.search(t)
    out = [m.group(0)] if m else []
    rest = SEIRI.sub('', t) if m else t
    return out + [x for x in rest.split(';') if x]


def page_lines(real: 'list[dict[str, Any]]', note: 'dict[tuple[str, str], dict[str, Any]]', k: int) -> 'list[tuple[str, str]]':
    """ページで1行の文（区分, 文）。先頭の行の抜けの疑い・車番の並び・疑いを外したこと"""
    if not real:
        return []
    r0 = real[0]
    head = f'{where(r0, k)}・{race(r0)}'
    n = len(real)
    out = []
    flags = {x for r in real for x in reasons(r)}
    b = next((note.get(key(r), {}) for r in real if note.get(key(r), {}).get('head')), {})
    if HEAD_ROW_FLAG in flags:
        out.append(('注意', f'{head} の{n}人を人へ：{head_why(b.get("head", ""))}。紙の1番車の選手が、結果の先頭にいるかを見る'))
    if CAR_ORDER_FLAG in flags:
        bad = [m for r in real for m in CAR_READ.finditer(r.get('理由', ''))]
        said = '、'.join(f'{m.group(2)}番目の行の車番を「{m.group(1)}」と読んだ' for m in bad) or '車番の読みが並び順と合わない'
        out.append(('注意', f'{head} の{n}人を人へ：{said}。行を読み落としたか、車番の欄の読み違い。紙の車番の欄と、結果の人数を見る'))
    off = next((note.get(key(r), {}).get('headoff', '') for r in real if note.get(key(r), {}).get('headoff')), '')
    if off:
        out.append(('正常', f'{head}：先頭の行の抜けの疑いを外した（{off}）'))
    return out


def missed(r: 'dict[str, Any]') -> bool:
    """車番の決まらなかった「選手の行を読み取れなかった（人が紙を見て打つ）」行か（2026-10-20 取手 10/20 14:34 の5R：7番車の行を読み落とし、
    この行が足されたのに、車番が空なのでページの行にも読み取り終了の行にも「人が確かめる0人」と出た）。ページ全体が読めない行は入らない"""
    return not r.get('車番') and (r.get('理由') or '').startswith(MISSED)


def _mid(b: 'dict[str, Any]') -> float | None:
    """行の場所の箱の縦の真ん中（箱が無ければ None）"""
    box = b.get('box') or []
    return (box[1] + box[3]) / 2 if len(box) == 4 else None


def missed_line(real: 'list[dict[str, Any]]', miss: 'list[dict[str, Any]]', raw: 'list[dict[str, Any]]', k: int) -> str:
    """車番の決まらなかった読み落としの行の文（ページの行の直後に「注意」で1行。2026-10-20）。紙の表の上から何番目の行か・読めた行のどこかを、
    行の場所の控え（raw）の縦の位置で書く。読み落としより下の行は結果の車番が1つずつずれていることがあるので、車番では書かず、読めた行の何行目かで書く。
    控えが無い・数が合わないときは場所を書かず、紙の何を見るかだけ書く"""
    r0 = real[0]
    page = r0.get('ページ', '')
    got = sorted(y for b in raw if b.get('page') == page and str(b.get('car', '')) and (y := _mid(b)) is not None)
    ys = sorted(y for b in raw if b.get('page') == page and not str(b.get('car', '')) and (y := _mid(b)) is not None)
    spots = []
    for y in ys if len(ys) == len(miss) and got else []:
        up = sum(1 for yy in got if yy < y)
        side = f'読めた行の{up}行目と{up + 1}行目の間' if 0 < up < len(got) else ('表のいちばん下' if up else '表のいちばん上')
        spots.append(f'上から{up + len(spots) + 1}番目の行（{side}）')
    at = '・'.join(spots) or '紙の何番目の行かは分からない（結果に無い選手を紙で探す）'
    return (
        f'{where(r0, k)}・{race(r0)} の{len(real) + len(miss)}人のうち{len(miss)}人は、選手の行を読み取れなかった（どの車番か決められない）→ 人へ：{at}。'
        '紙のその行の車番・整理番号・選手名を見て、人が打つ'
    )


def head_why(h: str) -> str:
    """先頭の行の抜けの疑いの中身（match/page_race.py の head_note：「すき間1.6」か「見出しの字…」）を、紙の言葉の文にする"""
    if h.startswith('すき間'):
        n = f'、選手1人分の行の{h[3:]}倍の' if h[3:] else 'の'  # 倍数が無い（行の間隔が決まらなかった）ときは数を書かない
        return f'1番車の選手の行（レース名のすぐ下）を読み落とした疑い。レース名の下から1番車の行まで{n}すき間があった（{HEAD_GAP}倍を超えると疑う）'
    if h.startswith('見出しの字'):
        m = re.search(r'(?<!\d)(\d{5})', h)
        what = f'名簿の登録番号と同じ数字「{m.group(1)}」' if m else '年齢の形の字（NN才）'
        return f'レース名の欄の中に{what}があった（読んだ字「{h[5:]}」。FAXの送り元の行などのことがある）。1番車の行をレース名の欄と取り違えた疑い'
    return '1番車の選手の行（レース名のすぐ下）を読み落とした疑い'


def seiri_text(r: 'dict[str, Any]', page_rows: 'list[dict[str, Any]]', why: str) -> str:
    """「整理番号が怪しい（…）」を、何と読んだか・紙の何を見るかの文にする"""
    s = r.get('整理番号', '')
    parts = []
    for x in (y for y in SEIRI.search(why).group(1).split(';') if y):  # pyright: ignore[reportOptionalMemberAccess]  呼ぶ側で SEIRI に当たる理由だけを渡す
        if m := re.fullmatch(r'整理番号の2回の読みが違う\((\d*)/(\d*)\)', x):
            parts.append(f'整理番号を1回目は「{m.group(1) or "読めず"}」、2回目は' + (f'「{m.group(2)}」と読んだ' if m.group(2) else '読めなかった'))
        elif x == '整理番号が重複':
            others = sum(1 for o in page_rows if o is not r and o.get('整理番号') == s)
            parts.append(f'同じページに「{s}」がもう{others}人いる' if others else '同じページに同じ整理番号の人がいる')
        elif m := re.fullmatch(r'整理番号の桁落ちの疑い\((\d*)/(\d*)\)', x):
            parts.append(f'整理番号を「{m.group(1)}」と読んだが、欄だけを読み直すと「{m.group(2)}」（桁が落ちた疑い）')
        elif m := re.fullmatch(r'整理番号の枠の読み直し\((\d*)\)', x):
            parts.append(f'欄だけを読み直すと「{m.group(1)}」')
        elif x == '整理番号の位置がほかの行とずれる':
            parts.append('整理番号として拾った数字の位置が、ほかの行とずれている（隣の欄の数字を拾った恐れ）')
        else:
            parts.append(x)
    return '。'.join(parts) + '。' + SEIRI_LOOK


def row_text(r: 'dict[str, Any]', page_rows: 'list[dict[str, Any]]') -> str:
    """人が確かめる行の文。ページで1行に書いた理由（先頭の行・車番の並び）は「上の行」とだけ書く"""
    who = f"{race(r)} {r.get('車番')}番車 {r.get('選手名') or '名前読めず'}（整理番号{r.get('整理番号') or '読めず'}・登録番号{r.get('登録番号') or '読めず'}）"
    rs = reasons(r)
    page_level = [x for x in rs if x in (HEAD_ROW_FLAG, CAR_ORDER_FLAG) or CAR_READ.fullmatch(x)]
    own = [x for x in rs if x not in page_level]
    txt = []
    for x in own:
        md_, alt_ = MD_NG.fullmatch(x), MD_ALT.fullmatch(x)  # 整理番号がマスタと合わない・機械の別の読みが表と同じ（2026-10-22。整理番号の欄の文と同じ形で、紙の整理番号の欄を見ると書く）
        txt.append(
            seiri_text(r, page_rows, x)
            if SEIRI.fullmatch(x)
            else f'整理番号{md_.group(1)}が、表のこの選手の整理番号{md_.group(2)}と合わない（整理番号の読み違いか選手変更）。{SEIRI_LOOK}'
            if md_
            else f"整理番号を{r.get('整理番号') or '読めず'}と読んだが、機械の別の読み（欄だけの読み直しか、桁落ちの疑いの長いほう）は{alt_.group(1)}で、"
            f'表のこの選手の整理番号{alt_.group(1)}と同じ。{SEIRI_LOOK}'
            if alt_
            # 2026-10-26 何が起きたかを書く（和歌山 10/26 11:00 着の7R：きれいな紙で「R番号が読めない」とだけ出て、現場がなぜ人に回ったか分からなかった）
            else f'{x}（見出しの「何R」の数字を機械が拾えず、同じFAXの前後のページの並び・発走時刻からも決められなかった）。紙の見出しの何Rを見て打つ。{PEN_ONE}'
            if x == NO_RACE
            else x
        )
    if page_level:
        txt.append('ページの理由は上の行')
    return f"人が確かめる行: {who}：{'。'.join(txt) or '-'}"


def waiting(r: 'dict[str, Any]') -> bool:
    """R番号か場名の確かめ待ちだけで要確認の行か（後ろのページの照合や AI で決まりうる。場名は2026-10-20 に足した）。
    確認待ち(割れ)の行は、前からの「手がかりが食い違う」の理由と一緒に付くので、その理由は確かめ待ちに数える。AI でも決められなかった後も
    割れのまま最後のページまで来た行として扱う（最後の文で、何と何に割れたかを書くため。2026-10-22）"""
    rs = reasons(r)
    if RACE_WAIT_SPLIT in rs or any(SPLIT_NG.match(x) for x in rs):
        rs = [x for x in rs if not x.startswith(SPLIT_FROM) and not SPLIT_NG.match(x)] or [RACE_WAIT_SPLIT]
    return bool(rs) and all(x.startswith(WAIT) or x == VENUE_NG for x in rs)


def race_or_venue_wait(x: str) -> bool:
    """理由 x が R番号か場名の確かめ待ちか、AI・予定表と食い違って R番号を空けた理由か（割れの手がかりの理由を含む。ほかの理由と一緒に付いた行を見分けるため。2026-10-28）"""
    return x.startswith(WAIT) or x == VENUE_NG or x.startswith(SPLIT_FROM) or x.startswith((RACE_AI_NG, RACE_AI_MS_NG))


def split_what(rows: 'list[dict[str, Any]]') -> str:
    """割れたまま決まらなかった行の、何と何に割れたかの文（紙面の言葉。割れていなければ空。2026-10-22）"""
    for r in rows:
        for x in reasons(r):
            m = SPLIT_NG.match(x)
            got = [m.group(1), m.group(2)] if m else sorted(set(x[len(SPLIT_FROM) :].rstrip(')').split(',')), key=int) if x.startswith(SPLIT_FROM) else []
            if len(got) == 2:
                return f'（見出しのレース番号を、機械が{got[0]}Rと{got[1]}Rの2通りに読んだ）'
    return ''


def wait_what(wait: 'list[dict[str, Any]]') -> str:
    """確かめ待ちの行が待っている物の文（場名が読めない行があれば場名も書く。R番号だけなら前からの文のまま）。
    AI の確かめ待ちの行（R番号も場名も決まっている行）があれば「AIで機械の読みを確かめる」を足す（2026-10-28）"""
    ai_ = [r for r in wait if not waiting(r)]
    wait = [r for r in wait if waiting(r)]
    r_ = 'R番号を前後のページの並び・発走時刻・AIで決める'
    if not wait and ai_:
        return AI_WAIT
    if not any(VENUE_NG in reasons(r) for r in wait):
        w_ = r_
    elif all(reasons(r) == [VENUE_NG] for r in wait):
        w_ = '場名を同じ送り元の後ろのページで決める'
    else:
        w_ = '場名を同じ送り元の後ろのページで、' + r_
    return w_ + ('。ほかは' + AI_WAIT if ai_ else '')


def counts(ok: int, ng: int, wait: int, what: str = 'R番号を前後のページの並び・発走時刻・AIで決める') -> str:
    """ページの1行目の人数の文。確かめ待ち（R番号を後ろのページで決める）は、最後のページまでは人が確かめるに数えない"""
    if not wait:
        return f'確定{ok}人・人が確かめる{ng}人'
    return f'確定{ok}人・確かめ待ち{wait}人（{what}。PDFを読み終えたら決まる）・人が確かめる{ng - wait}人'


def settle(rows: 'list[dict[str, Any]]', seen: 'dict[str, Any]', k: int, N: int) -> 'list[tuple[str, str, int, str, list[dict[str, Any]], list[dict[str, Any]]]]':
    """前に記録に出したページ（seen：ページ → 出した時のページ番号・確定の数・確かめ待ちで行を出さなかった車番）の、後ろのページの照合での変わり目の文。
    返り値：(区分, 文, そのページの番号, ev, 人が確かめる行として続けて出す行, そのページの行) のリスト。seen の確定の数は書き換える。
    ・確定が増えた：「…：R番号を「決め方」で決めた → n人確定」。場名が読めなかったページは「…：場名を高知、R番号を6Rに決めた（決め方）→ n人確定」（2026-10-20）
    ・確定が減った（並びが合わない・AIと食い違ってRを空けた）：「…：前に確定とした n人を人へ戻した（理由）」
    ・最後のページの後：まだR番号の確かめ待ちの行は「R番号を前後のページの並び・発走時刻・AIでも決められなかった → n人を人へ。紙のレース番号（何R）を見る」と、その行。
      R番号を1か2と読んで決まらなかった紙には、頭の「1」が薄い10R〜12Rならペンで濃くして入れ直す、を足す（2026-10-19）。
      確かめ待ちで行を出さなかったが、ほかの理由で人へ回った行は、その行だけ出す。ページを読んだ時に出した行は、もう出さない"""
    out = []
    for name, s_ in seen.items():
        if name.startswith('_'):
            continue  # 控えの印（_note_bad など）
        real = [r for r in rows if r.get('ページ') == name and r.get('車番')]
        if not real or s_['k'] == k:
            continue
        ok = sum(1 for r in real if r['判定'].startswith('確定'))
        head = f"{where(real[0], s_['k'])}・{race(real[0])}"
        aiw = s_.get('aiw', set())  # AI の確かめ待ちで行を出さなかった車番（2026-10-28）
        # AI の確かめで確定になった行（裏付けに AI一致）のうち、ページの時点で確かめ待ちにした行（R番号の確かめ待ちから AI 待ちに変わった行も入る）
        nai = sum(1 for r in real if r['判定'].startswith('確定') and 'AI一致' in (r.get('裏付け') or '') and key(r)[1] in s_['waited'])
        if ok > s_['ok'] and nai and ok - nai <= s_['ok']:  # 増えたのは AI の確かめの分だけ（R番号の決め方の欄は前から入っていることがあるので使わない。2026-10-28）
            out.append(('正常', f'{head}：最後のページの後のAIの確かめで{nai}人を確定 → {ok}人確定', s_['k'], 'page_settled', [], real))
        elif ok > s_['ok']:
            how = '・'.join(sorted({r['R番号の決め方'] for r in real if r.get('R番号の決め方')})) or '後ろのページの照合'
            by_ai = f'・AIの確かめで{nai}人' if nai else ''  # 同じ回に AI の確かめでも確定になった人数（かぎかっこの外に書く。2026-10-28）
            if s_.get('place') == '' and real[0].get('場'):  # 場名が読めず確かめ待ちにしたページ：何を何に決めたかを書く（2026-10-20）
                out.append(('正常', f"{head}：場名を{real[0]['場']}、R番号を{race(real[0])}に決めた（{how}）{by_ai}→ {ok}人確定", s_['k'], 'page_settled', [], real))
            else:
                out.append(('正常', f'{head}：R番号を「{how}」で決めた{by_ai} → {ok}人確定', s_['k'], 'page_settled', [], real))
        elif ok < s_['ok']:
            why = next((x for r in real if not r['判定'].startswith('確定') for x in reasons(r) if 'R番号' in x), '') or '後ろのページの照合'
            out.append(('注意', f'{head}：前に確定とした{s_["ok"] - ok}人を人へ戻した（{why}）', s_['k'], 'page_settled', [], real))
        s_['ok'] = ok
        if k == N and s_.get('waited'):
            left = [r for r in real if not r['判定'].startswith('確定') and key(r)[1] in s_['waited']]
            # R番号か場名がまだ決まらない行（ほかの理由も重なった行と、最後の AI・予定表と食い違って R番号を空けた行を含む。2026-10-28）
            still = [r for r in left if waiting(r) or any(race_or_venue_wait(x) for x in reasons(r))]
            if still and any(VENUE_NG in reasons(r) for r in still):  # 場名が読めないまま最後のページまで来た（2026-10-20）
                out.append(('注意', f'{head}：場名を同じ送り元の後ろのページの照合でも決められなかった → {len(still)}人を人へ。紙の見出しの場名を見る', s_['k'], 'page_check', still, real))
            elif still:
                pen = f'。{PEN_ONE}' if any(ONE_OR_TWO in reasons(r) for r in still) else ''  # 1か2で決まらない紙は、頭の「1」が薄い11R・12Rのことがある（2026-10-19）
                sp = split_what(still)  # 割れたまま決まらなかった紙は、何と何に割れたかを書く（2026-10-22）
                out.append(
                    ('注意', f'{head}：R番号を前後のページの並び・発走時刻・AIでも決められなかった → {len(still)}人を人へ。紙のレース番号（何R）を見る{sp}{pen}', s_['k'], 'page_check', still, real)
                )
            ai_left = [r for r in left if r not in still and key(r)[1] in aiw]  # AI の確かめ待ちだった行で、AI でも確定にならなかった行（2026-10-28）
            if ai_left:
                out.append(('注意', f'{head}：AIの確かめで確定にならなかった（AIの答えが合わない・上限などで送れなかった）→ {len(ai_left)}人を人へ', s_['k'], 'page_check', ai_left, real))
            other = [r for r in left if r not in still and key(r)[1] not in aiw]
            if other:
                out.append(('注意', f"{head}：{'場名・R番号' if s_.get('place') == '' else 'R番号'}は決まったが、ほかの理由で{len(other)}人を人へ", s_['k'], 'page_check', other, real))
    return out
