"""R番号の手がかりを見出しから集める（照合のページごとの2段目の前半。集めた手がかりから決めるのは match/page_race.py の _decide_race）。
2026-10-19 page_race.py が388行で350行の上限を超えたので、手がかりを集める関数6つと、その手がかりの名前・物差しをここへ分けた（中身は前のまま）。
・集めた手がかりは pc.cand に、手がかりの箱は cbox（番号 → 箱）に足す。手がかりごとの箱は pc.cue_box にも控える（同じ刷りの字を2通りに読んだ手がかりを1種類に数えるため。2026-10-26）
・2026-10-22 AIに見せる箱の形（_ai_box。page_race.py の3か所の同じ式をまとめた）と、2つの番号に割れた手がかりの控え（_split_cands）も、page_race.py からここへ分けた（中身は前のまま）"""

from loguru import logger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from match.page_context import PageContext
import re
import statistics
from common.text import box_center_y, box_center_x, box_left, box_right, box_height, box_top
from common.text import RACE_MAX  # レース番号の上限（12。2026-10-10 見出しの読み直しと同じ「1〜12」を1か所にまとめた）
from ocr.reread.reader import RMIN
from ocr.reread.race_box import nr_two_reads, rec_text  # 番号の箱の2通りの読み直し（割れた手がかりの控えで使う）

BLOB_HOW = 'Rの左(字のかたまりから)'  # ocr/header_race.py の read_blobs が付ける読み方の名前（2026-10-17）
BAND_HOW = 'Rの左(見出しの下の端で拾った)'  # ocr/header_race.py の read_band が付ける読み方の名前（2026-10-26）
BOX_KINDS = ('Rの左(形確認)', 'Rの左(下の端)')  # 数字の箱を控えて確かめ待ちにする「Rの左」の手がかりの種類（箱が無ければ決めない：match/page_race.py。2026-10-26）

# 2026-10-16 別府5R・6R：小さい「R」の字を「.」「n」と読み、数字は読めていたのにどの道にも入らず人に回った。Rの付かない大きな数字を手がかり1つにする
# （この手がかりの確かめ待ちの理由 RACE_WAIT_RNONE は match/page_race.py）
HINT_RNONE = '見出し縮小読み(Rなし)'
RNONE = re.compile(r'(\d{1,2})(?![\dR])\S')  # 数字の後ろがR以外の字（「5.S—般」）
HEAD_BIG = 2.0  # 縮小読みで見出しの大きな字とみなす高さ（読んだ字の高さの中央値の何倍か。上の「数字R」と同じ値）
RNONE_LEFT = 0.5  # Rの付かない数字は、ページの左半分にある物だけ（右の「2,025m」「17時25分」を拾わない）
HEAD1_LOW, HEAD1_HIGH = {'1', '2'}, {'10', '11', '12'}  # 頭の「1」の読み落としの組（1か2と10〜12の6通り）。この組に割れたページは確認待ち(割れ)にしない
HEAD1_SURE_MIN = 0.8  # 頭の1の組を AI に回すときの、高い番号の「Rの左」の読みの確からしさの下限（2通りの読みの両方。強い手がかりの下限 0.8 と同じ。2026-10-31）
AI_BOX_LEFT, AI_BOX_HALF, AI_BOX_RIGHT = 2.0, 0.8, 0.3  # AIに見せる箱の広げ幅（番号の箱の高さの何倍か：左へ・上下へ・右へ。値は前のまま。2026-10-22 名前を付けた）


def _keep_box(pc: PageContext, cbox: 'dict[str, dict[str, Any]]', kind: str, no: str, box: 'dict[str, Any]') -> None:
    """手がかりの箱を控える：cbox には番号ごとに最初の箱（AIに見せる箱・前のまま）、pc.cue_box には手がかりごとに (種類, 番号, 箱) を足す（2026-10-26）"""
    cbox.setdefault(no, box)
    pc.cue_box.append((kind, no, box))


