"""先頭の行の抜けの疑いと、人が確かめる記録の文の試験（2026-10-17 高知 10/17 16:31 の10R・青森 10/17 18:00 の6ページで、車番は1〜7の順に
読めていたのに「先頭の行の抜けの疑い」で7人全員が人に回った。記録の文は「先頭行てどこやねん」で、紙のどこを見ればよいか分からなかった）。
固定した試験のデータの実物の紙（佐世保 10/1 9:18 の7車立て）の読みに、高知・青森と同じ形を作り、照合の1〜4段目で読む。
・(ii) 見出しに名簿の登録番号と同じ数字（高知の FAX の行の「15159」の形）：全部の車番が並び順どおりなら疑いを外し、外したことを残す
・(i) 見出しが大きな字だけで、1番の行まで1.5行分を超えてあく（青森の形）：同じく外す
・1番の行の目印を消した（本当の読み落とし）・車番が読めない行がある：疑いは残る
・記録の文：疑いの中身・車番の並び・整理番号が怪しい・確かめ待ち・決まったとき・決まらなかったとき
・疑いを外した行は、前の版と同じく名前の欄を読み直さない（青森で読み直しが4回増え、1本が約7秒延びたため）"""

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
from common.config import Settings  # noqa: E402
from judge import result  # noqa: E402
from common.text import box_center_y, box_height  # noqa: E402
from match import page_missing, page_rows  # noqa: E402
from judge import verdict  # noqa: E402
from common.job import PdfJob  # noqa: E402
from match.page_race import HEAD_ROW_FLAG  # noqa: E402
from watch import check_text  # noqa: E402


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物）。立ち上げは重いので1回だけ"""
    if not os.path.exists(SASEBO):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()  # ほかの試験が場所の環境変数を書き替えたあとでも、固定した試験の場所で作る（2026-10-17 続けて流すと開催場マスタが「/x/1」になった）
    return result.build(Settings.from_env())


def read4(judge: 'Any', tmp: 'Path', edit: 'Any' = None) -> 'Any':
    """read_page（照合の1〜3段目）に4段目（見落とし・疑いを外す）を足して読む"""
    pc = read_page(judge, SASEBO, tmp, edit)
    page_missing.run(pc)
    return pc


def roster_no(judge: 'Any', pc: 'Any') -> str:
    """名簿の現役にあって、このページの選手ではない登録番号（高知の FAX の行の「15159」の代わり）"""
    on_page = {int(r['登録番号']) for r in pc.P}
    return f'{next(n for n in sorted(judge.matcher.roster.active) if n not in on_page and n >= 10000):05d}'


def fax_box(no: str) -> 'dict[str, Any]':
    """見出しの範囲（紙のいちばん上の FAX の行）に置く、名簿の番号を含む字の箱"""
    t = f'2026.10.17 {no}'
    return {'box': [[300, 60], [1300, 60], [1300, 120], [300, 120]], 'txt': t, 'score': 0.95}


def flags_left(pc: 'Any') -> bool:
    """先頭の行の抜けの疑いが、ページの理由か、どれかの行の理由に残っているか"""
    return HEAD_ROW_FLAG in pc.race_flags or any(HEAD_ROW_FLAG in r['理由'].split(';') for r in pc.P)


def test_head_note_ii_cleared_when_cars_in_order(judge: 'Any', tmp_path: 'Path') -> None:
    """(ii) 見出しに名簿の番号：3段目までは疑いが付き、4段目で車番1〜7が並び順どおりと分かれば外れ、外したことを残す"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    no = roster_no(judge, read_page(judge, SASEBO, tmp_path / 'a'))
    pc = read_page(judge, SASEBO, tmp_path / 'b', lambda items: items.append(fax_box(no)))
    assert HEAD_ROW_FLAG in pc.race_flags and pc.head_note.startswith('見出しの字') and no in pc.head_note
    page_missing.run(pc)
    assert not flags_left(pc)
    assert all(r['_carok'] and r['_head'] == '' and r['_headoff'] == '車番1〜7を紙で並び順どおりに読めた' for r in pc.P)


