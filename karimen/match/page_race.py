"""ページの見出しから、R番号・場名・日付・何日目・FAXの送り元・発走時刻を決める（照合のページごとの2段目。
2026-10-08 構成の作り直しで照合（extract.py）から分けた。中身は1文字も変えていない）。
・段をまたぐ値は、ページの入れ物 pc（match/page_loop.py が作る）の属性として受け渡す
・2026-10-10 長い run を、同じファイルの中で段ごとに名前を付けた関数に分けた（文の順と中身は前のまま。調べ物の表示を環境変数なしの logger.debug にした）
・2026-10-19 R番号の手がかりを集める関数6つ（_cands_head ほか）と、その名前・物差しを match/race_cands.py へ分けた
  （388行で350行の上限を超えたため。中身は前のまま。前と同じ名前で page_race.py から読める）"""

from loguru import logger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from match.page_context import PageContext
import re
from common.text import box_center_y, box_center_x, box_left, box_right, box_height, box_top
from common.text import RACE_MAX  # レース番号の上限（12。2026-10-10 見出しの読み直しと同じ「1〜12」を1か所にまとめた）
from match.race_cands import HINT_RNONE, BOX_KINDS, _cands_head, _cands_vertical, _cands_shrunk, _cands_alone  # R番号の手がかりを集める段（2026-10-19 race_cands.py へ分けた）
from match.race_cands import _digit_without_r, _add_digit_without_r  # noqa: F401  前と同じ名前で page_race.py から読める（試験が使う）
from match.race_cands import _blob_after_out_of_range  # 1〜12 の外の読みだけのページの字のかたまりの読み（2026-10-31）
from match.race_cands import _ai_box, _split_cands  # AIに見せる箱と、割れた手がかりの控え（2026-10-22 race_cands.py へ分けた。_split_cands は前と同じ名前で page_race.py から読める）

# 2026-10-16 別府5R・6R：小さい「R」の字を「.」「n」と読み、数字は読めていたのにどの道にも入らず人に回った。Rの付かない大きな数字を手がかり1つにする
RACE_WAIT_RNONE = 'R番号の確認待ち(Rなし)'  # この手がかりの確かめ待ち。並び・発走時刻で決まらなければ、最後のページの後にAIで確かめる（judge/ai/rows.py）
# 2026-10-22 四日市 10/21 20:53 の7R：見出しの手がかりが2つの番号（Rの左(形確認)「7」・見出し縮小読み「1」）に割れて R が空のまま、2枚の FAX で
# 前後のページ・発走時刻から埋める相手が足りず、6人が人に回った。割れた候補2つを控え、照合の後半で埋まらなければ、PDFの最後のページの後に AI に聞く（judge/ai/rows.py）
RACE_WAIT_SPLIT = 'R番号の確認待ち(割れ)'
SPLIT_FROM = 'R番号の手がかりが食い違う('  # 割れたページに前から付く理由の頭（_date_and_flags）。確認待ち(割れ)と一緒に付く
HEAD_ROW_FLAG = '先頭の行の抜けの疑い'  # ページの要確認の理由。4段目（match/page_missing.py）が、車番で読み落とし無しと分かったページでは外す（2026-10-17）
HEAD_GAP = 1.5  # 見出しの小さい字の下から1番の行まで、行の間隔の何倍より空いたら疑うか（値は前のまま。2026-10-17 名前を付けた）

RIDERS_MIN, RIDERS_MAX = 5, 9  # 1レースの選手の数（5〜9人）。外れたらページの要確認の理由にする（2026-10-10 名前を付けた。値は前のまま）
# 2026-10-25 防府 10/21 15:07：見出しに「1日目」と刷る紙で、「第N日」の形しか探さず日目が空になった。見出しの箱1つが丸ごと
# 「数字1字＋日目」のときだけ使う（目を日・月・自と読み違えた箱も同じ。過去の紙585ページで日日11・日月5・日自4箱）
DAYNO_BOX = re.compile(r'\s*([1-9])\s*日\s*[目日月自]\s*')
# 2026-10-27 別府 10/27 10:03 の仮メン：見出しの「第1日」を機械は7ページとも1つの箱で読めていたが、見出しの範囲（最初の目印から行の間隔の0.6倍より上）の
# 下の端より下、最初の目印のすぐ上に刷られていて、日目が空になった。見出しの範囲は広げない（R番号などの決め方に効くため）。箱1つが丸ごと「第N日」の形
DAYNO_DAI_BOX = re.compile(r'\s*[第弟]\s*([1-9])\s*日\s*')