def _cands_head(pc: PageContext) -> 'dict[str, dict[str, Any]]':
    """R番号の手がかりを見出しから集める（「nR」・大きな数字＋R・「Rの左」の読み直し・大きな数字1つ）。pc.cand・pc.rbox_・pc.ralt_ を初めの値にしてから足す。"""
    # レース番号：手がかりを全部集め、食い違えば要確認
    W = pc.J['shape'][1]
    pc.cand = []
    pc.rbox_ = None
    pc.ralt_ = ''
    pc.cue_box = []
    cbox = {}  # 手がかりの箱（AIに確かめさせるとき、その箱の左まで広げて切り抜く）
    for i in pc.head:
        m = re.match(r'(\d{1,2})R(?![-\d])', i['n'].replace(' ', ''))
        if m and i.get('score', 0) >= RMIN:
            pc.cand.append(('nR', m.group(1)))
            _keep_box(pc, cbox, 'nR', m.group(1), i)
    for r_ in [i for i in pc.head if i['n'].strip().upper() == 'R']:
        # 見出しのレース番号は大きく印刷される：数字がRの1.5倍以上の高さのときだけ（過去成績の欄の「4 R」などを拾わない）
        c = [
            i
            for i in pc.head
            if re.fullmatch(r'\d{1,2}', i['n'].strip())
            and i.get('score', 0) >= RMIN
            and -0.5 * box_height(r_) < box_left(r_) - box_right(i) < 3 * box_height(r_)
            and abs(box_center_y(i) - box_center_y(r_)) < box_height(i)
            and box_height(i) >= 1.5 * box_height(r_)
        ]
        if c:
            pc.cand.append(('数字+R', max(c, key=box_height)['n'].strip()))
            _keep_box(pc, cbox, '数字+R', max(c, key=box_height)['n'].strip(), max(c, key=box_height))  # 箱を控える：1つの手がかりだけのときの確かめ（AI）に使う
    # 「Rの左」の読み直し：数字の形を確かめられたもの（ocr/header_race.py の shape_ok）は強い手がかり、そうでなければ弱い手がかり
    for x in pc.J.get('race_no', []):
        if x.get('how') == BLOB_HOW:
            continue  # 字のかたまりからの読みは、ほかの手がかりが無いときだけ足す（_cands_alone）
        # 見出しの下の端で拾った R の読み（2026-10-26）：別の種類の手がかりにして、数字の箱を控える。これだけが手がかりのページは、
        # 1か2・手がかり1つの確かめ待ちになり（match/page_race.py の _decide_race）、並び・発走時刻で決まらなければ AI に回る。
        # 機械の読み1つだけで決める道は作らない（番号の箱の2通りの読み直しの一致だけで決める道をやめたのと同じ訳。和歌山 10/26 11:00 着の2ページ目は並びで決まる）
        if x.get('how') == BAND_HOW:
            pc.cand.append(('Rの左(下の端)', x['no']))
            if x.get('box'):
                _keep_box(pc, cbox, 'Rの左(下の端)', x['no'], dict(box=x['box']))
            continue
        if x.get('shape') and (x['score'] >= 0.8 or (x.get('agree') and min(x['score'], x.get('score2', 0)) >= 0.5)):
            pc.cand.append(('Rの左(形確認)', x['no']))  # 数字の形を確認でき、確からしさが高いか、読み方を変えた2回が同じ数字
            # 数字の箱を控える（2026-10-26）：これだけが手がかりのページは「1か2」「手がかり1つ」の確かめ待ちになり、並び・発走時刻・AI で確かめてから決める。
            # 前は箱が無く、機械の読み1つだけで決まっていた（本番と同じ状態の通しで20ページ・142人。誤りは0だったが、R が1・2 でも頭の1の読み落としの確かめに乗らなかった）
            if x.get('box'):
                _keep_box(pc, cbox, 'Rの左(形確認)', x['no'], dict(box=x['box']))
        elif x['score'] >= 0.8:
            pc.cand.append(('Rの左を読み直し', x['no']))  # 弱い手がかり（形を確認できない：表の縦線を1と読むことがある）
    # 大きな数字：確からしさの低い読みは使わない（大宮1Rで「A級」のAを確からしさ0.39で「4」と読んだ）
    # 2026-10-20 「R」（か「数字R」）の右の同じ高さの数字も使わない（佐世保3R：「3R」の右の「A級」のAを確からしさ0.72で「4」と読み、「3」と食い違って7人が人に回った）
    rs = [i for i in pc.head if i['n'].strip().upper() == 'R' or re.fullmatch(r'\d{1,2}R', i['n'].replace(' ', '').upper())]
    bigd = [
        i
        for i in pc.head
        if re.fullmatch(r'\d{1,2}', i['n'].strip())
        and box_height(i) > 2.2 * pc.ah
        and box_left(i) < 0.5 * W
        and i.get('score', 0) >= RMIN
        and not any(box_right(r_) <= box_left(i) and abs(box_center_y(r_) - box_center_y(i)) < box_height(i) for r_ in rs)
    ]
    if len(bigd) == 1:
        pc.cand.append(('大きな数字', bigd[0]['n'].strip()))
        _keep_box(pc, cbox, '大きな数字', bigd[0]['n'].strip(), bigd[0])
    return cbox


