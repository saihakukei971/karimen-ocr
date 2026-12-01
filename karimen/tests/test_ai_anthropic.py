"""Anthropic の送り口（judge/ai/send/anthropic.py）と、送り先の切り替えの試験（2026-10-19）。本物の AI には送らない（httpx の送り先は身代わり）。
・現場の操作：両方のキーのファイルを置き、設定.json の「AIの送り先」の1語だけを替えると、送り口・キー・モデル・単価が送り先に合う物になる。
  1語の書き揺れ（全角・大文字・空白）でも止まらない。キーを BOM 付きで保存しても送れる
・起動の記録に出す物：知らない送り先・Anthropic のキーのファイルが無い・キーの形が違う（AIを止める。読み取りは続ける）、
  「AIのモデル」がほかの送り先の物（送り先の既定を使う）
・Anthropic の送り口：送る中身（画像・指示文・答えの形・考える量・temperature を送らない）、答えの読み替え、断られたときの見分け
・AIに読ませる所（ask）を Anthropic の送り口で通したときの、料金の数え方・送り直す／送り直さない・送り先が示した待ち秒"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import base64
import dataclasses
import json
import os
import sys
import threading
import time

import httpx
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
import test_ai_send  # noqa: E402  名簿（ROSTER）と PDF1本の入れ物（PdfJob）
from judge.ai import check as ai_check, parts as ai_parts  # noqa: E402
from judge.ai.prompt import RSCHEMA, SCHEMA  # noqa: E402
from judge.ai.send import Reply, make  # noqa: E402
from judge.ai.send.anthropic import AnthropicError, AnthropicSender, strict_schema  # noqa: E402
from judge.ai.send.gemini import GeminiSender  # noqa: E402

ANSWER = dict(整理番号='10', 登録番号='15000', 期='', 姓名='', 級班='', 年齢='', 読めない項目=[])  # 身代わりの送り先が返す答え
KEY = 'sk-ant-api03-dummy'  # Anthropic のキーの形の身代わり（送らないので本物でなくてよい）


def _keys(tmp_path: 'Path', anthropic_key: str = KEY + '\n', bom: bool = False) -> 'tuple[str, str]':
    """Gemini と Anthropic のキーのファイル（中身は身代わり）を作り、(Gemini の場所, Anthropic の場所) を返す。bom なら Anthropic の方を BOM 付きで書く"""
    g, a = tmp_path / 'gemini_key.txt', tmp_path / 'anthropic_key.txt'
    g.write_text('gemini-dummy\n')
    a.write_bytes((b'\xef\xbb\xbf' if bom else b'') + anthropic_key.encode('utf-8'))
    return str(g), str(a)


def _setup(tmp_path: 'Path', conf: 'dict[str, Any]', gemini_key: str) -> 'ai_check.AiChecker':
    """設定（conf）と Gemini のキーの場所で、見張りの起動と同じく AiChecker を作る"""
    return ai_check.AiChecker.setup(conf, str(tmp_path), gemini_key, test_ai_send.ROSTER)


class _Http:
    """httpx の送り先の身代わり。決めた答え（番号・本文・見出し）を返し、送られた中身を覚え、呼ばれた回数を数える"""

    def __init__(self, status: int = 200, body: 'Any' = None, headers: 'dict[str, str] | None' = None) -> None:
        """返す番号・本文（dict・list なら JSON にする。例外なら上げる）・見出しを覚える"""
        self.status = status
        self.body = body
        self.headers = headers or {}
        self.calls = 0
        self.got: 'dict[str, Any]' = {}
        self.lock = threading.Lock()

    def post(self, url: str, json: 'Any' = None, headers: 'dict[str, str] | None' = None) -> httpx.Response:
        """送られた中身を覚えて、決めた答えを返す"""
        with self.lock:
            self.calls += 1
        self.got = {'url': url, 'json': json, 'headers': headers}
        if isinstance(self.body, Exception):
            raise self.body
        req = httpx.Request('POST', url)
        if isinstance(self.body, (dict, list)):
            return httpx.Response(self.status, json=self.body, headers=self.headers, request=req)
        return httpx.Response(self.status, text=self.body or '', headers=self.headers, request=req)


def _ok(answer: 'dict[str, Any]', stop: str = 'end_turn') -> 'dict[str, Any]':
    """Anthropic の答えの本文（考えた分のブロックの後に、答えの JSON の文のブロック）"""
    return {
        'content': [{'type': 'thinking', 'thinking': '', 'signature': 'x'}, {'type': 'text', 'text': json.dumps(answer, ensure_ascii=False)}],
        'stop_reason': stop,
        'usage': {'input_tokens': 1000, 'output_tokens': 50},
    }


def _body(kind: str, msg: str) -> 'dict[str, Any]':
    """Anthropic の断りの本文"""
    return {'type': 'error', 'error': {'type': kind, 'message': msg}}


def _err(status: int, kind: str, msg: str, headers: 'dict[str, str] | None' = None) -> AnthropicError:
    """身代わりの送り先に断らせ、送り口が上げた AnthropicError を返す"""
    with pytest.raises(AnthropicError) as got:
        AnthropicSender(_Http(status, _body(kind, msg), headers), 'k').send('m', b'png', 'p', SCHEMA)
    return got.value


# 送り先の切り替え（現場の操作）


def test_switch_by_one_word(tmp_path: 'Path') -> None:
    """両方のキーを置いた同じ設定で「AIの送り先」の1語だけ替えると、送り口・キー・モデル・単価が送り先に合う物になる。problems は空"""
    gkey, akey = _keys(tmp_path)
    conf = {'AIの送り先': 'gemini', 'AIのキーのファイル_Anthropic': akey}
    g = _setup(tmp_path, conf, gkey)
    assert isinstance(g.client, GeminiSender) and g.cfg.model == 'gemini-3.8-flash' and g.problems == []
    assert g.token_price == (0.75 / 1e6, 3.75 / 1e6)
    a = _setup(tmp_path, dict(conf, AIの送り先='anthropic'), gkey)
    assert isinstance(a.client, AnthropicSender) and a.client.key == KEY and a.problems == []
    assert a.cfg.model == 'claude-haiku-5-5' and a.token_price == (0.10 / 1e6, 0.50 / 1e6)


def test_sender_word_variants(tmp_path: 'Path') -> None:
    """「AIの送り先」の書き揺れ（大文字・全角・前後の空白）でも同じ送り先になる"""
    gkey, akey = _keys(tmp_path)
    for word in ('Anthropic', ' ANTHROPIC ', 'ａｎｔｈｒｏｐｉｃ', 'anthropic\n'):
        a = _setup(tmp_path, {'AIの送り先': word, 'AIのキーのファイル_Anthropic': akey}, gkey)
        assert isinstance(a.client, AnthropicSender) and a.problems == [], word
    assert isinstance(_setup(tmp_path, {'AIの送り先': 'Ｇｅｍｉｎｉ'}, gkey).client, GeminiSender)


def test_key_with_bom_and_blank_lines(tmp_path: 'Path') -> None:
    """メモ帳で BOM 付きで保存したキー・前後の空行があるキーも、頭の BOM と空白を除いて送る"""
    gkey, akey = _keys(tmp_path, anthropic_key='\r\n' + KEY + '\r\n\r\n', bom=True)
    a = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey}, gkey)
    assert isinstance(a.client, AnthropicSender) and a.client.key == KEY and a.problems == []


def test_anthropic_key_missing_stops_ai(tmp_path: 'Path') -> None:
    """Anthropic にしたのにキーの項目が無い・ファイルが無いときは、AIを止め、problems に ev='ai_key_missing' と場所・読み取りは続く・対処を残す"""
    gkey, _ = _keys(tmp_path)
    a = _setup(tmp_path, {'AIの送り先': 'anthropic'}, gkey)
    assert not a.enabled and [ev for ev, _ in a.problems] == ['ai_key_missing']
    assert 'AIのキーのファイル_Anthropic」が無い' in a.problems[0][1] and '読み取りは続ける' in a.problems[0][1] and '対処' in a.problems[0][1]
    b = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': str(tmp_path / '無い.txt')}, gkey)
    assert not b.enabled and [ev for ev, _ in b.problems] == ['ai_key_missing'] and '無い.txt' in b.problems[0][1]
    assert b.run('無い.csv', str(tmp_path), test_ai_send.PdfJob()) == 0  # 送り口が無いので何もしない


def test_anthropic_key_wrong_shape_stops_ai(tmp_path: 'Path') -> None:
    """キーの形が違う（Gemini のキーを貼った・説明の文ごと貼った・全角が混じる・2回貼った・UTF-8 で読めない）ときは、AIを止め、ev='ai_key_bad' と場所・対処を残す。
    前後の空白（全角の空白も）は除くので、形が違う扱いにはしない"""
    for i, text in enumerate(('AIzaSyDummyGeminiKey', 'キー: ' + KEY, 'ｓｋ-ant-api03-dummy', KEY + ' ' + KEY)):
        gkey, akey = _keys(tmp_path, anthropic_key=text)
        a = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey}, gkey)
        assert not a.enabled and [ev for ev, _ in a.problems] == ['ai_key_bad'], i
        assert akey in a.problems[0][1] and '対処' in a.problems[0][1] and '読み取りは続ける' in a.problems[0][1]
    gkey, akey = _keys(tmp_path)
    open(akey, 'wb').write(b'sk-ant-\x82\xa0')  # Shift_JIS の字が混じる
    a = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey}, gkey)
    assert not a.enabled and [ev for ev, _ in a.problems] == ['ai_key_bad']


def test_unknown_sender_found_before_key(tmp_path: 'Path') -> None:
    """知らない送り先は、Gemini のキーが無くても ai_sender_unknown を出す（前はキーが無いと何も出さずにAIを使わなかった）"""
    a = _setup(tmp_path, {'AIの送り先': 'antropic'}, str(tmp_path / '無い.txt'))
    assert not a.enabled and [ev for ev, _ in a.problems] == ['ai_sender_unknown'] and 'antropic' in a.problems[0][1]


def test_gemini_key_missing_is_as_before(tmp_path: 'Path') -> None:
    """Gemini のキーが無いときは前からの通り、記録に出さずにAIを使わない。AIを使わない設定なら何が欠けても記録に出さない"""
    assert _setup(tmp_path, {}, str(tmp_path / '無い.txt')).problems == []
    b = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIで読み直す': False}, str(tmp_path / '無い.txt'))
    assert not b.enabled and b.problems == []


def test_other_senders_model_is_replaced(tmp_path: 'Path') -> None:
    """「AIのモデル」がほかの送り先のモデルのまま送り先だけ替えたとき、送り先の既定のモデルと単価を使い（書いた単価も使わない）、problems に ev='ai_model_other' を残す。
    AIを使わない（キーが無い）ときは出さない"""
    gkey, akey = _keys(tmp_path)
    conf = {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey, 'AIのモデル': 'gemini-3.8-flash', 'AIの単価_入力_100万トークン_ドル': 0.75, 'AIの単価_出力_100万トークン_ドル': 3.75}
    a = _setup(tmp_path, conf, gkey)
    assert a.enabled and a.cfg.model == 'claude-haiku-5-5' and a.token_price == (0.10 / 1e6, 0.50 / 1e6)
    assert [ev for ev, _ in a.problems] == ['ai_model_other'] and 'gemini-3.8-flash' in a.problems[0][1] and '対処' in a.problems[0][1]
    b = _setup(tmp_path, {'AIの送り先': 'gemini', 'AIのモデル': 'claude-haiku-5-5'}, gkey)
    assert b.cfg.model == 'gemini-3.8-flash' and [ev for ev, _ in b.problems] == ['ai_model_other']
    assert _setup(tmp_path, {'AIの送り先': 'gemini', 'AIのモデル': 'claude-haiku-5-5'}, str(tmp_path / '無い.txt')).problems == []


def test_prices_without_model_belong_to_gemini(tmp_path: 'Path') -> None:
    """「AIのモデル」の行が無い単価の行は gemini の物とみなす：gemini ではそのまま使い、anthropic では使わず既定の単価で数え、ev='ai_price_other' を出す"""
    gkey, akey = _keys(tmp_path)
    prices = {'AIの単価_入力_100万トークン_ドル': 1.5, 'AIの単価_出力_100万トークン_ドル': 6.0, 'AIのキーのファイル_Anthropic': akey}
    g = _setup(tmp_path, dict(prices, AIの送り先='gemini'), gkey)
    assert g.token_price == (1.5 / 1e6, 6.0 / 1e6) and g.problems == []
    a = _setup(tmp_path, dict(prices, AIの送り先='anthropic'), gkey)
    assert a.token_price == (0.10 / 1e6, 0.50 / 1e6) and [ev for ev, _ in a.problems] == ['ai_price_other'] and '対処' in a.problems[0][1]
    b = _setup(tmp_path, dict(prices, AIの送り先='anthropic', AIのモデル='claude-haiku-5-5'), gkey)
    assert b.token_price == (1.5 / 1e6, 6.0 / 1e6) and b.problems == []  # モデルの行も書けば、その単価を使う


def test_own_model_is_kept(tmp_path: 'Path') -> None:
    """送り先に合うモデル（既定でない物）を書けば、そのモデルを使い、problems は単価が分からない物だけ"""
    gkey, akey = _keys(tmp_path)
    a = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey, 'AIのモデル': 'claude-sonnet-5-5'}, gkey)
    assert a.cfg.model == 'claude-sonnet-5-5' and [ev for ev, _ in a.problems] == ['ai_price_unknown']


def test_make_anthropic() -> None:
    """make('anthropic') は Anthropic の送り口を、1回の待ち秒を httpx の待ち時間にして作る"""
    s = make('anthropic', 'k', 7.0)
    assert isinstance(s, AnthropicSender) and s.key == 'k' and s.client.timeout.read == 7.0


# Anthropic の送り口


def test_send_body_and_reply() -> None:
    """送る中身（場所・キー・版・モデル・画像・指示文・答えの形・考える量）と、答えの読み替え（文のブロックだけ・使用量）。temperature は送らない"""
    h = _Http(200, _ok(ANSWER))
    r = AnthropicSender(h, 'the-key').send('claude-haiku-5-5', b'\x89PNG', '指示文', SCHEMA)
    assert r == Reply(json.dumps(ANSWER, ensure_ascii=False), 1000, 50)
    assert h.got['url'] == 'https://api.anthropic.com/v1/messages'
    assert h.got['headers']['x-api-key'] == 'the-key' and h.got['headers']['anthropic-version'] == '2023-06-01'
    body = h.got['json']
    assert body['model'] == 'claude-haiku-5-5' and 'temperature' not in body and body['output_config']['effort'] == 'low'
    img, txt = body['messages'][0]['content']
    assert img['source'] == {'type': 'base64', 'media_type': 'image/png', 'data': base64.b64encode(b'\x89PNG').decode()} and txt == {'type': 'text', 'text': '指示文'}
    fmt = body['output_config']['format']
    assert fmt['type'] == 'json_schema' and fmt['schema']['additionalProperties'] is False and fmt['schema']['required'] == SCHEMA['required']
    assert 'additionalProperties' not in SCHEMA  # 元の答えの形（Gemini と共通）は書き換えない


def test_strict_schema_nested() -> None:
    """入れ子の object（properties の中・items の中）にも additionalProperties: false を付け、object でない物には付けない"""
    s = strict_schema({'type': 'object', 'properties': {'a': {'type': 'object', 'properties': {}}, 'b': {'type': 'array', 'items': {'type': 'object'}}, 'c': {'type': 'string'}}})
    assert s['additionalProperties'] is False and s['properties']['a']['additionalProperties'] is False
    assert s['properties']['b']['items']['additionalProperties'] is False and 'additionalProperties' not in s['properties']['c']
    assert strict_schema(RSCHEMA)['additionalProperties'] is False


def test_no_answer_stops_and_no_usage() -> None:
    """断った（refusal）・上限で切れた（max_tokens）答えは本文なし（料金は数える）。使用量の無い答えは None。文のブロックが無ければ本文なし"""
    assert AnthropicSender(_Http(200, _ok(ANSWER, stop='refusal')), 'k').send('m', b'p', 'p', SCHEMA) == Reply(None, 1000, 50)
    assert AnthropicSender(_Http(200, _ok(ANSWER, stop='max_tokens')), 'k').send('m', b'p', 'p', SCHEMA) == Reply(None, 1000, 50)
    d = _ok(ANSWER)
    del d['usage']
    assert AnthropicSender(_Http(200, d), 'k').send('m', b'p', 'p', SCHEMA).tokens_in is None
    assert AnthropicSender(_Http(200, {'content': [], 'stop_reason': 'end_turn', 'usage': {'input_tokens': 5, 'output_tokens': 0}}), 'k').send('m', b'p', 'p', SCHEMA) == Reply(None, 5, 0)


def test_error_kinds() -> None:
    """断られたときの見分け：文の頭は番号。残高切れ（402・400 の残高や使う額の文・429 で retry-after なし）は送り方の誤りにしない。
    429 で retry-after あり・529・500 は、送り方の誤りでも残高切れでもない（送り直す）。記録の種類（_kind）も合う"""
    s = AnthropicSender(None, 'k')
    plain = _err(400, 'invalid_request_error', 'messages: bad')
    assert str(plain).startswith('400 invalid_request_error: messages: bad') and s.bad_request(plain) and not s.quota_exhausted(plain)
    assert ai_parts._kind(plain, s) == '送り方の誤り'
    for e in (_err(404, 'not_found_error', 'model: x'), _err(413, 'request_too_large', 'big')):
        assert s.bad_request(e) and not s.quota_exhausted(e)
    key = _err(401, 'authentication_error', 'invalid x-api-key')
    assert s.bad_request(key) and ai_parts._kind(key, s) == 'キーの誤り'
    deny = _err(403, 'permission_error', 'no')
    assert s.bad_request(deny) and ai_parts._kind(deny, s) == '拒否'  # 送り直さない。記録の種類は前からの「拒否」
    for e in (
        _err(400, 'invalid_request_error', 'Your credit balance is too low to access the Anthropic API.'),
        _err(400, 'invalid_request_error', 'You have reached your specified workspace spend limit.'),
        _err(402, 'billing_error', 'payment'),
        _err(429, 'rate_limit_error', 'monthly spend cap'),
    ):
        assert s.quota_exhausted(e) and not s.bad_request(e) and ai_parts._kind(e, s) == '前払いの残高切れ'
    burst = _err(429, 'rate_limit_error', 'Number of requests has exceeded your rate limit', {'retry-after': '3'})
    assert not s.quota_exhausted(burst) and not s.bad_request(burst) and ai_parts._kind(burst, s) == '回数の制限' and burst.retry_after == 3.0
    dated = _err(429, 'rate_limit_error', 'x', {'retry-after': 'Wed, 21 Oct 2026 07:28:00 GMT'})
    assert not s.quota_exhausted(dated) and dated.retry_after == 0.0  # 日時の形の待ちは秒に使わない（残高切れにもしない）
    for e in (_err(529, 'overloaded_error', 'Overloaded'), _err(500, 'api_error', 'x')):
        assert not s.quota_exhausted(e) and not s.bad_request(e)


def test_error_body_not_the_usual_shape() -> None:
    """JSON でない断り（前段で返る 413 など）・JSON でも決まった形でない断り（配列）も、番号を頭にした文にする"""
    with pytest.raises(AnthropicError) as html:
        AnthropicSender(_Http(413, '<html>too large</html>'), 'k').send('m', b'p', 'p', SCHEMA)
    assert str(html.value).startswith('413 ') and 'too large' in str(html.value)
    with pytest.raises(AnthropicError) as arr:
        AnthropicSender(_Http(400, ['x']), 'k').send('m', b'p', 'p', SCHEMA)
    assert str(arr.value).startswith('400 ') and AnthropicSender.bad_request(arr.value)


def test_network_errors_pass_through() -> None:
    """通信の失敗・時間切れは httpx の例外をそのまま上げ、記録の種類は通信の失敗・時間切れ（送り直す）"""
    s = AnthropicSender(None, 'k')
    for e, kind in ((httpx.ConnectError('connect failed'), '通信の失敗'), (httpx.ReadTimeout('timed out'), '時間切れ')):
        with pytest.raises(type(e)):
            AnthropicSender(_Http(body=e), 'k').send('m', b'p', 'p', SCHEMA)
        assert not s.quota_exhausted(e) and not s.bad_request(e) and ai_parts._kind(e, s) == kind


# AIに読ませる所（ask）を Anthropic の送り口で通す


def _checker(tmp_path: 'Path', http: _Http) -> 'ai_check.AiChecker':
    """Anthropic にした AiChecker の送り口を、身代わりの httpx の送り先にした物（やり直しの間隔は短く）"""
    gkey, akey = _keys(tmp_path)
    ai = _setup(tmp_path, {'AIの送り先': 'anthropic', 'AIのキーのファイル_Anthropic': akey}, gkey)
    ai.client = AnthropicSender(http, 'k')
    ai.cfg = dataclasses.replace(ai.cfg, retry_wait_sec=0.01)
    return ai


def _yen(tmp_path: 'Path') -> float:
    """今日の AI使用量.json の額"""
    return next(iter(json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8')).values()))['円']


def test_ask_counts_anthropic_price(tmp_path: 'Path') -> None:
    """答えの JSON を読み、料金を claude-haiku-5-5 の単価（入力0.10・出力0.50ドル／100万トークン）と為替160円で数える"""
    ai = _checker(tmp_path, _Http(200, _ok(ANSWER)))
    assert ai.ask(b'png') == ANSWER
    assert _yen(tmp_path) == round((1000 * 0.10 + 50 * 0.50) / 1e6 * 160, 3)


def test_ask_quota_stops_today(tmp_path: 'Path') -> None:
    """残高切れの答えは送り直さず（1回）、その日は止める"""
    h = _Http(400, _body('invalid_request_error', 'Your credit balance is too low to access the Anthropic API.'))
    ai = _checker(tmp_path, h)
    assert ai.ask(b'png') is None and h.calls == 1 and ai.usage.stopped_today() is not None
    assert ai.fails['前払いの残高切れ'] == 1


def test_ask_bad_request_not_retried_and_overload_retried(tmp_path: 'Path') -> None:
    """送り方の誤り（400）・キーの誤り（401）は送り直さず1回。混み合い（529）は決めた回数（既定3回）まで送り直す"""
    for status, kind in ((400, 'invalid_request_error'), (401, 'authentication_error')):
        bad = _Http(status, _body(kind, 'bad'))
        assert _checker(tmp_path, bad).ask(b'png') is None and bad.calls == 1
    busy = _Http(529, _body('overloaded_error', 'Overloaded'))
    ai = _checker(tmp_path, busy)
    assert ai.ask(b'png') is None and busy.calls == 3 and ai.usage.stopped_today() is None


def test_ask_waits_retry_after(tmp_path: 'Path') -> None:
    """回数の制限（429）で送り先が待ち秒（retry-after: 1）を示したら、やり直しの間隔（0.01秒）より長いその秒を待ってから送り直す"""
    h = _Http(429, _body('rate_limit_error', 'rate'), {'retry-after': '1'})
    ai = _checker(tmp_path, h)
    t0 = time.monotonic()
    assert ai.ask(b'png') is None and h.calls == 3
    assert time.monotonic() - t0 >= 2.0  # 3回送る間に2回、1秒ずつ待つ
