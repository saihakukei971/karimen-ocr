"""照合の前半：ページを1枚ずつ回し、4つの段で選手の行を作る（2026-10-08 構成の作り直しで照合（extract.py）から分けた。中身は1文字も変えていない）。
1段目（ここ）：目印（登録番号＋期）を探し、行の間隔と見出しの範囲を決める
2段目 match/page_race.py：R番号・場名など　3段目 match/page_rows.py：選手の行　4段目 match/page_missing.py：見落とし
・段をまたぐ値は、ページの入れ物 pc（match/page_context.py の PageContext）の属性として受け渡す。段の中だけで使う値は、その段の中の変数のまま
・名簿・開催場マスタ・読み直しの部品・PDF1本の入れ物も、pc に入れて各段へ渡す（PageMatcher が入れる）
・どれかの段がページを飛ばす（True を返す）と、残りの段とページの控え（PageMatcher.cache）への保存も飛ばす（前の continue と同じ）"""

from loguru import logger
import os
import re
import json
import glob
import statistics
import copy
import traceback
import cv2
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.job import PdfJob
    from data.roster import Roster
    from data.venues import VenueMaster
    from ocr.reread.reader import Rereader
from common.text import normalize_text, box_center_y, box_center_x, box_left, box_right, box_height
from match import page_race, page_rows, page_missing
from match.page_context import PageContext, ROSTER_COUNT_UNKNOWN, LOOSE_MARK
from common.catch import catch

ANCH = re.compile(r'(\d{5})[\s.,・:;]*(\d{2,3})\s*期')
KI = re.compile(r'\W*(\d{2,3})\s*期')
# 2026-10-17 取手：期の箱が登録番号の箱に字の高さの0.53〜0.59倍重なり、0.5倍までの決まりで組にならなかった
KI_OVERLAP = 0.7
# 2026-10-17 取手：登録番号の最後の数字が期の箱に入り込んだ（「5 87期」「694期」）
KI_TAIL = re.compile(r'\W*(\d)\s*(\d{2,3})\s*期')
FOREIGN_KI = 999  # 名簿で外国人選手に付く期（期の範囲に入れない）
# 2026-10-20 松阪 10/20 3R「150B3 109期」・取手 10/20 5R「161959期」：登録番号の数字を英字と読んだ・1字落とした「数字＋期」の箱。目印にならず行ごと抜けた
LOOSE = re.compile(r'[^0-9A-Za-z]{0,2}([0-9A-Za-z][0-9A-Za-z\s.,・:;]{4,10}?)\s*期')
DIGIT_LIKE = str.maketrans('BODQoIlSZ', '800001152')  # 数字と読み違えやすい英字（この組だけ数字に直す）
TSUHOU = re.compile(r'先頭誘導|誘導選手|通報書|予定先頭員|せん[変变]更状況|入替表|直近\s*2\s*場所|出場(?:あっせん|斡旋)')  # 出走表ではない紙の題の字（2026-10-26・10-29。紙は下のコメント）
# 2026-10-29 予定先頭員の表・あっせん変更状況の題も足した（熊本 10/29 16:03 の p09・p13、久留米 10/26 12:02 の p13・p16 で7行と1行ずつ人に回った。
# 「先頭員」だけは出走表の見出しの「先頭員 A2 …」に当たるので足さない。熊本の p13 は「変」を「变」、久留米の p16 は「あっせん」を「コせん」と読んでいたので「せん変更状況」で探す）
# 2026-10-29 入替表（取手 10/17 p12・西武園 10/28 p09・宇都宮 10/28 p13 で1行ずつ）と、あっせん選手一覧（直近2場所成績）（松戸 10/26 13:05 p02 13行・p04 11行）も人に回ったので足した。
# 控え1003ページの本物の出走表708ページに「入替表」「直近2場所」は0。「選手一覧」は字の間が空く紙があり、「欠場」「あっせん」は出走表にも刷られるので使わない
# 「出場あっせん」は熊本 10/29 p08 の逆さの出場あっせん選手一覧表で足した（確定の出たページに0）


