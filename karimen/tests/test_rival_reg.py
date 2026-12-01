"""登録番号の1字の読み違いで、別の選手のまま確定する穴を塞いだ試験（2026-10-20）。
登録番号5桁＋期の箱で1字だけ読み違え、同じ期・同じ級班・近い年齢の別の選手の番号になると、名前の代わりに期を使う道（data/names.py の check_name_ki）
か、名前の字の一部が合う道で、その選手のまま行ができた。名簿で起きうる形は、1字違いで名簿にいる組 50,342通りのうち65通り（期で名前の代わり52・一致率0.6以上13）。
・65通りを名簿の行から作り、全部に「別の選手も名簿と合う」の理由が付く（人に回る）
・名前の字が全部合う行・別の候補がいない行・名前で通っていない行には付かない
部品は固定の名簿（test_config.json の「名簿」）と、本物の check_name_ki・rival_reasons"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import datetime
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import testcfg  # noqa: E402
from data import roster  # noqa: E402
from data.names import check_name_ki, rival_reasons, RIVAL, NAME_FULL  # noqa: E402


class _Fixed:
    """年齢を数える日を 2026-10-20 に決めて読んだ名簿（ほかの試験が「今日」を変えても、年齢がずれて数が変わらないように）"""

    active = roster.read(testcfg.get('名簿'), datetime.date(2026, 10, 20))[0]


ROSTER = _Fixed


def band(m_: 'dict[str, Any]') -> list[str]:
    """紙の選手の行の帯の字（名前・級班・年齢・期）を、名簿の1人から作る"""
    return [m_['name'], m_['cls'], f"{m_['age']}才", f"{m_['ki']}期" if m_.get('ki') else '']


def holes() -> 'list[tuple[int, int, list[str], float]]':
    """紙の選手 x の登録番号を1字違いの y と読んだとき、y の選手のまま名前で通る組を、名簿から全部作る。(x, y, 合った項目, 名前の一致率) の一覧"""
    out = []
    for x, mx in ROSTER.active.items():
        s = f'{x:05d}'
        for p_ in range(5):
            for d_ in '0123456789':
                y = int(s[:p_] + d_ + s[p_ + 1 :])
                my = ROSTER.active.get(y)
                if y == x or not my:
                    continue
                ok, hit = check_name_ki(band(mx), my, str(mx['ki']) if mx.get('ki') else '')
                if '名前' in ok and len(ok) >= 2:
                    out.append((x, y, ok, hit))
    return out


def test_all_65_holes_go_to_human() -> None:
    """名簿で起きうる65通り（期で名前の代わり52・一致率0.6以上13）が、全部「別の選手も名簿と合う」で人に回る。直す前の版（0df3fba）には rival_reasons が無い"""
    hs = holes()
    assert len(hs) == 65 and sum(1 for _, _, ok, _ in hs if '期' in ok) == 52
    for x, y, ok, hit in hs:
        mx = ROSTER.active[x]
        why = rival_reasons(ROSTER.active, f'{y:05d}', band(mx), str(mx['ki']) if mx.get('ki') else '', ok, hit)
        assert len(why) == 1 and why[0].startswith(RIVAL), (x, y, ok, hit)


def test_full_name_or_no_rival_passes() -> None:
    """名前で通っていない行・別の選手の候補がいない行には、理由を付けない（今までどおり）。名前の字が全部合う行も、紙の選手が近くにいれば理由を付ける（2026-10-24）"""
    x, y, ok, hit = holes()[0]
    mx = ROSTER.active[x]
    ki = str(mx['ki'])
    why = rival_reasons(ROSTER.active, f'{y:05d}', band(mx), ki, ['名前', '級班', '年齢'], NAME_FULL)
    assert len(why) == 1 and why[0].startswith(RIVAL)  # 名前の字が全部合っても、紙の選手 x も同じく合う
    assert rival_reasons(ROSTER.active, f'{y:05d}', band(mx), ki, ['級班', '年齢'], 0.2) == []  # 名前で通っていない（もともと人に回る）
    # 紙どおりに読めた行：別の選手が同じ帯の字で通らなければ付かない（名簿の全員で数え、付くのは65通りの組の選手と、
    # 名簿に同姓同名の選手がいる選手だけ。2026-10-24 相手を名簿の現役の全員にしたので、同姓同名（高田 大輔・井上 将志・石井 貴子の3組）は名前・級班で必ず合う）
    seen: dict[str, list[int]] = {}
    for r, m in ROSTER.active.items():
        seen.setdefault(m['name'], []).append(r)
    paired = {a for a, _, _, _ in holes()} | {r for rs in seen.values() if len(rs) > 1 for r in rs}
    flagged = []
    for r, m in ROSTER.active.items():
        ok_, hit_ = check_name_ki(band(m), m, str(m['ki']) if m.get('ki') else '')
        if rival_reasons(ROSTER.active, f'{r:05d}', band(m), str(m['ki']) if m.get('ki') else '', ok_, hit_):
            flagged.append(r)
    assert set(flagged) <= paired


def test_past_paper_rows_read_right_are_not_stopped() -> None:
    """過去の紙で紙どおりに読めた行は止めない（直した最初の形では、名前の代わりに期で通る別の選手で止まった2行）。
    松阪 10/01 16:47 の3R 4番車 古川 尚耶 14221（一致率0.75）と別の選手 14222（期で通る・0.5）、いわき平 10/04 18:30 の6R 5番車 高本 美穂 15776（0.75）と 15770（期で通る・0.33）。
    帯の字は、その紙を照合したときの読取文字のまま"""
    for reg, texts, ki in (
        ('14221', 'n00六フルカワナオヤ栃木5RRRRS2100尚耶41才古7リンセイラボ3.92A5792期安', '92'),
        ('15776', '能太Fπ1P1A2I1562711位幼卜沐熊本6-2RRRR5L1高本美穗23才6753.79逃0拖0', '124'),
    ):
        ok, hit = check_name_ki([texts], ROSTER.active[int(reg)], ki)
        assert ok == ['名前', '級班', '年齢'] and hit == 0.75
        assert rival_reasons(ROSTER.active, reg, [texts], ki, ok, hit) == []


SAKAMOTO = {14792: {'name': '坂本 周輝', 'cls': 'S2', 'age': 35, 'ki': 100}, 14982: {'name': '坂本 周作', 'cls': 'S2', 'age': 34, 'ki': 100}}


def test_two_digit_rival_goes_to_ai() -> None:
    """登録番号を2字読み違えて、期も同じ別の選手になった行（坂本周輝 14792 を 14982 坂本周作と読んだ）にも理由を付ける（2026-10-24。前は1字違いの番号だけを見て、そのまま確定した）"""
    texts = band(SAKAMOTO[14792])
    ok, hit = check_name_ki(texts, SAKAMOTO[14982], '100')
    assert '名前' in ok and '級班' in ok and hit < NAME_FULL
    assert rival_reasons(SAKAMOTO, '14982', texts, '100', ok, hit) == [f'{RIVAL}(14792)']


def test_two_digit_rival_not_when_paper_name_reads_right() -> None:
    """紙どおりに読めた行（坂本周輝の紙を 14792 と読んだ）は、ほかの選手（坂本周作）の名前の一致率が低いので理由を付けない"""
    texts = band(SAKAMOTO[14792])
    ok, hit = check_name_ki(texts, SAKAMOTO[14792], '100')
    assert hit == NAME_FULL
    assert rival_reasons(SAKAMOTO, '14792', texts, '100', ok, 0.99) == []  # 一致率が1でなくても、坂本周作の一致率（0.75）の方が低い


def test_rival_from_number_before_fix() -> None:
    """読んだ番号（14982）が名簿に無く、1字補正で 14983（坂本周作）に移った行も、補正の後の番号から3字離れた紙の選手（14792 坂本周輝）を見つける
    （2026-10-24 相手を名簿の現役の全員にしたので、補正の前の番号を渡さなくても見つかる）"""
    from data.names import fix_reg

    active = {14792: SAKAMOTO[14792], 14983: dict(SAKAMOTO[14982])}
    texts = band(SAKAMOTO[14792])
    assert fix_reg(active, '14982', '100', texts) == '14983'
    ok, hit = check_name_ki(texts, active[14983], '100')
    ok = ok + ['登録番号を名簿で1字補正']
    assert rival_reasons(active, '14983', texts, '100', ok, hit) == [f'{RIVAL}(14792)']
    assert rival_reasons(active, '14983', texts, '100', ok, hit, '14982') == [f'{RIVAL}(14792)']


def test_rival_beyond_two_digits() -> None:
    """読んだ番号から3字以上離れた紙の選手も相手にする（2026-10-24 名簿の総当たりで、番号の近さで切ると3字以上の読み違いで595件残った）"""
    active = {14792: SAKAMOTO[14792], 15983: dict(SAKAMOTO[14982])}  # 4字違い
    texts = band(SAKAMOTO[14792])
    ok, hit = check_name_ki(texts, active[15983], '100')
    assert rival_reasons(active, '15983', texts, '100', ok, hit) == [f'{RIVAL}(14792)']
    inoue = {14841: {'name': '井上 将志', 'cls': 'A2', 'age': 42, 'ki': 100}, 14687: {'name': '井上 将志', 'cls': 'A2', 'age': 39, 'ki': 98}}  # 3字違いの同姓同名
    texts = band(inoue[14841])
    ok, hit = check_name_ki(texts, inoue[14687], '100')
    assert rival_reasons(inoue, '14687', texts, '100', ok, hit) == [f'{RIVAL}(14841)']
    noz = {11346: {'name': '野崎 修一', 'cls': 'A3', 'age': 60, 'ki': 46}, 11451: {'name': '重 一徳', 'cls': 'A3', 'age': 59, 'ki': 46}}  # 総当たりで残った3字違いの形
    texts = band(noz[11346])
    ok, hit = check_name_ki(texts, noz[11451], '46')
    assert '名前' in ok
    assert rival_reasons(noz, '11451', texts, '46', ok, hit) == [f'{RIVAL}(11346)']


def test_rival_not_when_no_other_rider() -> None:
    """紙どおりに読めた行で、名簿にほかに合う選手がいなければ理由を付けない"""
    active = {14792: SAKAMOTO[14792], 15983: {'name': '山田 太郎', 'cls': 'A1', 'age': 30, 'ki': 110}}
    texts = band(SAKAMOTO[14792])
    ok, hit = check_name_ki(texts, active[14792], '100')
    assert rival_reasons(active, '14792', texts, '100', ok, hit) == []


def test_rival_skips_numbers_not_in_roster() -> None:
    """読んだ番号・補正の前の番号の近くに、名簿の現役にいない番号しか無くても止まらず、理由を付けない（名簿にいない番号は相手にしない）"""
    active = {14982: dict(SAKAMOTO[14982])}
    texts = band(SAKAMOTO[14792])
    ok, hit = check_name_ki(texts, active[14982], '100')
    assert rival_reasons(active, '14982', texts, '100', ok, hit, '14983') == []


def test_full_name_rival_with_noise_goes_to_ai() -> None:
    """2字違いの別の選手の名前の字が、帯の字（名前とごみ）に全部そろい一致率1になっても、紙の選手も合うので理由を付ける（2026-10-24。前は一致率1の行を確かめず、その選手のまま確定した）"""
    active = {14792: SAKAMOTO[14792], 14982: {'name': '本田 輝周', 'cls': 'S2', 'age': 34, 'ki': 100}}
    texts = ['坂本 周輝', '田', 'S2', '35才', '100期']  # 「田」は帯の字のごみ
    ok, hit = check_name_ki(texts, active[14982], '100')
    assert hit == NAME_FULL and '級班' in ok and '年齢' in ok
    assert rival_reasons(active, '14982', texts, '100', ok, hit) == [f'{RIVAL}(14792)']