def _cands_vertical(pc: PageContext) -> None:
    """縦書きの見出し（数字の真下に「R」）から、拡大して読み直した番号を R番号の手がかりに足す（pc.cand・pc.rbox_）"""
    # 縦書きの見出し（松山：左端に「⑫」の真下に「R」）：選手の列より左で、数字（1〜12）の真下に「R」があり、
    # その数字を拡大して読み直しても同じ数字のときだけ（レース番号を誤ると別のレースに入るため、1回の読みでは決めない）
    axl = min(box_left(a[0]) for a in pc.A)
    digl = [i for i in pc.its if re.fullmatch(r'\d{1,2}', i['n'].strip()) and box_right(i) < axl and 1 <= int(i['n'].strip()) <= RACE_MAX]
    for n_ in digl:
        w_ = box_right(n_) - box_left(n_)
        # 車番の列（左に大きな数字が縦に3つ以上並ぶ）の数字は見出しではない（2026-10-04 いわき平3R：車番「2」の下の字を「R」と組み、
        # 見出しの「3R」と食い違って7人全員が人に回った）
        if sum(1 for j in digl if j is not n_ and abs(box_center_x(j) - box_center_x(n_)) < max(w_, box_height(n_) * 0.6) and 0.7 < box_height(j) / max(1, box_height(n_)) < 1.4) >= 2:
            continue  # 「R」は数字の真下の幅の中だけ（1番車の大きな「1」と、その左下の見出しの「R」を組み合わせた 2026-10-03）
        rb = [
            i
            for i in pc.its
            if i['n'].strip().upper() == 'R' and box_left(n_) - 0.2 * w_ <= box_center_x(i) <= box_right(n_) + 0.2 * w_ and 0 < box_center_y(i) - box_center_y(n_) < 2.5 * box_height(n_)
        ]
        if not rb:
            continue
        IMGV = pc.job.color(pc.J['img'])
        m_h = 0.3 * box_height(n_)
        # 読み直しの切り抜きの下端は、真下の「R」の手前で止める（2026-10-05 高知：数字とRがくっついて印刷され、切り抜きにRの上半分
        # （Rの43%・57%）が入って「②」を「Q」、「⑥」を「Or」と読み、2R・6Rが人に回った。Rの手前で止めると②0.99・6 0.99で読めた）
        yb_ = max(min(box_center_y(n_) + box_height(n_) / 2 + m_h, min(box_top(i) for i in rb) - 2), box_center_y(n_) + 0.25 * box_height(n_))
        rr = [re.sub(r'\D', '', i['n']) for i in pc.reader.reocr(IMGV, box_left(n_) - m_h, box_center_y(n_) - box_height(n_) / 2 - m_h, box_right(n_) + m_h, yb_, 1.5)]
        if n_['n'].strip() in rr:
            pc.cand.append(('縦の数字+R(読み直し一致)', n_['n'].strip()))
            pc.rbox_ = [int(box_left(n_) - m_h), int(box_center_y(n_) - box_height(n_) / 2 - m_h), int(box_right(n_) + m_h), int(box_center_y(n_) + box_height(n_) / 2 + m_h)]
    # 縦書きの見出しの数字を、ページ全体の読みで1〜12の外（「①」を「0」）と読んだとき：真下に「R」があれば、切り抜いて読み直す。
    # 読み直しが1〜12のどれか1つに決まれば手がかりにする。縦書きだけが手がかりなので、AIの読みと一致したときだけ使われる（vonly）
    # （2026-10-05 高知1R：「①」を確からしさ0.58で「0」と読み、読み直しに進まず1Rの7人が人に回った。切り抜いて読むと「①」1.00）
    if not any(h_.startswith('縦の数字+R') for h_, _ in pc.cand):
        for n_ in [i for i in pc.its if re.fullmatch(r'\d{1,2}', i['n'].strip()) and box_right(i) < axl and not 1 <= int(i['n'].strip()) <= RACE_MAX]:
            w_ = box_right(n_) - box_left(n_)
            if sum(1 for j in digl if abs(box_center_x(j) - box_center_x(n_)) < max(w_, box_height(n_) * 0.6) and 0.7 < box_height(j) / max(1, box_height(n_)) < 1.4) >= 2:
                continue  # 車番の列の中の字は使わない（上と同じ決まり）
            rb = [
                i
                for i in pc.its
                if i['n'].strip().upper() == 'R' and box_left(n_) - 0.2 * w_ <= box_center_x(i) <= box_right(n_) + 0.2 * w_ and 0 < box_center_y(i) - box_center_y(n_) < 2.5 * box_height(n_)
            ]
            if not rb:
                continue
            IMGV = pc.job.color(pc.J['img'])
            m_h = 0.3 * box_height(n_)
            yb_ = max(min(box_center_y(n_) + box_height(n_) / 2 + m_h, min(box_top(i) for i in rb) - 2), box_center_y(n_) + 0.25 * box_height(n_))
            rv = {
                v.lstrip('0')
                for v in (re.sub(r'\D', '', i['n']) for i in pc.reader.reocr(IMGV, box_left(n_) - m_h, box_center_y(n_) - box_height(n_) / 2 - m_h, box_right(n_) + m_h, yb_, 1.5))
                if v.lstrip('0').isdigit() and 1 <= int(v) <= RACE_MAX
            }
            if len(rv) == 1:
                pc.cand.append(('縦の数字+R(読み直しで決定)', rv.pop()))
                pc.rbox_ = [int(box_left(n_) - m_h), int(box_center_y(n_) - box_height(n_) / 2 - m_h), int(box_right(n_) + m_h), int(box_center_y(n_) + box_height(n_) / 2 + m_h)]
                break


