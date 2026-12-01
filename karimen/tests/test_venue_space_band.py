"""場名の空白の比べ直しと、逆さで届いた紙の下の端の帯を場名の探し先にしないことの試験（2026-11-03）。
・武雄 11/2 22:18 着（記者席の機械・逆さ）の2ページ：見出しは「武 雄(84#)」と字の間が空き、14人が場名なしで人に回った
・今までどおりの比べで場名が1つでも見つかるページは、結果が変わらない（空白の比べ直しは、1つも無いときだけ）
・空白の比べ直しでは先頭員の行を外す（「先頭員 S2 平 塚 太郎」の名字を場名として拾わない）
・下の端の送信情報の帯は読まない。帯の場名は送り元の場で、開催場と違う紙がある（松阪の帯で別府・熊本・奈良などの紙）"""

import os
import sys
import types
from typing import Any

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from common.job import PdfJob  # noqa: E402
from data.venues import VenueMaster  # noqa: E402
from match import page_race  # noqa: E402

VM = VenueMaster(testcfg.get('開催場マスタ'))
H, W = 2000, 1400  # 試験の紙の大きさ
BAND_H = 100  # 紙の下の端の帯の高さ（紙の高さの5%）。この高さ以下の切り抜きを帯の読み直しとみなす


def item(txt: str, y: float = 100.0, x: float = 100.0) -> dict:
    """字の箱1つ（照合の段の形：normalize 済みの字 n を持つ）"""
    return dict(box=[[x, y - 20], [x + 300, y - 20], [x + 300, y + 20], [x, y + 20]], txt=txt, n=txt)


class Reader:
    """読み直しの部品の身代わり。渡された切り抜きの大きさを控え、帯の大きさの切り抜きにだけ決めた字を返す"""

    def __init__(self, txts: 'list[str]') -> None:
        """返す字の並びを持つ"""
        self.txts = txts
        self.calls: list[tuple[int, int]] = []

    def reocr(self, img: 'np.ndarray', xa: float, ya: float, xb: float, yb: float, scale: float) -> list[dict]:
        """切り抜きの (高さ, 幅) を控え、帯の大きさの切り抜きにだけ決めた字の箱を返す（左上の読み直しには何も返さない）"""
        self.calls.append(img.shape[:2])
        return [item(t) for t in self.txts] if img.shape[0] <= BAND_H else []


def ctx(head: 'list[dict]', last_y: float, txts: 'list[str]') -> Any:
    """照合のページの入れ物の身代わり（最後の目印が last_y、行の間隔 300、紙は白）。型は Any（PageContext の身代わりとして関数へ渡すため）"""
    job = PdfJob()
    job.images['p01_rot.png'] = np.full((H, W), 255, np.uint8)
    A = [(item('15308114期', y), '15308', '114') for y in (300.0, last_y)]
    return types.SimpleNamespace(venues=VM, head=head, its=list(head), A=A, kis=[], ah=40.0, pitch=300.0, J=dict(img='p01_rot.png'),
                                 job=job, reader=Reader(txts), pdf='x.pdf', page='p01', place='')


def test_spaced_title_found_when_plain_finds_nothing() -> None:
    """見出しが「武 雄(84#)」だけなら、空白の比べ直しで武雄に決まる"""
    pc = ctx([item('11月3日(火)'), item('武 雄(84#)')], 1500.0, [])
    page_race._find_place(pc)
    assert pc.place == '武雄' and pc.reader.calls == []


def test_plain_match_unchanged_even_with_spaced_lead_row() -> None:
    """今までどおりの比べで場名が見つかるページは、空白の比べ直しをしない（先頭員「平 塚」を足さない）"""
    pc = ctx([item('四日市(48#)'), item('先頭員 S2 平 塚 太郎')], 1500.0, [])
    assert page_race._places(pc, pc.head) == {'四日市'}


def test_lead_row_dropped_in_nospace_retry() -> None:
    """空白の比べ直しでは先頭員の行を外す（見出しが「武 雄」、先頭員が「平 塚」でも武雄だけ）"""
    pc = ctx([item('武 雄(84#)'), item('先頭員 S2 平 塚 太郎')], 1500.0, [])
    assert page_race._places(pc, pc.head) == {'武雄'}


def test_lead_row_alone_is_not_a_place() -> None:
    """見出しが読めず先頭員の行だけなら、名字の場名で決めない"""
    pc = ctx([item('先頭員 S2 平 塚 太郎')], 1500.0, [])
    assert page_race._places(pc, pc.head) == set()


def test_bottom_band_not_used_for_place() -> None:
    """見出しに場名が無くても、下の端の帯は読まず、場名を決めない（帯に「松阪競輪場」とあっても松阪にしない。送り元の場で開催場と違うことがある）"""
    pc = ctx([item('11月3日(火)')], 1500.0, ['2026.10.01 16:47', '松阪競輪場', '0598000000'])
    page_race._find_place(pc)
    assert pc.place == ''
    assert all(c[0] > BAND_H for c in pc.reader.calls)
    assert not hasattr(page_race, '_place_from_bottom_band')