def ki_range(active: 'dict[int, dict[str, Any]]') -> 'tuple[int, int] | None':
    """名簿の現役の期の範囲（最小, 最大）。999期と期の無い選手は数えない。数えられる選手がいなければ None"""
    ks = [p['ki'] for p in active.values() if p.get('ki') and p['ki'] != FOREIGN_KI]
    return (min(ks), max(ks)) if ks else None


def ki_of(text: str, reg: str, kr: 'tuple[int, int] | None') -> str | None:
    """「NN期」の箱の文字から期を取る。reg：左の登録番号（5桁）、kr：期の範囲。期の形でなければ None"""
    m = KI.match(text)
    if m and (kr is None or kr[0] <= int(m.group(1)) <= kr[1]):
        return m.group(1)
    # 2026-10-17 範囲の外か期の形でないときだけ、登録番号の最後の数字と同じ先頭の1字を外して、範囲に入れば使う（範囲の中の「111期」は外さない）
    t = KI_TAIL.match(text)
    if kr and t and t.group(1) == reg[-1] and kr[0] <= int(t.group(2)) <= kr[1]:
        return t.group(2)
    return m.group(1) if m else None


def ki_tail1(ki: str, kr: 'tuple[int, int] | None') -> str:
    """「5桁＋期」の箱の期が範囲の外の3桁で、末尾が1・前の2桁が範囲の中なら2桁にする（「期」の左の縦の画を1と読んだ形）。それ以外は読んだまま"""
    # 2026-10-20 松阪 10/20 6R 3番車：「93期」を「931期」と読み、期の検算で人に回った（範囲の中の「111期」「121期」は直さない）
    if kr and len(ki) == 3 and not kr[0] <= int(ki) <= kr[1] and ki.endswith('1') and kr[0] <= int(ki[:2]) <= kr[1]:
        return ki[:2]
    return ki


def _one_more(short: str, long: str) -> bool:
    """long から1字を抜くと short になるか"""
    return len(long) == len(short) + 1 and any(long[:k] + long[k + 1 :] == short for k in range(len(long)))


def loose_anchor(text: str, active: 'dict[int, dict[str, Any]]', kr: 'tuple[int, int] | None') -> 'tuple[str, str] | None':
    """目印にならなかった「数字（英字は1字まで）＋期」の箱から (登録番号, 期) を取る。期は範囲の中の末尾2〜3桁。
    登録番号が5字なら英字を数字に直した物（名簿に無くてもよい。1字違いは照合の fix_reg が名前で直す）。4字・6字なら、1字の抜け・足しで
    同じ期の名簿の番号になる選手がちょうど1人のときだけ。分け方が2通り以上当たるときは使わない"""
    m = LOOSE.match(text)
    if not m or not kr:
        return None
    run = re.sub(r'[\s.,・:;]', '', m.group(1))
    if sum(not c.isdigit() for c in run) > 1:
        return None
    got = set()
    for n in (2, 3):
        ki, reg = run[-n:], run[:-n].translate(DIGIT_LIKE)
        # 2026-10-20 鬼テスト：頭が0の期は使わない（「11B280 56期」を期「056」・登録番号「11B28」と割っていた）
        if not ki.isdigit() or ki.startswith('0') or not kr[0] <= int(ki) <= kr[1] or not reg.isdigit():
            continue
        if len(reg) == 5:
            got.add((reg, ki))
        elif len(reg) in (4, 6):
            cs = [f'{s:05d}' for s, p in active.items() if p.get('ki') == int(ki)]
            got |= {(c, ki) for c in cs if _one_more(reg, c) or _one_more(c, reg)}
    # 2026-11-06 期の中の英字も数字に直す（別府 11/05 18:13 4R：108期を「10B期」と読み、佐藤の行が目印にならず抜けて7人が人に回った）。
    # 前の決まりで1つも当たらないときだけ。前の決まりで当たっていた箱の答えは変えない
    if not got and sum(not c.isdigit() for c in run[-3:]) == 1:
        alt = loose_anchor(run[:-3] + run[-3:].translate(DIGIT_LIKE) + '期', active, kr)
        # 2026-11-06 鬼テストで直した：期の英字直しの上に、登録番号の1字の抜け・足し（4字・6字）や割り直しまで重ねると、
        # 「1234 10B期」で108期の別人 12340、「12345 98S期」で85期の別人 12349 を目印にしていた。
        # 英字を直した期で使うのは、読んだ登録番号が5字そのままで、名簿のその人の期が直した期と同じときだけ
        if alt and run[:-len(alt[1])].translate(DIGIT_LIKE) == alt[0] and active.get(int(alt[0]), {}).get('ki') == int(alt[1]):
            logger.debug(f'目印の予備の道（期の英字を数字に直した）: 「{text}」→ 登録番号{alt[0]}・{alt[1]}期で目印にした')
            got.add(alt)
        elif alt:
            logger.debug(f'目印の予備の道（期の英字を数字に直した）: 「{text}」→ 登録番号{alt[0]}・{alt[1]}期は、読んだ番号そのままでない・名簿の期と違うので目印にしない')
        else:
            logger.debug(f'目印の予備の道（期の英字を数字に直した）: 「{text}」→ 英字を直しても登録番号が1つに決まらないので目印にしない')
    return got.pop() if len(got) == 1 else None