def _cands_shrunk(pc: PageContext, cbox: 'dict[str, dict[str, Any]]') -> None:
    """見出しの「1R」などが字として拾えていないとき、見出しを縮小して読み直した番号を手がかりに足す（pc.cand・cbox）"""
    # 見出しの「1R」が字として拾えていないとき：見出しを縮小して読み直し、一番大きい「数字＋R」を拾う
    if not any(h_ in ('nR', '数字+R', '大きな数字') for h_, _ in pc.cand):
        IMGH = pc.job.color(pc.J['img'])
        rnone = []  # 倍率ごとの、Rの付かない大きな数字（「数字R」が拾えなかった倍率の分だけ）
        for sc in (0.35, 0.5):  # 速さ：大きなレース番号が拾えるのはたいてい0.35倍。拾えたら0.5倍は読まない
            hi = pc.reader.reocr(IMGH, 0, 0, IMGH.shape[1], box_center_y(pc.A[0][0]) - 0.8 * pc.ah, sc)  # pyright: ignore[reportOptionalMemberAccess]  画像は1段目（page_loop.anchors）で有ることを確かめ済み
            # 調べ物の表示（2026-10-10 環境変数 DBGR をやめ、いつも logger.debug で出す。logging.json の細かさを DEBUG にすれば出る）
            logger.debug(f"  hdr {pc.page} {sc} {int(pc.top)} {[(i['n'], int(box_height(i))) for i in hi][:12]}")
            mt = [i for i in hi if re.match(r'(\d{1,2})\s?R(?![-\d])', i['n'].replace(' ', '')) and i.get('score', 0) >= RMIN]
            if hi and mt:
                med = statistics.median(box_height(i) for i in hi)
                b_ = max(mt, key=box_height)
                if box_height(b_) > 2.0 * med:
                    v_ = re.match(r'(\d{1,2})', b_['n'].replace(' ', '')).group(1)  # pyright: ignore[reportOptionalMemberAccess]  直前の正規表現で一致を確かめた物だけ
                    pc.cand.append(('見出し縮小読み', v_))
                    _keep_box(pc, cbox, '見出し縮小読み', v_, b_)
                    break  # 箱を控える：1か2なら下の「1か2」の確かめ（広げた読み直し＋AI）に回す
            # 数字と「R」が別の箱に分かれたとき：背の高い数字(1〜12)のすぐ右に、下端のそろった「R」の箱があれば採る
            if hi:
                med = statistics.median(box_height(i) for i in hi)
                got = None
                for d_ in [i for i in hi if re.fullmatch(r'\d{1,2}', i['n'].strip()) and box_height(i) > 2.0 * med and i['score'] >= RMIN and 1 <= int(i['n'].strip()) <= RACE_MAX]:
                    bot = max(p_[1] for p_ in d_['box'])
                    rr = [
                        i
                        for i in pc.head
                        if i['n'].strip().upper() == 'R'
                        and -0.3 * box_height(d_) < box_left(i) - box_right(d_) < 1.0 * box_height(d_)
                        and abs(max(p_[1] for p_ in i['box']) - bot) < 0.25 * box_height(d_)
                    ]
                    if rr:
                        got = d_['n'].strip()
                        gbox = d_
                        break
                if got:
                    pc.cand.append(('見出し縮小読み', got))
                    _keep_box(pc, cbox, '見出し縮小読み', got, gbox)  # pyright: ignore[reportPossiblyUnboundVariable]  got を入れるときに必ず入れる
                    break
            rnone.append(_digit_without_r(hi, IMGH.shape[1]))  # pyright: ignore[reportOptionalMemberAccess]  画像は1段目（page_loop.anchors）で有ることを確かめ済み
        _add_digit_without_r(pc, cbox, rnone)
    # ↑ 見出し縮小読みの番号も、1か2なら「1か2」の確かめに回す（2026-10-05 奈良：右に傾いた「7R」の7を縮小読みで「1」と読み、
    #   この道だけ箱を控えていなかったため確かめが働かず、7人を1Rで誤って確定した）


