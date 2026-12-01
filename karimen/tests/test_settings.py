"""端末ごとに変わる場所を設定.json から読む所（common/config.py の Settings）の試験（2026-10-09）。
正常：項目がそろえば環境変数に入る／異常：設定.json が無い・壊れている・項目が足りないときは、理由を出して止まる（黙って別の場所を使わない）
2026-10-10 足した：C1 読み取りの部品の調整を設定.json から環境変数へ（手で入れた環境変数が勝つ）・B6 止まる理由の README の見出し・
C2 名簿の現役とみなす出走日（名簿づくりの --workdb が使う）・「Tesseractの待ち_秒」の形の確かめ"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import json
import re
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import config  # noqa: E402
from data import make_roster  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # リポジトリの直下
ALL_ENV = ['OCR_CONF', 'OCR_TESS_TIMEOUT'] + list(config.NEEDED.values()) + list(config.EXTRA.values()) + list(config.SHARED.values()) + list(config.TUNING.values())

FULL = {k: f'/x/{i}' for i, k in enumerate(config.NEEDED)}


def write(tmp_path: Path, c: dict[str, str]) -> str:
    """設定の中身 c を tmp_path の設定.json（BOM付き）に書き、その場所を返す"""
    p = tmp_path / '設定.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    return str(p)


def test_load_sets_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """項目のそろった設定.json を読むと、それぞれの場所が Settings に入り、部品が読む環境変数（手元のDBを含む）にも入ることを確かめる"""
    for e in list(config.NEEDED.values()) + list(config.EXTRA.values()):
        monkeypatch.delenv(e, raising=False)
    s = config.Settings.load(write(tmp_path, dict(FULL, 名簿_手元のDB='/x/db')))
    assert s.raw['開催場マスタ'] == FULL['開催場マスタ']
    assert (s.roster_file, s.venue_master, s.tesseract, s.win_tmp, s.ai_key_file, s.work_db) == (
        FULL['名簿ファイル'],
        FULL['開催場マスタ'],
        FULL['Tesseractの場所'],
        FULL['Windowsの一時フォルダ'],
        FULL['AIのキーのファイル'],
        '/x/db',
    )
    for k, e in config.NEEDED.items():
        assert os.environ[e] == FULL[k]
    assert os.environ['OCR_WORKDB'] == '/x/db'
    assert config.need('OCR_TESS') == FULL['Tesseractの場所']


def test_missing_file(tmp_path: Path) -> None:
    """設定.json が無いときは「設定.json が見つからない」で止まることを確かめる"""
    with pytest.raises(SystemExit, match='設定.json が見つからない'):
        config.Settings.load(str(tmp_path / 'ない.json'))


def test_broken_json(tmp_path: Path) -> None:
    """設定.json が途中で切れていて読めないときは「設定.json が読めない」で止まることを確かめる"""
    p = tmp_path / '設定.json'
    p.write_text('{"名簿ファイル": ', encoding='utf-8')
    with pytest.raises(SystemExit, match='設定.json が読めない'):
        config.Settings.load(str(p))


def test_missing_keys(tmp_path: Path) -> None:
    """項目が足りないときは、足りない項目の名前を並べて止まることを確かめる"""
    c = dict(FULL)
    del c['Tesseractの場所'], c['AIのキーのファイル']
    with pytest.raises(SystemExit, match='項目が無い: Tesseractの場所・AIのキーのファイル'):
        config.Settings.load(write(tmp_path, c))


def test_need_without_load(monkeypatch: pytest.MonkeyPatch) -> None:
    """設定.json を読まずに場所を求めた（環境変数が無い）ときは、その項目の名前を出して止まることを確かめる"""
    monkeypatch.delenv('OCR_WINTMP', raising=False)
    with pytest.raises(SystemExit, match='Windowsの一時フォルダ'):
        config.need('OCR_WINTMP')


def test_from_env_same_as_load(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """環境変数から作った Settings が、設定.json を読んで作った物と同じになることを確かめる"""
    for e in list(config.NEEDED.values()) + list(config.EXTRA.values()) + list(config.SHARED.values()):
        monkeypatch.delenv(e, raising=False)
    s = config.Settings.load(write(tmp_path, FULL))
    assert config.Settings.from_env() == s  # 別の処理として動いた側も、入口と同じ場所を受け取る


def keep_env(monkeypatch: pytest.MonkeyPatch, keep: tuple[str, ...] = ()) -> None:
    """設定.json を読むと入る環境変数を、試験の後に元へ戻すよう覚えさせ、keep 以外は外しておく（ほかの試験へ値を漏らさない）"""
    for e in ALL_ENV:
        monkeypatch.setenv(e, os.environ.get(e, '-'))  # 今の値（無ければ仮の値）を入れて、試験の後に元の状態へ戻るようにする
        if e not in keep:
            monkeypatch.delenv(e)


def write_conf(tmp_path: Path, **kw: Any) -> str:
    """必須の場所の項目のそろった設定.json を tmp_path に書き、場所を返す（kw で項目を足す・差し替える）"""
    c: dict[str, Any] = {k: str(tmp_path / f'x{i}') for i, k in enumerate(config.NEEDED)}
    c['名簿ファイル'] = str(tmp_path / '名簿.csv')
    c.update(kw)
    p = tmp_path / '設定.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8-sig')
    return str(p)


# ===== C1・B6 設定.json を読む所


def test_c1_tuning_goes_to_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """読み取りの部品の調整を設定.json に書けば環境変数に入り、書かなければ入れない（部品の既定のまま）ことを確かめる"""
    keep_env(monkeypatch)
    config.Settings.load(write_conf(tmp_path))
    assert all(e not in os.environ for e in config.TUNING.values())
    c = {'読み取りのスレッド数': 6, '場所探しの大きさ': 1800, '文字読みの最低幅': 80, '照合の読み直しの文字読みの最低幅': 64, '場所探しの部品': 'onnxruntime'}
    config.Settings.load(write_conf(tmp_path, **c))
    assert [os.environ[config.TUNING[k]] for k in c] == ['6', '1800', '80', '64', 'onnxruntime']


def test_c1_hand_set_env_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """環境変数を手で入れてあるときは、設定.json の値で上書きしない（試験の上書き用）ことを確かめる"""
    keep_env(monkeypatch, keep=('OCR_THREADS',))
    monkeypatch.setenv('OCR_THREADS', '2')
    config.Settings.load(write_conf(tmp_path, 読み取りのスレッド数=6, 場所探しの大きさ=1800))
    assert os.environ['OCR_THREADS'] == '2' and os.environ['OCR_DET'] == '1800'


@pytest.mark.parametrize('key,val', [('読み取りのスレッド数', 0), ('場所探しの大きさ', '2000'), ('文字読みの最低幅', True), ('場所探しの部品', 'openvno')])
def test_c1_bad_values_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, val: Any) -> None:
    """値の形が違う（0・文字の数・真偽・知らない部品の名前）ときは、どの項目かを出して止まり、環境変数には入れないことを確かめる"""
    keep_env(monkeypatch)
    with pytest.raises(SystemExit, match=f'値の形が違う: 「{key}」'):
        config.Settings.load(write_conf(tmp_path, **{key: val}))
    assert config.TUNING[key] not in os.environ


def test_b6_stop_message_points_to_real_heading(tmp_path: Path) -> None:
    """項目が無いときの止まる理由が、README の実際の見出し「設定.json の全項目」を指すことを確かめる"""
    readme = open(os.path.join(ROOT, 'README.md'), encoding='utf-8').read()
    assert re.search(r'^## (［[^］]*］)?設定\.json の全項目$', readme, re.M)  # 見出しの頭の確かさの［ ］は付いていてよい
    p = tmp_path / '設定.json'
    p.write_text('{}', encoding='utf-8')
    with pytest.raises(SystemExit, match='README の「設定.json の全項目」'):
        config.Settings.load(str(p))


def test_c2_active_since_from_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """「名簿_現役とみなす出走日」が既定（2024/01/01）なら前と同じ選手が現役になり、書けばその日で数え、形が違えば止まることを確かめる"""
    keep_env(monkeypatch)
    db = tmp_path / 'work.db'
    con = sqlite3.connect(db)
    con.execute('create table nvis_race_entry_players (scode, sname, sage, sclass, rdate)')
    con.executemany('insert into nvis_race_entry_players values (?,?,?,?,?)', [(1, '古い', 40, 'A1', '2023/12/31'), (2, '新しい', 30, 'S1', '2024/01/02')])
    con.commit()
    con.close()
    monkeypatch.setenv('OCR_WORKDB', str(db))
    s = config.Settings.load(write_conf(tmp_path))
    assert s.active_since == '2024/01/01' == config.ACTIVE_SINCE
    act = {r['登録番号']: r['現役'] for r in make_roster.from_workdb(s.active_since, lambda m: None)}
    assert act == {'1': '0', '2': '1'}
    s2 = config.Settings.load(write_conf(tmp_path, 名簿_現役とみなす出走日='2023/01/01'))
    assert {r['登録番号']: r['現役'] for r in make_roster.from_workdb(s2.active_since, lambda m: None)} == {'1': '1', '2': '1'}
    for bad in ('2024-01-01', '2024/13/01', 20240101):
        with pytest.raises(SystemExit, match='名簿_現役とみなす出走日'):
            config.Settings.load(write_conf(tmp_path, 名簿_現役とみなす出走日=bad))


@pytest.mark.parametrize('val', ['十秒', '10', 0, -1, True, None, [10]])
def test_tess_timeout_bad_value_stops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, val: Any) -> None:
    """「Tesseractの待ち_秒」が数でない・0以下なら、項目の名前と書いた値と直し方の1行で止まり、環境変数に入れないことを確かめる
    （2026-10-10。前は数でないと ValueError の例外の流れで止まり、0以下は通った）"""
    keep_env(monkeypatch)
    with pytest.raises(SystemExit, match=re.escape(f'「Tesseractの待ち_秒」の形が違う（{val!r}）。対処: 0より大きい数')):
        config.Settings.load(write_conf(tmp_path, Tesseractの待ち_秒=val))
    assert 'OCR_TESS_TIMEOUT' not in os.environ and 'OCR_ROSTER' not in os.environ


@pytest.mark.parametrize('val,want', [(None, 10.0), (2.5, 2.5), (30, 30.0)])
def test_tess_timeout_good_value(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, val: Any, want: float) -> None:
    """「Tesseractの待ち_秒」は、書かなければ既定の10秒、正の数ならその秒になり、環境変数にも入ることを確かめる"""
    keep_env(monkeypatch)
    s = config.Settings.load(write_conf(tmp_path, **({} if val is None else {'Tesseractの待ち_秒': val})))
    assert s.tess_timeout == want and os.environ['OCR_TESS_TIMEOUT'] == str(want)
