"""期を読み違えた行の試験（2026-10-19 大宮 10/01 12:31 2R 6番車：かすれた68期を180度の紙で「08」、0度・270度の紙で「88」と読んだ）。
固定した試験のデータの実物の紙（佐世保 10/1 9:18 の7車立て）を照合の1〜4段目で読み、3番目の行の期を書き替えて判定（verdict）にかける。
・期が近い選手と合わず、名前・級班・年齢の3つとも名簿と合う：期は名簿の値になり、人に回さない
・期が近い選手と合わず、裏付けが名前・級班の2つだけ：今までどおり期の理由で人に回り、期の欄は読んだまま
・期が近い選手とは合うが名簿と違う行：確定にせず、期の理由で AI へ回す（2026-10-24。前は確定にして期の欄だけ名簿の値で出していた）
・年齢の「才」を読み違えた字（寸・年・中・字・子・手）で合った年齢は、期を名簿の期で救う所だけに使う（2026-10-24）
・名簿にほかに同じ帯の字で名前・級班・年齢が合う選手がいれば、期を名簿の期で救わない（2026-10-24）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from test_car_column import SASEBO, read_page  # noqa: E402  固定データのページを照合の1〜3段目で読む小道具（同じ物を使う）
from test_head_row import CountBand  # noqa: E402  名前の欄の読み直しの部品の身代わり（同じ物を使う）
from common.config import Settings  # noqa: E402
from common.job import PdfJob  # noqa: E402
from judge import result, verdict  # noqa: E402
from match import page_missing  # noqa: E402


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物）。立ち上げは重いので1回だけ"""
    if not os.path.exists(SASEBO):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()
    return result.build(Settings.from_env())


def no_r_wait(rows: 'list[dict[str, Any]]') -> 'list[dict[str, Any]]':
    """佐世保の紙の見出しの 2R は、同じ刷りの字を2通りに読んだ手がかりの組なので、1種類に数えて「1か2」の確かめ待ちになる（2026-10-26。並び・AI で決まる所）。
    この試験は期・名前の決め方だけを見るので、R は確かめで決まった物として、確かめ待ちの理由を外す"""
    for x in rows:
        x['理由'] = ';'.join(y for y in x['理由'].split(';') if y and not y.startswith('R番号の確認待ち'))
    return rows


def judged(judge: 'Any', tmp: 'Path', ki_delta: int, proof: str) -> 'tuple[dict[str, Any], int, str]':
    """佐世保の紙を4段目まで読み、3番目の行の期を名簿の期＋ki_delta に、裏付けを proof にして判定する。(その行, 名簿の期, 書き替えた期) を返す"""
    pc = read_page(judge, SASEBO, tmp)
    page_missing.run(pc)
    rows = no_r_wait(pc.P)
    r = rows[2]
    ki = judge.matcher.roster.active[int(r['登録番号'])]['ki']
    wrong = str(ki + ki_delta)
    r.update(期=wrong, 裏付け=proof)
    verdict.run(rows, [], {}, judge.matcher.roster, CountBand(), PdfJob())  # pyright: ignore[reportArgumentType]  名前の欄の読み直しの部品の身代わりを渡す
    return r, ki, wrong


def test_misread_ki_takes_roster_when_three_match(judge: 'Any', tmp_path: 'Path') -> None:
    """期が近い選手と合わなくても、名前・級班・年齢の3つとも名簿と合えば、期は名簿の値になり、期の理由で人に回さない"""
    r, ki, _ = judged(judge, tmp_path, 40, '名前,級班,年齢')
    assert r['期'] == str(ki)
    assert '期' not in r['理由'], r['理由']
    assert r['判定'] == '確定', r['理由']


def test_misread_ki_still_stops_with_two_proofs(judge: 'Any', tmp_path: 'Path') -> None:
    """裏付けが名前・級班の2つだけなら、今までどおり期の理由で人に回り、期の欄は読んだまま"""
    r, _, wrong = judged(judge, tmp_path, 40, '名前,級班')
    assert f'期{wrong}が登録番号の近い選手と合わない' in r['理由'].split(';')
    assert r['判定'] == '要確認'
    assert r['期'] == wrong