def _digit_without_r(hi: 'list[dict[str, Any]]', W: int) -> 'tuple[str, dict[str, Any]] | None':
    """縮小して読み直した見出しから、Rの付かない大きな数字（「5. S—般」の5）を (番号, 箱) で返す。無い・番号が2つ以上なら None"""
    if not hi:
        return None
    med = statistics.median(box_height(i) for i in hi)
    got = []
    for i in hi:
        m = RNONE.match(i['n'].replace(' ', ''))
        if m and box_height(i) > HEAD_BIG * med and i.get('score', 0) >= RMIN and box_left(i) < RNONE_LEFT * W and 1 <= int(m.group(1)) <= RACE_MAX:
            got.append((m.group(1).lstrip('0'), i))
    return got[0] if len({v for v, _ in got}) == 1 else None


def _cands_alone(pc: PageContext, cbox: 'dict[str, dict[str, Any]]') -> None:
    """ほかの手がかりが1つも無いときだけ、字のかたまりからの読み（read_blobs）か見出しの nR の読み直し（confirm_nr）を足す（pc.cand・cbox）。
    2026-10-17：手がかりのあるページに足すと2種類目になり、前後のページの並びの確かめを通らずに決まった（取手10/17 3〜11R・武雄10/16 3・5・6R）。
    nR は箱を控えて「手がかり1つ」の確かめ待ちにし、並び・発走時刻・AI で確かめてから決める"""
    if pc.cand:
        return
    blob = sorted({x['no'] for x in pc.J.get('race_no', []) if x.get('how') == BLOB_HOW})
    if blob:
        pc.cand += [('Rの左(形確認)', v) for v in blob]
        for x in pc.J.get('race_no', []):  # 数字の箱を控える（2026-10-26。見出しの範囲の中の「Rの左(形確認)」と同じ。これだけのページは確かめ待ちになる）
            if x.get('how') == BLOB_HOW and x.get('box'):
                _keep_box(pc, cbox, 'Rの左(形確認)', x['no'], dict(box=x['box']))
        return
    for v in pc.J.get('race_nr', []):
        if v in ('1', '2'):
            continue  # 1・2 は今までどおり「1か2」の確かめに回すので足さない
        b_ = next((i for i in pc.head if re.match(rf'0?{v}\s?R(?![-\d])', i['n'].replace(' ', '').upper()) or i['n'].strip().lstrip('0') == v), None)
        if b_ is None:
            continue  # 箱が見つからなければ確かめ待ちにできないので足さない
        pc.cand.append(('nR(読み直し一致)', v))
        _keep_box(pc, cbox, 'nR(読み直し一致)', v, b_)


