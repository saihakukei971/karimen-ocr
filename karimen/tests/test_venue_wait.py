"""場名が読めないページを、R番号の確かめ待ちと同じく最後のページまで「確かめ待ち」にする試験（2026-10-20 高知 16:31着の1ページ目・6R：
場名が読めず7人を「人が確かめる」と記録に出し、31秒後に場名が決まって7人確定したのに、記録に場名を決めた行が無かった）。
・途中のページ：確かめ待ちと書き、人が確かめる行は出さない
・後ろのページで場名が決まった：何を何に決めたかを1行書く
・最後まで決まらない：今までどおり人が確かめる（場名が読めない）の行を出し、確定は1人も増えない
部品は記録の身代わりと、場名を補う本物の関数（judge/file_race.py）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from test_watch_checks import Said  # noqa: E402
from judge import file_race  # noqa: E402
from watch import check_text, page_log  # noqa: E402

F = '_2026_10_20_16_31_00_212284.pdf'


def page(name: str, place: str, fax: str, ok: bool = False) -> 'list[dict[str, Any]]':
    """7人のページの行（場名が読めないページは place を空にする）"""
    return [
        dict(元ファイル=F, ページ=name, 車番=str(k), 場=place, R='6', 送り元FAX=fax, 選手名='山崎 航', 整理番号=str(k), 登録番号='15000', 判定='確定' if ok else '要確認', 理由='', R番号の決め方='')
        for k in range(1, 8)
    ]


def read_page(rec: Said, rows: 'list[dict[str, Any]]', name: str, k: int, N: int, seen: 'dict[str, Any]', tmp: 'Path') -> None:
    """場名を補う関数を通し、ページを読んだ時の記録を出す（照合の後・記録の前の順）"""
    file_race._fill_place(rows)
    for r in rows:
        r['判定'] = '要確認' if r['理由'] else '確定'
    page_log.page_report(rec, k, N, name, rows, str(tmp), 1.0, None, seen)  # type: ignore[arg-type]


def test_unread_place_is_waiting_not_human_check(tmp_path: 'Path') -> None:
    """1ページ目の場名が読めない（まだ後ろのページがある）：「確かめ待ち7人・人が確かめる0人」で、区分は正常、人が確かめる行は出さない"""
    rec, seen = Said(), {}
    rows = page('p01', '', 'A')  # 1ページ目を読んだ時点では、ほかのページはまだ無い
    read_page(rec, rows, 'p01', 1, 2, seen, tmp_path)
    msg, kubun, _, kw = rec.one('page')
    assert msg.startswith('場名なし 6R 7人 → 確定0人・確かめ待ち7人（場名を同じ送り元の後ろのページで決める。PDFを読み終えたら決まる）・人が確かめる0人')
    assert kubun == '正常' and kw['wait'] == 7 and kw['check'] == 7
    assert 'row_check' not in rec.evs() and seen['p01']['place'] == '' and len(seen['p01']['waited']) == 7
    assert all(check_text.waiting(r) for r in rows[:7]) and rows[0]['理由'] == check_text.VENUE_NG


def test_settled_place_is_written(tmp_path: 'Path') -> None:
    """後ろのページで場名が決まって7人確定：「場名を高知、R番号を6Rに決めた（…）→ 7人確定」の1行を出す"""
    rec, seen = Said(), {}
    read_page(rec, page('p01', '', 'A'), 'p01', 1, 2, seen, tmp_path)
    rows = page('p01', '', 'A') + page('p02', '高知', 'A')
    file_race._fill_place(rows)  # 2ページ目まで読んだ照合：同じ送り元の高知で補う
    assert {r['場'] for r in rows} == {'高知'}
    for r in rows:
        r['判定'], r['理由'] = '確定', ''
    page_log.settle_report(rec, 2, 2, rows, seen)  # type: ignore[arg-type]
    msg, kubun, _, _ = rec.one('page_settled')
    assert kubun == '正常' and msg == '16:31着の1ページ目・6R：場名を高知、R番号を6Rに決めた（後ろのページの照合）→ 7人確定'
    assert 'page_check' not in rec.evs()


def test_unsettled_place_goes_to_human(tmp_path: 'Path') -> None:
    """最後のページを読んでも場名が決まらない（送り元が違う）：確定は増えず、「人へ」の1行と、理由「場名が読めない」の人が確かめる行を7行出す"""
    rec, seen = Said(), {}
    read_page(rec, page('p01', '', 'A'), 'p01', 1, 2, seen, tmp_path)
    rec.lines.clear()
    rows = page('p01', '', 'A') + page('p02', '松山', 'B')
    file_race._fill_place(rows)
    for r in rows:
        r['判定'] = '要確認' if r['理由'] else '確定'
    page_log.settle_report(rec, 2, 2, rows, seen)  # type: ignore[arg-type]
    msg, kubun, _, _ = rec.one('page_check')
    assert kubun == '注意' and msg == '16:31着の1ページ目・6R：場名を同じ送り元の後ろのページの照合でも決められなかった → 7人を人へ。紙の見出しの場名を見る'
    checks = [x for x in rec.lines if x[2] == 'row_check']
    assert len(checks) == 7 and all('場名が読めない' in x[0] and x[1] == '注意' for x in checks)
    assert 'page_settled' not in rec.evs() and not any(r['判定'].startswith('確定') for r in rows[:7])


def test_last_page_unread_place_is_human_at_once(tmp_path: 'Path') -> None:
    """PDF の最後のページ（後ろのページが無い）で場名が読めないときは、待たずに今までどおり人が確かめる"""
    rec = Said()
    read_page(rec, page('p01', '', 'A'), 'p01', 1, 1, {}, tmp_path)
    msg, kubun, _, kw = rec.one('page')
    assert '確定0人・人が確かめる7人' in msg and kubun == '注意' and kw['wait'] == 0
    assert rec.evs().count('row_check') == 7


def test_wait_what_text() -> None:
    """待っている物の文：R番号だけなら前からの文のまま、場名だけ・場名とR番号の両方ならそれを書く"""
    r_ = dict(理由='R番号の確認待ち(手がかり1つ)')
    v_ = dict(理由=check_text.VENUE_NG)
    both = dict(理由=f'{check_text.VENUE_NG};R番号の確認待ち(1か2)')
    assert check_text.wait_what([r_]) == 'R番号を前後のページの並び・発走時刻・AIで決める'
    assert check_text.wait_what([v_]) == '場名を同じ送り元の後ろのページで決める'
    assert check_text.wait_what([both, r_]).startswith('場名を同じ送り元の後ろのページで、R番号を')
    assert check_text.waiting(both) and not check_text.waiting(dict(理由=f'{check_text.VENUE_NG};名前が名簿と合わない(33%)'))