def test_ki_differs_from_roster_goes_to_ai(judge: 'Any', tmp_path: 'Path') -> None:
    """近い選手とは合っても、読んだ期が名簿と違う行は確定にせず、期の理由で AI へ回す（2026-10-24。前は確定にして期の欄だけ名簿の値で出していた。
    登録番号を3字以上読み違えて、期の近い別の選手になった行が、その選手のまま確定する道を塞ぐ）"""
    r, ki, wrong = judged(judge, tmp_path, 1, '名前,級班')
    assert f'期{wrong}が名簿の期{ki}と違う' in r['理由'].split(';'), r['理由']
    assert r['判定'] == '要確認'


@pytest.mark.parametrize('mark', list('才歳オ'))
def test_age_read_with_sai(mark: str) -> None:
    """才・歳・オの前の年齢は、前と同じく「年齢」として合う"""
    from data.names import check_name

    ok, _ = check_name([f'S1西村光太40{mark}'], {'name': '西村 光太', 'cls': 'S1', 'age': 40})
    assert ok == ['名前', '級班', '年齢']


@pytest.mark.parametrize('mark', list('寸年中字子手'))
def test_age_read_with_misread_sai(mark: str) -> None:
    """年齢の「才」を FAX で読み違えた字（2026-10-24 奈良 10/23 21:11 11R 3番車の「40手」）で合った年齢は、読み違いの印（AGE_MISREAD_PROOF）にする"""
    from data.names import AGE_MISREAD_PROOF, check_name

    ok, _ = check_name([f'S1西村光太40{mark}'], {'name': '西村 光太', 'cls': 'S1', 'age': 40})
    assert ok == ['名前', '級班', AGE_MISREAD_PROOF]


def test_age_not_read_from_other_numbers() -> None:
    """年齢の字の後ろでない数字（期・登録番号）は年齢にしない"""
    from data.names import AGE_MISREAD_PROOF, check_name

    ok, _ = check_name(['S1西村光太4096期14537'], {'name': '西村 光太', 'cls': 'S1', 'age': 40})
    assert '年齢' not in ok and AGE_MISREAD_PROOF not in ok


def test_age_not_read_from_reg_tail_before_name() -> None:
    """登録番号の下2桁のすぐ後に名前の頭の字（中など）が続いても、年齢にしない（前に数字が続く2桁は拾わない。2026-10-24 の穴）"""
    from data.names import AGE_MISREAD_PROOF, check_name

    ok, _ = check_name(['S1中村光太14537中村'], {'name': '中村 光太', 'cls': 'S1', 'age': 37})
    assert '年齢' not in ok and AGE_MISREAD_PROOF not in ok


def test_misread_age_not_counted_in_reasons() -> None:
    """読み違いの字で合った年齢は、級班・年齢の照らしには数えない（名前だけなら前と同じく「級班・年齢とも合わない」）"""
    from data.names import AGE_MISREAD_PROOF, name_reasons

    assert name_reasons(['名前', AGE_MISREAD_PROOF], 1.0) == ['級班・年齢とも合わない']


def test_misread_age_not_used_for_name_substitute() -> None:
    """読み違いの字で合った年齢は、名前の代わりの照らし（期・級班・年齢がそろえば名前の確認の代わり）に使わない"""
    from data.names import check_name_ki

    ok, _ = check_name_ki(['S1中光40手'], {'name': '中村 光太', 'cls': 'S1', 'age': 40, 'ki': 96}, '96')
    assert '名前' not in ok


def test_misread_ki_takes_roster_with_misread_age(judge: 'Any', tmp_path: 'Path') -> None:
    """期が近い選手と合わず、名前・級班と、読み違いの字で合った年齢がそろえば、期は名簿の値になり、人に回さない"""
    from data.names import AGE_MISREAD_PROOF

    r, ki, _ = judged(judge, tmp_path, 40, f'名前,級班,{AGE_MISREAD_PROOF}')
    assert r['期'] == str(ki)
    assert r['判定'] == '確定', r['理由']