FAXNUM = re.compile(r'(?<![\d])0\d{1,4}[-‐ー]?\d{1,4}[-‐ー]?\d{3,4}(?![\d])')
LEAD_ROW = re.compile(r'先頭|誘導')  # 見出しの先頭員（誘導員）の行。空白を消した比べ直しでは外す（名字が場名と同じことがある。2026-11-03）


def fax_numbers(its: 'list[dict[str, Any]]', H: int) -> set[str]:
    """ページのいちばん上の帯（FAXが印字する送り元の行）にある電話番号（10〜11桁）"""
    out = set()
    for i in its:
        if box_center_y(i) > 0.05 * H:
            continue
        for m in FAXNUM.findall(i['n']):
            d = re.sub(r'\D', '', m)
            if 10 <= len(d) <= 11:
                out.add(d)
    return out


# 発走時刻（2026-10-06）：見出しの「21時20分」。距離（「1,625m」）の真下に印刷される。上の帯の送信時刻（「26年10月05日17時04分」）や、
# 同じ見出しにある別の時刻（印刷した時刻「17時13分」：どのページも同じ値）とは、距離の真下にあるかどうかで見分ける
STM = re.compile(r'\D{0,3}?(\d{1,2})\s*時\s*(\d{2})\s*分\D{0,4}')
DIST = re.compile(r'\d[,.]?\d{3}\s*[mrｍ]|^\d{3}\s*[mrｍ]')


def start_time(head: 'list[dict[str, Any]]') -> int | None:
    """見出しの発走時刻を「0時からの分」で返す。距離の真下にある時刻が1つだけのときだけ。無ければ None"""
    got = set()
    for i in head:
        t = i['n'].strip()
        if re.search(r'[年月日宛]', t):
            continue
        m = STM.fullmatch(t)
        if not m or not (0 <= int(m[1]) <= 23 and int(m[2]) <= 59):
            continue
        h, w = box_height(i), box_right(i) - box_left(i)
        if any(DIST.search(j['n'].replace(' ', '')) and 0 < box_center_y(i) - box_center_y(j) < 2.5 * h and abs(box_center_x(j) - box_center_x(i)) < max(w, 3 * h) for j in head if j is not i):
            got.add(int(m[1]) * 60 + int(m[2]))
    return got.pop() if len(got) == 1 else None


def run(pc: PageContext) -> bool:
    """2段目：見出しからR番号・場名などを決める。ページを飛ばすときは True（今は飛ばさないので、いつも False）。
    段ごとに名前を付けた関数に分けた（2026-10-10。前は1つの関数が約200行。文の順と中身は前のまま）：
    見出しの手がかり → 縦書きの手がかり → 縮小した見出しの手がかり → R番号を決める → 場名 → FAXの送り元 → 日付・何日目・ページの要確認の理由"""
    cbox = _cands_head(pc)
    _cands_vertical(pc)
    _cands_shrunk(pc, cbox)
    _cands_alone(pc, cbox)
    _decide_race(pc, cbox)
    # 2026-11-06 上の帯の送信日の年の頭の「2」が別の箱に分かれた形（「026年11月5日」）も上の帯の日付として外す
    # （小倉 11/05 23:32 3R：紙の「11月6日」より先に上の帯の「11月5日」を拾い、7人が日付 11/5 で確定した）
    htxt = ' '.join(i['n'] for i in pc.head if ':' not in i['n'] and '時' not in i['n'] and not re.search(r'20\d\d[/年]|(?<!\d)0\d\d年', i['n']))
    log_split_year(pc)
    _find_place(pc)
    race_flags_pre = _check_fax(pc)
    _date_and_flags(pc, htxt, race_flags_pre)
    return False


def log_split_year(pc: PageContext) -> None:
    """2026-11-06 上の帯の送信日のうち、年の頭の「2」が分かれた形（「026年」）だけで日付の手がかりから外した箱を、詳しい記録に1行ずつ出す（黙って外さない）"""
    for i in pc.head:
        if ':' not in i['n'] and '時' not in i['n'] and not re.search(r'20\d\d[/年]', i['n']) and re.search(r'(?<!\d)0\d\d年', i['n']):
            logger.debug(f'上の帯の送信日（年の頭の2が分かれた形）として日付に使わない: 「{i["n"]}」 {pc.pdf} {pc.page}')


