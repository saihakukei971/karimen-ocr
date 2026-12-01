"""照合と AI の確かめの、2026-10-10 開発の基準との照合で直した動きの試験（AIの控え・使用量・料金・見分け）。本物の AI には送らない（送り口は身代わり）。読み取りの部品も使わない。
・A1：AIの答えの控え（ai_cache.json）が壊れていても、「注意」を出して空の控えから続け、書くときは一時ファイルから置き替える
・A3：AI使用量.json が読めないときは、起動のとき（setup）にAIを止め、problems に理由と対処を残す
・A8：料金の単価と為替を設定.json から読み、既定の単価は既定のモデルのときだけ使う。単価が分からないときは見込みの額で数える
・C3：送り方の誤り（400・404）の見分けを1か所にし、AiSettings の既定の値を1か所にした"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import dataclasses
import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import test_ai_send  # noqa: E402  AIの送り口の身代わり（Fake）と、AIに送る行を持つ結果の CSV を作る道具（make）
from test_ai_send import Fake, make  # noqa: E402
from judge.ai import check as ai_check, parts as ai_parts  # noqa: E402
from judge.ai.usage import AiUsage  # noqa: E402
from judge.ai.send.gemini import GeminiSender  # noqa: E402

ANSWER = dict(整理番号='10', 登録番号='15000', 期='', 姓名='', 級班='', 年齢='', 読めない項目=[])  # 身代わりのAIが返す答え


# ---- A1：AIの答えの控え ----


def test_broken_cache_starts_empty_with_warning(tmp_path: Path) -> None:
    """控えが壊れているとき、例外にせず「注意」（ev='ai_cache_bad'）を出し、空の控えから送り直して、読める控えに書き直すことを確かめる"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    (tmp_path / 'ai_cache.json').write_text('{壊れた', encoding='utf-8')
    ai.client = Fake(answer=ANSWER)
    said: list[Any] = []
    ai.run(p, str(tmp_path), job, log=said.append)
    bad = [m for m in said if getattr(m, 'ev', '') == 'ai_cache_bad']
    assert len(bad) == 1 and bad[0].kubun == '注意' and 'JSONDecodeError' in bad[0] and '読み取りは続ける' in bad[0] and '対処' in bad[0]
    assert ai.client.calls == 2
    assert len(json.load(open(tmp_path / 'ai_cache.json', encoding='utf-8'))) == 2  # 読める控えに書き直した
    assert not os.path.exists(tmp_path / 'ai_cache.json.tmp')  # 一時ファイルは残らない


def test_cache_not_a_dict_starts_empty(tmp_path: Path) -> None:
    """控えの中身が辞書でない（JSON としては読める）ときも、「注意」を出して空の控えから始めることを確かめる"""
    said: list[Any] = []
    cf = tmp_path / 'ai_cache.json'
    cf.write_text('[1, 2]', encoding='utf-8')
    assert ai_check._load_cache(str(cf), said.append) == {}
    assert said[0].ev == 'ai_cache_bad' and '中身の形が違う' in said[0]


def test_cache_write_keeps_old_file_when_interrupted(tmp_path: Path) -> None:
    """控えを書く途中で失敗したとき（JSON にできない値）、前の控えはそのまま残る（一時ファイルから置き替える）ことを確かめる"""
    cf = tmp_path / 'ai_cache.json'
    cf.write_text('{"a": {"整理番号": "1"}}', encoding='utf-8')
    with pytest.raises(TypeError):
        ai_check._save_cache(str(cf), {'b': object()})
    assert json.load(open(cf, encoding='utf-8')) == {'a': {'整理番号': '1'}}


# ---- A3・A8：起動のときの確かめと料金 ----


def _key(tmp_path: Path) -> str:
    """AIのキーのファイル（中身は身代わり。送らないので本物でなくてよい）を作って場所を返す"""
    k = tmp_path / 'key.txt'
    k.write_text('dummy-key')
    return str(k)