def test_misread_age_not_used_to_fix_reg() -> None:
    """名前と読み違いの字の年齢だけでは、登録番号を1字違いの別の選手に直さない（才なら前と同じく直す）"""
    from data.names import fix_reg

    active = {14587: {'name': '西村 光太', 'cls': 'S1', 'age': 40, 'ki': 96}}
    assert fix_reg(active, '14537', '96', ['西村光太40手']) == ''
    assert fix_reg(active, '14537', '96', ['西村光太40才']) == '14587'


def test_misread_age_not_counted_for_rival() -> None:
    """別の選手が、名前と読み違いの字の年齢だけで合っても、どちらの選手か決められない理由にしない（才なら前と同じく理由にする）"""
    from data.names import AGE_MISREAD_PROOF, RIVAL, rival_reasons

    active = {14537: {'name': '西村 光太', 'cls': 'A1', 'age': 50, 'ki': 96}, 14587: {'name': '西村 光太', 'cls': 'S1', 'age': 40, 'ki': 96}}
    assert rival_reasons(active, '14537', ['西村光大A140手'], '96', ['名前', '級班'], 0.75) == []
    assert rival_reasons(active, '14537', ['西村光大A140才'], '96', ['名前', '級班'], 0.75) == [f'{RIVAL}(14587)']
    assert rival_reasons(active, '14537', ['西村光大40手'], '96', ['名前', AGE_MISREAD_PROOF], 0.75) == []  # 読んだ選手の側も印は数えない


def test_misread_age_reg_tail_split_box() -> None:
    """帯の箱が数字の途中で割れても（「145」「37中村」）、登録番号の下2桁を読み違いの字の年齢と拾わない"""
    from data.names import AGE_MISREAD_PROOF, check_name

    ok, _ = check_name(['S1中村光太', '145', '37中村'], {'name': '中村 光太', 'cls': 'S1', 'age': 37})
    assert AGE_MISREAD_PROOF not in ok


SAKAMOTO = {14792: {'name': '坂本 周輝', 'cls': 'S2', 'age': 35, 'ki': 100}, 14982: {'name': '坂本 周作', 'cls': 'S2', 'age': 34, 'ki': 105}}


def sakamoto_row(age: str, active: 'dict[int, dict[str, Any]]') -> 'tuple[bool, dict[str, Any]]':
    """紙は坂本周輝（14792・100期）で、登録番号を2字読み違えて 14982（坂本周作・105期）と読んだ行を、照合の前半の名前の照らしから期の救いまで通す。
    帯の年齢は age（「35才」か「35手」）。(期を救ったか, 行) を返す"""
    import types

    from match.page_rows import name_check

    texts = [f'S2坂本周輝{age}']
    ok, _ = name_check(texts, SAKAMOTO[14982], '100', {}, active)
    r = {'場': '試験', 'R': '1', '車番': '1', '登録番号': '14982', '期': '100', '裏付け': ','.join(ok), '_band': texts}
    return verdict._ki_from_roster(r, types.SimpleNamespace(active=active)), r  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す


@pytest.mark.parametrize('age', ['35才', '35手'])
def test_ki_not_rescued_when_other_rider_matches(age: str) -> None:
    """登録番号を2字読み違えた別の選手（坂本周輝 14792 を 14982 坂本周作と読んだ）は、名前・級班・年齢が合っても、名簿にほかに合う選手（紙の選手）がいるので期を救わない。
    年齢が「才」で合った行も、読み違いの字で合った行も同じ"""
    saved, r = sakamoto_row(age, SAKAMOTO)
    assert not saved
    assert r['期'] == '100'


@pytest.mark.parametrize('age', ['35才', '35手'])
def test_ki_rescued_when_no_other_rider(age: str) -> None:
    """名簿にほかに名前・級班・年齢が合う選手がいなければ、今までどおり期を名簿の期で救う"""
    saved, r = sakamoto_row(age, {14982: SAKAMOTO[14982]})
    assert saved
    assert r['期'] == '105'


