"""名簿との照らし合わせ（名前・級班・年齢・期）と、登録番号の1字の補正（2026-10-08 構成の作り直しで照合から分け、名簿の側として data に置いた。中身は1文字も変えていない）"""

import re
from common.text import normalize_text, normalize_name
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

from common.text import CLS  # 級班の書き方（照合の前半と1か所で決める。2026-10-10）

# 年齢の「才」の字（2026-10-24 読み違いの字と分けた。この3字は前と同じく、どの照らしにも使う）
AGE_MARKS = '才歳オ'
# FAXで「才」を読み違えた字（2026-10-24 過去の紙の約120本で、年齢の数字の後ろが 寸47・年19・中14・字11・子8・手5 回。
# 奈良 10/23 21:11 11R 3番車は「40手」で年齢が照らせず、期の読み違いを名簿の期で救えずに人へ回った）。
# 中・子・年などは名前の頭の字にもなり、登録番号の下2桁の後ろに名前が続くと年齢でない数を拾う。前に数字が続く2桁は拾わず、合っても AGE_MISREAD_PROOF の印にして、
# 名前・級班まで合った行の期を名簿の期で救う所（judge/verdict.py の _ki_from_roster）にだけ使う。級班・年齢の照らし・名前の代わりの照らし（check_name_ki）には使わない
# 2026-11-06 「X」「+」を足した（小倉 11/05 23:32 1R：年齢の箱が「37X」「26+」で、期の読み違い（111→11）と、その巻き添えで期の照らしに止まった2人が、
# 名前・級班まで名簿と合うのに期を名簿の期で救えず人へ回った）。使い道は上と同じく期を名簿の期で救う所だけ
AGE_MISREAD = '寸年中字子手X+'
AGE_MISREAD_PROOF = '年齢(才の読み違い)'


def without_proof(ok: 'list[str]') -> 'list[str]':
    """合った項目から AGE_MISREAD_PROOF の印を除く。数で決める所はこれで数え、#82 の前と同じにする（2026-10-24 印を2つ目と数え、fix_reg が名前と「40手」だけで1字違いの別の選手に直す道があった）"""
    return [x for x in ok if x != AGE_MISREAD_PROOF]


# 2026-10-10：名簿の名前が空なら一致率0（合わない扱い）にした（前は0で割って ZeroDivisionError で止まった）
def check_name(texts: 'list[str]', m_: 'dict[str, Any]') -> 'tuple[list[str], float]':
    """帯の文字と名簿の1人を照らす。合った項目（名前・級班・年齢）と名前の一致率を返す。名簿の名前が空なら一致率0"""
    t_ = normalize_name(''.join(texts))
    ok_ = []
    cl_ = [c.replace(' ', '') for c in CLS.findall(normalize_text(' '.join(texts)).upper().replace(' ', ''))]
    ag_ = [int(m.group(1)) for x in texts for m in re.finditer(rf'(\d{{2}})\s*[{AGE_MARKS}]', x)]
    # 読み違いの字は帯の字をつないでから探す（箱が数字の途中で割れた「145」「37中村」でも、登録番号の下2桁を年齢と拾わない。2026-10-24）
    ag2_ = [int(m.group(1)) for m in re.finditer(rf'(?<!\d)(\d{{2}})\s*[{AGE_MISREAD}]', ''.join(texts))]
    nm_ = normalize_name(m_['name'])
    hit_ = sum(ch in t_ for ch in nm_) / len(nm_) if nm_ else 0.0
    if hit_ >= 0.6:
        ok_.append('名前')
    if m_['cls'] in cl_:
        ok_.append('級班')
    if any(abs(x - m_['age']) <= 1 for x in ag_):
        ok_.append('年齢')
    elif any(abs(x - m_['age']) <= 1 for x in ag2_):
        ok_.append(AGE_MISREAD_PROOF)
    return ok_, hit_


