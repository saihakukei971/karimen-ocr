"""読み取り部品（RapidOCR）の設定を1か所で決める（2026-10-08 構成の作り直しで、4つのファイルに散らばっていた設定を集めた。値は1つも変えていない）。
部品は4つと、あっせん表の道具の1つ。どれも呼ぶたびに新しい設定の入れ物を返す（部品が設定を書き換えても、ほかの部品に移らないように）
・page：ページ全体の場所探しと文字読み（読み取り：ocr/pages.py）。スレッド数は環境変数 OCR_THREADS（既定8）
・header：見出しのレース番号の読み直し（ocr/header_race.py）。文字読みだけ、4スレッド
・rec：照合での欄の読み直し（ocr/reread/rec.py の make_rec。Rereader が1つ持つ）。文字読みだけ、4スレッド
・name：名前の帯の読み直し（Rereader.name_engine。ページの一部の読み直しと共用）。4スレッド
・assen：あっせん表の道具（assen_ocr.py）のページ全体の読み取り。6スレッド（2026-10-10 道具の中にあった設定をここへ移した。値は1つも変えていない）
CPUは12スレッド。4つを合わせると最大20スレッドになるが、同時に動くのはふつう1つか2つ"""

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


def page() -> 'dict[str, Any]':
    """ページ全体を読む部品の設定"""
    return {
        "Global.use_cls": False,
        "Global.max_side_len": 6000,
        "Global.log_level": "warning",
        "Global.text_score": 0.3,
        "EngineConfig.onnxruntime.intra_op_num_threads": int(os.environ.get('OCR_THREADS', '8')),
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        "Det.limit_type": "max",
        "Det.limit_side_len": 2000,
        "Det.box_thresh": 0.4,
        "Det.unclip_ratio": 1.6,
        # 場所探しの候補の上限（部品の既定1000）：手書きのコメントで細かいかたまりが多い紙は1000を超え、紙の上側の候補が捨てられた
        # （2026-10-03 松山：逆さの紙で酒井・大石の行、正しい向きでも上の帯のFAXの送り元の行と場名が消えていた）
        "Det.max_candidates": 5000,
    }


def header() -> 'dict[str, Any]':
    """見出しのレース番号を読み直す部品の設定（文字読みだけ）"""
    return {"Global.use_cls": False, "Global.log_level": "warning", "Global.text_score": 0.0, "EngineConfig.onnxruntime.intra_op_num_threads": 4}


def rec() -> 'dict[str, Any]':
    """照合で欄を読み直す部品の設定（文字読みだけ）"""
    return {"Global.use_cls": False, "Global.log_level": "warning", "Global.text_score": 0.0, "EngineConfig.onnxruntime.intra_op_num_threads": 4}


def name(detov: 'dict[str, Any]') -> 'dict[str, Any]':
    """名前の帯を読み直す部品の設定。detov は場所探しを OpenVINO で行うときの追加の設定（使わないときは空）"""
    return {
        **detov,
        "Global.use_cls": False,
        "Global.log_level": "warning",
        "Global.text_score": 0.3,
        "Global.max_side_len": 6000,
        "EngineConfig.onnxruntime.intra_op_num_threads": 4,
        "Det.limit_type": "max",
        "Det.limit_side_len": 3000,
        "Det.box_thresh": 0.3,
        "Det.unclip_ratio": 1.6,
        "Det.max_candidates": 5000,
    }


def assen() -> 'dict[str, Any]':
    """あっせん表の道具（assen_ocr.py）がページ全体を読む部品の設定（場所探しと文字読み）。見張りとは別の道具で、同時には動かさない"""
    return {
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