def test_ki_not_rescued_without_band() -> None:
    """帯の字の無い行は、ほかに合う選手がいないかを確かめられないので救わない"""
    import types

    from data.names import AGE_MISREAD_PROOF

    r = {'場': '試験', 'R': '1', '車番': '1', '登録番号': '14982', '期': '100', '裏付け': f'名前,級班,{AGE_MISREAD_PROOF}'}
    assert not verdict._ki_from_roster(r, types.SimpleNamespace(active={14982: SAKAMOTO[14982]}))  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す


class ProofBand(CountBand):
    """名前の欄の読み直しの身代わり。1つ目の倍率で text だけを読んだことにする"""

    def __init__(self, text: str) -> None:
        """読んだことにする字を控える"""
        super().__init__()
        self.text = text

    def band(self, job: 'Any', img: str, box: 'list[int]') -> 'Any':
        """呼ばれた回数を足し、3つの倍率の読み（1つ目だけ text）を返す"""
        self.n += 1
        yield from ([self.text], [], [])


def test_reread_misread_age_only_not_taken(judge: 'Any', tmp_path: 'Path') -> None:
    """判定の読み直しで、読み違いの字の年齢の印だけが増え、名前の一致率も同じなら、読み直しの結果を採らない（#82 の前と同じ）"""
    pc = read_page(judge, SASEBO, tmp_path)
    page_missing.run(pc)
    rows = no_r_wait(pc.P)
    r = rows[2]
    m_ = judge.matcher.roster.active[int(r['登録番号'])]
    r.update(理由='級班・年齢とも合わない', _swhy=[], _namectx=([m_['name'].replace(' ', '')], [0, 0, 10, 10], 'x', m_))
    verdict.run(rows, [], {}, judge.matcher.roster, ProofBand(f"{m_['age']}手"), PdfJob())  # pyright: ignore[reportArgumentType]  名前の欄の読み直しの部品の身代わりを渡す
    assert '読み直し' not in r['裏付け'].split(','), r['裏付け']
    assert r['判定'] != '確定'


def test_misread_age_only_row_goes_to_reread(judge: 'Any', tmp_path: 'Path', monkeypatch: 'Any') -> None:
    """照合の前半で、名前と読み違いの字の年齢の印だけが合った行は、#82 の前と同じく名前の欄の読み直しに回す（読み直しの材料 _namectx を付ける）"""
    from data.names import AGE_MISREAD_PROOF
    from match import page_rows

    monkeypatch.setattr(page_rows, 'name_check', lambda *a_: (['名前', AGE_MISREAD_PROOF], 1.0))
    pc = read_page(judge, SASEBO, tmp_path)
    assert pc.P and all(r.get('_namectx') for r in pc.P if r['登録番号'])


SUZUKI = {13197: {'name': '鈴木 幸紀', 'cls': 'A1', 'age': 50, 'ki': 78}, 13608: {'name': '鈴木 誠', 'cls': 'A1', 'age': 49, 'ki': 84}}


def test_ki_rescued_when_other_rider_far_or_weaker() -> None:
    """紙どおりの行（帯「A1鈴木幸紀50才」・13197）は、3字離れた選手（13608 鈴木 誠）や、名前の一致率が低い選手が合っても、期を名簿の期で救う
    （2026-10-24 四日市 10/21 21:21 4R 5番車：名簿の全員を相手にしていたので、鈴木 誠で止めた）"""
    import types

    texts = ['A1鈴木幸紀50才']
    for active in (SUZUKI, {13197: SUZUKI[13197], 13198: SUZUKI[13608]}):  # 3字離れた選手・1字違いでも一致率の低い選手
        r = {'場': '試験', 'R': '4', '車番': '5', '登録番号': '13197', '期': '87', '裏付け': '名前,級班,年齢', '_band': texts}
        assert verdict._ki_from_roster(r, types.SimpleNamespace(active=active))  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す
        assert r['期'] == '78'


