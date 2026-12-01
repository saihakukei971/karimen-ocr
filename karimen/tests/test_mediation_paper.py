"""整理番号のマスタ（あっせんの表）の照らしを、固定した試験のデータの実物の紙（佐世保 10/1 9:18 の7車立て・2ページ）で、照合の入口 Judge.run から通す試験（2026-10-22）。
・表が無いとき・その開催が表に無いとき：結果の CSV と行の場所の控え（.rows.json）が、表を持たない照合と1バイトも同じ
・紙の読みと同じ番号の表：判定・番号は1つも変わらず、欄だけ「DBのあっせん表と一致」。ページの数は1ページ目で「7人中7人一致」
・1人だけ表の番号が違う表：その1人だけ要確認に下げ、ほかの6人は前のまま
・前の日に届く紙（紙の日付の翌日が開催の初日）でも引ける
直す前の版 0f01e8b では data/mediation.py が無く、読み込みから落ちる"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from typing import Any

import csv
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from test_car_column import SASEBO  # noqa: E402  固定データの佐世保の紙（同じ物を使う）
from common.config import Settings  # noqa: E402
from common.job import PdfJob  # noqa: E402
from data.mediation import Mediation  # noqa: E402
from judge import result  # noqa: E402

HEAD = 'kplacecd\tksdate\tkedate\tkdays\tsserino\tscode\takcode\takname\n'


@pytest.fixture(scope='module')
def judge() -> 'Any':
    """照合の入口（名簿・開催場マスタは固定した写し、読み直しの部品は本物。表は持たない）。立ち上げは重いので1回だけ"""
    if not os.path.exists(SASEBO):
        pytest.skip('固定した試験のデータが無い')
    testcfg.set_env()
    return result.build(Settings.from_env())


def run(judge: 'Any', tmp: 'Path', name: str, med: 'Mediation | None') -> 'tuple[list[dict[str, str]], bytes, bytes, Any]':
    """佐世保の紙のフォルダを写して照合し、(結果の行, CSV のバイト, .rows.json のバイト, 照合の入口) を返す。med が None なら表を持たない照合"""
    d = tmp / name
    d.mkdir()
    testcfg.stage_pages(os.path.dirname(SASEBO), str(d))
    j = result.Judge(judge.roster, judge.venues, judge.reader, med)
    out = str(d / 'result.csv')
    j.run([str(d)], out, '', True, PdfJob())
    with open(out, encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    return rows, open(out, 'rb').read(), open(out + '.rows.json', 'rb').read(), j


def master(tmp: 'Path', rows: 'list[dict[str, str]]', start: str, change: str = '') -> Mediation:
    """紙の読みの整理番号で表を作る（佐世保＝場コード85。開催は start から3日）。change の登録番号の選手だけ、表の番号を1つずらす"""
    p = tmp / f'表_{start.replace("/", "")}_{change or "同じ"}.tsv'
    y, m, d = start.split('/')
    end = f'{y}/{m}/{int(d) + 2:02d}'
    lines = [
        f"85\t{start}\t{end}\t3\t{int(r['整理番号']) + (1 if r['登録番号'] == change else 0):03d}\t{int(r['登録番号']):06d}\t100\t正あっせん" for r in rows if r.get('車番') and r['整理番号'].isdigit()
    ]
    p.write_text(HEAD + ''.join(x + '\n' for x in lines), encoding='utf-8')
    return Mediation(str(p))


def test_no_table_and_no_kaisai_same_bytes(judge: 'Any', tmp_path: 'Path') -> None:
    """表が無い・その開催が無いときは、結果の CSV と .rows.json が表を持たない照合と1バイトも同じ"""
    rows, c0, j0, _ = run(judge, tmp_path, 'なし', None)
    assert len([r for r in rows if r.get('車番')]) == 14 and rows[0]['日付'] == '10/2'  # 2ページ（1R・6R）×7人
    _, c1, j1, _ = run(judge, tmp_path, '無いファイル', Mediation(str(tmp_path / '無い.tsv')))
    _, c2, j2, _ = run(judge, tmp_path, '開催なし', master(tmp_path, rows, '2026/08/02'))
    assert (c1, j1) == (c0, j0) and (c2, j2) == (c0, j0)


def test_same_numbers_change_nothing_but_column(judge: 'Any', tmp_path: 'Path') -> None:
    """紙の読みと同じ番号の表なら、判定・番号は1つも変わらず、欄だけ「DBのあっせん表と一致」。ページは「7人中7人一致」。前の日に届く紙（翌日が初日）でも同じ"""
    rows, *_ = run(judge, tmp_path, 'なし', None)
    for start in ('2026/10/02', '2026/10/03'):
        got, _, js, j = run(judge, tmp_path, f'同じ_{start[-2:]}', master(tmp_path, rows, start))
        assert [(r['判定'], r['整理番号'], r['登録番号'], r['理由']) for r in got] == [(r['判定'], r['整理番号'], r['登録番号'], r['理由']) for r in rows]
        assert all(r['整理番号照合'] == 'DBのあっせん表と一致' for r in got if r.get('車番'))
        info = next(iter(j.mediation_pages.values()))
        assert (info['照らした'], info['一致'], info['違う']) == (7, 7, 0) and b'"md": ' in js


def test_one_wrong_number_stops_only_that_row(judge: 'Any', tmp_path: 'Path') -> None:
    """1人だけ表の番号が違えば、その1人だけ要確認（理由付き）に下げ、ほかの6人は前のまま"""
    rows, *_ = run(judge, tmp_path, 'なし', None)
    target = next(r for r in rows if r.get('車番') == '3')
    got, *_ = run(judge, tmp_path, 'ひとり違う', master(tmp_path, rows, '2026/10/02', target['登録番号']))
    for a, b in zip(rows, got):
        if a['登録番号'] == target['登録番号']:
            assert b['判定'] == '要確認' and b['入力に使う番号'] == '' and f"あっせんの表と整理番号が違う（読み{a['整理番号']}・表では{int(a['整理番号']) + 1}）" in b['理由']
        else:
            assert (b['判定'], b['整理番号'], b['理由']) == (a['判定'], a['整理番号'], a['理由'])
