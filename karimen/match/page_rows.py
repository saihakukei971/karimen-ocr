"""選手の行を作る（車番・整理番号・登録番号・名簿との照合）。照合のページごとの3段目（2026-10-08 構成の作り直しで照合から分けた。中身は1文字も変えていない）。
・段をまたぐ値は、ページの入れ物 pc の属性として受け渡す"""

from loguru import logger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from match.page_context import PageContext
import re
import statistics
from common.text import normalize_text, normalize_name, box_center_y, box_center_x, box_left, box_right, box_height, box_top
from common.text import CLS  # 級班（2026-10-10 名簿の側 data/names.py から読んでいた物を、1か所にまとめた common/text.py から読む）
from ocr.reread.reader import read_cell, reread_car, reread_digits, RMIN
from ocr.reread.cell import car_digit_box
from data.names import check_name, check_name_ki, fix_reg, name_reasons, rival_reasons, without_proof
from match.page_context import LOOSE_MARK
from match.race_cands import BOX_KINDS  # 数字の箱を控えて確かめ待ちにする「Rの左」の手がかりの種類（2026-10-26）

CAR_ORDER_FLAG = '車番の並びが紙と合わない'  # ページの要確認の理由（記録の文 watch/check_text.py もこの文で見分ける。2026-10-17 名前を付けた）
SEIRI_MAX = 200  # 整理番号の上限（1〜200。これを超える読みは範囲外として確定にしない。2026-10-10 名前を付けた。値は前のまま）
# 2026-10-17 高知10/16・10/17：左の余白の手書きの丸数字を車番と読み、ページの7人全員が人に回った。車番の列は、整理番号（目印の高さの約0.9倍）を
# 取り違えないよう、目印の高さの1.2倍を超える数字の箱で決める（松阪の9車立ての車番は約1.4倍、高知・佐世保は3倍以上）
CAR_MIN_H = 1.2
FRAME_REACH = 3.0  # 枠の列を探す範囲（車の列の左端から、車の列の幅の何倍まで左か）
FRAME_ROW_BAND = 0.5  # 枠の数字の箱とみなす上下の範囲（車番の数字の高さの位置から、行の間隔の何倍まで）
FRAME_MIN_H = 0.5  # 枠の数字の箱の高さの下限（車番の数字の高さの何倍か）
TABLE_MARGIN = 0.1  # 表の左端を、枠（無ければ車）の列の左端から、車の列の幅の何倍だけ左に取るか
CELL_SIDE = 0.3  # マスを探すとき、車の列の左右に足す幅（車の列の幅の何倍か。数字が箱より太く写っても切らない）


def name_check(texts: 'list[str]', m_: 'dict[str, Any]', ki: str, a: 'dict[str, Any]', active: 'dict[int, dict[str, Any]]') -> 'tuple[list[str], float]':
    """帯の文字と名簿の1人を照らす（check_name_ki）。予備の道（数字＋期）で補った目印の行（a に LOOSE_MARK）は、期で名前の代わりにする道を使わず
    （名前の一致率0.6以上だけ）、読んだ期と名簿の期が違うか、同じ期の名簿にほかに名前が合う選手がいれば名前が合ったとしない。active：名簿の現役"""
    # 2026-10-20 鬼テスト：「13332 80期」を「133S2 80期」と読み、13352（同じ80期・A1・同じ年齢で名前の字が半分重なる別人）の目印にした。
    # 期で名前の代わりを認めたので fix_reg が呼ばれず、別人の登録番号のまま行ができた（本物の名簿で同じ形が19組）
    if not a.get(LOOSE_MARK):
        return check_name_ki(texts, m_, ki)
    ok, hit = check_name(texts, m_)
    # 2026-10-20 鬼テスト：「14810 100期」を「14O10 100期」と読み、O を0に直した 14010（89期）が目印になり、名前・級班が通った。
    # 紙の選手は100期なので、下の「同じ期のほかの選手」の確かめに入らない。読んだ期と名簿の期が違えば名前が合ったとしない
    if str(m_.get('ki')) != ki:
        ok = [x for x in ok if x != '名前']
    # 2026-10-20 鬼テスト：1字抜けに1字の読み違いが重なると（「11346 57期」を「1145 57期」）、別の選手 11451 が目印になり名前の一致率も0.6を超えた。
    # 紙の選手も同じ期の名簿にいて名前が合うので、ほかに名前が合う選手がいる行は名前が合ったとしない（本物の名簿で数えて残りが21通り→0通り）
    others = [s for s, p in active.items() if p is not m_ and p.get('ki') == m_.get('ki') and '名前' in check_name(texts, p)[0]] if '名前' in ok else []
    if others:
        logger.debug(f"予備の道の目印の行で、同じ{m_.get('ki')}期の名簿にほかに名前が合う選手がいるので名前が合ったとしない: {m_['name']}／ほか {others[:3]}")
        ok = [x for x in ok if x != '名前']
    return ok, hit


