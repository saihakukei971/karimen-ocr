"""見出しの「大きな数字」の手がかりの試験（2026-10-20 佐世保3R：「3R」の右の「A級」のAを確からしさ0.72で「4」と読み、「3」と食い違って7人が人に回った）。
・「R」か「数字R」の右で同じ高さの大きな数字は、手がかりにしない
・Rの左の大きな数字・Rの無い見出しの大きな数字は、今までどおり手がかりにする"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import hashlib
import os
import sys
import types

import numpy as np
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from match import page_race, race_cands  # noqa: E402
from watch import check_text  # noqa: E402
from judge.ai import race_split  # noqa: E402
from judge.ai.settings import RACE_AI_NG  # noqa: E402
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（同じ物を使う）


def item(n: str, x: float, y: float, w: float, h: float, score: float = 0.99) -> 'dict[str, Any]':
    """見出しの読み1か所の身代わり（左上 x・y、幅 w、高さ h のページの座標の箱）"""
    return {'box': [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], 'n': n, 'txt': n, 'score': score}


def page(head: 'list[dict[str, Any]]') -> 'Any':
    """佐世保の紙と同じ大きさ（幅4000）・目印の高さ80のページの身代わり"""
    return race_pc(head=head, ah=80.0, J={'shape': [5873, 4000, 3], 'race_no': []})


def test_digit_right_of_nr_is_not_a_hint() -> None:
    """佐世保3R の実際の読み：「3R」（横957〜1244）の右の「4」（横1386〜1469・確からしさ0.72）は手がかりにしない"""
    pc = page([item('3R', 957, 692, 287, 363, 0.83), item('4', 1386, 724, 83, 214, 0.72), item('21時20分', 2123, 803, 400, 155)])
    race_cands._cands_head(pc)
    assert ('nR', '3') in pc.cand
    assert not any(h == '大きな数字' for h, _ in pc.cand)


def test_digit_right_of_lone_r_is_not_a_hint() -> None:
    """数字と「R」が別の箱でも、「R」の右の同じ高さの大きな数字は手がかりにしない"""
    pc = page([item('5', 900, 700, 200, 360), item('R', 1120, 960, 90, 100), item('4', 1386, 724, 83, 214, 0.9)])
    race_cands._cands_head(pc)
    assert ('数字+R', '5') in pc.cand
    assert ('大きな数字', '4') not in pc.cand  # Rの左の「5」は今までどおり大きな数字の手がかりにもなる


def test_big_digit_without_r_still_a_hint() -> None:
    """Rの無い見出しの大きな数字は今までどおり手がかりにする（右の Rは別の高さの行の物）"""
    pc = page([item('7', 960, 700, 200, 360), item('R', 2232, 1234, 74, 79)])
    race_cands._cands_head(pc)
    assert ('大きな数字', '7') in pc.cand


BLOB_4 = dict(no='4', score=1.0, how=race_cands.BLOB_HOW, shape=True, agree=True, score2=1.0, box=[[1012, 736], [1111, 736], [1111, 1000], [1012, 1000]])


def kumamoto_page(zero: str = '0', score: float = 0.702, nos: 'list[dict[str, Any]] | None' = None) -> 'Any':
    """熊本 11/1 4R の実際の読み：大きな「4」の上半分を「0」、下の棒と「R」を「TR」と読み、字のかたまりからは「4」と読めたページ（目印の高さ87）"""
    head = [item(zero, 1004, 713, 117, 227, score), item('TR', 1051, 902, 153, 112), item('10時00分', 2091, 786, 337, 153)]
    pc = race_pc(head=head, ah=87.0, J={'shape': [5768, 4000, 3], 'race_no': [BLOB_4] if nos is None else nos, 'race_nr': [], 'img': 'x.png'})
    pc.A = [({'box': [[1000, 1400], [1200, 1400], [1200, 1480], [1000, 1480]], 'n': '13359 80期'}, '13359', '80')]
    pc.job = types.SimpleNamespace(color=lambda _img: np.zeros((5768, 4000, 3), dtype=np.uint8))
    pc.reader = types.SimpleNamespace(reocr=lambda *_: [])
    pc.weakR, pc.split_, pc.split_hit = '', [], ''
    return pc


def decide(pc: 'Any') -> 'Any':
    """手がかりを集めて R番号を決め、理由までそろえる（本番の2段目と同じ順。場名と FAX の段は使わない）"""
    cbox = race_cands._cands_head(pc)
    race_cands._cands_shrunk(pc, cbox)
    race_cands._cands_alone(pc, cbox)
    page_race._decide_race(pc, cbox)
    page_race._date_and_flags(pc, '11月1日', [])
    return pc


@pytest.mark.parametrize('zero', ['0', '00', '13', '67', '74', '99'])
def test_out_of_range_read_sends_blob_to_ai(zero: str) -> None:
    """1〜12 の外の読みだけのページ：R は空のまま手がかりにも足さず、割れと同じ確かめ待ちにして、AI に見せる箱を控える（並びや予定表だけでは決めない）"""
    pc = decide(kumamoto_page(zero))
    assert pc.R == '' and pc.cand == [] and pc.split_[0] == '4' and pc.split_hit == '' and pc.rbox_ is not None
    assert page_race.RACE_WAIT_SPLIT in pc.race_flags and any(x.startswith(page_race.SPLIT_FROM) for x in pc.race_flags)
    assert 'R番号が読めない' not in pc.race_flags


def test_no_blob_stays_unreadable() -> None:
    """字のかたまりの読みが無ければ、今までどおり「R番号が読めない」で AI にも聞かない"""
    pc = decide(kumamoto_page(nos=[]))
    assert pc.R == '' and pc.split_ == [] and pc.rbox_ is None and 'R番号が読めない' in pc.race_flags


def test_two_blob_numbers_are_not_used() -> None:
    """字のかたまりの読みが2つの番号に割れたら使わない"""
    pc = decide(kumamoto_page(nos=[BLOB_4, dict(BLOB_4, no='9')]))
    assert pc.split_ == [] and 'R番号が読めない' in pc.race_flags


def test_low_score_read_keeps_old_route() -> None:
    """確からしさが下限より低い「0」は手がかりに入らないので、今までどおり字のかたまりの手がかりになる（別府 10/29 4R）"""
    pc = decide(kumamoto_page(score=0.34))
    assert pc.cand == [('Rの左(形確認)', '4')] and pc.R == '4' and pc.split_ == []


def test_in_range_read_keeps_old_route() -> None:
    """10R の実際の形：大きな「0」（確からしさ0.999）と Rの左の「10」がある紙は、前と同じく 10 で決まり、字のかたまりの確かめに回らない"""
    good = dict(no='10', score=0.99, how='Rの左', shape=True, agree=True, score2=0.99, box=[[900, 700], [1100, 700], [1100, 1000], [900, 1000]])
    pc = decide(kumamoto_page(score=0.999, nos=[good, BLOB_4]))
    assert pc.R == '10' and pc.split_ == []


def rows_for_ai(second_time: int = 600) -> 'list[dict[str, Any]]':
    """熊本の2枚の FAX の行：1枚目は 3R で決まり、2枚目が確かめ待ち（割れの形）"""
    why = f'{page_race.SPLIT_FROM}4,0);{page_race.RACE_WAIT_SPLIT}'
    base = dict(元ファイル='k.pdf', 場='熊本', 判定='要確認', **{'送り元FAX': '0963836888', 'R番号の決め方': ''})
    return [dict(base, ページ='p01', R='3', 理由='', _stime=580, 判定='確定'), dict(base, ページ='p02', R='', 理由=why, _stime=second_time)]


def apply_ai(rows: 'list[dict[str, Any]]', answer: str, times: 'dict[str, int] | None' = None, ms: str = '') -> None:
    """AI の答えの控えを身代わりで渡して、確認待ち(割れ)の決め方を通す"""
    png = b'crop'
    h = 'R:' + hashlib.sha1(png).hexdigest()
    job: 'Any' = types.SimpleNamespace(race_logged={})
    b = dict(split=['4', '0', ''], stimes=times or {'p01': 580, 'p02': 600}, ms=ms)
    race_split._apply_split(rows, [dict(r) for r in rows], ('k.pdf', 'p02'), (b, [1], page_race.RACE_WAIT_SPLIT), png, {h: {'数字': answer}}, lambda _: None, job, {})


def test_ai_same_as_blob_decides() -> None:
    """AI の答えが字のかたまりと同じで、前のページの 3R と発走の間隔（20分）とも合えば 4R に決まる"""
    rows = rows_for_ai()
    apply_ai(rows, '4')
    assert rows[1]['R'] == '4' and rows[1]['R番号の決め方'] == '手がかりが割れ、前後のページの並び・発走時刻とAIが一致' and rows[1]['理由'] == ''


@pytest.mark.parametrize('answer', ['9', '', '0'])
def test_ai_differs_from_blob_goes_to_human(answer: str) -> None:
    """AI の答えが字のかたまりと違う・読めないときは決めずに人へ"""
    rows = rows_for_ai()
    apply_ai(rows, answer)
    assert rows[1]['R'] == '' and RACE_AI_NG in rows[1]['理由']


def test_order_mismatch_goes_to_human() -> None:
    """AI と字のかたまりが同じ番号に誤っても、前のページと続き番号でなければ人へ（字のかたまり 9・AI 9）"""
    rows = rows_for_ai()
    h = 'R:' + hashlib.sha1(b'crop').hexdigest()
    b = dict(split=['9', '0', ''], stimes={'p01': 580, 'p02': 600})
    job: 'Any' = types.SimpleNamespace(race_logged={})
    race_split._apply_split(rows, [dict(r) for r in rows], ('k.pdf', 'p02'), (b, [1], page_race.RACE_WAIT_SPLIT), b'crop', {h: {'数字': '9'}}, lambda _: None, job, {})
    assert rows[1]['R'] == ''


def test_unread_time_goes_to_human() -> None:
    """発走時刻が読めないページは、AI と字のかたまりが同じ番号で並びが合っても決めず人へ（崩した紙：紙 9R・字のかたまり 10・AI 10・前後 8・9・11R）"""
    rows = rows_for_ai()
    apply_ai(rows, '4', {'p01': 580})
    assert rows[1]['R'] == '' and RACE_AI_NG in rows[1]['理由']


def test_out_of_range_answer_goes_to_human() -> None:
    """AI が消えた読みを答えても決めない（前のページが 12R で番号だけ続く 13 も、1〜12 の外なので止まる）"""
    rows = rows_for_ai()
    rows[0]['R'] = '12'
    h = 'R:' + hashlib.sha1(b'crop').hexdigest()
    b = dict(split=['4', '13', ''], stimes={'p01': 580, 'p02': 600})
    job: 'Any' = types.SimpleNamespace(race_logged={})
    race_split._apply_split(rows, [dict(r) for r in rows], ('k.pdf', 'p02'), (b, [1], page_race.RACE_WAIT_SPLIT), b'crop', {h: {'数字': '13'}}, lambda _: None, job, {})
    assert rows[1]['R'] == ''


@pytest.mark.parametrize('head', [[item('13R', 1004, 713, 300, 227)], [item('13', 1004, 713, 150, 227), item('R', 1170, 880, 90, 60)]])
def test_out_of_range_nr_and_digit_r(head: 'list[dict[str, Any]]') -> None:
    """大きな数字のほか、「13R」の語と「13」と「R」の箱の範囲外も同じ確かめ待ちにする"""
    pc = kumamoto_page()
    pc.head = head
    decide(pc)
    assert pc.R == '' and pc.split_ == ['4', '13'] and page_race.RACE_WAIT_SPLIT in pc.race_flags


def test_blob_without_box_is_not_used() -> None:
    """箱の無い字のかたまりは AI に見せる箱が作れないので使わない"""
    pc = decide(kumamoto_page(nos=[{k: v for k, v in BLOB_4.items() if k != 'box'}]))
    assert pc.split_ == [] and pc.rbox_ is None and 'R番号が読めない' in pc.race_flags


def test_field_text_names_both_reads() -> None:
    """現場の文は、紙の見出しの読みが2通りに分かれたと出す（理由の「4,0」で落ちない）"""
    assert '0Rと4R' in check_text.split_what([{'理由': f'{page_race.SPLIT_FROM}4,0);{page_race.RACE_WAIT_SPLIT}'}])


def test_two_pages_with_same_blob_go_to_human() -> None:
    """同じ送りの2ページの字のかたまりがどちらも 4 なら、AI が 4 と答えても決めない（紙 8R と 7R の入れ替わりの形）"""
    rows = rows_for_ai()
    rows.append(dict(rows[1], ページ='p03', _stime=620))
    apply_ai(rows, '4')
    assert rows[1]['R'] == '' and RACE_AI_NG in rows[1]['理由']


def test_other_split_with_other_number_still_decides() -> None:
    """同じ送りの別の割れのページが別の番号なら、今までどおり決まる"""
    rows = rows_for_ai()
    rows.append(dict(rows[1], ページ='p03', _stime=620, 理由=f'{page_race.SPLIT_FROM}5,0);{page_race.RACE_WAIT_SPLIT}'))
    apply_ai(rows, '4')
    assert rows[1]['R'] == '4'


def test_ordinary_split_with_same_number_goes_to_human() -> None:
    """同じ送りの普通の割れのページ（1,4）の2つ目の候補が同じ番号でも決めない"""
    rows = rows_for_ai()
    rows.append(dict(rows[1], ページ='p03', _stime=620, 理由=f'{page_race.SPLIT_FROM}1,4);{page_race.RACE_WAIT_SPLIT}'))
    apply_ai(rows, '4')
    assert rows[1]['R'] == ''


def test_schedule_differs_from_ai_goes_to_human() -> None:
    """AI の答えと予定表の番号が違えば決めない。同じなら決まる"""
    rows = rows_for_ai()
    apply_ai(rows, '4', ms='5')
    assert rows[1]['R'] == ''
    rows = rows_for_ai()
    apply_ai(rows, '4', ms='4')
    assert rows[1]['R'] == '4'


def test_time_not_in_schedule_goes_to_human() -> None:
    """その日の予定表に紙の発走時刻のレースが無いページは、AI と並びと時刻が合っても決めない（時刻の読み違いか予定表の古さ）"""
    rows = rows_for_ai()
    apply_ai(rows, '4', ms='無し')
    assert rows[1]['R'] == '' and RACE_AI_NG in rows[1]['理由']

