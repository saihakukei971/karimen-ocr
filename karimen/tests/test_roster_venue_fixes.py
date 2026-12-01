"""名簿との照らし合わせ（data/names.py）と開催場マスタ（data/venues.py）の直しの試験（2026-10-10 コード解説を書いて見つかった直す点）。
・名簿の名前が空の選手と照らしても0で割って止まらず、名前は合わない扱い（一致率0）。名前のある選手の結果は前と同じ
・開催場マスタの別の行に同じ書き方・同じFAXの番号があると、重なりを覚え、見張りの起動の記録に「注意」（場・書き方・番号）を出す。
  止めず、後の行の場で読む動きは前のまま。重なりが無ければ何も足さない"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import testcfg  # noqa: E402
from common import config  # noqa: E402
from common.text import normalize_name  # noqa: E402
from data import names, venues  # noqa: E402
from watch import startup  # noqa: E402
from test_watch_checks import Said  # noqa: E402
from test_watch_fixes import HEAD, master  # noqa: E402


# ===== 名簿の名前が空


def test_check_name_empty_roster_name() -> None:
    """名簿の名前が空の選手と照らすと、ZeroDivisionError で止まらず、一致率0で「名前」は合わない扱いになり、級班・年齢は前のとおり見ることを確かめる"""
    ok, hit = names.check_name(['山田 太郎 A1 30才'], dict(name='', cls='A1', age=30))
    assert hit == 0.0 and ok == ['級班', '年齢']
    ok2, hit2 = names.check_name_ki(['山田 太郎 A1 30才'], dict(name='', cls='A1', age=30, ki=117), '117')
    assert hit2 == 0.0 and '名前' not in ok2


def test_check_name_with_name_unchanged() -> None:
    """名前のある選手の一致率と合った項目は、前の式（名簿の名前の字のうち、読んだ文字にある字の割合）と同じであることを確かめる"""
    texts = ['山田 太朗 A1 31才']
    name = '山田太郎'
    ok, hit = names.check_name(texts, dict(name=name, cls='A1', age=30))
    t = normalize_name(''.join(texts))
    assert hit == sum(ch in t for ch in normalize_name(name)) / len(normalize_name(name)) == 0.75
    assert ok == ['名前', '級班', '年齢']


# ===== 開催場マスタの重なり


def test_venue_master_notes_duplicates(tmp_path: Path) -> None:
    """別の行に同じ書き方・同じFAXの番号があると dups に (種類, 値, 前の行の場, 後の行の場) が入り、表は前と同じく後の行の場になることを確かめる。
    同じ行の中の重なり（正式名を別の書き方にも書いた）は数えない"""
    p = master(tmp_path / 'm.csv', HEAD, ['11,函館,函館;函館競輪,0138-00-0001,,', '12,青森,函館競輪,0138-00-0001;017-000-0002,,', '13,いわき平,いわき,0246-00-0003,,'])
    vm = venues.VenueMaster(p)
    assert vm.dups == [('書き方', '函館競輪', '函館', '青森'), ('FAXの番号', '0138000001', '函館', '青森')]
    assert vm.alias['函館競輪'] == '青森' and vm.faxmap['0138000001'] == '青森' and vm.alias['函館'] == '函館' and vm.n_places == 3


def test_check_venues_logs_duplicates(tmp_path: Path) -> None:
    """重なりのあるマスタでは、見張りの起動の記録に「注意」（venue_dup）で場・書き方・番号と直し方を出し、止めずにマスタを返すことを確かめる。
    重なりの無い試験の開催場マスタでは venue_dup を出さない"""
    p = master(tmp_path / 'm.csv', HEAD, ['11,函館,函館競輪,0138-00-0001,,', '12,青森,函館競輪,0138-00-0001,,'])
    s = config.Settings(path='', roster_file='', venue_master=p, tesseract='', win_tmp='', ai_key_file='', work_db='')
    rec = Said()
    vm = startup.check_venues(s, rec)  # type: ignore[arg-type]
    msg, kubun, _, kw = rec.one('venue_dup')
    assert kubun == '注意' and vm.n_places == 2
    assert '書き方「函館競輪」函館→青森・FAXの番号「0138000001」函館→青森' in msg and '見張りは止めない' in msg and '対処: 開催場マスタ.csv の重なっている行を直し' in msg
    assert kw['dups'] == [dict(種類='書き方', 値='函館競輪', 前の場='函館', 後の場='青森'), dict(種類='FAXの番号', 値='0138000001', 前の場='函館', 後の場='青森')]
    s2 = config.Settings(path='', roster_file='', venue_master=testcfg.get('開催場マスタ'), tesseract='', win_tmp='', ai_key_file='', work_db='')
    rec2 = Said()
    assert startup.check_venues(s2, rec2).dups == []  # type: ignore[arg-type]
    assert 'venue_dup' not in rec2.evs()