def find_anchors(its: 'list[dict[str, Any]]', active: 'dict[int, dict[str, Any]]') -> 'list[tuple[dict[str, Any], str, str]]':
    """目印（登録番号＋期）を探す。active：名簿の現役（Roster.active）。(箱, 登録番号, 期) の並び（上から順）を返す"""
    A = []
    kr = ki_range(active)
    for i in sorted(its, key=box_center_y):
        i['n'] = re.sub(r'(?<=\d)[|｜](?=\d)', '', i['n'])  # 数字の間に縦線が混ざる（松山「1|5106」2026-10-03）：汚れや罫線。数字だけつなぐ
        m = ANCH.search(i['n'])
        hit = (m.group(1), ki_tail1(m.group(2), kr)) if m else None
        if not hit:  # 登録番号と期が別の箱に分かれた場合：5桁の箱のすぐ右に「NN期」
            m5 = re.fullmatch(r'\D{0,2}(\d{5})\D{0,2}', i['n'].replace(' ', ''))
            if m5:
                nb = [j for j in its if abs(box_center_y(j) - box_center_y(i)) < 0.6 * box_height(i) and -KI_OVERLAP * box_height(i) <= box_left(j) - box_right(i) < 3 * box_height(i)]
                mk = [k for k in (ki_of(j['n'], m5.group(1), kr) for j in nb) if k]
                if mk:
                    hit = (m5.group(1), mk[0])
            # 登録番号の前後に余計な1字が付いて6桁に読んだ（松阪6R9番車「148091」2026-10-03）：前5桁・後5桁のうち名簿にあるのが1つだけで、
            # すぐ右に「NN期」があるときだけ目印にする（確定にするかは、これまでどおり名前などの照合で決まる）
            m6 = re.fullmatch(r'\D{0,2}(\d{6})\D{0,2}', i['n'].replace(' ', '')) if not hit else None
            if m6:
                c5 = {s for s in (m6.group(1)[:5], m6.group(1)[1:]) if int(s) in active}
                # 余計な1字は、たいてい右の「NN期」の先頭の字を重ねて読んだもの（箱が重なる）。重なりも1字分まで認める
                nb = [j for j in its if j is not i and abs(box_center_y(j) - box_center_y(i)) < 0.6 * box_height(i) and -1.0 * box_height(i) <= box_left(j) - box_right(i) < 3 * box_height(i)]
                mk = [x for x in (re.match(r'\W*(\d{2,3})\s*期', j['n']) for j in nb) if x]
                if len(c5) == 1 and mk:
                    hit = (c5.pop(), mk[0].group(1))
        if hit and (not A or box_center_y(i) - box_center_y(A[-1][0]) > 2.0 * box_height(i)):
            A.append((i, hit[0], hit[1]))
    if not A:
        return A
    # 期が読めず目印から漏れた行：名簿にある5桁だけの箱で、他の目印と左端がそろっているもの
    ax_med = statistics.median(box_left(a[0]) for a in A)
    ah0 = statistics.median(box_height(a[0]) for a in A)
    for i in its:
        m5 = re.match(r'\D{0,2}(\d{5})(?!\d)', i['n'].strip())
        if m5 and int(m5.group(1)) in active and abs(box_left(i) - ax_med) < 1.5 * ah0 and all(abs(box_center_y(i) - box_center_y(a[0])) > 2 * ah0 for a in A):
            A.append((i, m5.group(1), ''))
    # 2026-10-20 登録番号を英字と読んだ・1字落とした「数字＋期」の箱で、他の目印と左端がそろっているもの（確定にするかは、これまでどおり名前などの照合で決まる）
    for i in its:
        if abs(box_left(i) - ax_med) < 1.5 * ah0 and all(abs(box_center_y(i) - box_center_y(a[0])) > 2 * ah0 for a in A) and LOOSE.match(i['n']):
            hit = loose_anchor(i['n'], active, kr)
            logger.debug(f"目印の予備の道（数字＋期）: 「{i['n']}」→ {'登録番号' + hit[0] + '・' + hit[1] + '期で目印にした' if hit else '登録番号が1つに決まらないので目印にしない'}")
            if hit:
                i[LOOSE_MARK] = True
                A.append((i, hit[0], hit[1]))
    A.sort(key=lambda a: box_center_y(a[0]))
    return A