def test_head_note_i_cleared_when_cars_in_order(judge: 'Any', tmp_path: 'Path') -> None:
    """(i) 見出しの小さい字が紙のいちばん上だけ（青森の形）：すき間の倍数が中身に入り、車番が並び順どおりなら外れる"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    pc0 = read_page(judge, SASEBO, tmp_path / 'a')
    y1 = box_center_y(pc0.A[0][0])
    keep_top = 200  # 紙のいちばん上の FAX の行だけ残す

    def edit(items: 'list[dict[str, Any]]') -> None:
        items[:] = [i for i in items if not (keep_top < box_center_y(i) < y1 - 0.6 * pc0.pitch and box_height(i) < 2.2 * pc0.ah)]

    pc = read_page(judge, SASEBO, tmp_path / 'b', edit)
    assert HEAD_ROW_FLAG in pc.race_flags and pc.head_note.startswith('すき間')
    assert float(pc.head_note[3:]) > 1.5
    page_missing.run(pc)
    assert not flags_left(pc)


def test_first_row_really_missing_keeps_flag(judge: 'Any', tmp_path: 'Path') -> None:
    """1番の行の目印（登録番号＋期）を消す（本当の読み落とし）：残りの行の車番は2から読めて並び順と合わず、疑いは残る"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    pc0 = read_page(judge, SASEBO, tmp_path / 'a')
    no = roster_no(judge, pc0)
    first = pc0.A[0][0]['txt']

    def edit(items: 'list[dict[str, Any]]') -> None:
        items[:] = [i for i in items if i['txt'] != first]
        items.append(fax_box(no))

    pc = read4(judge, tmp_path / 'b', edit)
    assert len(pc.P) == 6
    assert flags_left(pc)
    assert not any(r.get('_headoff') for r in pc.P)


