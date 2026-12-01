"""整理番号のマスタ（あっせんの表）で整理番号を照らす試験（2026-10-22）。足した動きを1つずつ通す。直す前の版 0f01e8b では data/mediation.py が無く、読み込みから落ちる。
・表の読み：列が足りない・日付の崩れ・照らす区分（正あっせん）・整理番号が2つ・頭の0・区分の名前の列の有る無し
・開催の引き方：紙の日付を含む開催・前の日に届く紙（翌日が初日）・2つに当たると決めない
・照らす：合う・合わない（要確認に下げる）・機械の別の読みが表と同じ（AI の確かめに残し、AI は表の番号でしか確定しない）・照らせない（表が無い・開催が無い・表に無い選手）
・記録の6つ：起動（読めた・無い・読めない）・入れ替え（読めない知らせは1回）・ページごと（一致の数）・人が確かめる行の文・載っていない選手・紙1本に1行の飛ばした訳
実物の紙を通しで照らす試験は test_mediation_paper.py"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import copy
import datetime
import os
import sys
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import pytest  # noqa: E402
from common.config import mediation_path  # noqa: E402
from data.mediation import Mediation, read  # noqa: E402
from judge import mediation_check as mc  # noqa: E402
from judge.ai.check import AiChecker  # noqa: E402
from judge.ai.parts import _eligible, machine_seiri  # noqa: E402
from watch import check_text, mediation_log  # noqa: E402

HEAD = 'kplacecd\tksdate\tkedate\tkdays\tsserino\tscode\takcode\takname\n'
CODES = {'佐世保': '85', '松山': '75'}  # 開催場マスタの場コード（data/venues.py の codes と同じ形）


def tsv(tmp: 'Path', lines: 'list[str]', head: str = HEAD, name: str = 'あっせん_DB書き出し.tsv') -> str:
    """書き出しのファイルを作り、場所を返す（mariadb --batch と同じく見出し1行・タブ区切り）"""
    p = tmp / name
    p.write_text(head + ''.join(x + '\n' for x in lines), encoding='utf-8')
    return str(p)


BASIC = [
    '85\t2026/10/02\t2026/10/04\t3\t020\t013479\t100\t正あっせん',
    '85\t2026/10/02\t2026/10/04\t3\t034\t014172\t100\t正あっせん',
    '85\t2026/10/02\t2026/10/04\t3\t\t015023\t420\t補充(2日目から)',
    '85\t2026/10/02\t2026/10/04\t3\t999\t015777\t500\t配分欠場',
    '75\t2026/10/05\t2026/10/07\t3\t006\t015106\t100\t正あっせん',
]


def row(**kw: 'Any') -> 'dict[str, Any]':
    """照合の後半3まで済んだ選手の行（佐世保 10/2 の紙・確定）。kw で書き替える"""
    r = dict(元ファイル='_2026_10_01_09_18_12_212284.pdf', ページ='p01', 場='佐世保', 日付='10/2', R='1', 車番='1', 登録番号='13479', 整理番号='20')
    r.update(判定='確定', 入力に使う番号='整理番号', 理由='', 整理番号照合='あっせん表なし', 整理番号の注意='')
    r.update(kw)
    return r


class Rec:
    """記録の部品（watch/base/log.py の Recorder）の身代わり：書いた文と区分・出来事を覚える"""

    def __init__(self) -> None:
        self.lines: list[tuple[str, str, str]] = []

    def log(self, msg: object, 区分: str = '正常', **kw: 'Any') -> None:
        self.lines.append((区分, kw.get('ev', ''), str(msg)))


def test_read_columns_dates_kinds(tmp_path: 'Path') -> None:
    """照らすのは正あっせんで整理番号のある選手だけ。頭の0を外す。日付の崩れた行は数えて読まない。区分の名前を覚える。列が足りなければ ValueError"""
    p = tsv(tmp_path, BASIC + ['85\t204/10/10\t2026/10/04\t3\t001\t011111\t100\t正あっせん', '85\t2026/10/02\t2026/10/04\t3\t999\t012222\t100\t正あっせん'])
    table, spans, others, n = read(p)
    k = ('85', '2026/10/02')
    assert table[k] == {13479: '20', 14172: '34'} and table[('75', '2026/10/05')] == {15106: '6'}
    assert others[k] == {15023: '補充(2日目から)', 15777: '配分欠場', 12222: '正あっせん（整理番号が空）'}
    assert n == dict(行=7, 照らす行=3, 開催=2, 日付の崩れ=1, 整理番号が2つ=0)
    assert spans['85'] == [(datetime.date(2026, 10, 2), datetime.date(2026, 10, 4), k)]
    bad = tsv(tmp_path, ['85\t2026/10/02'], head='kplacecd\tksdate\n', name='列不足.tsv')
    with pytest.raises(ValueError, match='列が足りない: kedate,sserino,scode,akcode'):
        read(bad)


def test_read_year_zero_row_is_broken_date(tmp_path: 'Path') -> None:
    """年が0000の日付の行が1行あっても、表全体は読めて、その行だけ「日付の崩れ」に数えて読まない（2026-10-24 前は datetime.date が ValueError を出し、表全体が読めない扱いになった）"""
    p = tsv(tmp_path, BASIC + ['85\t0000/01/01\t2026/10/04\t3\t001\t011111\t100\t正あっせん', '85\t2026/10/02\t0000/12/31\t3\t002\t011112\t100\t正あっせん'])
    table, _, _, n = read(p)
    assert table[('85', '2026/10/02')] == {13479: '20', 14172: '34'}
    assert n['日付の崩れ'] == 2 and n['行'] == 7
    med = Mediation(p)
    assert med.ok() and med.error == ''


def test_read_without_kind_column_and_twice(tmp_path: 'Path') -> None:
    """区分の名前の列が無い書き出しでも読める（区分の番号で書く）。同じ開催で同じ選手に違う整理番号が2つあれば、その選手は照らさない"""
    head = 'kplacecd\tksdate\tkedate\tsserino\tscode\takcode\n'
    p = tsv(tmp_path, ['85\t2026/10/02\t2026/10/04\t020\t013479\t100', '85\t2026/10/02\t2026/10/04\t021\t013479\t100', '85\t2026/10/02\t2026/10/04\t\t015023\t420'], head=head)
    table, _, others, n = read(p)
    assert table[('85', '2026/10/02')] == {} and others[('85', '2026/10/02')] == {13479: '整理番号が2つ', 15023: '区分420'}
    assert n['整理番号が2つ'] == 1


def test_kaisai_same_day_day_before_and_two(tmp_path: 'Path') -> None:
    """紙の日付を含む開催を引く。前の日に届く紙（翌日が初日）も引ける。2つの開催に当たれば決めない"""
    m = Mediation(tsv(tmp_path, BASIC + ['85\t2026/10/05\t2026/10/07\t3\t001\t011111\t100\t正あっせん']))
    assert m.kaisai('85', datetime.date(2026, 10, 3)) == ('85', '2026/10/02')
    assert m.kaisai('85', datetime.date(2026, 10, 1)) == ('85', '2026/10/02')  # 前日の紙
    assert m.kaisai('85', datetime.date(2026, 10, 4)) is None  # 10/4 と 翌日 10/5 で2つの開催に当たる
    assert m.kaisai('85', datetime.date(2026, 9, 29)) is None and m.kaisai('11', datetime.date(2026, 10, 3)) is None


def test_mediation_missing_broken_reload(tmp_path: 'Path') -> None:
    """無い・読めないときは空の表で照らさない。壊れたファイルは更新時刻が変わるまで読み直さない。置き換われば読み直す"""
    assert Mediation(str(tmp_path / '無い.tsv')).error == 'ファイルが無い'
    p = tmp_path / 'あっせん_DB書き出し.tsv'
    p.write_bytes(b'\xff\xfe\x00broken')
    m = Mediation(str(p))
    assert not m.ok() and m.error.startswith('UnicodeDecodeError') and not m.changed()
    tsv(tmp_path, BASIC)
    os.utime(p, (m.tried + 10, m.tried + 10))
    assert m.changed() and m.reload() and m.ok() and not m.changed() and m.error == ''


def test_empty_export_is_zero_riders(tmp_path: 'Path') -> None:
    """0行の書き出し（mariadb は見出しも書かない＝0バイト）は、列が足りないのではなく照らす選手が0人の表。起動の記録は「照らす選手…が0人」と注意で出す"""
    p = tmp_path / 'あっせん_DB書き出し.tsv'
    p.write_bytes(b'')
    m = Mediation(str(p))
    assert not m.ok() and m.error == '' and m.counts['行'] == 0
    rec = Rec()
    mediation_log.loaded(rec, m)  # pyright: ignore[reportArgumentType]  身代わり
    assert rec.lines[0][0] == '注意' and '照らす選手（正あっせんで整理番号のある選手）が0人' in rec.lines[0][2]


def test_setting_path_default_and_given() -> None:
    """置き場は設定.json の「あっせん_置き場のファイル」、書かなければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv"""
    assert mediation_path('', '/a/名簿/名簿.csv') == '/a/名簿/あっせん_DB書き出し.tsv'
    assert mediation_path('/b/x.tsv', '/a/名簿/名簿.csv') == '/b/x.tsv'


def test_match_and_mismatch(tmp_path: 'Path') -> None:
    """合う行は判定も番号も変えず欄だけ「DBのあっせん表と一致」。合わない行は要確認に下げ、理由を足す（「整理番号」で始めず AI に送らない）"""
    m = Mediation(tsv(tmp_path, BASIC))
    ok, ng = row(), row(車番='2', 登録番号='14172', 整理番号='43')
    info = mc.run([ok, ng], m, CODES)
    assert (ok['判定'], ok['整理番号'], ok['整理番号照合'], ok['_md']) == ('確定', '20', 'DBのあっせん表と一致', '20')
    assert (ng['判定'], ng['入力に使う番号'], ng['理由']) == ('要確認', '', 'あっせんの表と整理番号が違う（読み43・表では34）')
    assert ng['整理番号照合'] == 'DBのあっせん表と違う(表では34。整理番号の読み違いか選手変更)' and not _eligible(ng)
    assert info[(ok['元ファイル'], 'p01')] | dict(載っていない=[]) == dict(場='佐世保', 日付='10/2', 照らした=2, 一致=1, 違う=1, 別の読み=0, 照らせない=0, 訳='', 載っていない=[])


def test_added_rider_is_checked(tmp_path: 'Path') -> None:
    """正追加（110）も照らす（2026-11-02）。2回とも同じ読み違いなら人へ回す。合えば判定を変えない。番号が空の正追加と、予備を正に変更（130）は今までどおり照らさない"""
    lines = BASIC + [
        '85\t2026/10/02\t2026/10/04\t3\t019\t013074\t110\t正追加',
        '85\t2026/10/02\t2026/10/04\t3\t\t015125\t110\t正追加',
        '85\t2026/10/02\t2026/10/04\t3\t087\t015195\t130\t予備を正に変更',
    ]
    med = Mediation(tsv(tmp_path, lines))
    bad = row(登録番号='13074', 整理番号='10')
    good = row(登録番号='13074', 整理番号='19', 車番='2')
    empty = row(登録番号='15125', 整理番号='20', 車番='3')
    kept = row(登録番号='15195', 整理番号='88', 車番='4')
    mc.run([bad, good, empty, kept], med, CODES)
    assert bad['判定'] == '要確認' and bad['入力に使う番号'] == '' and '読み10・表では19' in bad['理由']
    assert good['判定'] == '確定' and good['整理番号照合'] == mc.COL_OK
    assert empty['判定'] == '確定' and empty['整理番号照合'] == mc.COL_KIND.format(k='正追加（整理番号が空）')
    assert kept['判定'] == '確定' and kept['整理番号照合'] == mc.COL_KIND.format(k='予備を正に変更')


def test_alt_reading_stays_for_ai(tmp_path: 'Path') -> None:
    """読みは表と違うが、欄だけの読み直しが表と同じ要確認の行は、今の AI の確かめの道に残す。AI は表の番号のときだけ確定にする"""
    m = Mediation(tsv(tmp_path, BASIC))
    r = row(整理番号='29', 判定='要確認', 入力に使う番号='', 理由='整理番号が怪しい（整理番号の2回の読みが違う(29/20);整理番号の枠の読み直し(20)）')
    r['整理番号の注意'] = '整理番号の2回の読みが違う(29/20);整理番号の枠の読み直し(20)'
    assert machine_seiri(r) == {'29', '20'}  # 表の無い今の版の候補
    mc.run([r], m, CODES)
    assert r['判定'] == '要確認' and r['理由'].endswith(';整理番号は表では20（機械の別の読みと同じ）') and _eligible(r)
    assert r['整理番号照合'] == 'DBのあっせん表では20(機械の別の読みと同じ)' and machine_seiri(r) == {'20'}
    ai = types.SimpleNamespace(roster=types.SimpleNamespace(names={13479: '佐世保 太郎'}))
    for answer, hit in (('29', []), ('20', [0])):  # AI が紙の読み違いと同じ 29 なら確定にしない。表と同じ 20 なら確定（整理番号を 20 に）
        rr = copy.deepcopy(r)
        assert AiChecker._match_rows(ai, [rr], {0: ('h', b'')}, {'h': {'整理番号': answer, '登録番号': '13479', '姓名': '佐世保 太郎'}}) == hit  # pyright: ignore[reportArgumentType]  身代わり
        assert rr['整理番号'] == ('20' if hit else '29')


def test_skip_keeps_rows_as_now(tmp_path: 'Path') -> None:
    """表が無い・その開催が無い・場や日付が読めないときは、行を1文字も変えない（整理番号の照合だけ飛ばす）"""
    rows = [row(), row(車番='2', 登録番号='14172', 整理番号='43'), row(車番='3', 場='函館', 登録番号='11111', 整理番号='5')]
    for med, why in ((Mediation(str(tmp_path / '無い.tsv')), mc.SKIP_NO_FILE), (Mediation(tsv(tmp_path, BASIC[4:])), mc.SKIP_NO_KAISAI)):
        rs = copy.deepcopy(rows)
        info = mc.run(rs, med, CODES)
        assert rs == rows and info[(rows[0]['元ファイル'], 'p01')]['訳'].startswith(why)
    rs = copy.deepcopy(rows)
    mc.run(rs, Mediation(tsv(tmp_path, BASIC)), CODES)
    assert rs[2] == rows[2]  # 場コードの無い場（函館は CODES に無い）


def test_not_listed_and_kinds(tmp_path: 'Path') -> None:
    """表に無い選手と、表では補充などの選手を分けて書く。判定は今の決まりのまま。今のあっせん表の欄（--assen で照らした行）は書き替えない"""
    m = Mediation(tsv(tmp_path, BASIC))
    a, b, c = row(登録番号='99999'), row(車番='2', 登録番号='15023', 整理番号='34'), row(車番='3', 整理番号='21', 整理番号照合='あっせん表と一致', 判定='確定')
    info = mc.run([a, b, c], m, CODES)[(a['元ファイル'], 'p01')]
    assert a['整理番号照合'] == 'DBのあっせん表に載っていない選手（照らせない）' and a['判定'] == '確定'
    assert b['整理番号照合'] == 'DBのあっせん表では補充(2日目から)（照らせない）' and b['判定'] == '確定'
    assert c['整理番号照合'] == 'あっせん表と一致' and c['判定'] == '要確認'  # 欄は書き替えないが、合わなければ止める
    lines = mediation_log.page_lines(info)
    assert lines[1] == ('正常', '1R 1番車（登録番号99999）：表に載っていない選手なので整理番号を照らせなかった（確定か要確認かは今の決まりのまま）')
    assert lines[2][1].startswith('1R 2番車（登録番号15023）：表では補充(2日目から)の選手（整理番号を照らす正あっせんでない）なので')


def test_date_from_other_page(tmp_path: 'Path') -> None:
    """日付の読めないページは、同じPDF・同じ場のほかのページの日付が1つだけならその日付で引く"""
    m = Mediation(tsv(tmp_path, BASIC))
    a, b = row(), row(ページ='p02', 日付='', 車番='1', 登録番号='14172', 整理番号='34')
    mc.run([a, b], m, CODES)
    assert b['整理番号照合'] == 'DBのあっせん表と一致'


def test_log_start_and_reload(tmp_path: 'Path') -> None:
    """記録の1・2：起動の1行（読めた・無い・読めない）と、入れ替え（読めない知らせは同じファイルで1回）"""
    rec = Rec()
    mediation_log.loaded(rec, Mediation(tsv(tmp_path, BASIC)))  # pyright: ignore[reportArgumentType]  身代わり
    mediation_log.loaded(rec, Mediation(str(tmp_path / '無い.tsv')))  # pyright: ignore[reportArgumentType]  身代わり
    bad = tmp_path / '壊れ.tsv'
    bad.write_text('a\tb\n1\t2\n', encoding='utf-8')
    mediation_log.loaded(rec, Mediation(str(bad)))  # pyright: ignore[reportArgumentType]  身代わり
    (k1, e1, t1), (k2, e2, t2), (k3, e3, t3) = rec.lines
    assert (k1, e1) == ('正常', 'mediation_loaded') and '5行・照らす選手3人・開催2・いちばん新しい開催は 10/5 初日（いちばん古い開催は 10/2 初日）' in t1
    assert (k2, e2) == ('正常', 'mediation_missing') and '整理番号の照合は飛ばして続ける' in t2 and '名簿書き出し_DB側.bat' in t2
    assert (k3, e3) == ('注意', 'mediation_bad') and '列が足りない' in t3 and '対処:' in t3
    m, rec2, seen = Mediation(str(bad)), Rec(), {}
    os.utime(bad, (1000, 1000))  # 置き換わった（が、まだ壊れている）
    for _ in (1, 2):  # 同じ壊れたファイルは1回だけ読み、1回だけ知らせる
        mediation_log.reload_if_changed(rec2, m, seen)  # pyright: ignore[reportArgumentType]  身代わり
    assert [e for _, e, _ in rec2.lines] == ['mediation_reload_fail']
    bad.write_text(HEAD + BASIC[0] + '\n', encoding='utf-8')
    os.utime(bad, (2000, 2000))
    mediation_log.reload_if_changed(rec2, m, seen)  # pyright: ignore[reportArgumentType]  身代わり
    assert rec2.lines[-1][1] == 'mediation_reload' and m.ok()


def test_log_page_and_skip(tmp_path: 'Path') -> None:
    """記録の3・4：ページごとの一致の数と、紙1本に1行の飛ばした訳（場・日付／飛ばした／訳）"""
    m = Mediation(tsv(tmp_path, BASIC))
    rows = [row(車番=str(i), 登録番号=r, 整理番号=s) for i, (r, s) in enumerate([('13479', '20'), ('14172', '34')], 1)]
    info = mc.run(rows, m, CODES)
    assert mediation_log.page_lines(info[(rows[0]['元ファイル'], 'p01')]) == [('正常', '整理番号を表と照らした：2人中2人一致')]
    rows2 = [row(場='松山', 日付='10/12', 登録番号='15106', 整理番号='6'), row(ページ='p02', 場='松山', 日付='10/12', 登録番号='15106', 整理番号='6')]
    rec = Rec()
    mediation_log.skipped(rec, 2, mc.run(rows2, m, CODES))  # pyright: ignore[reportArgumentType]  身代わり
    assert len(rec.lines) == 1 and rec.lines[0][1] == 'mediation_skip'
    assert rec.lines[0][2].startswith('松山・10/12（p01・p02）／整理番号の照合を飛ばした（ほかの確かめは今のまま）／その開催の表がまだ取り込まれていない（表の最新は ')
    assert rec.lines[0][2].endswith('に取り込んだ分で、いちばん新しい開催は 10/5 初日）')


def test_log_check_row_text(tmp_path: 'Path') -> None:
    """記録の5：合わない行・機械の別の読みが表と同じ行の、人が確かめる行の文（今の文と同じ形で、紙の整理番号の欄を見ると書く）"""
    m = Mediation(tsv(tmp_path, BASIC))
    ng = row(車番='2', 登録番号='14172', 整理番号='43', 選手名='佐世保 次郎')
    alt = row(整理番号='29', 判定='要確認', 理由='整理番号が怪しい（整理番号の枠の読み直し(20)）', 整理番号の注意='整理番号の枠の読み直し(20)', 選手名='佐世保 太郎')
    mc.run([ng, alt], m, CODES)
    t1, t2 = check_text.row_text(ng, [ng, alt]), check_text.row_text(alt, [ng, alt])
    assert t1.endswith('：整理番号43が、表のこの選手の整理番号34と合わない（整理番号の読み違いか選手変更）。紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）')
    assert '整理番号を29と読んだが、機械の別の読み（欄だけの読み直しか、桁落ちの疑いの長いほう）は20で、表のこの選手の整理番号20と同じ。紙の整理番号の欄を見る' in t2


def test_log_alt_from_short_digit(tmp_path: 'Path') -> None:
    """機械の別の読みが桁落ちの疑いの長いほうでも、人が確かめる行の文とページごとの記録の文が出どころを言い切らない（2026-10-24 前は「欄だけの読み直し」と書いた）"""
    m = Mediation(tsv(tmp_path, BASIC))
    alt = row(整理番号='2', 判定='要確認', 理由='整理番号が怪しい（桁落ちの疑い(2/20)）', 整理番号の注意='桁落ちの疑い(2/20)', 選手名='佐世保 太郎')
    info = mc.run([alt], m, CODES)[(alt['元ファイル'], 'p01')]
    assert alt['整理番号照合'] == 'DBのあっせん表では20(機械の別の読みと同じ)'
    assert '整理番号を2と読んだが、機械の別の読み（欄だけの読み直しか、桁落ちの疑いの長いほう）は20で、表のこの選手の整理番号20と同じ。' in check_text.row_text(alt, [alt])
    assert '・1人は読みが表と違うが機械の別の読みが表と同じ（AIの答えが表の番号なら確定）' in mediation_log.page_lines(info)[0][1]


def test_days_same_as_before() -> None:
    """月の日数を calendar で数えるようにしても、開催の日付（day_of）と紙の日付（paper_day）は前の月の日数の表と同じ日を返す（2026-10-24 うるう年・月の終わり・月が0や13）"""
    from data.mediation import day_of, real_day

    def old(y: int, mo: int, d: int) -> 'datetime.date | None':
        """直す前に day_of と paper_day に書いてあった月の日数の表"""
        ok = 1 <= mo <= 12 and 1 <= d <= [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1]
        return datetime.date(y, mo, d) if ok else None

    for y in (1900, 1999, 2000, 2024, 2025, 2026, 2027, 2028, 2100):
        for mo in range(0, 14):
            for d in range(0, 33):
                assert real_day(y, mo, d) == old(y, mo, d), (y, mo, d)
                assert day_of(f'{y:04d}/{mo:02d}/{d:02d}') == old(y, mo, d), (y, mo, d)
    today = datetime.date(2026, 10, 24)
    assert mc.paper_day('2/29', today) is None  # 前後1年（2025〜2027）にうるう年が無い
    assert mc.paper_day('2/29', datetime.date(2027, 10, 24)) == datetime.date(2028, 2, 29)  # 前後1年の中のうるう年
    assert mc.paper_day('12/31', datetime.date(2027, 1, 1)) == datetime.date(2026, 12, 31)  # 年をまたぐ紙
    assert mc.paper_day('2/30', today) is None and mc.paper_day('13/1', today) is None