def _decide_race(pc: PageContext, cbox: 'dict[str, dict[str, Any]]') -> None:
    """集めた手がかりから R番号を決める（pc.cand を1〜12にしぼる・pc.vonly・pc.one12・pc.one1・pc.rbox_・pc.ralt_・pc.R・pc.weakR・pc.split_・pc.split_hit）"""
    # 調べ物の表示は、いつも logger.debug で出す（2026-10-10。前は環境変数 DBGR を入れたときだけ呼び、細かさ INFO で捨てられて出なかった。
    # settings/logging.json の「道具の画面」の細かさを DEBUG にすれば出る）
    logger.debug(f"Rcand {pc.pdf[-30:]} {pc.page} {pc.cand} | {' '.join(i['n'] for i in pc.head)[:150]}")
    in_range = [v.lstrip('0').isdigit() and 1 <= int(v) <= RACE_MAX for _, v in pc.cand]
    dropped = [v for (_, v), ok in zip(pc.cand, in_range) if not ok]  # 2026-10-31 消す読みを控える
    pc.cand = [c for c, ok in zip(pc.cand, in_range) if ok]  # レース番号は1〜12だけ
    # 縦書きの「⑫」だけが手がかり：同じ部品の2回の読みが同じように誤ることがある（混ぜたPDFで⑫を2回とも「2」と読み、6人を2Rで確定 2026-10-03）
    # → AIにも番号の部分を読ませ、一致したときだけ使う（judge/ai/check.py）。それまでは要確認
    if any(h_ != 'Rの左を読み直し' for h_, _ in pc.cand):  # 強い手がかりがあるときは、弱い手がかり（縦線を1と読むことがある）は数えない
        pc.cand = [(h_, v) for h_, v in pc.cand if h_ != 'Rの左を読み直し']
    # 縦書きの「⑫」だけが手がかり（弱い手がかりを除いたあとで判定。逆さの紙で弱い手がかり「1」が残り、AIの確認を通らず⑫を2と読んだまま確定した 2026-10-03）
    pc.vonly = bool(pc.cand) and all(h_.startswith('縦の数字+R') for h_, _ in pc.cand)
    # 頭の「1」の読み落とし：11R→1R、12R→2R に化ける（2026-10-03 松阪の仮メン「12R」の1の左に汚れの縦線があり「2R」と読み、8人を2Rで確定した）。
    # Rが1か2で、手がかりが1種類しかないときは、その箱の左まで広げてAIにも読ませ、一致したときだけ使う
    pc.one12 = False
    kinds_ = _kinds(pc)
    if not pc.vonly and kinds_ == 1 and {v.lstrip('0') for _, v in pc.cand} <= {'1', '2'}:
        b_ = cbox.get(pc.cand[0][1])
        if b_ is not None:
            pc.one12 = True
            pc.rbox_ = _ai_box(b_)
            # 機械にも、左まで広げて拡大して読み直させる（AIの読みと一致したら、その番号を使う：2つの読み手の一致）
            IMGR2 = pc.job.color(pc.J['img'])
            m2 = re.findall(r'(\d{1,2})\s*R', ' '.join(i['n'] for i in pc.reader.reocr(IMGR2, *pc.rbox_, 2.0)).replace(' ', ''))  # pyright: ignore[reportCallIssue]  rbox_ は4つの数
            pc.ralt_ = m2[0].lstrip('0') if m2 and 1 <= int(m2[0]) <= RACE_MAX else ''
    # 1か2以外の番号でも、手がかりが1種類しかないときは読み違い（7↔1、3↔8、3↔6、5↔8、9↔8 など）を止められない（2026-10-06）。
    # 箱を控えて「確かめ待ち」にし、あとで前後のページの並び・発走時刻と合えばAIに聞かずに決める。合わせる相手がいない（1枚だけのFAX等）ときだけAIで確かめる
    pc.one1 = False
    if not pc.vonly and not pc.one12 and kinds_ == 1 and len({v.lstrip('0') for _, v in pc.cand}) == 1:
        b_ = cbox.get(pc.cand[0][1])
        if b_ is not None:
            pc.one1 = True
            pc.rbox_ = _ai_box(b_)
    vals = {v.lstrip('0') for _, v in pc.cand}
    pc.R = vals.pop() if len(vals) == 1 else ''
    # 「Rの左を読み直し」だけが根拠のときは決めない（武雄2Rで表の縦線を1と読んだ。後で前後のページと合えば決める）
    # 数字の箱の無い「Rの左」の手がかりだけのページも、同じく決めない（2026-10-26：箱が無いと確かめ待ちにできず、機械の読み1つだけで決まる。
    # 読み直しの段は箱を書くので起きない見込みだが、前の版で作ったページの読み（p*.json）などで箱が欠けたときの守り）
    nobox_ = bool(pc.R) and not (pc.vonly or pc.one12 or pc.one1) and {h_ for h_, _ in pc.cand} <= set(BOX_KINDS) and cbox.get(pc.cand[0][1]) is None
    pc.weakR = pc.R if pc.R and (all(h_ == 'Rの左を読み直し' for h_, _ in pc.cand) or nobox_) else ''
    if pc.weakR:
        pc.R = ''
    # 2026-10-26 確かめ待ちのページの番号の箱を2通りに読み直して控える所（rsure。2026-10-17）を外した。控えた番号で AI を通らずに決める道
    # （judge/file_race.py）をやめたため。2つの読みが同じ誤りにそろう形（12R→2R・7R→9 など）で誤って確定していた
    pc.split_, pc.split_hit = _split_cands(pc, cbox)
    if not pc.split_:
        pc.split_, pc.split_hit = _blob_after_out_of_range(pc, dropped)


