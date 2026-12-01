"""文字の正規化と、読み取りの箱（4つの角の座標）の位置の小道具と、紙の決まった書き方の正規表現（2026-10-08 構成の作り直しで分けた）。
・照合（extract）と見出しの読み直し（header_pass）に同じ物が2つずつあったので、1つにまとめた（中身は1文字も変えていない）
・OLD2NEW（古い字→今の字の表）と normalize_name は、照合・AIの確かめ（judge/ai）・あっせん表（assen_ocr）の名前の比べに使う1つの表
  （2026-10-24 3か所に字の数の違う表があり、名簿が「龍」「爲」の選手の紙が「竜」「為」で刷られて AI の確かめ・照合で合わなかったので、1つにまとめて字を足した）
  （2026-10-28 表の中身は settings/old_kanji.json に移し、起動のときに読む）
・ANCH・CLS・RACE_MAX（2026-10-10）：読み取り（ocr）と照合（match）に同じ中身の写しがあったので、ここの1か所にまとめた（中身は1文字も変えていない）"""

import json
import os
import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

# 選手の目印「登録番号5桁＋期」（例「15106 117期」）。向きの判定（ocr/orient.py）と見出しの読み直し（ocr/header_race.py）が、
# 有る無しだけを見る。2026-10-10 同じ中身の2か所をここへまとめた。照合の1段目（match/page_loop.py）の物は、番号と期を取り出す
# かっこ（グループ）が付いていて中身が違うので、まとめていない
ANCH = re.compile(r'\d{5}[\s.,・:;]*\d{2,3}\s*期')
# 級班（SS・S1・S2・A1・A2・A3・L1。字の間の空白も認める）。照合の3段目（match/page_rows.py）と4段目（match/page_missing.py）が使う。
# 2026-10-10 同じ中身の2か所（名簿の側 data/names.py と、照合の4段目の中）をここへまとめた
CLS = re.compile(r'(SS|S\s*[12]|A\s*[123]|L\s*1)')
# レース番号の上限（1日のレースは1〜12R）。見出しの読み直し（ocr/header_race.py）と照合の2段目（match/page_race.py）の「1〜12」（2026-10-10 名前を付けた）
RACE_MAX = 12

# 古い字・異体字 → 今の字の表（2026-10-28 コードの直書きから settings/old_kanji.json へ移した。選手は増えたり引退したりし、紙や AI の字の形もそのたびに
# 変わるので、字を足すときにコードを触らずに済むようにした。中身は前の52字に、AI の答えで名簿と1字だけ違った同じ字の古い形 蔣・樂・栁 を足した55字）
OLD_KANJI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'settings', 'old_kanji.json')


def read_old_kanji(path: str) -> 'dict[int, str]':
    """古い字の表のファイルを読み、str.translate に渡す表（字の番号 → 今の字）を返す。ファイルが無い・形が違うときは、止まる理由と対処を渡して止める"""
    if not os.path.exists(path):
        raise SystemExit(f'古い字の表 {path} が無いので止めた。対処: リポジトリの karimen/settings/old_kanji.json を元の場所に戻す')
    table = json.load(open(path, encoding='utf-8')).get('古い字と今の字')
    bad = [f'{k}→{v}' for k, v in (table or {}).items() if not (isinstance(k, str) and isinstance(v, str) and len(k) == 1 and len(v) == 1)]
    if not table or bad:
        raise SystemExit(f'古い字の表 {path} の「古い字と今の字」が空か、1字→1字でない組がある（{"・".join(bad[:5])}）ので止めた。対処: 1字→1字の組だけにする')
    return str.maketrans(table)


OLD2NEW = read_old_kanji(OLD_KANJI)


def normalize_text(s: str | None) -> str:
    """全角・半角などを1つの形にそろえる（NFKC）。None は空文字"""
    return unicodedata.normalize('NFKC', s or '')


def normalize_name(s: str | None) -> str:
    """名前の比べ用：normalize_text のうえで空白を消し、古い字を今の字にする"""
    return normalize_text(s).replace(' ', '').replace('　', '').translate(OLD2NEW)


def box_center_y(i: 'dict[str, Any]') -> float:
    """箱の縦の真ん中"""
    return sum(p[1] for p in i['box']) / 4


def box_center_x(i: 'dict[str, Any]') -> float:
    """箱の横の真ん中"""
    return sum(p[0] for p in i['box']) / 4


def box_left(i: 'dict[str, Any]') -> float:
    """箱の左の端"""
    return min(p[0] for p in i['box'])


def box_right(i: 'dict[str, Any]') -> float:
    """箱の右の端"""
    return max(p[0] for p in i['box'])


def box_height(i: 'dict[str, Any]') -> float:
    """箱の高さ"""
    return max(p[1] for p in i['box']) - min(p[1] for p in i['box'])


def box_top(i: 'dict[str, Any]') -> float:
    """箱の上の端"""
    return min(p[1] for p in i['box'])
