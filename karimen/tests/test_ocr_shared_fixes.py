"""読み取り（ocr）・照合の前半（match）・あっせん表の道具（assen_ocr.py）の直しの試験（2026-10-10）。（1か所にまとめた物・名前を付けた数・向き・あっせん表の道具）
・C3：同じ中身の正規表現・箱の位置の小道具・読み取り部品の設定・Tesseract の待ちの秒・PowerShell の呼び出しを1か所にまとめた
・C5・C6：名前を付けた数と、段ごとに分けた照合の2段目の結果の文が前のまま
・C7：あっせん表の道具の行が0のとき・数の出し方・入口を関数に包んだこと
・Q4：向きをそろえて読むとき、まだ読んでいない箱を全部読む（「2段で読む」道を消した後も既定の動きのまま）
・Q7：あっせん表の道具の手元のDBの取り出し文を設定.json から読み、無ければ理由と対処を出して止める
2026-10-10 足した（コード解説を書いて見つかった直す点）：使っていない引数を外した shape_ok・_content の結果が前のまま・あっせん表の道具の行が0なら終了コード1"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any

import json
import os
import re
import sqlite3
import subprocess
import sys
import types

import cv2
import numpy as np
import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from common import text, config  # noqa: E402
from ocr import pages, engine, orient, header_race  # noqa: E402
from ocr.pdf import image as pdf_image  # noqa: E402
from ocr.reread import reader as reread  # noqa: E402
from match import page_race, page_rows, page_missing, page_loop, page_context  # noqa: E402
import assen_ocr  # noqa: E402
from test_ocr_render_fixes import race_pc  # noqa: E402  照合の2段目のページの入れ物の身代わり（同じ物を使う）

ENV_KEYS = ('OCR_CONF', 'OCR_ROSTER', 'OCR_MASTER', 'OCR_TESS', 'OCR_WINTMP', 'OCR_AIKEY', 'OCR_WORKDB', 'OCR_TESS_TIMEOUT')


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に loguru で出た表示を、細かさ DEBUG から全部集める（集めた物は loguru の記録の dict の一覧）"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def said(got: 'list[Any]', level: str) -> list[str]:
    """集めた表示のうち、細かさ level の本文の一覧"""
    return [r['message'] for r in got if r['level'].name == level]


# ---- C3：1か所にまとめた物 ----


def test_shared_patterns_are_one_object() -> None:
    """目印・級班の正規表現は common/text.py の1つを使い、中身は前の写しと1文字も同じであることを確かめる。
    照合の1段目の目印（番号と期を取り出すかっこ付き）は中身が違うのでまとめていない"""
    assert text.ANCH.pattern == r'\d{5}[\s.,・:;]*\d{2,3}\s*期' and text.CLS.pattern == r'(SS|S\s*[12]|A\s*[123]|L\s*1)'
    assert orient.ANCH is text.ANCH and header_race.ANCH is text.ANCH
    assert page_rows.CLS is text.CLS and page_missing.CLS is text.CLS and not hasattr(page_missing, 'CLS1')
    assert page_loop.ANCH.pattern == r'(\d{5})[\s.,・:;]*(\d{2,3})\s*期'
    for s in ('15106 117期', '15106.117期', '1510 117期', '15106 1期'):  # 当たり外れは同じ（かっこの有無だけが違う）
        assert bool(page_loop.ANCH.search(s)) == bool(text.ANCH.search(s))


def test_assen_uses_shared_helpers() -> None:
    """あっせん表の道具は、文字と箱の位置の小道具と名前の比べ（古い字の表）を common/text.py の物で使うことを確かめる（2026-10-24 古い字の表を1つにまとめた。前は自分の表を持っていた）"""
    for k in ('normalize_text', 'normalize_name', 'box_center_y', 'box_left', 'box_right', 'box_height'):
        assert getattr(assen_ocr, k) is getattr(text, k)
    assert assen_ocr.normalize_name('髙 橋') == '高橋' and assen_ocr.normalize_name('槇') == '槙'  # 槇は前は照合の表だけにあった
    assert assen_ocr.render is pages.render
    src = open(os.path.join(HERE, 'assen_ocr.py'), encoding='utf-8').read()
    assert 'powershell.exe' not in src and 'wslpath' not in src and 'RapidOCR(\n' not in src and 'nvis_' not in src


def test_winpath_names_are_separate() -> None:
    """wslpath を呼ぶ読み取りの小道具は wslpath_to_win という名前で、記録の小道具 winpath（中身が違う）とまぎれないことを確かめる"""
    assert not hasattr(pages, 'winpath') and callable(pages.wslpath_to_win)
    assert not hasattr(assen_ocr, 'winpath')


def test_engine_settings_in_one_place() -> None:
    """あっせん表の道具の読み取り部品の設定は ocr/engine.py の assen にあり、値は前と同じ。Tesseract の待ちの既定の秒は common/config.py の1か所"""
    assert engine.assen() == {
        "Global.use_cls": False,
        "Global.max_side_len": 7000,
        "Global.log_level": "warning",
        "Global.text_score": 0.3,
        "EngineConfig.onnxruntime.intra_op_num_threads": 6,
        "Det.limit_type": "max",
        "Det.limit_side_len": 4000,
        "Det.box_thresh": 0.4,
        "Det.unclip_ratio": 1.6,
    }
    assert engine.assen() is not engine.assen()  # 呼ぶたびに新しい入れ物
    assert reread.TESS_TIMEOUT is config.TESS_TIMEOUT and reread.TessReader('x').timeout == 10.0


# ---- C5・C6：名前を付けた数と、分けた照合の2段目 ----


def test_named_numbers_keep_values() -> None:
    """名前を付けた数の値が前のままで、直接取り出した画像をそろえる大きさも前と同じであることを確かめる"""
    assert pdf_image.RENDER_WIDTH == 4000 and pdf_image.LANDSCAPE_RATIO == 1.4142 and pdf_image.CCITT_COLUMNS == 1728
    assert pdf_image.scaled(np.zeros((300, 200), np.uint8)).shape == (6000, 4000)
    assert pdf_image.scaled(np.zeros((200, 300), np.uint8)).shape == (int(round(200 * 5657 / 300)), 5657)
    assert text.RACE_MAX == 12 and page_rows.SEIRI_MAX == 200 and (page_race.RIDERS_MIN, page_race.RIDERS_MAX) == (5, 9)
    assert page_context.ROSTER_COUNT_UNKNOWN == 99 and reread.TESS_THREADS == 8 and header_race.SECOND_H == 64
    assert (orient.SAMPLE_BOXES, orient.MIN_ANCHORS, orient.SURE_ANCHORS, orient.WIDE_RATIO, orient.WIDE_SHARE) == (24, 2, 3, 1.5, 0.7)


def test_race_flags_text_unchanged() -> None:
    """分けた照合の2段目の最後の段（日付・ページの要確認の理由）が、前と同じ文を出すことを確かめる（選手数の外れ・R番号が読めない）"""
    pc = race_pc()
    page_race._date_and_flags(pc, '10月3日 第2日', ['場名とFAXの送り元の場が食い違う(松山/高知)'])
    assert pc.race_flags == ['場名とFAXの送り元の場が食い違う(松山/高知)', 'R番号が読めない', '選手数4が5〜9の外']
    assert (pc.date, pc.dayno, pc.stime) == ('10/3', '2', None)


# ---- Q4：向きをそろえて読むとき、残りの箱を全部読む ----


class FakeEngine:
    """ページ全体を読む部品の身代わり。箱は30個（横長）。切り抜きは箱の番号を入れた1画素の画像で、読むと番号ごとの文字を返す"""

    def __init__(self) -> None:
        """30個の箱と、読んだ回数（読んだ箱の番号の一覧）を用意する"""
        self.boxes = np.array([[[10, 10 + 30 * k], [110 + k, 10 + 30 * k], [110 + k, 30 + 30 * k], [10, 30 + 30 * k]] for k in range(30)], dtype=np.float32)
        self.read: list[int] = []

    def text_det(self, im: Any) -> types.SimpleNamespace:
        """場所探し：いつも30個の箱を返す"""
        return types.SimpleNamespace(boxes=self.boxes.copy())

    def crop_text_regions(self, im: Any, boxes: Any) -> list[Any]:
        """切り抜き：箱の番号を入れた1画素の画像"""
        return [np.full((1, 1), k, np.uint8) for k in range(len(boxes))]

    def recognize_txt(self, crops: list[Any]) -> types.SimpleNamespace:
        """文字読み：番号26〜29（いちばん横長の4つ）は目印「151kk 117期」、それ以外は「字k」"""
        ks = [int(c[0, 0]) for c in crops]
        self.read += ks
        return types.SimpleNamespace(txts=[f'151{k} 117期' if k >= 26 else f'字{k}' for k in ks], scores=[0.9] * len(ks))


def test_orient_reads_every_box_by_default() -> None:
    """「2段で読む」道を消した後も、見本の24箱のあと残りの6箱を読み、30箱全部の文字を返すことを確かめる（消した道の名前も残っていない）"""
    assert not hasattr(orient, 'SELECT') and not hasattr(orient, '_zones')
    assert 'OCR_SELECT' not in re.sub(r'#.*', '', open(os.path.join(HERE, 'ocr', 'orient.py'), encoding='utf-8').read())
    fe = FakeEngine()
    pe = types.SimpleNamespace(get=lambda: fe, det_side=orient.DET_SIDE)
    r = orient._try(pe, np.full((1000, 400, 3), 255, np.uint8), set())  # pyright: ignore[reportArgumentType]  部品の身代わりを渡す
    assert r is not None
    flipped, its, n, s = r
    assert flipped is False and its is not None and len(its) == 30 and n == 4 and s == 4
    assert sorted(set(fe.read)) == list(range(30)) and sorted(fe.read[-6:]) == list(range(6))  # 見本に入らなかった6箱を最後にまとめて読んだ
    assert [i['txt'] for i in its][:2] == ['字0', '字1'] and its[29]['txt'] == '15129 117期'


# ---- 使っていない引数を外した（結果は前のまま） ----


def _shape_ok_before(f: 'dict[str, Any]', h: float, xa: int, xb: int, rbot: float) -> bool:
    """外す前の shape_ok の式（切り抜きの上下 ya・yb は式に出てこない）を写した物"""
    H = f['y1'] - f['y0']
    return f['y0'] > 2 and abs(f['y1'] - rbot) <= 0.45 * h and 2.0 * h <= H <= 4.4 * h and (xb - xa) - f['x1'] <= 1.8 * h and f['minw'] >= 0.35 * h and 1 <= f['n'] <= 2


@pytest.mark.parametrize(
    'chg',
    [{}, dict(y0=1), dict(y1=30), dict(y0=25), dict(y0=-10), dict(x1=30), dict(minw=3), dict(n=0), dict(n=3), dict(n=2, minw=3.5)],
)
def test_shape_ok_without_unused_args(chg: 'dict[str, Any]') -> None:
    """shape_ok の引数から ya・yb を外し、数字の形の6つの確かめの結果が外す前の式と同じ（合う形は True、1つでも外れれば False）であることを確かめる"""
    import inspect

    assert list(inspect.signature(header_race.shape_ok).parameters) == ['f', 'h', 'xa', 'xb', 'rbot']
    f = dict(dict(y0=10, y1=40, x1=50, minw=5, n=1), **chg)
    got = header_race.shape_ok(f, 10.0, 0, 60, 40.0)
    assert got == _shape_ok_before(f, 10.0, 0, 60, 40.0) and got is (chg in ({}, dict(n=2, minw=3.5)))


def test_content_without_unused_arg() -> None:
    """_content の引数から inh を外し、ページの中身のストリームを解いてつなぐ・画像を指す物を飛ばす・扱えない圧縮は PdfErr、が前のままであることを確かめる。
    オブジェクトの表（_objects）は 番号→[辞書の文字列, 中身全体 or None, ストリームの始まり or None] の3つの組であることも確かめる"""
    import inspect
    import zlib

    from ocr.pdf.parse import Pdf, PdfErr, _objects

    assert list(inspect.signature(pdf_image._content).parameters) == ['p', 'd']
    s1 = zlib.compress(b'q 1 0 0 1 0 0 cm /Im0 Do Q')
    data = (
        b'1 0 obj << /Type /Page /Contents [4 0 R 6 0 R 5 0 R] >> endobj\n'
        + b'4 0 obj << /Length %d /Filter /FlateDecode >> stream\n' % len(s1)
        + s1
        + b'\nendstream endobj\n'
        + b'5 0 obj << /Length 3 >> stream\n% x\nendstream endobj\n'
        + b'6 0 obj << /Type /XObject /Subtype /Image /Length 1 >> stream\nZ\nendstream endobj\n'
        + b'7 0 obj << /Length 1 /Filter /DCTDecode >> stream\nZ\nendstream endobj\n'
        + b'8 0 obj << /Type /Page /Contents 7 0 R >> endobj\n'
    )
    p = Pdf(data)
    assert pdf_image._content(p, p.head(1)) == b'q 1 0 0 1 0 0 cm /Im0 Do Q\n% x\n'
    with pytest.raises(PdfErr, match='中身の圧縮が扱えない'):
        pdf_image._content(p, p.head(8))
    o = _objects(data)
    assert all(len(v) == 3 for v in o.values()) and o[1][1:] == [None, None] and o[5][1] is not None and o[5][1][o[5][2] :].startswith(b'% x')


# ---- C7・Q7：あっせん表の道具 ----


def test_assen_import_has_no_side_effects() -> None:
    """あっせん表の道具は、読み込んだだけでは何もせず（引数を読まない・止まらない）、入口は main() にあることを確かめる"""
    assert callable(assen_ocr.main) and not hasattr(assen_ocr, 'eng') and not hasattr(assen_ocr, 'db')
    with pytest.raises(SystemExit) as e:
        assen_ocr.parse_args([])
    assert e.value.code == 1


def test_assen_zero_rows_writes_header(tmp_path: Path, logs: 'list[Any]') -> None:
    """行が0のときは IndexError で落ちず、見出しの行だけの CSV を書いて「注意」を出すことを確かめる。行があるときの列の並びは前の行の並びのまま"""
    out = tmp_path / 'a.csv'
    assen_ocr.write_csv(str(out), [])
    assert out.read_bytes() == '\ufeff場,開催日程,ファイル,整理番号,登録番号,名簿の選手名,読取名,判定\r\n'.encode('utf-8')  # BOM 付き・Windows の改行（前と同じ書き方）
    assert any('見出しの行だけの CSV' in m for m in said(logs, 'WARNING'))


@pytest.mark.parametrize('n_rows', [0, 1])
def test_assen_zero_rows_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, logs: 'list[Any]', n_rows: int) -> None:
    """あっせん表の道具の入口は、対応表の行が0なら見出しの行だけの CSV を書いて、理由と対処を「異常」で出して1を返し、行があれば0を返すことを確かめる
    （2026-10-10。前は0行でも0で終わった。読み取り部品・手元のDB・描き直しは身代わり）"""
    row = dict(場='松山', 開催日程='', ファイル='a.pdf', 整理番号='1', 登録番号='15106', 名簿の選手名='山田太郎', 読取名='山田太郎', 判定='名簿一致')
    monkeypatch.setattr(assen_ocr, 'setup_tool', lambda: None)  # 試験の処理の表示の出し先は変えない
    monkeypatch.setattr(assen_ocr.config.Settings, 'load', staticmethod(lambda p: types.SimpleNamespace(raw={}, path=p, active_since='2024/01/01', book_dir='')))
    monkeypatch.setattr(assen_ocr.config, 'need', lambda k: str(tmp_path))
    monkeypatch.setattr(assen_ocr, 'db_queries', lambda raw, path: ('?', ''))
    monkeypatch.setattr(assen_ocr, 'RapidOCR', lambda params: None)
    monkeypatch.setattr(assen_ocr, 'load_roster', lambda *a: ({}, []))
    monkeypatch.setattr(assen_ocr, 'read_pdf', lambda *a: [row] * n_rows)
    out = tmp_path / 'o.csv'
    rc = assen_ocr.main([str(tmp_path / 'a.pdf'), '-o', str(out), '--conf', 'c.json'])
    assert rc == (0 if n_rows else 1) and out.read_text(encoding='utf-8-sig').count('\n') == 1 + n_rows
    err = said(logs, 'ERROR')
    if n_rows:
        assert not err
    else:
        assert len(err) == 1 and 'PDF 1本から、対応表の行を1行も作れなかった（終了コード1）' in err[0] and '対処:' in err[0]


def test_assen_reads_page_and_counts(tmp_path: Path, logs: 'list[Any]') -> None:
    """読み取り済みの控え（p01.json）のあるページから行を作り、見つけた5桁の数（範囲外の番号も数える。前の regs の長さと同じ数）を出すことを確かめる"""
    win = tmp_path / 'win'
    d = win / 'assen' / '試験_あっせん'
    d.mkdir(parents=True)
    cv2.imwrite(str(d / 'p01.png'), np.full((10, 10), 255, np.uint8))

    def box(x: float, y: float, w: float = 300, h: float = 40) -> list[list[float]]:
        """左上 (x, y)・幅 w・高さ h の箱の4つの角"""
        return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]

    its = [
        dict(box=box(100, 100, 800), txt='松山競輪 10月3日~10月5日', score=0.9),
        dict(box=box(100, 1000), txt='12 15106 山田 太郎', score=0.9),
        dict(box=box(100, 1100), txt='99999', score=0.9),
    ]
    (d / 'p01.json').write_text(json.dumps(its, ensure_ascii=False))
    rows = assen_ocr.read_pdf(None, str(tmp_path / '試験 あっせん.pdf'), str(win), {15106: '山田太郎'}, ['松山'])
    assert rows == [dict(場='松山', 開催日程='10/3-10/5', ファイル='試験 あっせん.pdf', 整理番号='12', 登録番号='15106', 名簿の選手名='山田太郎', 読取名='山田太郎', 判定='名簿一致')]
    assert '試験_あっせん 松山 10/3-10/5 登録番号 2' in said(logs, 'INFO')
    assert not (win / 'render.ps1').exists()  # 画像がもう有るので、台本は写さない（描き直さない）


def test_assen_render_failure_skips_pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, logs: 'list[Any]') -> None:
    """画像にできない PDF は、理由を「異常」で出して飛ばし（空の一覧）、ほかの PDF は続けることを確かめる"""

    def fail(*a: Any, **k: Any) -> list[str]:
        """描き直しの身代わり：いつも失敗する"""
        raise RuntimeError('PDFを画像にできません（試験）')

    monkeypatch.setattr(assen_ocr, 'render', fail)
    assert assen_ocr.read_pdf(None, str(tmp_path / 'x.pdf'), str(tmp_path), {}, []) == []
    assert any('x.pdf を画像にできない: PDFを画像にできません（試験）' in m for m in said(logs, 'ERROR'))


def test_assen_db_queries_from_settings(tmp_path: Path) -> None:
    """手元のDBの取り出し文は設定.json から読み、無い・? が1つでないときは理由と対処を出して止め、あれば ? に現役とみなす出走日を入れて読むことを確かめる"""
    with pytest.raises(SystemExit, match=r'名簿を取り出す文が無い: あっせん表_手元のDBの取り出し文_選手・あっせん表_手元のDBの取り出し文_場名。対処: 設定.json に足す'):
        assen_ocr.db_queries({}, '設定.json')
    with pytest.raises(SystemExit, match=r'「あっせん表_手元のDBの取り出し文_選手」に \? が 0 個ある。対処'):
        assen_ocr.db_queries({assen_ocr.SQL_PLAYERS: 'select 1', assen_ocr.SQL_PLACES: 'select 1'}, '設定.json')
    db = tmp_path / 'w.db'
    con = sqlite3.connect(str(db))
    con.executescript(
        "create table riders(no, name, day); insert into riders values (15106, '山田太郎', '2025/05/01'), (15106, '山田太郎', '2023/01/01'), (14000, '昔の人', '2023/12/31');"
        "create table venues(nm); insert into venues values ('松山'), ('いわき平');"
    )
    con.commit()
    con.close()
    players, places = assen_ocr.db_queries(
        {assen_ocr.SQL_PLAYERS: 'select no, name, max(day) from riders where day>=? group by no', assen_ocr.SQL_PLACES: 'select distinct nm from venues'}, '設定.json'
    )
    names, place_list = assen_ocr.load_roster(str(db), players, places, '2024/01/01')
    assert names == {15106: '山田太郎'} and place_list == ['いわき平', '松山']


def test_assen_stops_without_sql_setting(tmp_path: Path) -> None:
    """あっせん表の道具を本物の処理として動かし、設定.json に取り出し文が無いときは、どの項目が無いかと対処を CRITICAL で出して終了コード1で止まることを確かめる
    （読み取り部品も PowerShell も動かす前に止まる）"""
    t = str(tmp_path)
    c = {
        '名簿ファイル': t + '/名簿.csv',
        '開催場マスタ': t + '/m.csv',
        'Tesseractの場所': t + '/tess',
        'Windowsの一時フォルダ': t + '/wintmp',
        'AIのキーのファイル': t + '/key',
        '名簿_手元のDB': t + '/w.db',
    }
    conf = tmp_path / '設定.json'
    conf.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    env = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    r = subprocess.run([sys.executable, 'assen_ocr.py', t + '/x.pdf', '-o', t + '/o.csv', '--conf', str(conf)], cwd=HERE, capture_output=True, text=True, env=env, timeout=300)
    lines = [ln for ln in r.stdout.splitlines() if ' | CRITICAL | ' in ln]
    assert r.returncode == 1 and lines, r.stdout[-800:] + r.stderr[-800:]
    assert 'あっせん表_手元のDBの取り出し文_選手・あっせん表_手元のDBの取り出し文_場名' in lines[0] and '対処: 設定.json に足す' in lines[0]
    assert not os.path.exists(t + '/wintmp') and not os.path.exists(t + '/o.csv')