def _holds(a: 'dict[str, Any]', b: 'dict[str, Any]') -> bool:
    """箱 a が、箱 b の真ん中を含むか"""
    return box_left(a) <= box_center_x(b) <= box_right(a) and box_top(a) <= box_center_y(b) <= box_top(a) + box_height(a)


def _kinds(pc: PageContext) -> int:
    """R番号の手がかりの種類の数。同じ番号の手がかりで、一方の数字の箱がもう一方の箱の真ん中を含む物は、同じ刷りの字を2通りに読んだ物なので1種類に数える（2026-10-26）。
    松阪 10/03 17:33 の p11・p12：「Rの左(形確認)」「Rの左(下の端)」と「見出し縮小読み」が同じ「11R」「12R」を読んだ物で、2種類にそろったとしてその場で決まり、
    頭の1の読み落としや 7↔1 などの確かめ（1か2・手がかり1つの確かめ待ち）を通らなかった。同じ字を2通りに読んでも、同じ誤りにそろうことがある
    （番号の箱の2通りの読み直しの一致で決める道をやめたのと同じ訳）。
    箱の無い手がかり（縦の数字+R・Rの左を読み直し）は今までどおり1種類ずつ。縦の数字+R と見出しの手がかりは別の字なので、別の種類のまま"""
    kinds = {h_ for h_, _ in pc.cand}
    grp = {h_: h_ for h_ in kinds}
    boxes = [(h_, v.lstrip('0'), b_) for h_, v, b_ in pc.cue_box if (h_, v) in pc.cand]
    for h1, v1, b1 in boxes:
        for h2, v2, b2 in boxes:
            if v1 == v2 and grp[h1] != grp[h2] and (_holds(b1, b2) or _holds(b2, b1)):
                old = grp[h2]
                grp = {k: grp[h1] if g == old else g for k, g in grp.items()}
    if len(set(grp.values())) < len(kinds):
        logger.debug(f'同じ字の手がかりを1種類に数えた {pc.pdf[-30:]} {pc.page} {sorted(grp.items())}')
    return len(set(grp.values()))


def _places(pc: PageContext, items: 'list[dict[str, Any]]') -> set[str]:
    """箱の並び items の字にある開催場（正式名）の集まり。今までどおりの比べで1つも無いときだけ、先頭員の行（LEAD_ROW）を外し、
    空白を消して比べ直す（2026-11-03 2字の場名は見出しで字の間を空けて刷られ「武 雄(84#)」「豊 橋(45#)」と読む。武雄 11/2 22:18 着の紙は
    逆さで届いて上の帯に場名が無く、14人が場名なしで人に回った。先頭員の名前も「飯 塚 直人」と空けて刷られ、名字が場名と同じこともあるので外す）"""
    found = pc.venues.find_places(''.join(i['n'] for i in items))
    if found:
        return found
    return pc.venues.find_places(re.sub(r'\s+', '', ''.join(i['n'] for i in items if not LEAD_ROW.search(i['n']))))


