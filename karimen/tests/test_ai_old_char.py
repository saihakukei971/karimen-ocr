"""名前の比べの古い字の表を1つにまとめ、字を足した試験（2026-10-24）。
名簿が「龍」の選手の紙は「竜」で、「爲」の選手の紙は「為」で刷られることがあり、AI の確かめでは AI が紙どおり書くと名簿の名前と合わず、
照合では名前の一致率が下がって別の選手（爲田 学に上田 学）と並び、きれいな紙が人に回った。
古い字の表は common/text.py の OLD2NEW の1つにまとめ（AI の確かめ judge/ai/parts.py の15字の表・あっせん表 assen_ocr.py の21字の表をやめた）、11字を足した。
・足した字と、前の AI の表に無かった字は、名簿の古い字と紙の今の字が同じになる。AI・照合・あっせん表は同じそろえ方を使う
・AI の答えが「竜」の行も、整理番号・登録番号が機械と同じなら確定にしてよい行になる。登録番号が違えば今までどおり確定にしない
・照合で、紙の「為田学」が名簿の爲田 学と一致率1になる（前は0.67で、上田 学と同じだった）
・足しても、名簿で別の選手どうしが同じ名前になる組は増えない（部品は固定の名簿 test_config.json の「名簿」）"""

import collections
import os
import sys
import types
import unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testcfg  # noqa: E402
import assen_ocr  # noqa: E402
from common import text  # noqa: E402
from data import roster  # noqa: E402
from data.names import check_name  # noqa: E402
from judge.ai.check import AiChecker  # noqa: E402
from judge.ai.parts import normalize_ai_text  # noqa: E402

AI_BEFORE = str.maketrans(
    {'髙': '高', '﨑': '崎', '邊': '辺', '邉': '辺', '澤': '沢', '濱': '浜', '濵': '浜', '齋': '斎', '齊': '斉', '嶋': '島', '德': '徳', '眞': '真', '國': '国', '廣': '広', '櫻': '桜'}
)  # 直す前の AI の表
ADDED = {'爲': '為', '瀧': '滝', '與': '与', '佛': '仏', '條': '条', '禮': '礼', '滿': '満', '會': '会', '埜': '野', '將': '将', '峯': '峰'}  # 照合の表に足した11字
TEXT_BEFORE = {k: v for k, v in text.OLD2NEW.items() if chr(k) not in ADDED}  # 直す前の照合の表（41字）


def test_one_table_for_all() -> None:
    """AI の確かめ・照合・あっせん表は同じそろえ方（common/text.py の normalize_name）を使い、足した11字と龍はどれも今の字にそろう"""
    assert assen_ocr.normalize_name is text.normalize_name
    for old, new in list(ADDED.items()) + [('龍', '竜')]:
        assert normalize_ai_text(old) == new and text.normalize_name(old) == new
    assert normalize_ai_text('宮田竜一') == normalize_ai_text('宮田 龍一')
    assert normalize_ai_text('為田学') == normalize_ai_text('爲田 学') == normalize_ai_text('爲田学')


def _match(name: str, reg: str) -> 'list[int]':
    """名簿に宮田 龍一（16002）だけがいる身代わりで、AI の答え（姓名 name・登録番号 reg）を照らす（check.py の run と同じ）。確定にしてよい行を返す"""
    me = types.SimpleNamespace(roster=types.SimpleNamespace(names={16002: '宮田 龍一'}))
    r = {'判定': '要確認', '車番': '1', 'R': '2', '整理番号': '11', '登録番号': '16002', '期': '117', '理由': '別の選手も名簿と合う(16024)'}
    return AiChecker._match_rows(me, [r], {0: ('h', b'')}, {'h': {'整理番号': '11', '登録番号': reg, '姓名': name}})  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す


def test_ai_answer_with_new_form_confirms() -> None:
    """AI が紙どおり「宮田 竜一」と書いても、整理番号・登録番号が機械と同じなら確定にしてよい行になる（前の AI の表では名前が合わず人に回った）"""
    assert _match('宮田 竜一', '16002') == [0]
    before = unicodedata.normalize('NFKC', '宮田 竜一').replace(' ', '').translate(AI_BEFORE)
    assert before != unicodedata.normalize('NFKC', '宮田 龍一').replace(' ', '').translate(AI_BEFORE)  # 直す前の AI の表では合わなかった


def test_ai_answer_other_reg_still_human() -> None:
    """名前がそろっても、AI の登録番号が機械と違えば今までどおり確定にしない"""
    assert _match('宮田 竜一', '16024') == []


def test_paper_tame_matches_roster_full() -> None:
    """照合で、紙の「為田学」（高知 10/06 1R 3番車の読み）は名簿の爲田 学と一致率1になり、上田 学（0.67）より高い。前は爲田 学も0.67で、別の選手の確かめで止まった"""
    band = ['A3為田学54才']
    _, hit = check_name(band, {'name': '爲田 学', 'cls': 'A3', 'age': 54})
    _, hit_other = check_name(band, {'name': '上田 学', 'cls': 'A3', 'age': 54})
    assert hit == 1.0 and hit_other < hit


def test_no_new_same_name_pairs() -> None:
    """足しても、名簿で別の選手どうしが同じ名前になる組は、直す前の照合の表と同じ数のまま（同姓同名の組だけ）"""
    everyone = roster.read(testcfg.get('名簿'))[0]

    def pairs(table: 'dict[int, str]') -> int:
        """表 table で名前をそろえたとき、2人以上が同じ名前になる組の数"""
        g: collections.Counter[str] = collections.Counter(unicodedata.normalize('NFKC', m['name']).replace(' ', '').replace('　', '').translate(table) for m in everyone.values())
        return sum(1 for v in g.values() if v > 1)

    assert pairs(text.OLD2NEW) == pairs(TEXT_BEFORE)