def _add_digit_without_r(pc: PageContext, cbox: 'dict[str, dict[str, Any]]', rnone: 'list[tuple[str, dict[str, Any]] | None]') -> None:
    """ほかの手がかりが1つも無いときだけ、Rの付かない数字を手がかり1つとして足す（手がかりのあるページに足すと食い違いになり、決まっていたRを空けるため）。
    倍率ごとの読みが食い違えば足さない"""
    got = [x for x in rnone if x]
    if pc.cand or not got or len({v for v, _ in got}) != 1:
        return
    pc.cand.append((HINT_RNONE, got[0][0]))
    _keep_box(pc, cbox, HINT_RNONE, got[0][0], got[0][1])


def _ai_box(b_: 'dict[str, Any]') -> 'list[int]':
    """番号の箱 b_ から、AIに見せる切り抜きの箱 [左, 上, 右, 下] を作る（左へ字2つ分・上下に字0.8つ分・右へ0.3つ分。1か2・手がかり1つ・割れで同じ形）"""
    hb_ = box_height(b_)
    return [int(box_left(b_) - AI_BOX_LEFT * hb_), int(box_center_y(b_) - AI_BOX_HALF * hb_), int(box_right(b_) + AI_BOX_RIGHT * hb_), int(box_center_y(b_) + AI_BOX_HALF * hb_)]


def _blob_after_out_of_range(pc: PageContext, dropped: 'list[str]') -> 'tuple[list[str], str]':
    """1〜12 の外の手がかりだけが消えて手がかりが0個になったページで、字のかたまりの読み（形の確認と2通りの読みの一致がそろった物）が1つに決まれば、
    (割れの候補 [その番号, 消えた読み], '') を返し、AI に見せる箱（pc.rbox_）を控える。無ければ ([], '')。
    2つ目は「2通りの読み直しが当たった候補」で、空にして渡す（入れると発走時刻を照らせないページも決まり、崩した紙で時刻の読めない 10R の誤確定が出た）。
    2026-10-31 熊本 11/1 4R：大きな「4」の上半分を「0」（確からしさ0.702）と読み、「0」が手がかりとして残るので字のかたまりで読めた「4」を使わず、7人が人に回った。
    手がかりには足さず、手がかりが割れたページと同じ確かめ（AI・並び・発走時刻。judge/ai/race_split.py）を通す。手がかりに足すと、並びや予定表だけで決まり、
    崩した紙で 1,214〜1,450 ページの誤確定が増えた（5,000通り）"""
    if pc.cand or not dropped or pc.vonly:
        return [], ''
    blob = [x for x in pc.J.get('race_no', []) if x.get('how') == BLOB_HOW and x.get('box')]
    nos = {x['no'].lstrip('0') for x in blob}
    if len(nos) != 1:
        logger.debug(f"1〜12 の外の読みだけだが、字のかたまりの読みを使わない {pc.pdf[-30:]} {pc.page} 消えた読み{dropped} 箱のある読み{sorted(nos)}")
        return [], ''
    no = nos.pop()
    pc.rbox_ = _ai_box(dict(box=blob[0]['box']))
    logger.debug(f'1〜12 の外の読みだけなので、字のかたまりの読みを AI に確かめさせる {pc.pdf[-30:]} {pc.page} 消えた読み{dropped} 字のかたまり{no}')
    return [no, dropped[0].lstrip('0') or '0'], ''


