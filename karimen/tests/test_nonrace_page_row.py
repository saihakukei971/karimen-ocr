"""登録番号が見つからないページに「人が紙を見て打つ」の行を置くかの試験（2026-10-21 同じPDFに選手の行があるだけで、
売上・手書きのメモ・欠場の知らせのページにも行を置いていた：取手 10/20 16:08 の2ページ目・小田原 10/20 13:09 の3ページ目など4ページ）。
固定した試験のデータの実物の紙（佐世保 10/1 9:18 の7車立て）を照合の1〜4段目で読み、同じPDFの別のページを「ページごと読めなかった」として判定（verdict）にかける。
・名簿の番号が0〜1個のページ：同じPDFに選手の行があっても、行を置かない
・名簿の番号が2つ以上のページ：今までどおり「このページの選手を読み取れない（人が紙を見て打つ）」の行を1行置く
・選手の行の判定は、読めないページがあっても変わらない"""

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

UNREAD = 'このページの選手を読み取れない（人が紙を見て打つ）'  # judge/verdict.py がページごと読めなかったページに置く行の理由


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物）。立ち上げは重いので1回だけ"""
    if not os.path.exists(SASEBO):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()
    return result.build(Settings.from_env())


def judged(judge: 'Any', tmp: 'Path', nroster: int) -> 'list[dict[str, Any]]':
    """佐世保の紙を4段目まで読み、同じPDFの p09 を名簿の番号が nroster 個の「ページごと読めなかった」ページとして足して判定する。判定後の行を返す"""
    pc = read_page(judge, SASEBO, tmp)
    page_missing.run(pc)
    rows = pc.P
    unread = [dict(元ファイル=rows[0]['元ファイル'], ページ='p09', 名簿の番号の数=nroster)]
    verdict.run(rows, unread, {}, judge.matcher.roster, CountBand(), PdfJob())  # pyright: ignore[reportArgumentType]  名前の欄の読み直しの部品の身代わりを渡す
    return rows


@pytest.mark.parametrize('nroster', [0, 1])
def test_no_row_for_page_without_roster_numbers(judge: 'Any', tmp_path: 'Path', nroster: int) -> None:
    """名簿の番号が0〜1個のページは、同じPDFに選手の行があっても、人が打つ行を置かない"""
    rows = judged(judge, tmp_path, nroster)
    assert [r for r in rows if r['ページ'] == 'p09'] == []
    assert not any(r.get('理由') == UNREAD for r in rows)


def test_row_for_page_with_roster_numbers(judge: 'Any', tmp_path: 'Path') -> None:
    """名簿の番号が2つ以上のページは、今までどおり人が打つ行を1行置く"""
    rows = judged(judge, tmp_path, 2)
    p9 = [r for r in rows if r['ページ'] == 'p09']
    assert len(p9) == 1
    assert p9[0]['理由'] == UNREAD and p9[0]['判定'] == '要確認'


def test_player_rows_unchanged_by_unread_page(judge: 'Any', tmp_path: 'Path') -> None:
    """読めないページの有る無しで、選手の行の判定・番号は変わらない"""

    def key(rows: 'list[dict[str, Any]]') -> 'list[tuple[str, ...]]':
        return [(r['車番'], r['整理番号'], r['登録番号'], r['判定']) for r in rows if r.get('車番')]

    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    with_page = judged(judge, tmp_path / 'a', 0)
    pc = read_page(judge, SASEBO, tmp_path / 'b')
    page_missing.run(pc)
    verdict.run(pc.P, [], {}, judge.matcher.roster, CountBand(), PdfJob())  # pyright: ignore[reportArgumentType]  名前の欄の読み直しの部品の身代わりを渡す
    assert key(with_page) == key(pc.P) and len(key(pc.P)) == 7


@pytest.mark.parametrize('title, mark', [('あっせん变更状況(取消日順)', 'せん变更状況'), ('コせん変更状況(取消日順)', 'せん変更状況'), ('売上の速報', '')])
def test_skipped_page_gets_nonrace_mark(judge: 'Any', tmp_path: 'Path', title: str, mark: str) -> None:
    """目印が無く1段目で飛ばすページにも、出走表ではない紙の題の字があれば、読み取れなかった行の控えに印を付ける（2026-10-29 熊本 10/29 16:03 p13・
    久留米 10/26 12:02 p16 のあっせん変更状況で「人が打つ」の1行が外れずに残っていた）。題の字が無ければ今までどおり印を付けない"""
    import json

    import numpy as np

    d = tmp_path / 'k__917f8cc1'
    d.mkdir()
    img = str(d / 'p13_rot.png')
    items = [dict(box=[[100, 100], [900, 100], [900, 160], [100, 160]], txt=title, score=0.99), dict(box=[[100, 300], [400, 300], [400, 340], [100, 340]], txt='14735', score=0.99)]
    (d / 'p13.json').write_text(json.dumps(dict(pdf=str(d) + '.pdf', page='p13', img=img, shape=[2000, 1400, 3], items=items)), encoding='utf-8')
    job = PdfJob()
    job.images[img] = np.full((2000, 1400), 255, dtype=np.uint8)  # 向きをそろえた画像の身代わり（白い紙）
    rows: 'list[dict[str, Any]]' = []
    unread: 'list[dict[str, Any]]' = []
    judge.matcher.run(job, [str(d)], '', rows, unread, True)
    assert rows == [] and len(unread) == 1  # 目印が無いので「読み取れなかった」の控えが1つ
    assert unread[0].get('_nonrace', '') == mark


@pytest.mark.parametrize('flipped, mark', [('あっせん変更状況(取消日順)', 'せん変更状況'), ('', '')])
def test_upside_down_page_title_reread(judge: 'Any', tmp_path: 'Path', monkeypatch: 'Any', flipped: str, mark: str) -> None:
    """名簿の番号が2つ以上あり題の字の無い目印なしのページは、180度回した上の帯を読み直して題の字を探し、あれば印を付ける（2026-10-29 久留米 10/26 12:02 p17：
    あっせん変更状況を逆さに読み、字が数字だけで「人が打つ」の1行が残った）。読み直しで題の字が無ければ今までどおり印を付けない"""
    import json

    import numpy as np

    ids = [str(k) for k in list(judge.matcher.roster.active)[:2]]  # 名簿にいる登録番号を2つ（人が打つ行になるページの形）
    d = tmp_path / 'k__ae614b87'
    d.mkdir()
    img = str(d / 'p17_rot.png')
    items = [dict(box=[[100 + 600 * k, 300], [400 + 600 * k, 300], [400 + 600 * k, 340], [100 + 600 * k, 340]], txt=n, score=0.99) for k, n in enumerate(ids)]
    (d / 'p17.json').write_text(json.dumps(dict(pdf=str(d) + '.pdf', page='p17', img=img, shape=[2000, 1400, 3], items=items)), encoding='utf-8')
    job = PdfJob()
    job.images[img] = np.full((2000, 1400), 255, dtype=np.uint8)
    got = [dict(box=[[100, 100], [900, 100], [900, 160], [100, 160]], txt=flipped, score=0.9, n=flipped)] if flipped else []
    monkeypatch.setattr(judge.matcher.reader, 'reocr', lambda *a, **k: got)  # 回した上の帯の読み直しの身代わり
    rows: 'list[dict[str, Any]]' = []
    unread: 'list[dict[str, Any]]' = []
    judge.matcher.run(job, [str(d)], '', rows, unread, True)
    assert rows == [] and len(unread) == 1 and unread[0]['名簿の番号の数'] == 2
    assert unread[0].get('_nonrace', '') == mark