def check_name_ki(texts: 'list[str]', m_: 'dict[str, Any]', ki: str) -> 'tuple[list[str], float]':
    """check_name に、期の一致を足す（2026-10-04）。名前の字が崩れて一部しか合わない（防府7R5番 辰己→「宸岂」）ときでも、
    読んだ期が名簿の期と同じで、級班・年齢も合い、名前の字が1つ以上合えば、名前の確認の代わりにする"""
    ok, hit = check_name(texts, m_)
    if '名前' not in ok and hit >= 0.3 and str(ki).isdigit() and m_.get('ki') == int(ki) and '級班' in ok and '年齢' in ok:
        ok = ['名前'] + ok + ['期']
    return ok, hit


def twin(texts: 'list[str]', m_: 'dict[str, Any]', active: 'dict[int, dict[str, Any]]', reg: str, reg0: str = '') -> int | None:
    """名簿の現役の、m_ のほかの選手で、同じ帯の字 texts で名前（6割以上）・級班と年齢（±1。才の読み違いの字の印も）が合い、
    名前の一致率も m_ と同じか高い選手がいれば、その登録番号を返す。いなければ None。reg・reg0 は使わない（呼ぶ側の形をそろえるため残す）
    （2026-10-24 登録番号を2字読み違えると、名前の6割・級班・年齢±1が合う別の選手になる。名簿の現役で62組。坂本周輝 14792 と坂本周作 14982）。
    2026-10-24 初めは一致率を比べず、紙どおりの 鈴木 幸紀 13197（一致率1）を、鈴木 誠 13608（一致率0.67）で止めた（四日市 10/21 21:21 4R 5番車）。
    相手を2字違いまでに絞ったこともあるが、3字以上の読み違いで別の選手のまま確定する形が名簿の総当たりで595件残ったので、名簿の現役の全員を相手にする"""
    hit = check_name(texts, m_)[1]
    t_ = normalize_name(''.join(texts))
    for s in sorted(active):
        p = active[s]
        nm = _norm_name(p.get('name'))
        if p is m_ or not nm or sum(ch in t_ for ch in nm) / len(nm) < NAME_KI_MIN:  # 名前の一致率は check_name と同じ数え方（速さのため先にふるう）
            continue
        o, h = check_name(texts, p)
        if '名前' in o and '級班' in o and ('年齢' in o or AGE_MISREAD_PROOF in o) and h >= hit:
            return s
    return None


def fix_reg(active: 'dict[int, dict[str, Any]]', reg: str, ki: str, texts: 'list[str]') -> str:
    """active：名簿の現役（Roster.active）。読んだ登録番号が名簿に無い・名前と合わないとき、1字だけ違う番号で、名簿の期が読んだ期と同じで、名前と（級班か年齢）が合う選手が
    ちょうど1人なら、その番号を返す（2026-10-04 大宮：15918を16918、15693を15093と読み、きれいな紙の2人が人に回った）"""
    if not str(ki).isdigit() or not re.fullmatch(r'\d{5}', reg or ''):
        return ''
    got = []
    for p_ in range(5):
        for d_ in '0123456789':
            if d_ == reg[p_]:
                continue
            c_ = reg[:p_] + d_ + reg[p_ + 1 :]
            m2 = active.get(int(c_))
            if not m2 or m2.get('ki') != int(ki):
                continue
            ok2, _ = check_name(texts, m2)
            if '名前' in ok2 and len(without_proof(ok2)) >= 2:
                got.append(c_)
    return got[0] if len(got) == 1 else ''


RIVAL = '別の選手も名簿と合う'  # 別の選手で確定になる穴を塞いだときの要確認の理由の頭（2026-10-20。2026-10-24 名簿の現役の全員を見るので「1字違いの」を外した）
NAME_KI_MIN = 0.3  # check_name_ki が名前の代わりを認める名前の一致率の下限。これより低い選手は名前が合うことがないので照らさない
NAME_FULL = 1.0  # 名前の字が全部合ったときの一致率（2026-10-24 から rival_reasons は一致率1の行も確かめる。試験で使う）