class PageMatcher:
    """照合の前半：ページを1枚ずつ回し、4つの段で選手の行を作る。寿命：起動から終わりまで
    ・roster・venues・reader：名簿（Roster）・開催場マスタ（VenueMaster）・読み直しの部品（Rereader）。ページの入れ物に入れて各段へ渡す
    ・cache：(JSONの場所, 更新時刻, あっせん表) → そのページの (行, 読み取れなかったページ, 失敗 or None)（照合の前半）。同じページを2回照合しない。名簿を入れ替えたら forget() で空にする
    ・errors：ページの処理で失敗したもの (PDF, ページ, エラーの種類と文, 詳しいエラー（どの行で起きたか。末尾2000字）)。見張りが記録に出す
    ・控えから出したページの失敗も run のたびに errors に足す（記録に出すのは PDF1本の処理の中で1ページ1回。見張りが決める）"""

    def __init__(self, roster: 'Roster', venues: 'VenueMaster', reader: 'Rereader') -> None:
        """名簿・開催場マスタ・読み直しの部品を覚え、空の控えと空の失敗の一覧を作る"""
        self.roster = roster
        self.venues = venues
        self.reader = reader
        self.cache: dict[tuple[str, float, str], tuple[list[dict[str, Any]], list[dict[str, Any]], tuple[str, str, str, str] | None]] = {}
        self.errors: list[tuple[str, str, str, str]] = []

    def forget(self) -> None:
        """照合の途中の結果の控えを空にする（名簿を入れ替えたとき）"""
        self.cache.clear()

    def run(self, job: 'PdfJob', dirs: 'list[str]', ASSEN: str, rows: 'list[dict[str, Any]]', unread: 'list[dict[str, Any]]', quiet: bool) -> None:
        """ページを1枚ずつ照合し、rows（選手の行）と unread（読み取れなかったページ）に足す。quiet：画面に途中の表示を出さない。
        job：PDF1本の入れ物（PdfJob。向きをそろえた画像をメモリから使う）"""
        for d in dirs:
            for jf in sorted(glob.glob(d + '/p*.json')):
                page = os.path.splitext(os.path.basename(jf))[0]
                pdf = os.path.basename(d.rstrip('/'))
                ck = (jf, os.path.getmtime(jf), ASSEN)
                if ck in self.cache:
                    c_rows, c_unread, c_err = self.cache[ck]
                    rows += copy.deepcopy(c_rows)
                    unread += copy.deepcopy(c_unread)
                    # 2026-10-10：控えから出したページの失敗も errors に足す（前は2回目から足さなかった。記録に何回出すかは見張りが決める）
                    if c_err is not None:
                        self.errors.append(c_err)
                    continue
                r0, u0 = len(rows), len(unread)
                err = None  # このページの失敗（控えにも入れる）
                pc = PageContext(rows, unread, jf, pdf, page, self.roster, self.venues, self.reader, job)  # ページの入れ物（段をまたぐ値）
                caught: list[BaseException] = []
                with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                    if anchors(pc) or page_race.run(pc) or page_rows.run(pc):
                        # 2026-10-29 飛ばすページにも題の字の印を付ける（目印の無いあっせん変更状況のページの「人が打つ」の1行が外れなかった：熊本 10/29 16:03 p13・久留米 10/26 12:02 p16）
                        mark_nonrace(getattr(pc, 'its', []), rows[r0:] + unread[u0:])
                        continue  # ページを飛ばす（控えにも保存しない）
                    page_missing.run(pc)
                if caught:  # このページだけ読み取れない扱いにして、次のページへ
                    e = caught[0]
                    rows[:] = [r for r in rows if not (r['元ファイル'] == pc.pdf and r['ページ'] == pc.page)]
                    unread.append(dict(元ファイル=pc.pdf, ページ=pc.page, 名簿の番号の数=ROSTER_COUNT_UNKNOWN, 失敗=str(e)[:100]))
                    err = (pc.pdf, pc.page, f'{type(e).__name__}: {e}', ''.join(traceback.format_exception(e))[-2000:])
                    self.errors.append(err)
                    if not quiet:
                        logger.warning(f'ページの処理で失敗（このページは人が打つ扱い） {pc.pdf} {pc.page} {e}')
                # 出走表ではない紙（先頭誘導選手通報書・予定先頭員の表など）：題の字で見分け、このページの行と読み取れなかった行の控えに印（_nonrace）を付ける。
                # 行は今までどおり作り、場名・R番号の補いと判定が済んだ後、結果を書く前に外す（judge/result.py）。
                # （2026-10-26 奈良 10/05 12:53 の6ページ目・高知 10/05 15:10 の9ページ目：登録番号が4〜5個あるので #79 の守り（名簿の番号0〜1個）を通らず、
                # 5行と7行が要確認で人に回った。照合の最初で飛ばすと、同じ送りの場名の補い（judge/file_race.py の _fill_place）の元が無くなり、
                # 見出しに場名の無い高知 10/05 15:10 の p01〜p07 の49行が「場名が読めない」になった。題の違う通報書は拾えないが、拾えなければ今と同じく人に回る）
                mark_nonrace(getattr(pc, 'its', []), rows[r0:] + unread[u0:])
                self.cache[ck] = (copy.deepcopy(rows[r0:]), copy.deepcopy(unread[u0:]), err)


