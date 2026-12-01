"""古い字の表をコードから settings/old_kanji.json へ移し、3字を足した試験（2026-10-28）。足した動きを1つずつ通す。
大垣 10/28 9R 4番車：AI は「蔣野翔太」と正しく読んだが、名簿の「蒋野翔太」と合わず人へ回り、記録にも訳が出なかった。
直す前の版 d2d604c では、蔣・樂・栁 は今の字にそろわず、AI の名前だけ1字違う行の記録も無い。
・表の読み：55字（前の52字＋3字）がそろう・愼は足さない（名簿の佐藤 慎太郎と佐藤 愼太郎が同じ名前になる）
  形の似た別の字（宣と宜）はそろえない・ファイルが無い／1字→1字でない組は止める理由と対処を出して止まる
・AI の確かめ：「蔣野翔太」の答えで確定にしてよい行になる。登録番号が違えば確定にしない
・記録：名前だけ名簿と1字違いで確定にしなかった行を1行出す。確定にした行・登録番号や整理番号も違う行は出さない
・足しても、名簿で別の選手どうしが同じ名前になる組は増えない（部品は固定の名簿 test_config.json の「名簿」）
・名簿を読むたびに、表でそろえると別の名前の現役が同じ名前になる組を見て、あれば注意を1行出す（同姓同名は出さない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import collections
import json
import os
import sys
import types
import unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pytest  # noqa: E402
import testcfg  # noqa: E402
from common import text  # noqa: E402
from data import roster  # noqa: E402
from loguru import logger  # noqa: E402
from judge.ai.check import AiChecker  # noqa: E402
from judge.ai.parts import one_char_notes  # noqa: E402

ADDED = {'蔣': '蒋', '樂': '楽', '栁': '柳'}  # 10/28 に足した3字（AI の答え19,643件で、名簿と1字だけ違った同じ字の古い形）


def test_table_from_file() -> None:
    """表はファイルから読み、前の52字と足した3字がそろう。形の似た別の字はそろえない"""
    table = json.load(open(text.OLD_KANJI, encoding='utf-8'))['古い字と今の字']
    assert len(table) == 55 and '愼' not in table and text.OLD2NEW == str.maketrans(table)
    for old, new in list(ADDED.items()) + [('髙', '高'), ('爲', '為')]:
        assert text.normalize_name(old) == new
    assert text.normalize_name('蔣野 翔太') == text.normalize_name('蒋野翔太')
    assert text.normalize_name('安藤宣明') != text.normalize_name('安藤宜明') and text.normalize_name('斎藤') != text.normalize_name('斉藤')


def test_missing_or_bad_file_stops(tmp_path: 'Path') -> None:
    """ファイルが無いとき・1字→1字でない組があるときは、止まる理由と対処を渡して止まる"""
    with pytest.raises(SystemExit, match='が無いので止めた。対処'):
        text.read_old_kanji(str(tmp_path / '無い.json'))
    p = tmp_path / 'old_kanji.json'
    p.write_text(json.dumps({'古い字と今の字': {'髙': '高', '齋藤': '斎藤'}}, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(SystemExit, match='1字→1字でない組がある（齋藤→斎藤）'):
        text.read_old_kanji(str(p))


def _row() -> 'dict[str, str]':
    """大垣 10/28 9R 4番車の行（別の選手で止めた要確認の行）"""
    return {'判定': '要確認', '車番': '4', 'R': '9', '整理番号': '17', '登録番号': '15377', '期': '115', '理由': '別の選手も名簿と合う(14192)', '_md': '17'}


def _answer(name: str, reg: str = '15377', seiri: str = '17') -> 'dict[str, dict[str, str]]':
    """AI の答えの控え（ai_cache.json の1件の形）"""
    return {'h': {'整理番号': seiri, '登録番号': reg, '姓名': name}}


NAMES = {15377: '蒋野 翔太', 12878: '安藤 宜明'}


def test_ai_answer_with_old_form_confirms() -> None:
    """AI が「蔣野翔太」と書いても、整理番号・登録番号が機械と同じなら確定にしてよい行になる。登録番号が違えば確定にしない"""
    me = types.SimpleNamespace(roster=types.SimpleNamespace(names=NAMES))
    assert AiChecker._match_rows(me, [_row()], {0: ('h', b'')}, _answer('蔣野翔太')) == [0]  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す
    assert AiChecker._match_rows(me, [_row()], {0: ('h', b'')}, _answer('蔣野翔太', reg='14192')) == []  # pyright: ignore[reportArgumentType]  名簿だけの身代わりを渡す


def test_one_char_note() -> None:
    """名前だけ名簿と1字違いで確定にしなかった行を1行出す。確定にした行・登録番号や整理番号も違う行・2字違う行は出さない"""
    r = dict(_row(), 登録番号='12878', R='3', 車番='2')
    notes = one_char_notes([r], {0: ('h', b'')}, _answer('安藤宣明', reg='12878'), [], NAMES)
    assert notes == [
        '  3R 2番車（登録番号12878）：AIの名前 安藤宣明 が名簿の 安藤宜明 と1字だけ違う（宣と宜）ので確定にしなかった。同じ字の古い形なら settings/old_kanji.json に足すと次の紙から確定になる'
    ]
    assert one_char_notes([r], {0: ('h', b'')}, _answer('安藤宣明', reg='12878'), [0], NAMES) == []  # 確定にした行
    assert one_char_notes([r], {0: ('h', b'')}, _answer('安藤宣明', reg='12873'), [], NAMES) == []  # 登録番号も違う
    assert one_char_notes([r], {0: ('h', b'')}, _answer('安藤宣明', reg='12878', seiri='71'), [], NAMES) == []  # 整理番号も違う
    assert one_char_notes([r], {0: ('h', b'')}, _answer('安東宣明', reg='12878'), [], NAMES) == []  # 2字違う


def test_no_new_same_name_pairs() -> None:
    """3字を足しても、名簿で別の選手どうしが同じ名前になる組の数は、足す前の表と同じ"""
    everyone = roster.read(testcfg.get('名簿'))[0]
    before = {k: v for k, v in text.OLD2NEW.items() if chr(k) not in ADDED}

    def pairs(table: 'dict[int, str]') -> int:
        """表 table で名前をそろえたとき、2人以上が同じ名前になる組の数"""
        g: collections.Counter[str] = collections.Counter(unicodedata.normalize('NFKC', m['name']).replace(' ', '').replace('　', '').translate(table) for m in everyone.values())
        return sum(1 for v in g.values() if v > 1)

    assert pairs(text.OLD2NEW) == pairs(before)


def test_roster_warns_merged_names(tmp_path: 'Path') -> None:
    """名簿を読むとき、表でそろえると別の名前の現役が同じ名前になる組（髙橋 一と高橋 一）があれば注意を1行出す。同姓同名・引退した選手は出さない"""
    assert roster.merged_names({13001: '髙橋一', 13002: '高橋一', 13003: '山田太郎', 13004: '山田太郎'}) == ['髙橋一 13001・高橋一 13002']
    p = tmp_path / '名簿.csv'
    head = '登録番号,選手名,生年月日,年齢,期,級班,現役\n'
    p.write_text(head + '013001,髙橋　一,1990/01/01,,100,A1,1\n013002,高橋　一,1991/01/01,,101,A2,1\n', encoding='utf-8')
    seen: list[str] = []
    sink = logger.add(lambda m: seen.append(m.record['message']), level='WARNING')
    roster.read(str(p))
    p.write_text(head + '013001,髙橋　一,1990/01/01,,100,A1,1\n013002,高橋　一,1991/01/01,,101,A2,0\n', encoding='utf-8')
    roster.read(str(p))
    logger.remove(sink)
    assert seen == ['古い字の表でそろえると、名簿の別の名前の現役が同じ名前になる組が1組あった（照合は続ける）。例: 髙橋一 13001・高橋一 13002。対処: settings/old_kanji.json から、その字の組を外す']