def rival_reasons(active: 'dict[int, dict[str, Any]]', reg: str, texts: 'list[str]', ki: str, ok: 'list[str]', hit: float, reg0: str = '') -> 'list[str]':
    """名前で通った行で、名簿の現役のほかの選手も（reg0 は使わない。呼ぶ側の形をそろえるため残す）、
    同じ帯の字（texts）で同じように通り（check_name_ki で名前と、ほかに1つ以上）、名前の一致率も同じか高いなら、どちらの選手か決められないので要確認の理由を1つ返す。
    一致率を比べるのは、読んだ選手の名前の字の方がよく合う行（紙どおりに読めた行）を止めないため（過去の紙で、松阪 10/01 16:47 の3R 4番車 古川 尚耶（一致率0.75）が、
    名前の代わりに期で通る 14222（一致率0.5）で止まった）。
    いなければ空（今までどおり）。名前で通っていない行も空。
    2026-10-20 登録番号の1字の読み違いが別の選手の番号になると、その選手のまま確定した（名簿で起きうる形は、1字違いで名簿にいる組 50,342通りのうち65通り：
    期で名前の代わり52・名前の一致率0.6以上13）。1字違いの候補は、形の似た数字に限らず全部の数字で見る。
    2026-10-24 名簿の総当たりで、登録番号を2字読み違えて別の選手（期も同じ）になり、名前と級班で確定する形が #82 の前から1,353件（465組）残っていた
    （坂本周輝 14792 を 14982 坂本周作と読む形など）。1字違いの番号だけでは2字離れた紙の選手を見つけられないので、2字違いまで見る。
    2026-10-24 番号の近さで相手を切る（2字違いまで）と、3字以上の読み違いで別の選手のまま確定する形が、名簿の総当たりで595件（141組）残った
    （野崎 修一 11346 を 11451 重 一徳と読む形など）。番号の近さでは切らず、名簿の現役の全員を相手にする。
    その代わり、正しく確定していた行も帯の字のごみで別の選手と合って止まる（過去の出力の確定3,501行で67行。AI に回り、名前と番号が読めれば確定に戻る）。
    2026-10-24 前は名前の一致率が1で期を名前の代わりに使っていない行を確かめなかったが、2字違いの別の選手の名前の字が帯の字（名前とごみ）に全部そろうと、
    その選手のまま確定する道があったので、名前で通った行は全部確かめる（相手も一致率が同じか高いことが要るので、紙どおりの行は近い番号に名前の字が全部そろう選手がいるときだけ止まる）"""
    if '名前' not in ok or len(without_proof(ok)) < 2 or not str(reg or '').isdigit():
        return []
    t_ = normalize_name(''.join(texts))
    for c in sorted(active):
        m2 = active[c]
        nm = _norm_name(m2.get('name'))
        if c == int(reg) or not nm or sum(ch in t_ for ch in nm) / len(nm) < NAME_KI_MIN:  # 名前の一致率は check_name と同じ数え方（速さのため先にふるう）
            continue
        ok2, hit2 = check_name_ki(texts, m2, ki)
        if '名前' in ok2 and len(without_proof(ok2)) >= 2 and hit2 >= hit:
            return [f'{RIVAL}({c:05d})']
    return []


_NORM: 'dict[str, str]' = {}  # 名簿の名前 → 比べる形（名簿の全員を行ごとに照らすので、1回だけ作って使い回す）


def _norm_name(name: str | None) -> str:
    """名簿の名前を比べる形（normalize_name）にして返す。作った物は控えて使い回す"""
    k = name or ''
    if k not in _NORM:
        _NORM[k] = normalize_name(k)
    return _NORM[k]


def name_reasons(ok: 'list[str]', hit: float) -> 'list[str]':
    """照らし合わせの結果（合った項目・名前の一致率）から、要確認の理由を返す（名前が合わない／級班・年齢とも合わない。どちらでもなければ空）"""
    if '名前' not in ok:
        return [f'名前が名簿と合わない({int(hit * 100)}%)']
    if len([x for x in without_proof(ok) if x != '読み直し']) < 2:  # 才の読み違いの字で合った年齢は数えない（2026-10-24）
        return ['級班・年齢とも合わない']
    return []