def mark_nonrace(its: 'list[dict[str, Any]]', page_rows: 'list[dict[str, Any]]') -> str:
    """ページの字に出走表ではない紙の題の字（TSUHOU）があれば、このページの行と読み取れなかった行の控え（page_rows）に印 _nonrace（見つけた字）を付けて、その字を返す。無ければ空（10-26・10-29）"""
    hit_ = TSUHOU.search(''.join(i.get('n', '') for i in its))
    if not hit_:
        return ''
    for x in page_rows:
        x['_nonrace'] = hit_.group(0)
    return hit_.group(0)


def _find_with_ids(pc: PageContext) -> 'list[tuple[dict[str, Any], str, str]]':
    """目印を探す。「5桁＋期」が1つも無ければ、名簿にある5桁だけの箱が縦にそろって3つ以上あるときそれを目印にする（2026-10-19 読み直しの後も同じ探し方にするため、anchors から分けた）"""
    A = find_anchors(pc.its, pc.roster.active)
    if not A:
        # 期が読めず目印が1つも無いとき：名簿にある5桁だけの箱が縦にそろって3つ以上あれば、それを目印にする
        cs = [i for i in pc.its if (m5 := re.match(r'\D{0,2}(\d{5})(?!\d)', i['n'].strip())) and int(m5.group(1)) in pc.roster.active]
        if len(cs) >= 3:
            mx = statistics.median(box_left(i) for i in cs)
            mh = statistics.median(box_height(i) for i in cs)
            cs = sorted([i for i in cs if abs(box_left(i) - mx) < 1.5 * mh], key=box_center_y)
            A = [(i, re.match(r'\D{0,2}(\d{5})', i['n'].strip()).group(1), '') for i in cs] if len(cs) >= 3 else []  # pyright: ignore[reportOptionalMemberAccess]  直前の正規表現で一致を確かめた物だけ
    return A