def test_setup_stops_ai_when_usage_file_is_broken(tmp_path: Path) -> None:
    """AI使用量.json が壊れているとき、setup がAIを止め（送り先なし）、problems に ev='ai_usage_bad' と、何が起きたか・読み取りは続く・対処を残すことを確かめる"""
    (tmp_path / 'AI使用量.json').write_text('{壊れた', encoding='utf-8')
    ai = ai_check.AiChecker.setup({}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.client is None and not ai.enabled
    assert [ev for ev, _ in ai.problems] == ['ai_usage_bad']
    msg = ai.problems[0][1]
    assert 'AIでの読み直しを止めた' in msg and '読み取りは続ける' in msg and '対処' in msg and 'JSONDecodeError' in msg
    assert ai.run('無い.csv', str(tmp_path), test_ai_send.PdfJob()) == 0  # 送り先が無いので何もしない（結果のCSVも読まない）


@pytest.mark.parametrize(
    'content,why',
    [
        ('[1]', '中身の形が違う'),
        (json.dumps({time.strftime('%Y-%m-%d'): {'回数': 'x', '円': 0, '送った行': 0, '確定にした行': 0}}), '回数'),
        (json.dumps({time.strftime('%Y-%m-%d'): {'回数': 1}}), '円'),
    ],
)
def test_usage_problem_kinds(tmp_path: Path, content: str, why: str) -> None:
    """AI使用量.json の中身の形が違う・今日の項目が数でない・項目が無いときに、理由の文を返すことを確かめる"""
    f = tmp_path / 'AI使用量.json'
    f.write_text(content, encoding='utf-8')
    got = AiUsage(str(f), 100, 2000, 0.6).problem()
    assert got is not None and why in got


def test_usage_ok_has_no_problem(tmp_path: Path) -> None:
    """AI使用量.json が無い（初めての日）・正しいときは問題なし、setup の problems も空であることを確かめる"""
    assert AiUsage(str(tmp_path / 'AI使用量.json'), 100, 2000, 0.6).problem() is None
    AiUsage(str(tmp_path / 'AI使用量.json'), 100, 2000, 0.6).add(回数=1, 円=0.4)
    assert AiUsage(str(tmp_path / 'AI使用量.json'), 100, 2000, 0.6).problem() is None
    ai = ai_check.AiChecker.setup({}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.enabled and ai.problems == []


def test_price_settings_from_json(tmp_path: Path) -> None:
    """設定.json の単価・為替の3項目が AiSettings に入り、書かなければ既定のモデルは前の直書きの単価（0.75・3.75ドル／100万トークン、1ドル160円）になることを確かめる"""
    d = ai_check.AiSettings.from_conf({}, str(tmp_path))
    assert d.model == 'gemini-3.8-flash' and d.token_yen() == (0.75 / 1e6, 3.75 / 1e6) and d.yen_per_usd == 160
    c = ai_check.AiSettings.from_conf({'AIの単価_入力_100万トークン_ドル': 1.5, 'AIの単価_出力_100万トークン_ドル': 6, 'AIの為替_円': 150}, str(tmp_path))
    assert c.token_yen() == (1.5 / 1e6, 6 / 1e6) and c.yen_per_usd == 150.0


def test_default_model_cost_is_same_as_before(tmp_path: Path) -> None:
    """既定のモデルの1回の額が、前の直書きの式（(入力×0.75/1e6＋出力×3.75/1e6)×160）と同じ値で使用量に入ることを確かめる（ふだんの記録を変えない）"""
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json')), test_ai_send.ROSTER, Fake(answer=ANSWER))
    assert ai.ask(b'png') == ANSWER
    u = next(iter(json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8')).values()))
    assert u['円'] == round(0 + (1000 * (0.75 / 1e6) + 50 * (3.75 / 1e6)) * 160, 3)


def test_unknown_model_price_counts_estimate(tmp_path: Path) -> None:
    """既定の単価を持たないモデルで単価を書いていないとき、setup の problems に ev='ai_price_unknown' が入り、AIは使い、1回ごとに見込みの額で数えることを確かめる"""
    ai = ai_check.AiChecker.setup({'AIのモデル': '別のモデル', 'AIの1回の見込み_円': 0.9}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.enabled and [ev for ev, _ in ai.problems] == ['ai_price_unknown']
    msg = ai.problems[0][1]
    assert '別のモデル' in msg and '読み取りは続ける' in msg and '対処' in msg and '0.9円' in msg
    ai.client = Fake(answer=ANSWER)
    ai.ask(b'png')
    u = next(iter(json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8')).values()))
    assert u['円'] == 0.9


def test_other_model_with_prices_uses_them(tmp_path: Path) -> None:
    """既定でないモデルでも、単価を2つとも書けば問題なしで、その単価と為替で数えることを確かめる"""
    conf = {'AIのモデル': '別のモデル', 'AIの単価_入力_100万トークン_ドル': 2.0, 'AIの単価_出力_100万トークン_ドル': 10.0, 'AIの為替_円': 100}
    ai = ai_check.AiChecker.setup(conf, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.problems == []
    ai.client = Fake(answer=ANSWER)
    ai.ask(b'png')
    u = next(iter(json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8')).values()))
    assert u['円'] == round((1000 * 2.0 / 1e6 + 50 * 10.0 / 1e6) * 100, 3)


def test_only_one_price_for_other_model_is_unknown(tmp_path: Path) -> None:
    """既定でないモデルで単価を片方しか書いていないときは、単価が分からない扱いになることを確かめる"""
    s = ai_check.AiSettings.from_conf({'AIのモデル': '別のモデル', 'AIの単価_入力_100万トークン_ドル': 2.0}, str(tmp_path))
    assert s.token_yen() is None


# ---- C3：見分けと既定の値を1か所に ----


def test_bad_request_is_judged_the_same_for_retry_and_record(tmp_path: Path) -> None:
    """送り方の誤りの見分けが、送り直しの判断と記録に出す種類で同じになることを確かめる
    （前は「文の途中に400がある」エラーを、記録では送り方の誤り、送り直しでは通信の失敗として扱い、食い違っていた）"""
    for e, bad in ((Exception('400 INVALID_ARGUMENT'), True), (Exception('404 NOT_FOUND'), True), (Exception('upstream said 400 bad'), False), (ConnectionError('connect failed'), False)):
        assert GeminiSender.bad_request(e) is bad, e
        assert (ai_parts._kind(e, GeminiSender(None)) == '送り方の誤り') is bad, e
        fake = Fake(error=e)
        ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / f'u{id(e)}.json'), tries=3, retry_wait_sec=0.0), test_ai_send.ROSTER, fake)
        ai.ask(b'png')
        assert fake.calls == (1 if bad else 3), e  # 送り方の誤りだけは送り直さない


def test_ai_settings_defaults_in_one_place(tmp_path: Path) -> None:
    """設定.json に何も書かないときの AiSettings が、欄の既定の値と同じになる（既定の値は1か所）ことを確かめる"""
    assert ai_check.AiSettings.from_conf({}, str(tmp_path)) == ai_check.AiSettings(usage_file=os.path.join(str(tmp_path), 'AI使用量.json'))
    names = {f.name for f in dataclasses.fields(ai_check.AiSettings)}
    # 設定の項目は欄と1対1（other_model・dropped_prices は書いた項目でなく、送り先と合わないモデル・単価を外した印。2026-10-19）
    assert {field for field, _ in ai_check.CONF_KEYS.values()} == names - {'usage_file', 'other_model', 'dropped_prices'}
