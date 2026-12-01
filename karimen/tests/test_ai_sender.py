"""AIの送り口（judge/ai/send）の試験（2026-10-19）。本物の AI には送らない（google-genai の送り先は身代わり）。
・設定.json に「AIの送り先」が無ければ Gemini の送り口になり、書けば書いた送り先になる
・知らない送り先なら、起動のとき（setup）にAIを止め、problems に理由と対処を残す（読み取りは続ける）
・Gemini の送り口は、答えの使用量を「送った・返ってきた（考えた分を含む）トークン数」に読み替える。使用量の無い答えは None
・残高切れ・送り方の誤りの見分けは送り口に聞く（送り先を替えたとき、その送り先の番号・文で見分けられる）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import test_ai_send  # noqa: E402  名簿（ROSTER）と PDF1本の入れ物（PdfJob）
from judge.ai import check as ai_check, parts as ai_parts  # noqa: E402
from judge.ai.send import Reply, make  # noqa: E402
from judge.ai.send.gemini import GeminiSender  # noqa: E402


def _key(tmp_path: 'Path') -> str:
    """AIのキーのファイル（中身は身代わり。送らないので本物でなくてよい）を作って場所を返す"""
    k = tmp_path / 'key.txt'
    k.write_text('dummy-key')
    return str(k)


def test_default_sender_is_gemini(tmp_path: 'Path') -> None:
    """「AIの送り先」を書いていない設定（今の設定.json）では、Gemini の送り口になり、problems は空のまま"""
    ai = ai_check.AiChecker.setup({}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.cfg.sender == 'gemini' and isinstance(ai.client, GeminiSender) and ai.enabled and ai.problems == []


def test_sender_from_settings(tmp_path: 'Path') -> None:
    """「AIの送り先」に gemini と書けば、Gemini の送り口になる"""
    ai = ai_check.AiChecker.setup({'AIの送り先': 'gemini'}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert isinstance(ai.client, GeminiSender) and ai.problems == []


def test_unknown_sender_stops_ai(tmp_path: 'Path') -> None:
    """知らない送り先のとき、例外にせずAIを止め（送り口なし）、problems に ev='ai_sender_unknown' と、書いた名前・書ける名前・読み取りは続く・対処を残す"""
    ai = ai_check.AiChecker.setup({'AIの送り先': '知らない送り先'}, str(tmp_path), _key(tmp_path), test_ai_send.ROSTER)
    assert ai.client is None and not ai.enabled
    assert [ev for ev, _ in ai.problems] == ['ai_sender_unknown']
    msg = ai.problems[0][1]
    assert '知らない送り先' in msg and 'gemini' in msg and '読み取りは続ける' in msg and '対処' in msg
    assert ai.run('無い.csv', str(tmp_path), test_ai_send.PdfJob()) == 0  # 送り口が無いので何もしない


def test_make_unknown_name_raises() -> None:
    """make は知らない名前で ValueError を上げる（起動の処理が受け止めて AI を止める）"""
    with pytest.raises(ValueError) as bad:  # 2026-10-19 try/except をなくす（精髄 04 I15）。ValueError にならなければ試験が落ちる
        make('知らない送り先', 'dummy-key', 5.0)
    assert '知らない送り先' in str(bad.value)


class _Resp:
    """google-genai の答えの身代わり（本文と使用量）"""

    def __init__(self, text: 'str | None', usage: 'Any') -> None:
        """本文と使用量を覚える"""
        self.text = text
        self.usage_metadata = usage


class _Usage:
    """google-genai の使用量の身代わり（送った分・返ってきた分・考えた分。考えた分は None のこともある）"""

    def __init__(self, prompt: 'int | None', cand: 'int | None', thoughts: 'int | None') -> None:
        """3つの数を覚える"""
        self.prompt_token_count = prompt
        self.candidates_token_count = cand
        self.thoughts_token_count = thoughts


class _Client:
    """google-genai の送り先の身代わり。決めた答えを返し、渡された引数を覚える"""

    def __init__(self, resp: _Resp) -> None:
        """返す答えを覚える"""
        self.models = self
        self.resp = resp
        self.got: 'dict[str, Any]' = {}

    def generate_content(self, **k: 'Any') -> _Resp:
        """引数を覚えて、決めた答えを返す"""
        self.got = k
        return self.resp


def test_gemini_reply_tokens() -> None:
    """Gemini の送り口が、使用量を (送った, 返ってきた＋考えた) に読み替え、モデル・画像・指示文をそのまま渡す。None の項目は0として足す"""
    c = _Client(_Resp('{"整理番号": "10"}', _Usage(1000, 50, 7)))
    r = GeminiSender(c).send('身代わりのモデル', b'png', '指示文', {'type': 'object'})
    assert r == Reply('{"整理番号": "10"}', 1000, 57)
    assert c.got['model'] == '身代わりのモデル' and c.got['contents'][1] == '指示文'
    assert c.got['config'].response_json_schema == {'type': 'object'} and c.got['config'].temperature == 0
    assert GeminiSender(_Client(_Resp('{}', _Usage(None, 3, None)))).send('m', b'png', 'p', {}) == Reply('{}', 0, 3)


def test_gemini_reply_without_usage() -> None:
    """使用量の無い答えは、使用量を None で返す（呼んだ側が1回の見込みの額で数える）"""
    assert GeminiSender(_Client(_Resp(None, None))).send('m', b'png', 'p', {}) == Reply(None, None, None)


def test_kind_asks_the_sender() -> None:
    """送れなかった理由の種類のうち、残高切れ・送り方の誤りは送り口の見分けを使う（Gemini の番号でない送り先でも、その送り先の文で見分けられる）"""

    class Other:
        """番号でなく文で残高切れを知らせる送り先の見分け（例）"""

        @staticmethod
        def quota_exhausted(e: Exception) -> bool:
            """文に credit balance is too low があれば残高切れ"""
            return 'credit balance is too low' in str(e)

        @staticmethod
        def bad_request(e: Exception) -> bool:
            """送り方の誤りは無いことにする"""
            return False

    low = Exception('400 Your credit balance is too low to access the API')
    assert ai_parts._kind(low, Other()) == '前払いの残高切れ'
    assert ai_parts._kind(low, GeminiSender(None)) == '送り方の誤り'  # Gemini の見分けでは頭の 400 で送り方の誤り
    assert ai_parts._kind(Exception('402 RESOURCE_EXHAUSTED prepayment credits are depleted'), GeminiSender(None)) == '前払いの残高切れ'