def _no_anchor(pc: PageContext) -> bool:
    """目印が1つも無いページ：「読み取れなかった」を1行足して飛ばす（返り値はいつも True）"""
    nroster = sum(1 for i in pc.its if (m5 := re.search(r'(?<!\d)(\d{5})(?!\d)', i['n'])) and int(m5.group(1)) in pc.roster.active)
    # 2026-10-29 人が打つ行になるページ（名簿の番号2つ以上）で題の字が無ければ、逆さに読んだ紙かもしれないので、180度回した上の3割を読み直して題の字を探す
    # （久留米 10/26 12:02 p17：あっせん変更状況の紙を逆さに読み、字が数字だけで印が付かず「人が打つ」の1行が残った。足した字は印を付けるのにだけ使う）
    img_ = pc.job.color(pc.J['img']) if nroster >= 2 and not TSUHOU.search(''.join(i['n'] for i in pc.its)) else None
    if img_ is not None:
        flip = cv2.rotate(img_, cv2.ROTATE_180)
        pc.its = pc.its + [dict(i, n=normalize_text(i.get('n') or i.get('txt', ''))) for i in pc.reader.reocr(flip, 0, 0, flip.shape[1], 0.3 * flip.shape[0], 1.0)]
    pc.unread.append(dict(元ファイル=pc.pdf, ページ=pc.page, 名簿の番号の数=nroster))
    return True