def test_unread_car_keeps_flag(judge: 'Any', tmp_path: 'Path', monkeypatch: 'Any') -> None:
    """車番が紙で確かめられない行がある（3番車の箱を消し、マスも読めない）：疑いは外さない（今までの判断のまま）"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    pc0 = read_page(judge, SASEBO, tmp_path / 'a')
    no = roster_no(judge, pc0)
    y3 = box_center_y(pc0.A[2][0])
    col = pc0.carcol
    assert col is not None

    def edit(items: 'list[dict[str, Any]]') -> None:
        items[:] = [i for i in items if not (col[0] <= page_rows.car_x(dict(i, n=i['txt'])) <= col[1] and abs(box_center_y(i) - y3) < 0.5 * pc0.pitch)]  # 「33」の箱は右の字で見る
        items.append(fax_box(no))

    monkeypatch.setattr(page_rows, 'car_cell', lambda *a, **k: None)  # マスも読めない
    pc = read4(judge, tmp_path / 'b', edit)
    assert not pc.P[2]['_carok']
    assert flags_left(pc)


def row(**kw: str) -> 'dict[str, str]':
    """結果の CSV の行の身代わり（高知 10/17 16:31 の5ページ目）"""
    r = dict(元ファイル='_2026_10_17_16_31_05_212284.pdf', ページ='p05', R='10', 車番='1', 選手名='山崎 航', 整理番号='69', 登録番号='15000', 理由='', 判定='要確認', R番号の決め方='')
    r.update(kw)
    return r


def test_text_head_and_car_order() -> None:
    """記録の文：疑いの中身（すき間・見出しの字）と車番の並びを、何時着の何ページ目・何R・何人・紙の何を見るかの1行にする"""
    rs = [row(車番=str(k), 理由=HEAD_ROW_FLAG) for k in range(1, 8)]
    notes = {('p05', '1'): dict(head='すき間1.60')}
    ((lv, t),) = check_text.page_lines(rs, notes, 5)
    assert lv == '注意' and t.startswith('16:31着の5ページ目・10R の7人を人へ：1番車の選手の行（レース名のすぐ下）を読み落とした疑い')
    assert '選手1人分の行の1.60倍のすき間' in t and '紙の1番車の選手が、結果の先頭にいるかを見る' in t
    notes = {('p05', '1'): dict(head='見出しの字2026.10.17 15159')}
    ((lv, t),) = check_text.page_lines(rs, notes, 5)
    assert '名簿の登録番号と同じ数字「15159」' in t and '読んだ字「2026.10.17 15159」' in t
    rs = [row(車番=str(k), 理由=('車番の読み2と並び順7が違う;' if k == 7 else '') + '車番の並びが紙と合わない') for k in range(1, 8)]
    ((lv, t),) = check_text.page_lines(rs, {}, 3)
    assert '3ページ目・10R の7人を人へ：7番目の行の車番を「2」と読んだ' in t and '紙の車番の欄と、結果の人数を見る' in t
    off = check_text.page_lines([row(判定='確定')], {('p05', '1'): dict(headoff='車番1〜7を紙で並び順どおりに読めた')}, 5)
    assert off == [('正常', '16:31着の5ページ目・10R：先頭の行の抜けの疑いを外した（車番1〜7を紙で並び順どおりに読めた）')]


def test_text_seiri() -> None:
    """記録の文：整理番号が怪しい行は、1回目・2回目に何と読んだか、同じ番号がもう何人いるか、紙の何を見るかを書く"""
    a = row(R='3', 理由='整理番号が怪しい（整理番号の2回の読みが違う(69/);整理番号が重複）')
    b = row(R='3', 車番='4', 選手名='別の 人')
    t = check_text.row_text(a, [a, b])
    assert t == (
        '人が確かめる行: 3R 1番車 山崎 航（整理番号69・登録番号15000）：整理番号を1回目は「69」、2回目は読めなかった。同じページに「69」がもう1人いる。'
        '紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）'
    )
    c = row(理由=HEAD_ROW_FLAG + ';名前が名簿と合わない(33%)')
    assert check_text.row_text(c, [c]).endswith('：名前が名簿と合わない(33%)。ページの理由は上の行')


def test_text_waiting_and_settled() -> None:
    """記録の文：R番号の確かめ待ちは途中で「確かめ待ち」と書き、後ろのページで決まったら1行、減ったら戻した1行、最後まで決まらなければ「人へ」と行を出す。
    確かめ待ちで行を出さなかったが R は決まり、ほかの理由（整理番号）で人へ回った行は、R の文を付けずにその行だけ出す。ページを読んだ時に出した行は出さない"""
    assert check_text.counts(0, 7, 7) == '確定0人・確かめ待ち7人（R番号を前後のページの並び・発走時刻・AIで決める。PDFを読み終えたら決まる）・人が確かめる0人'
    assert check_text.counts(5, 2, 0) == '確定5人・人が確かめる2人'
    f = '_2026_10_15_19_29_00_212284.pdf'
    w = [row(元ファイル=f, R='5', 車番=str(k), 理由='R番号の確認待ち(手がかり1つ)') for k in range(1, 8)]
    assert all(check_text.waiting(r) for r in w)
    seen = {'p05': dict(k=1, ok=0, waited={str(k) for k in range(1, 8)})}
    done = [dict(r, 判定='確定', 理由='', R番号の決め方='前後のページと並びが合う') for r in w]
    out = check_text.settle(done, seen, 2, 3)
    assert [(x[0], x[1], x[2], x[3]) for x in out] == [('正常', '19:29着の1ページ目・5R：R番号を「前後のページと並びが合う」で決めた → 7人確定', 1, 'page_settled')]
    assert seen['p05']['ok'] == 7
    # 後ろのページの照合で確定が減った：戻した1行（理由は行の R番号の理由）
    back = [dict(r, 判定='要確認', 理由='R番号の手がかりが食い違う(5,6)') if r['車番'] in '12' else r for r in done]
    out = check_text.settle(back, seen, 3, 4)
    assert out[0][:4] == ('注意', '19:29着の1ページ目・5R：前に確定とした2人を人へ戻した（R番号の手がかりが食い違う(5,6)）', 1, 'page_settled')
    # 最後のページの後：まだ確かめ待ち3人は「決められなかった」、Rは決まったが整理番号で人へ2人は、その行だけ。ページを読んだ時に出した行（7番）は出さない
    seen = {'p05': dict(k=1, ok=0, waited={'1', '2', '3', '4', '5', '6'})}
    last = [dict(r, 理由='整理番号が怪しい（整理番号の2回の読みが違う(17/7)）', R番号の決め方='前後のページと並びが合う') if r['車番'] in '45' else r for r in w]
    last[5] = dict(last[5], 判定='確定', 理由='')
    out = check_text.settle(last, seen, 3, 3)
    assert out[0][1] == '19:29着の1ページ目・5R：R番号を「前後のページと並びが合う」で決めた → 1人確定'  # 6番車が確定になった
    assert out[1][1] == '19:29着の1ページ目・5R：R番号を前後のページの並び・発走時刻・AIでも決められなかった → 3人を人へ。紙のレース番号（何R）を見る'
    assert [r['車番'] for r in out[1][4]] == ['1', '2', '3']
    assert out[2][1] == '19:29着の1ページ目・5R：R番号は決まったが、ほかの理由で2人を人へ' and [r['車番'] for r in out[2][4]] == ['4', '5']


def test_text_faint_one_pen() -> None:
    """頭の「1」が薄い10R〜12Rの紙（2026-10-19）：1か2で最後まで決まらない紙と、R番号が読めない行には、ペンで「1」を濃くしてスキャンし直して入れ直す、を足す。
    ほかの確かめ待ち（手がかり1つ・縦書き）と、ほかの理由の行には足さない（頭の「1」の読み落としは1か2と、10Rの「0」しか作らない）"""
    pen = '紙が10R・11R・12Rで頭の「1」が薄いときは、ペンで濃くしてからスキャンし直して入れ直す'
    f = '_2026_10_03_16_38_17_212315.pdf'
    seen = {'p05': dict(k=1, ok=0, waited={str(k) for k in range(1, 8)})}
    w = [row(元ファイル=f, R='2', 車番=str(k), 理由='R番号の確認待ち(1か2)') for k in range(1, 8)]
    out = check_text.settle(w, seen, 2, 2)
    assert out[0][1] == f'16:38着の1ページ目・2R：R番号を前後のページの並び・発走時刻・AIでも決められなかった → 7人を人へ。紙のレース番号（何R）を見る。{pen}'
    for why in ('R番号の確認待ち(手がかり1つ)', 'R番号の確認待ち(縦書き)'):
        seen = {'p05': dict(k=1, ok=0, waited={str(k) for k in range(1, 8)})}
        out = check_text.settle([dict(r, 理由=why) for r in w], seen, 2, 2)
        assert out[0][1].endswith('紙のレース番号（何R）を見る') and pen not in out[0][1]
    r = row(R='', 理由='R番号が読めない')
    # 2026-10-26 何が起きたかも書く（見出しの何Rを拾えず、前後のページ・発走時刻からも決められなかった）
    assert check_text.row_text(r, [r]).endswith(
        f'：R番号が読めない（見出しの「何R」の数字を機械が拾えず、同じFAXの前後のページの並び・発走時刻からも決められなかった）。紙の見出しの何Rを見て打つ。{pen}'
    )
    r = row(理由='名前が名簿と合わない(33%)')
    assert pen not in check_text.row_text(r, [r])


@pytest.mark.parametrize('note', ['', 'すき間1.6', 'すき間', '見出しの字12才'])
def test_head_why_never_empty(note: str) -> None:
    """疑いの中身が無い・年齢の形のときも、紙の言葉の文になる"""
    t = check_text.head_why(note)
    assert t and '目印' not in t and '見出しの下端' not in t


def test_notes_unreadable_is_reported(tmp_path: 'Path') -> None:
    """行の場所の控えが無い・壊れているときは、空の表と読めなかった訳を返す（呼ぶ側が記録に「注意」を出す。前は黙って空にしていた）"""
    got, why = check_text.notes(str(tmp_path))
    assert got == {} and why.startswith('FileNotFoundError')
    (tmp_path / 'result.csv.rows.json').write_text('{壊れ', encoding='utf-8')
    got, why = check_text.notes(str(tmp_path))
    assert got == {} and why.startswith('JSONDecodeError')
    (tmp_path / 'result.csv.rows.json').write_text('[{"行": 0, "page": "p01", "car": 1, "headoff": "車番1〜7を紙で並び順どおりに読めた"}]', encoding='utf-8')
    got, why = check_text.notes(str(tmp_path))
    assert why == '' and got[('p01', '1')]['headoff'] == '車番1〜7を紙で並び順どおりに読めた'


def test_text_with_int_car_numbers() -> None:
    """見張りに渡る行は照合が返した物そのままで、車番が数。控えの表（文字の車番）に当たり、疑いを外した1行が出る（2026-10-17 本物の見張りで出なかった）"""
    rs = [dict(row(判定='確定'), 車番=k) for k in range(1, 8)]
    out = check_text.page_lines(rs, {('p05', '1'): dict(headoff='車番1〜7を紙で並び順どおりに読めた')}, 5)
    assert out == [('正常', '16:31着の5ページ目・10R：先頭の行の抜けの疑いを外した（車番1〜7を紙で並び順どおりに読めた）')]
    w = [dict(row(R='5', 理由='R番号の確認待ち(手がかり1つ)'), 車番=k) for k in range(1, 4)]
    out = check_text.settle(w, {'p05': dict(k=1, ok=0, waited={'1', '2', '3'})}, 3, 3)
    assert len(out[0][4]) == 3


def test_zero_pitch_does_not_stop(judge: 'Any', tmp_path: 'Path') -> None:
    """行の間隔が0のページでも、先頭の行の疑いの決め方で止まらない（前と同じ掛け算で比べる。倍数は記録の文だけ）"""
    from match import page_race

    pc = read_page(judge, SASEBO, tmp_path)
    pc.pitch = 0.0
    page_race._date_and_flags(pc, '', [])  # 止まらないこと
    assert isinstance(pc.head_note, str)


class CountBand:
    """名前の欄の読み直し（Rereader.band）の身代わり。呼ばれた回数を数え、3つの倍率とも何も読めなかったことにする"""

    def __init__(self) -> None:
        """呼ばれた回数を0にする"""
        self.n = 0

    def band(self, job: 'Any', img: str, box: 'list[int]') -> 'Any':
        """呼ばれた回数を足し、3つの倍率の読み（どれも空）を返す"""
        self.n += 1
        yield from ([], [], [])


def name_miss(pc: 'Any', headoff: str) -> 'list[dict[str, Any]]':
    """4段目まで読んだページの3番目の行を、名前が名簿と合わない行にし（読み直しの材料を付ける）、疑いを外した印を headoff にした行の一覧を返す"""
    rows = pc.P
    r = rows[2]
    m_ = {'name': '試験 太郎', 'age': 30, 'cls': 'A1', 'ki': 100}
    r.update(理由='名前が名簿と合わない(33%)', _swhy=[], _namectx=(['試験'], [0, 0, 10, 10], 'x', m_), _headoff=headoff)
    return rows


def test_headoff_row_is_not_reread(judge: 'Any', tmp_path: 'Path') -> None:
    """疑いを外した行（_headoff あり）は、名前が名簿と合わなくても名前の欄を読み直さない（前の版と同じ秒）。外していない行は今までどおり読み直す"""
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    for d, headoff, want in (('a', '車番1〜7を紙で並び順どおりに読めた', 0), ('b', '', 1)):
        pc = read4(judge, tmp_path / d)
        rows = name_miss(pc, headoff)
        rd = CountBand()
        verdict.run(rows, [], {}, judge.matcher.roster, rd, PdfJob())  # pyright: ignore[reportArgumentType]  名前の欄の読み直しの部品の身代わりを渡す
        assert rd.n == want, (headoff, rd.n)
        assert rows[2]['判定'] != '確定'  # 読み直さなくても、名前の合わない行は人が確かめる（前の版と同じ）