def _find_place(pc: PageContext) -> None:
    """見出しから開催場を決める（pc.place）。見出しに無ければ、最初の選手より上・選手の列より左を拡大して探す"""
    fp_ = _places(pc, pc.head)  # 2026-11-03 空白の比べ直しを足した（_places）
    pc.place = fp_.pop() if len(fp_) == 1 else ''

    def one_place(items: 'list[dict[str, Any]]') -> str:  # 場名が1つに決まるときだけ。2つ以上なら決めない
        """箱の並びの字の中の開催場が1つに決まれば、その正式名を返す。無い・2つ以上なら空（2026-11-03 文字列から箱の並びに変えた。空白の比べ直しのため）"""
        f_ = _places(pc, items)
        return f_.pop() if len(f_) == 1 else ''

    if not pc.place:  # 見出しに場名が無い（松山：左上の小さな「松山」を文字として見つけられなかった）。最初の選手より上・選手の列より左だけを拡大して探す
        # （選手の行の中の過去の成績欄「9.13 岐阜」を拾って場名を岐阜にした 2026-10-03。選手の行には入らない）
        IMGP = pc.job.color(pc.J['img'])
        ylim = box_center_y(pc.A[0][0]) - 0.6 * pc.ah
        pc.place = one_place([i for i in pc.its if box_right(i) < min(box_left(a[0]) for a in pc.A) and box_center_y(i) < ylim])
        if not pc.place and ylim > 0:
            pc.place = one_place(pc.reader.reocr(IMGP, 0, 0, min(box_left(a[0]) for a in pc.A), ylim, 1.0))
    # 2026-11-03 逆さで届いた紙の下の端の送信情報の帯は、場名の探し先にしない。帯の場名は送り元の場で、開催場と違う紙がある
    # （控え2,112ページのうち、帯と見出しの両方で場名が1つに決まる616ページ中72ページが食い違う。松阪の帯で別府・熊本・奈良などの紙）。
    # 帯だけで決めると違う場名で確定しうる。あっせんの表は表に無い選手を照らさないので止まらない


def _check_fax(pc: PageContext) -> list[str]:
    """紙の上の帯の送り元の FAX の番号を読み（pc.faxs）、開催場マスタの場と場名が食い違えば場名を空にする。返り値：ページの要確認の理由（食い違いがあれば1つ）"""
    pc.faxs = fax_numbers(pc.its, pc.J['shape'][0])
    fplace = {pc.venues.faxmap[f_] for f_ in pc.faxs if f_ in pc.venues.faxmap}
    if len(fplace) > 1 or (fplace and pc.place and pc.place not in fplace):
        race_flags_pre = ['場名とFAXの送り元の場が食い違う(' + '/'.join(sorted(fplace | ({pc.place} if pc.place else set()))) + ')']
        pc.place = ''
    else:
        race_flags_pre = []
        # 場名が読めないときに、開催場マスタのFAXの番号で場を埋めるのはやめた（2026-10-06：番号を集めて振り分けるのは現実的に厳しい。
        # 番号の変更や代わりの場からの送信で別の場に埋める恐れ）。場名が読めないページは、同じ送りのページの場名で補うか、人に回る
    return race_flags_pre


def _dayno_below_head(pc: PageContext) -> str:
    """見出しの範囲の下の端（pc.top）から最初の目印の真ん中までの箱で、箱1つが丸ごと「第N日」か「N日目」の数。無ければ空。
    違う数が2つ読めたら決めない（空。詳しい記録に1行）。決めたときも、どこから読んだかを詳しい記録に1行（2026-10-27）"""
    y1 = box_center_y(pc.A[0][0])
    got = {m.group(1) for i in pc.its if pc.top <= box_center_y(i) < y1 and (m := DAYNO_DAI_BOX.fullmatch(i['n']) or DAYNO_BOX.fullmatch(i['n']))}
    if len(got) > 1:
        logger.debug(f'日目の候補が見出しの下で割れたので空にした {pc.pdf[-30:]} {pc.page} {sorted(got)}')
        return ''
    if got:
        logger.debug(f'日目を見出しの範囲の下（最初の選手の行の上）から読んだ {pc.pdf[-30:]} {pc.page} 日目{min(got)}')
    return got.pop() if got else ''


