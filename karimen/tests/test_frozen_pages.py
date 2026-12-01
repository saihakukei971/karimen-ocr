"""固定した試験のデータの画像を、~/ocr_test/karimen/cache のシンボリックリンク（固定データを指す、名前だけの特別なファイル）を通さずに読む小道具の試験（2026-10-15）。
testcfg.page_image・stage_pages・missing_images と、見本との比べで前の場所と今の場所の画像の場所を同じ印にすること（golden.page_roots）を確かめる"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import golden  # noqa: E402
import testcfg  # noqa: E402

OLD = '/home/aokei/ocr_test/karimen/cache/'  # 固定データのページの読みが今も指している、写す前の本番の作業フォルダ


def make_data(tmp_path: Path, with_image: bool = True) -> Path:
    """仮の試験のデータ（cache/松山__abc/p01.json と画像）を作る。p01.json の画像の場所は、写す前の本番の作業フォルダを指す（固定データと同じ形）"""
    d = tmp_path / 'data' / 'cache' / '松山__abc'
    d.mkdir(parents=True)
    J = {'img': OLD + '松山__abc/p01_rot.png', 'page': 'p01', 'items': [{'txt': '1'}], 'shape': [10, 20]}
    (d / 'p01.json').write_text(json.dumps(J, ensure_ascii=False), encoding='utf-8')
    if with_image:
        (d / 'p01_rot.png').write_bytes(b'png')
    return tmp_path / 'data'


def test_page_image_is_next_to_json(tmp_path: Path) -> None:
    """正常：ページの読みが指す画像の場所を、JSON と同じフォルダの同じ名前にする"""
    data = make_data(tmp_path)
    j = data / 'cache' / '松山__abc' / 'p01.json'
    assert testcfg.page_image(str(j), OLD + '松山__abc/p01_rot.png') == str(j.parent / 'p01_rot.png')


def test_stage_pages_rewrites_only_img(tmp_path: Path) -> None:
    """正常：写したページの読みは画像の場所だけが固定データの中になり、ほかの中身は同じ。固定データは書き替えず、画像は写さない"""
    data = make_data(tmp_path)
    src = data / 'cache' / '松山__abc'
    before = (src / 'p01.json').read_bytes()
    dst = tmp_path / 'out' / '固定データの写し' / '松山__abc'
    assert testcfg.stage_pages(str(src), str(dst)) == str(dst)
    J0 = json.loads(before)
    J1 = json.loads((dst / 'p01.json').read_text(encoding='utf-8'))
    assert J1['img'] == str(src / 'p01_rot.png') and os.path.exists(J1['img'])
    assert {k: v for k, v in J1.items() if k != 'img'} == {k: v for k, v in J0.items() if k != 'img'}
    assert (src / 'p01.json').read_bytes() == before
    assert sorted(os.listdir(dst)) == ['p01.json']


def test_missing_images_ignores_old_place(tmp_path: Path) -> None:
    """正常：画像が JSON の横にあれば、写す前の本番の作業フォルダのシンボリックリンクが無くても「無い画像」は0個"""
    data = make_data(tmp_path)
    assert not os.path.exists(OLD + '松山__abc/p01_rot.png')
    assert testcfg.missing_images(str(data)) == []


def test_missing_images_reports_missing(tmp_path: Path) -> None:
    """異常：JSON の横に画像が無ければ、その場所を「無い画像」として返す（照合の試験は流す前に止まる）"""
    data = make_data(tmp_path, with_image=False)
    assert testcfg.missing_images(str(data)) == [str(data / 'cache' / '松山__abc' / 'p01_rot.png')]


def test_stop_if_images_missing_stops(tmp_path: Path) -> None:
    """異常：画像が無ければ、理由を出して止める（黙って違う結果を出さない）"""
    data = make_data(tmp_path, with_image=False)
    with pytest.raises(SystemExit):
        testcfg.stop_if_images_missing(str(data))


def test_golden_same_mark_for_old_and_new_place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """正常：見本との比べで、行の箱（*.rows.json）の画像の場所は、前の場所でも固定データの中でも同じ印になる（前の出力と比べられる）"""
    data = make_data(tmp_path)
    cfg = tmp_path / 'test_config.json'
    cfg.write_text(json.dumps({'試験のデータの置き場': str(data)}, ensure_ascii=False), encoding='utf-8')
    monkeypatch.setattr(testcfg, 'PATH', str(cfg))
    roots = golden.page_roots()
    old = json.dumps([{'行': 0, 'img': OLD + '松山__abc/p01_rot.png'}], ensure_ascii=False)
    new = json.dumps([{'行': 0, 'img': str(data / 'cache' / '松山__abc' / 'p01_rot.png')}], ensure_ascii=False)
    assert golden._text(old, roots) == golden._text(new, roots)
    assert '<固定データのページ>/松山__abc/p01_rot.png' in golden._text(new, roots)
    other = json.dumps([{'img': '/home/aokei/ocr_test/karimen/cache_oni/pages/p01_rot.png'}])
    assert golden._text(other, roots) == other  # 鬼テストの場所（cache_oni）は書き替えない