def test_ki_not_rescued_two_digit_with_sai() -> None:
    """「才」の年齢でも、2字違いの紙の選手が名簿にいれば、相手の範囲を2字違いまでに狭めた後も期を救わない
    （名簿の総当たりで #85 が消した14件の形。紙は 14120 永田 修一、読んだ番号は 14490 永田 隼一）"""
    import types

    active = {14120: {'name': '永田 修一', 'cls': 'A1', 'age': 40, 'ki': 90}, 14490: {'name': '永田 隼一', 'cls': 'A1', 'age': 41, 'ki': 93}}
    r = {'場': '試験', 'R': '1', '車番': '1', '登録番号': '14490', '期': '90', '裏付け': '名前,級班,年齢', '_band': ['A1永田修一40才']}
    assert not verdict._ki_from_roster(r, types.SimpleNamespace(active=active))  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す
    assert r['期'] == '90'


def judged_roster(judge: 'Any', tmp: 'Path', make: 'Any') -> 'tuple[dict[str, Any], int, int]':
    """佐世保の紙を4段目まで読み、名簿の写しに make(読んだ登録番号, 名簿の選手, 読んだ期) が返す選手を足して判定する（読んだ期は紙のまま。近い選手とは合う）。
    (3番目の行, 読んだ期, その番号の名簿の期) を返す"""
    import types

    pc = read_page(judge, SASEBO, tmp)
    page_missing.run(pc)
    rows = no_r_wait(pc.P)
    r = rows[2]
    reg, ki = int(r['登録番号']), int(r['期'])
    active = dict(judge.matcher.roster.active)
    active.update(make(reg, active[reg], ki))
    verdict.run(rows, [], {}, types.SimpleNamespace(active=active), CountBand(), PdfJob())  # pyright: ignore[reportArgumentType]  名簿と読み直しの部品の身代わりを渡す
    return r, ki, int(active[reg]['ki'])


def test_same_name_far_reg_goes_to_ai(judge: 'Any', tmp_path: 'Path') -> None:
    """同姓同名で登録番号が3字違いの選手（井上 将志 14841・100期 と 14687・98期）の形：紙の選手でない方の番号で読み、その選手の名簿の期が
    読んだ期と違えば、名前・級班が合っても確定にせず、期の理由で AI へ回す（2026-10-24 案C）"""
    from judge.ai.parts import _eligible

    r, ki, roster_ki = judged_roster(judge, tmp_path, lambda reg, m, ki: {reg: dict(m, name='井上 将志', ki=ki - 2), 99999: dict(m, name='井上 将志', ki=ki)})
    assert roster_ki == ki - 2
    assert r['判定'] == '要確認'
    assert f'期{ki}が名簿の期{roster_ki}と違う' in r['理由'].split(';'), r['理由']
    assert _eligible(r)


def test_ki_far_from_roster_goes_to_ai(judge: 'Any', tmp_path: 'Path') -> None:
    """清水 邦章の形（読んだ期88・名簿68）：近い選手とは合っても、名簿の期と20違う行は確定にせず、期の理由で AI へ回す（2026-10-24 案C）"""
    from judge.ai.parts import _eligible

    r, ki, roster_ki = judged_roster(judge, tmp_path, lambda reg, m, ki: {reg: dict(m, ki=ki - 20)})
    assert roster_ki == ki - 20
    assert r['判定'] == '要確認'
    assert f'期{ki}が名簿の期{roster_ki}と違う' in r['理由'].split(';'), r['理由']
    assert _eligible(r)


def test_age_misread_x_and_plus_count_for_ki_rescue() -> None:
    """年齢の「才」を「X」「+」と読んだ形（小倉 11/05 23:32 1R の「37X」「26+」）も、期を名簿の期で救う所に使う年齢の印になる（2026-11-06）。
    級班・年齢の照らしには使わない（年齢の項目にはならない）"""
    from data.names import AGE_MISREAD_PROOF, check_name

    for band, age in ((['A3大中拓磨', '37X', '545'], 37), (['A3右近陸人', '26+', '617'], 26)):
        ok, _ = check_name(band, {'name': '大中拓磨' if age == 37 else '右近陸人', 'cls': 'A3', 'age': age})
        assert AGE_MISREAD_PROOF in ok and '年齢' not in ok, ok