def head1_drop(low: str, high: str) -> bool:
    """割れた候補の2つが、頭の「1」を読み落とした形か（1 と 11、2 と 12 の2通りだけ。2026-10-31）"""
    return low in HEAD1_LOW and high == '1' + low


def _head1_sure(pc: PageContext, vals: 'list[str]') -> bool:
    """頭の1の組のページで、高い番号の「Rの左」の読みに形の確認・2通りの読みの一致・箱がそろっているか（2026-10-31）。
    弥彦 11/1 11R：全体の読みが右の「1」だけを拾って 1、Rの左は形を確かめて 11（確からしさ 1.0・2回とも 11）に割れ、きれいな紙の7人が人に回った。
    そろったページだけ AI と DB の予定表の確かめに回す（judge/ai/race_split.py）。字のかたまり・下の端の読みは使わない"""
    if not head1_drop(*vals) or any(x['no'].lstrip('0') == vals[0] for x in pc.J.get('race_no', [])):  # 「Rの左」に低い番号の読みもある紙は決めない（いわき平 10/4・宇都宮 10/28 の紙 1R の形）
        return False
    return any(
        x.get('how') not in (BLOB_HOW, BAND_HOW) and x['no'].lstrip('0') == vals[1] and x.get('shape') and x.get('agree') and x.get('box') and min(x['score'], x.get('score2', 0)) >= HEAD1_SURE_MIN
        for x in pc.J.get('race_no', [])
    )


def _split_cands(pc: PageContext, cbox: 'dict[str, dict[str, Any]]') -> 'tuple[list[str], str]':
    """手がかりが2つの番号に割れて R が空のページ：(割れた候補2つ, 番号の箱の2通りの読み直しが当たった候補) を返し、AIに見せる箱（pc.rbox_）を控える（2026-10-22）。
    割れていない・縦書きだけ・弱い手がかりで決めた・3つ以上に割れた・頭の1の組（1か2と10〜12の6通り）のページは ([], '')（今のまま人に回す。頭の1は現場がペンで濃くする決め）。
    ただし 1 と 11、2 と 12 で高い番号の形の確認がそろうページは控える（_head1_sure。2026-10-31）。
    2通りの読み直しは nr_two_reads（灰色のまま・白黒・左の字まで含めた読み）で、候補ごとに全部の箱を読み、ちょうど1つの候補に当たったときだけ控える。
    AIに見せる箱は「1か2」と同じ形（番号の箱の左へ字2つ分・上下に字0.8つ分）。当たった候補の箱、無ければ縮小読みでない手がかりの箱、無ければ縮小読みの箱から作る。箱が無ければ作らない（AIに聞けず人に回る）"""
    vals = sorted({v.lstrip('0') for _, v in pc.cand}, key=int)
    if pc.R or pc.weakR or pc.vonly or len(vals) != 2 or (HEAD1_LOW & set(vals) and HEAD1_HIGH & set(vals) and not _head1_sure(pc, vals)):
        if not pc.R and len(vals) == 2 and HEAD1_LOW & set(vals) and HEAD1_HIGH & set(vals):
            logger.debug(f'頭の1の組に割れたが、高い番号の形の確認がそろわないので AI に回さない {pc.pdf[-30:]} {pc.page} 候補{vals}')
        return [], ''
    boxes = [(v.lstrip('0'), b_) for v, b_ in cbox.items() if v.lstrip('0') in vals]
    read = rec_text(pc.reader.rec)
    hits = set()
    for v, b_ in boxes:
        ys_ = [p_[1] for p_ in b_['box']]
        hits |= {c for c in vals if nr_two_reads(read, pc.G, (c, box_left(b_), min(ys_), box_right(b_), max(ys_)), left_read=True)}
    hit = hits.pop() if len(hits) == 1 else ''
    plain = [v for v in vals if any(h_ != '見出し縮小読み' and x.lstrip('0') == v for h_, x in pc.cand)]
    b_ = next((b for v in [hit, *plain, *vals] for c, b in boxes if v and c == v), None)
    if b_ is not None:
        pc.rbox_ = _ai_box(b_)
    return vals, hit