def car_x(i: 'dict[str, Any]') -> float:
    """車番の箱の横の真ん中。「44」のように枠番と車番が1つの箱は、右の字（車番）の真ん中"""
    return (box_center_x(i) + box_right(i)) / 2 if len(i['n'].replace(' ', '')) == 2 else box_center_x(i)


def car_frame(pc: PageContext, picks: 'list[tuple[int, dict[str, Any]]]', digits: 'list[dict[str, Any]]') -> 'dict[str, float]':
    """車の列のマスの形（左右・数字の高さ・目印からの上下のずれ）と、表の左端（枠の列があれば枠の列の左端、無ければ車の列の左端）を、
    列にそろった車番の箱（行の番号, 箱）から決める（2026-10-17）。digits：ページの「1〜2桁の数字だけ」の箱（run がページで1回だけ選ぶ）"""
    left = statistics.median(box_center_x(i) if len(i['n'].replace(' ', '')) == 2 else box_left(i) for _, i in picks)
    right = statistics.median(box_right(i) for _, i in picks)
    f = dict(left=left, right=right, h=statistics.median(box_height(i) for _, i in picks), dy=statistics.median(box_center_y(i) - box_center_y(pc.A[k - 1][0]) for k, i in picks))
    w = max(right - left, 1.0)
    fl = []  # 枠の列：車の列のすぐ左の大きな数字で、並び順以下の数字（左の余白の手書きの数字を枠と取り違えない）
    for k, (a, reg, ki) in enumerate(pc.A, 1):
        c = [
            i
            for i in digits
            if left - FRAME_REACH * w < box_center_x(i) < left
            and abs(box_center_y(i) - box_center_y(a) - f['dy']) < FRAME_ROW_BAND * pc.pitch
            and box_height(i) > FRAME_MIN_H * f['h']
            and i.get('score', 0) >= RMIN
            and int(i['n'].replace(' ', '')[-1]) <= k
        ]
        if c:
            fl.append(box_left(max(c, key=box_right)))
    f['table_left'] = (statistics.median(fl) if len(fl) >= max(3, len(pc.A) // 2) else left) - TABLE_MARGIN * w
    return f


def car_cell(pc: PageContext, f: 'dict[str, float]', ya: float) -> 'dict[str, Any] | None':
    """目印の高さ ya の行の、車の列のマスの中の数字の箱（reread_car に渡す。2026-10-17）。マスの探し方は ocr/reread/cell.py の car_digit_box"""
    w = max(f['right'] - f['left'], 1.0)
    return car_digit_box(pc.G, f['left'] - CELL_SIDE * w, f['right'] + CELL_SIDE * w, ya, pc.pitch, f['h'])


def read_cells_later(pc: PageContext, read: bool) -> None:
    """車の列に箱が無かった行（_carlater）のマスの数字を読み直し、並び順と合えば車番の読みにする（2026-10-17）。
    この読みは「車番が紙で確かめられた」（_carok・_carread）にしか効かず、それを使うのは、行の読み落とし（4段目）と選手数・行の抜けの
    疑い（照合の後半）があるページだけ。read：そのページか（4段目が決める。前は全部の行で読み、過去の紙82ページで照合の3段目が約1.4秒延びた）。
    印（_carlater）は読まなくても外す"""
    for r in pc.P:
        if not r.pop('_carlater', False) or not read or pc.carframe is None:
            continue
        cell = car_cell(pc, pc.carframe, r['_ya'])
        if cell and reread_car(pc.reader.rec, pc.G, cell, pc.ah) == str(r['車番']):
            r['_carread'] = str(r['車番'])
            r['_carok'] = True


def _joins(a: 'dict[str, Any]', b: 'dict[str, Any]', ah: float) -> bool:
    """整理番号の数字の箱 a の右に b がつながるか：すき間が -0.3〜1.2 字か、-0.6〜-0.3 字の重なりで両方の箱が字の高さの半分以上（2026-11-06）"""
    gap = box_left(b) - box_right(a)
    return -0.3 * ah <= gap < 1.2 * ah or (-0.6 * ah <= gap < -0.3 * ah and min(box_height(a), box_height(b)) >= 0.5 * ah)


def run(pc: PageContext) -> bool:
    """3段目：目印ごとに選手の行を作り、ページの中で並び・整理番号の位置を確かめる。ページを飛ばすときは True"""
    # 車番の列：行ごとに、並び順と同じ数字で終わる大きな箱のいちばん右の物（枠の列があれば右が車の列）。
    # （2026-10-17 前は上下がいちばん近い物で、過去の紙290ページのうち11ページで枠の列を車番の列と取り違え、
    #   「11」のように枠番と車番が1つになった箱を数えず、佐世保などの7車立てでは列が決まらなかった）
    digits = [i for i in pc.its if re.fullmatch(r'\d{1,2}', i['n'].replace(' ', ''))]  # 1〜2桁の数字だけの箱（行のループの前にページで1回だけ選ぶ）
    picks = []
    for k, (a, reg, ki) in enumerate(pc.A, 1):
        c = [
            i for i in digits if i['n'].replace(' ', '')[-1] == str(k) and box_height(i) > CAR_MIN_H * pc.ah and box_right(i) < box_left(a) and abs(box_center_y(i) - box_center_y(a)) < 0.5 * pc.pitch
        ]
        if c:
            picks.append((k, max(c, key=box_right)))
    pc.carcol = None
    frame = None  # 車の列のマスの形（列が決まったときだけ）
    in_col = set()  # 車の列にそろった車番の箱が、ページ全体の読みで見つかった行の番号
    kept: set[int] = set()  # 表の中の箱（id）。表の外を切ったときだけ使う
    its_all = pc.its  # 表の外の箱も含めた全部（名前の帯の読み直しの切り抜きの場所だけに使う。切り抜きは前と同じ場所にする）
    if len(picks) >= max(3, len(pc.A) // 2):
        mx = statistics.median(car_x(i) for _, i in picks)
        ins = [(k, i) for k, i in picks if abs(car_x(i) - mx) < 1.0 * pc.ah]
        if len(ins) >= max(3, len(pc.A) // 2):
            pc.carcol = (mx - 1.0 * pc.ah, mx + 1.0 * pc.ah)
            frame = car_frame(pc, ins, digits)
            in_col = {k for k, _ in ins}
            # 表の左端（並び順の数字の列の左端）より左の箱は、左の余白（選手コメントのマス目・手書き）のごみ。選手の行の読みと4段目の見落としの
            # 確かめに使わない（2026-10-17 ユーザーの指示）。見出し（表より上）は切らない
            pc.its = [i for i in pc.its if box_center_y(i) <= pc.top or box_center_x(i) >= frame['table_left']]
            kept = {id(i) for i in pc.its}
    pc.carframe = frame
    pstart = len(pc.rows)
    for k, (a, reg, ki) in enumerate(pc.A, 1):
        ya, ax = box_center_y(a), box_left(a)
        why = []
        swhy = []
        geo = [i for i in its_all if ya - 0.45 * pc.pitch < box_center_y(i) < ya + 0.15 * pc.pitch and i is not a]
        band = geo if its_all is pc.its else [i for i in geo if id(i) in kept]
        geo = geo + [a]
        btxt = normalize_name(''.join(i['n'] for i in band))
        # 車番: 目印より左の大きな数字（枠番と並ぶときは右側）
        big = sorted(
            [
                i
                for i in digits  # 1〜2桁の数字だけの箱（2026-10-17 前は行ごとにページの全部の箱へ正規表現をかけていた。結果は同じ）
                if (not kept or id(i) in kept)  # 表の外として切った箱は使わない
                and box_height(i) > 2.2 * pc.ah
                and box_right(i) < ax
                and i.get('score', 0) >= RMIN
                and abs(box_center_y(i) - ya) < 0.25 * pc.pitch
                and (pc.carcol is None or pc.carcol[0] <= car_x(i) <= pc.carcol[1])  # 車番の列に入る箱だけ（2026-10-17）
            ],
            key=box_right,
        )
        car_read = big[-1]['n'].replace(' ', '')[-1] if big else ''  # 枠番と車番が並ぶときは右側が車番
        if car_read not in '123456789':
            car_read = ''  # 車番は1〜9。ありえない読み（「4」を「0」等）は「読めない」扱いにし、並びの食い違いに数えない
        # （2026-10-04 武雄ナイター1R：4番車の「4」を確からしさ0.71で「0」と読み、きれいな紙の1R全員を人に回していた。
        #   先頭の読み落としによるずれは2・3…のようにありえる番号でずれるので、この扱いで並びの検査は弱まらない）
        # 整理番号: 目印より左・普通の大きさの数字だけの字
        dg = sorted(
            [
                i
                for i in band
                if box_right(i) <= ax + pc.ah
                and box_height(i) < 1.8 * pc.ah
                # 2026-11-06 数字の後ろの英字の O は 0 として拾う（四日市 11/05 20:49 4R 6番車：整理番号「40」を「4O」と読んで捨て、人に回った）。
                # 頭の字は今までどおり数字だけ（頭の O は拾わない）。拾った番号は今までどおり2回目の読みと表で確かめる
                and re.fullmatch(r'\d([\s.,・·･:]?[\dOo]){0,2}', i['n'].strip())
                and not (pc.carcol and pc.carcol[0] <= box_center_x(i) <= pc.carcol[1])
            ],
            key=box_left,
        )
        for i in dg:
            if 'O' in i['n'] or 'o' in i['n']:
                logger.debug(f'整理番号の数字の後ろの英字の O を 0 として拾った: 「{i["n"]}」 {pc.pdf} {pc.page}')
            i['n'] = re.sub(r'\D', '', i['n'].replace('O', '0').replace('o', '0'))  # 「4·5」「4 5」→「45」・「4O」→「40」
        groups = []  # 間を空けて印刷された数字（「1 7」）を、同じ高さで近いものどうし1つにまとめる
        for i in dg:
            # 2026-11-06 重なりの下限を -0.3 から -0.6 字に広げた（混在テスト1 の松阪 5R 6番車：紙「54」の「5」と「4」の箱が33画素（0.33字）重なり、別々のかたまりになって
            # 目印に近い「4」だけを整理番号にし、2回目の読みも斜めの線のかかった「5」を捨てて「4」とそろい、紙と違う値で確定していた。まとめれば「54」と2回目の「4」が食い違い人に回る）。
            # 広げた分（-0.3 字より深い重なり）は、両方の箱が字の高さの半分以上あるときだけ（静岡 10/05 16:25 2R 7番車：「57」に高さ0.3字の点の「1」が重なり「571」になった）
            g = next((g for g in groups if abs(box_center_y(g[-1]) - box_center_y(i)) < 0.6 * pc.ah and _joins(g[-1], i, pc.ah)), None)
            g.append(i) if g else groups.append([i])
        groups = [g for g in groups if len(''.join(i['n'].replace(' ', '') for i in g)) <= 3]
        groups.sort(key=lambda g: abs(box_center_y(g[-1]) - ya) + abs(box_right(g[-1]) - ax))
        seiri = ''.join(i['n'].replace(' ', '') for i in groups[0]) if groups else ''
        seiri_score = round(min(i['score'] for i in groups[0]), 2) if groups else 0
        seiri2 = reread_digits(pc.reader.rec, pc.G, groups[0], ax, pc.ah) if groups else ''
        gbox = (
            [int(min(box_left(i) for i in groups[0])), int(min(box_top(i) for i in groups[0])), int(max(box_right(i) for i in groups[0])), int(max(max(p[1] for p in i['box']) for i in groups[0]))]
            if groups
            else None
        )
        if seiri and seiri2 != seiri:
            swhy.append(f'整理番号の2回の読みが違う({seiri}/{seiri2})')
        elif seiri and (seiri.startswith('0') or not 1 <= int(seiri) <= SEIRI_MAX):
            swhy.append(f'整理番号{seiri}が範囲外')
        cls_all = [c.replace(' ', '') for c in CLS.findall(normalize_text(' '.join(i['n'] for i in band)).upper().replace(' ', ''))]
        cls_read = cls_all[0] if cls_all else ''
        m_ = pc.roster.active.get(int(reg))
        ok = []
        namectx = None
        reg_fix = ''
        reg0 = reg  # 1字補正の前に読んだ番号（別の選手を探す起点にする。2026-10-24）
        if not m_ or '名前' not in name_check([i['n'] for i in band], m_, ki, a, pc.roster.active)[0]:
            reg_fix = fix_reg(pc.roster.active, reg, ki, [i['n'] for i in band])
            if reg_fix:
                reg = reg_fix
                m_ = pc.roster.active.get(int(reg))
        if not m_:
            why.append('登録番号が名簿にない')
        else:
            ok, hit = name_check([i['n'] for i in band], m_, ki, a, pc.roster.active)
            if reg_fix:
                ok = ok + ['登録番号を名簿で1字補正']
            why += name_reasons(ok, hit)
            why += rival_reasons(pc.roster.active, reg, [i['n'] for i in band], ki, ok, hit, reg0)  # 別の選手のまま確定する穴を塞ぐ（2026-10-20。2026-10-24 2字違いまで）
            if '名前' not in ok or len(without_proof(ok)) < 2:  # 汚れで名前が崩れた：帯の読み直しは後で、判定が変わり得る行だけ行う（速さのため）
                namectx = (
                    [i['n'] for i in band],
                    [int(min(box_left(i) for i in geo) - 6 * pc.ah), int(ya - 0.5 * pc.pitch), int(max(box_right(i) for i in geo) + pc.ah), int(ya + 0.2 * pc.pitch)],
                    pc.J['img'],
                    m_,
                )
        if big and car_read != str(k):
            # 車番の読みが並び順と違う・読めないときは、その欄だけを切り抜いて読み直す（2026-10-04）。
            # 読み直しが並び順と同じなら食い違いとしない（1字の読み違いで、きれいな紙のレース全員を人に回さない）。
            # 先頭や途中の選手を読み落として本当に並びがずれたときは、読み直しても違う番号になるので、検査は弱まらない
            car2 = reread_car(pc.reader.rec, pc.G, big[-1], pc.ah)
            if car2:
                car_read = car2
        if not big and k in in_col:
            # 車の列に、並び順と同じ数字で終わる箱がページ全体の読みで見つかった行（列を決めた箱）。マスを読み直しても、使うのは並び順と
            # 合ったときだけなので、読み直さずにその読みを使う（2026-10-17。過去の紙87ページで、マスの読み直し339回・約2.9秒の大半がこの行だった）
            car_read = str(k)
        if frame and big and car_read != str(k):
            # 車番の列の箱を読み直しても並び順と違うときは、その行の車の列のマスの数字を読み直す（2026-10-17 高知：印刷の「7」が
            # ページ全体の読みで箱にならず、左の余白の手書きの「②」を読んでいた。手書きは列の外なので、今は箱にならない）
            cell = car_cell(pc, frame, ya)
            car3 = reread_car(pc.reader.rec, pc.G, cell, pc.ah) if cell else ''
            if car3:
                car_read = car3
        # 車番の列に箱が無い行は、前の作りでは確かめていなかった。マスの読みは並び順と合ったときだけ使う（合わない読みで、前に確定していた行を
        # 人に回さない。松阪 10/1 4R：7番車の「7」を「1」と読んだ）。読むのは、その読みを使うページだけ（read_cells_later）
        later = bool(frame) and not big and car_read != str(k)
        if car_read and car_read != str(k):
            why.append(f'車番の読み{car_read}と並び順{k}が違う')
        pc.rows.append(
            dict(
                元ファイル=pc.pdf,
                ページ=pc.page,
                向き=pc.J['rot'],
                場=pc.place,
                送り元FAX=';'.join(sorted(pc.faxs)),
                日付=pc.date,
                日目=pc.dayno,
                R=pc.R,
                車番=k,
                整理番号=seiri,
                登録番号=reg,
                期=ki,
                選手名=(m_['name'] if m_ else ''),
                級班=(m_['cls'] if m_ else cls_read),
                年齢=(m_['age'] if m_ else ''),
                判定='',
                理由=';'.join(pc.race_flags + why),
                裏付け=','.join(ok),
                読取文字=btxt[:60],
                整理番号確度=seiri_score,
                _stime=pc.stime,
                _carread=car_read,
                _nA=len(pc.A),
                _gbox=gbox,
                _swhy=swhy,
                _reg0=reg0,  # 1字補正の前に読んだ登録番号（判定の読み直しでも別の選手を探す起点にする。2026-10-24）
                _band=[i['n'] for i in band],  # 帯の字（期を名簿の期で救う前に、ほかに合う選手がいないかを見る。2026-10-24）
                _seiri2=seiri2,
                _carok=(car_read == str(k)),
                _carlater=later,
                _head=pc.head_note,
                _rc=sorted({v.lstrip('0') for _, v in pc.cand}),
                _weakR=pc.weakR,
                # 2026-10-26 箱を控えた「Rの左」の手がかりだけで確かめ待ちになったページの印。judge/file_race.py が、並びと食い違っても前後のページから埋めず
                # AI に回し、ほかのページの並びの確かめと埋める元にも使わない
                _leftbox=bool((pc.one1 or pc.one12) and pc.R and {h_ for h_, _ in pc.cand} <= set(BOX_KINDS)),
                _namectx=namectx,
                _ax=ax,
                _ya=ya,
                _ah=pc.ah,
                _grp=((box_right(groups[0][-1]), box_center_y(groups[0][-1])) if groups else None),
                _rbox=(pc.rbox_ if ((pc.vonly or pc.one12 or pc.one1) and pc.R) or pc.split_ else None),
                _split=([*pc.split_, pc.split_hit] if pc.split_ else None),  # 2026-10-22 割れた候補2つと、2通りの読み直しが当たった候補（judge/ai/rows.py が使う）
                _ralt=(pc.ralt_ if pc.one12 else ''),
                _img=pc.J['img'],
                _box=[int(min(box_left(i) for i in geo) - 6 * pc.ah), int(ya - 0.5 * pc.pitch), int(max(box_right(i) for i in geo) + pc.ah), int(ya + 0.2 * pc.pitch)],
            )
        )
    # 「期」が1つも読めず5桁だけを目印にしたページで、名前が名簿と合う行がほとんど無い（2割以下）＝出走表ではない紙か、読みが崩れたページ。
    # 1行ずつの怪しい行を出さず、ページ1行の「読み取れない（人が紙を見る）」にまとめる（2026-10-04 あっせん表（逆さ）から名前の合わない5行が出た。直す前から）
    pc.P = pc.rows[pstart:]
    if pc.P and all(not a[2] for a in pc.A) and sum('名前' in r['裏付け'].split(',') for r in pc.P) <= 0.2 * len(pc.P):
        del pc.rows[pstart:]
        pc.unread.append(dict(元ファイル=pc.pdf, ページ=pc.page, 名簿の番号の数=len(pc.P)))
        return True
    # 車番の並びの確認：1行でも、紙の車番の読みと並び順が食い違えば、このページの並びは崩れている（目印の取りこぼし）。全行を要確認にする
    pc.P = pc.rows[pstart:]
    if any(any(w.startswith('車番の読み') for w in r['理由'].split(';')) for r in pc.P):
        for r in pc.P:
            r['理由'] = ';'.join(x for x in (r['理由'].split(';') + [CAR_ORDER_FLAG]) if x)
    # 整理番号の枠の読み直し：このページで2回の読みが一致した行から「目印に対する整理番号の位置」を学び、全行の枠を2通りで読む
    pc.P = pc.rows[pstart:]
    refs = [r for r in pc.P if r['_grp'] and r['整理番号'] and r['_seiri2'] == r['整理番号'] and not r['_swhy']]
    if len(refs) >= 2:
        dx = statistics.median(r['_grp'][0] - r['_ax'] for r in refs)
        dy = statistics.median(r['_grp'][1] - r['_ya'] for r in refs)
        # 調べ物の表示は、いつも logger.debug で出す（2026-10-10。前は環境変数 DBG を入れたときだけ呼び、細かさ INFO で捨てられて出なかった。
        # settings/logging.json の「道具の画面」の細かさを DEBUG にすれば出る）
        logger.debug(f"dxdy {pc.page} {round(dx)} {round(dy)} {round(pc.P[0]['_ah'])} {[(r['車番'], round(r['_grp'][0] - r['_ax']), round(r['_grp'][1] - r['_ya'])) for r in refs]}")
        # 位置の確認：整理番号として拾った数字の位置が、このページのほかの行（2回の読みが一致した行）とずれていたら確定にしない
        # （場所探しを粗くした試験で、隣の欄の数字を整理番号として2回とも同じに読み、確定にした誤りが出たため）
        for r in pc.P:
            if r['_grp'] and r['整理番号'] and (abs(r['_grp'][0] - r['_ax'] - dx) > 1.0 * r['_ah'] or abs(r['_grp'][1] - r['_ya'] - dy) > 0.6 * r['_ah']):
                r['_swhy'].append('整理番号の位置がほかの行とずれる')
        for r in pc.P:
            cell_joined, cell_each, nc = read_cell(pc.reader.rec, pc.G, r['_ax'] + dx - 4.5 * r['_ah'], r['_ax'] + dx + 0.6 * r['_ah'], r['_ya'] + dy, r['_ah'])
            r['_cell'] = (cell_joined, cell_each)
            logger.debug(f"cell {pc.pdf} {pc.page} {r['R']} {r['車番']} {r['整理番号']} {r['_seiri2']} {cell_joined} {cell_each} {nc}")
    return False