def anchors(pc: PageContext) -> bool:
    """1段目：ページのJSONと画像を読み、目印を探して、行の間隔と見出しの範囲を決める。ページを飛ばすときは True"""
    pc.J = json.load(open(pc.jf))
    pc.its = pc.J['items']
    pc.page = pc.J['page']
    pc.pdf = os.path.basename(pc.J['pdf'])
    img0 = pc.job.color(pc.J['img'])
    # 向きをそろえた画像がメモリにもディスクにも無いページは、理由を書いて人が打つ扱いにする（2026-10-13。前は OpenCV の内部の例外
    # 「!_src.empty()」がそのまま記録に残り、何が起きたか読めなかった。人が打つ扱いになるのは前と同じ）。ファイル名を先に書く（記録の理由は100字で切るため）
    if img0 is None:
        raise FileNotFoundError(f"向きをそろえた画像が無い：{os.path.basename(pc.J['img'])}（{pc.J['img']}）")
    pc.G = cv2.cvtColor(img0, cv2.COLOR_BGR2GRAY)
    for i in pc.its:
        i['n'] = normalize_text(i['txt'])
    # あっせん表（「出場あっせん選手一覧表」など）：仮メンではない。表の題で見分ける。「あっせん」の字だけでは決めない
    # （2026-10-04 小松島1R：選手欄の「[あっせん保留 153日間]」でページごと読み飛ばし、7人が警告なしで抜けた。松戸2Rも同じ）
    if re.search(r'(あっせん|斡旋)[^\s]{0,6}(一覧|名簿)|出場(あっせん|斡旋)', ''.join(i['n'] for i in pc.its)):
        return True
    pc.A = _find_with_ids(pc)
    if not pc.A:
        return _no_anchor(pc)
    # 行の見落とし対策：行と行の間が1.5行分以上あいていたら、その間を切り出して拡大し、文字を探し直す
    # 2026-10-10：行末の説明を実際に合わせた（前は「目印が0個ならここで例外」と書いていたが、0個のときは手前の if not pc.A で返る）
    ah0 = statistics.median(box_height(a[0]) for a in pc.A)  # noqa: F841  値は使っていない。目印が0個のときは手前で返るので、ここで例外にはならない（行を消すかは別のPRで扱う）
    if len(pc.A) > 1:
        p0 = statistics.median([box_center_y(b[0]) - box_center_y(a[0]) for a, b in zip(pc.A, pc.A[1:])])
        gaps = [(box_center_y(a[0]), box_center_y(b[0])) for a, b in zip(pc.A, pc.A[1:]) if box_center_y(b[0]) - box_center_y(a[0]) > 1.5 * p0]
        # 調べ物の表示は、いつも logger.debug で出す（2026-10-10。前は環境変数 DBG を入れたときだけ。settings/logging.json の細かさを DEBUG にすれば出る）
        logger.debug(f"gaps {pc.J['page']} {[(int(a), int(b)) for a, b in gaps]} {int(p0)}")
        if gaps:
            IMG = pc.job.color(pc.J['img'])
            for ya_, yb_ in gaps:
                y0_, y1_ = int(ya_ + 0.3 * p0), int(yb_ - 0.3 * p0)
                new_its = pc.reader.reocr(IMG, 0, y0_, IMG.shape[1], y1_, 1.5)  # pyright: ignore[reportOptionalMemberAccess]  画像は1段目（anchors）で有ることを確かめ済み
                logger.debug(f"  reocr {y0_} {y1_} {[i['n'] for i in new_its if re.search(r'\d{5}', i['n'])]}")
                if any(ANCH.search(i['n']) or ((m5 := re.match(r'\D{0,2}(\d{5})(?!\d)', i['n'].strip())) and int(m5.group(1)) in pc.roster.active) for i in new_its):
                    pc.its = [i for i in pc.its if not (y0_ <= box_center_y(i) <= y1_)] + new_its
            # 2026-10-19 読み直しの後も初めと同じ探し方にする（「5桁＋期」だけで探し直し、期の読めない紙で目印が0個になって中央値で例外になった）。
            # 探し直しで目印が1つも見つからなければ、読み直しの前の目印のまま進める
            pc.A = _find_with_ids(pc) or pc.A
    # 「NN期」は読めたのに、その左の登録番号（5桁）が読めず目印にならなかった行：期の左だけを切り出して拡大し、読み直す
    # （2026-10-03 松山12R：7人中3人の登録番号を、文字として見つけられなかった／4桁しか読めなかった）
    pc.kis = [i for i in pc.its if KI.match(i['n'])]
    if len(pc.kis) >= 3:
        kx = statistics.median(box_left(i) for i in pc.kis)
        kh = statistics.median(box_height(i) for i in pc.kis)
        pc.kis = [i for i in pc.kis if abs(box_left(i) - kx) < 3 * kh]  # 選手の行の期の列だけ
        lost = [k for k in pc.kis if all(abs(box_center_y(k) - box_center_y(a[0])) > 0.6 * box_height(k) for a in pc.A)]
        if lost:
            IMGK = pc.job.color(pc.J['img'])
            added = False
            for k in lost:
                xa_, xb_ = box_left(k) - 5.0 * box_height(k), box_left(k) + 0.2 * box_height(k)
                ya_, yb_ = box_center_y(k) - 0.9 * box_height(k), box_center_y(k) + 0.9 * box_height(k)
                new_its = pc.reader.reocr(IMGK, xa_, ya_, xb_, yb_, 2.0)
                if any(re.search(r'(?<!\d)\d{5}(?!\d)', re.sub(r'(?<=\d)[|｜](?=\d)', '', i['n'])) for i in new_its):
                    pc.its = [i for i in pc.its if not (xa_ <= box_center_x(i) <= xb_ and ya_ <= box_center_y(i) <= yb_)] + new_its
                    added = True
            if added:
                pc.A = _find_with_ids(pc) or pc.A  # 2026-10-19 上と同じ（読み直しの後も初めと同じ探し方。見つからなければ前の目印のまま）
    pc.ah = statistics.median(box_height(a[0]) for a in pc.A)
    pc.pitch = statistics.median([box_center_y(b[0]) - box_center_y(a[0]) for a, b in zip(pc.A, pc.A[1:])]) if len(pc.A) > 1 else 10 * pc.ah
    # 行の間隔：目印が少ないと間隔を見誤る（松山で4人しか見つからず、実際の約2倍と見誤った）。期の並びも使って決める
    if len(pc.kis) >= 3:
        ys = sorted({round(box_center_y(a[0])) for a in pc.A} | {round(box_center_y(k)) for k in pc.kis})
        m_ = []
        for y in ys:
            if not m_ or y - m_[-1] > 2.0 * pc.ah:
                m_.append(y)
        if len(m_) > len(pc.A) and len(m_) >= 3:
            pc.pitch = statistics.median([b - a for a, b in zip(m_, m_[1:])])
    pc.top = box_center_y(pc.A[0][0]) - 0.6 * pc.pitch
    pc.head = [i for i in pc.its if box_center_y(i) < pc.top]
    return False
