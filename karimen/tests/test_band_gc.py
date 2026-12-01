"""名前の帯の読み直しのごみの片付けの試験（2026-11-04 四日市 11/3 16:36 着の紙で、照合の1回に帯を114回読み直し、
Python 3.14 が大きな画像のごみの片付けを溜めてメモリが 2.5GB→4.5GB と増え、見張りが上限で落ちた）。
・帯を新しく読むたびに、ごみの片付け（gc.collect）を1回する
・前に読んだ帯（控えにある帯）は読み直さないので、片付けもしない
・読んだ文字は前と同じく、倍率ごとに返す"""

import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
from ocr.reread import reader as reader_mod  # noqa: E402


def make_reader(calls: 'list[tuple[int, ...]]') -> 'reader_mod.Rereader':
    """読み取り部品を立ち上げずに、帯の読み直しだけを試す入れ物を作る（名前の部品は、読んだ帯の大きさを calls に残して決まった文字を返す身代わり）"""
    rd = reader_mod.Rereader.__new__(reader_mod.Rereader)
    rd._pages = {}
    rd._bands = {}

    def name(img: 'np.ndarray') -> 'types.SimpleNamespace':
        calls.append(img.shape)
        return types.SimpleNamespace(txts=['山田太郎'])

    setattr(rd, '_name', name)  # 名前の部品の身代わり（本物の RapidOCR の型ではないので、型の検査を通る setattr で入れる）
    return rd


def test_band_collects_garbage_each_new_read(monkeypatch: 'object') -> None:
    """帯を新しく読むたびに片付けを1回する。3つの倍率を全部読めば3回"""
    calls: 'list[tuple[int, ...]]' = []
    gcs: 'list[int]' = []
    monkeypatch.setattr(reader_mod.gc, 'collect', lambda *a: gcs.append(1) or 0)  # type: ignore[attr-defined]
    rd = make_reader(calls)
    job = types.SimpleNamespace(color=lambda p: np.full((400, 1200, 3), 255, np.uint8))
    got = list(rd.band(job, 'p01_rot.png', [10, 20, 610, 120]))  # type: ignore[arg-type]
    assert got == [['山田太郎'], ['山田太郎'], ['山田太郎']]
    assert len(calls) == 3
    assert len(gcs) == 3


def test_band_cached_does_not_collect(monkeypatch: 'object') -> None:
    """同じ帯をもう一度読むときは控えから返すので、読み直しも片付けもしない"""
    calls: 'list[tuple[int, ...]]' = []
    gcs: 'list[int]' = []
    monkeypatch.setattr(reader_mod.gc, 'collect', lambda *a: gcs.append(1) or 0)  # type: ignore[attr-defined]
    rd = make_reader(calls)
    job = types.SimpleNamespace(color=lambda p: np.full((400, 1200, 3), 255, np.uint8))
    list(rd.band(job, 'p01_rot.png', [10, 20, 610, 120]))  # type: ignore[arg-type]
    again = list(rd.band(job, 'p01_rot.png', [10, 20, 610, 120]))  # type: ignore[arg-type]
    assert again == [['山田太郎'], ['山田太郎'], ['山田太郎']]
    assert len(calls) == 3
    assert len(gcs) == 3


def test_band_stops_early_keeps_collect_per_read(monkeypatch: 'object') -> None:
    """呼んだ側が1.5倍で合って止めたときは、読んだ1回分だけ片付ける（読まない倍率の分は片付けない）"""
    calls: 'list[tuple[int, ...]]' = []
    gcs: 'list[int]' = []
    monkeypatch.setattr(reader_mod.gc, 'collect', lambda *a: gcs.append(1) or 0)  # type: ignore[attr-defined]
    rd = make_reader(calls)
    job = types.SimpleNamespace(color=lambda p: np.full((400, 1200, 3), 255, np.uint8))
    it = rd.band(job, 'p01_rot.png', [10, 20, 610, 120])  # type: ignore[arg-type]
    first = next(it)
    assert first == ['山田太郎']
    assert len(calls) == 1
    assert len(gcs) == 1