def _date_and_flags(pc: PageContext, htxt: str, race_flags_pre: list[str]) -> None:
    """発走時刻・日付・何日目を決め（pc.stime・pc.date・pc.dayno）、ページの要確認の理由をそろえる（pc.race_flags）。"""
    pc.stime = start_time(pc.head)  # 発走時刻（R番号の並びの確かめに使う）
    md = re.search(r'(\d{1,2})月\s*(\d{1,2})日', htxt)
    pc.date = f'{md.group(1)}/{md.group(2)}' if md else ''
    dn = re.search(r'[第弟]\s*(\d)\s*日', htxt)
    # 2026-10-25「第N日」が無ければ「N日目」の箱を見る。違う数が2つ読めたら決めない（空のまま。詳しい記録に出す）
    days = {m.group(1) for i in pc.head if (m := DAYNO_BOX.fullmatch(i['n']))}
    if not dn and len(days) > 1:
        logger.debug(f'日目の候補が割れたので空にした {pc.pdf[-30:]} {pc.page} {sorted(days)}')
    pc.dayno = dn.group(1) if dn else (min(days) if len(days) == 1 else '')  # 2026-10-27 pop をやめた（下の判定で days を使う）
    if not dn and not days:
        # 2026-10-27 見出しの範囲に日目の箱が1つも無ければ、見出しの下の端から最初の目印までの箱も見る（別府 10/27 の「第1日」）
        pc.dayno = _dayno_below_head(pc)
    pc.race_flags = list(race_flags_pre)
    rn_ = any(h_ == HINT_RNONE for h_, _ in pc.cand)
    if (pc.vonly or pc.one12) and pc.R:
        pc.race_flags.append(RACE_WAIT_RNONE if rn_ else ('R番号の確認待ち(縦書き)' if pc.vonly else 'R番号の確認待ち(1か2)'))
    elif pc.one1 and pc.R:
        pc.race_flags.append(RACE_WAIT_RNONE if rn_ else 'R番号の確認待ち(手がかり1つ)')
    if not pc.R:
        # 2026-10-31 1〜12 の外の読みと字のかたまりの読みが分かれたページも、手がかりが割れたページと同じ理由にする（_blob_after_out_of_range）
        if pc.split_ and not pc.cand:
            pc.race_flags.append(SPLIT_FROM + ','.join(pc.split_) + ')')
        else:
            pc.race_flags.append('R番号が読めない' if not pc.cand or pc.weakR else SPLIT_FROM + ','.join(v for _, v in pc.cand) + ')')
        if pc.split_:
            pc.race_flags.append(RACE_WAIT_SPLIT)  # 2026-10-22 照合の後半で埋まらなければ AI に聞く。食い違うの理由は残す（判定の決まり judge/verdict.py を変えないため）
    gaps = [box_center_y(b[0]) - box_center_y(a[0]) for a, b in zip(pc.A, pc.A[1:])]
    if any(g > 1.5 * pc.pitch for g in gaps):
        pc.race_flags.append('行の抜けの疑い')
    # 先頭の行の抜け：見出しのいちばん下の字と最初の目印の間が1.5行分以上あく（車番は上から順に振るので、先頭が抜けると全員の車番がずれる）。
    # または、見出しの範囲に選手の行のもの（名簿にある登録番号5桁・年齢「NN才」）がある。疑いの中身（すき間の倍数・見つけた字）は記録の文に出す（2026-10-17）
    hb = [box_center_y(i) for i in pc.head if box_height(i) < 2.2 * pc.ah]
    gap_px = box_center_y(pc.A[0][0]) - max(hb) if hb else 0.0  # 比べは前と同じ掛け算（行の間隔が0のページでも止まらない）。倍数は記録の文だけに使う
    far = gap_px > HEAD_GAP * pc.pitch
    rider = [i for i in pc.head if ((m5 := re.search(r'(?<!\d)(\d{5})', i['n'])) and int(m5.group(1)) in pc.roster.active) or re.search(r'\d{2}\s*[才歳]', i['n'])]
    hit = rider[0] if rider and not far else None
    pc.head_note = (f'すき間{gap_px / pc.pitch:.2f}' if pc.pitch else 'すき間') if far else (f'見出しの字{hit["n"][:30]}' if hit else '')
    if pc.head_note:
        pc.race_flags.append(HEAD_ROW_FLAG)
    if not RIDERS_MIN <= len(pc.A) <= RIDERS_MAX:
        pc.race_flags.append(f'選手数{len(pc.A)}が{RIDERS_MIN}〜{RIDERS_MAX}の外')
