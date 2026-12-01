"""Anthropic（Messages API）の送り口（2026-10-19。Gemini と同じ形で足した。新しい部品は入れず、入っている httpx で送る）。
・答えの形：output_config.format（json_schema）で、決めた JSON の形に従わせる
・temperature は送らない（claude-haiku-5-5 などは 1 以外を送ると 400 で断る。公式の移行の手引き 2026-10-19 に確かめた）
・考える量（effort）は low にする（1行を書き写すだけなので。既定のままだと考えた分の時間とトークンが乗る。本物の紙での比べは未確認）
・断られたとき：エラーの文の頭に番号を付けた AnthropicError を上げる（Gemini と同じく、文の頭の番号で見分けるため）"""

import base64
import copy

import httpx

from judge.ai.send import Reply
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

URL = 'https://api.anthropic.com/v1/messages'
API_VERSION = '2023-06-01'
# 1回の答えの上限のトークン数。答えの JSON は短いが、考えた分も同じ上限に入るので余裕を取る
MAX_TOKENS = 4096
EFFORT = 'low'

# 送り方の誤りを表す番号（400＝送った中身の誤り・401＝キーの誤り・403＝キーに使う許しが無い・404＝モデルが無い・413＝大きすぎる）と、
# 文の頭の何文字の中で探すか。やり直しても同じ結果になるので、送り直さない（403 の記録の種類は「拒否」のまま）
BAD_REQUEST_CODES = ('400', '401', '403', '404', '413')
HEAD = 5
# 残高切れ・使う額の上限に当たったことを表す物（その日はもう送らない）。公式のエラーの説明（2026-10-19 確かめた）：
# 402＝支払いの誤り／400＝組織に決めた使う額の上限に当たった／429 で retry-after が無い＝月の使う額の上限に当たった（時間をおいても通らない）。
# 400 の残高切れは文で見分ける（ふつうの 400 は送り方の誤り。上限に当たったときの実際の文は公式に無いので、言葉で広く見る）
QUOTA_CODES = ('402',)
QUOTA_WORDS = ('credit balance', 'spend limit', 'usage limit', 'spend cap')
NO_RETRY_AFTER = 'retry-after なし'
# 答えが決めた形にならない終わり方（断った・上限で切れた）。本文は使わず、答えなしとして人に回す
NO_ANSWER_STOPS = ('refusal', 'max_tokens')


class AnthropicError(Exception):
    """Anthropic に断られた。文の頭は番号（例「400 invalid_request_error: …」）。retry_after：429 で送り先が示した待ち秒（無ければ 0）"""

    def __init__(self, text: str, retry_after: float = 0.0) -> None:
        """文と、送り先が示した待ち秒を覚える"""
        super().__init__(text)
        self.retry_after = retry_after


def strict_schema(schema: 'dict[str, Any]') -> 'dict[str, Any]':
    """答えの形を Anthropic の決まり（object には additionalProperties: false が要る）に合わせた写しを返す。元の形は書き換えない。
    たどるのは properties と items の中だけ（今の答えの形 SCHEMA・RSCHEMA が使う物。anyOf・$defs などを足すときは、ここも足す）"""
    out = copy.deepcopy(schema)
    stack = [out]
    while stack:
        s = stack.pop()
        if s.get('type') == 'object':
            s.setdefault('additionalProperties', False)
        stack.extend(v for v in s.get('properties', {}).values() if isinstance(v, dict))
        if isinstance(s.get('items'), dict):
            stack.append(s['items'])
    return out


class AnthropicSender:
    """Anthropic の送り口。client：httpx の送り先（Client。試験では身代わり）・key：API のキー"""

    def __init__(self, client: 'Any', key: str) -> None:
        """httpx の送り先とキーを覚える"""
        self.client = client
        self.key = key

    @classmethod
    def connect(cls, key: str, wait_sec: float) -> 'AnthropicSender':
        """キーと1回の待ち秒で httpx の送り先を作る"""
        return cls(httpx.Client(timeout=wait_sec), key)

    def send(self, model: str, png: bytes, prompt: str, schema: 'dict[str, Any]') -> Reply:
        """画像と指示文を1回送り、答えを決めた JSON の形で受け取る。断られたら AnthropicError、通信の失敗は httpx の例外をそのまま上げる"""
        body = {
            'model': model,
            'max_tokens': MAX_TOKENS,
            'messages': [
                {
                    'role': 'user',
                    'content': [
                        {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': base64.b64encode(png).decode('ascii')}},
                        {'type': 'text', 'text': prompt},
                    ],
                }
            ],
            'output_config': {'format': {'type': 'json_schema', 'schema': strict_schema(schema)}, 'effort': EFFORT},
        }
        r = self.client.post(URL, json=body, headers={'x-api-key': self.key, 'anthropic-version': API_VERSION, 'content-type': 'application/json'})
        if r.status_code != 200:
            raise _error(r)
        d = r.json()
        u = d.get('usage')
        tin, tout = (None, None) if not u else (u.get('input_tokens') or 0, u.get('output_tokens') or 0)
        if d.get('stop_reason') in NO_ANSWER_STOPS:  # 断った・上限で切れた：答えなし（料金は数える）
            return Reply(None, tin, tout)
        text = ''.join(b.get('text', '') for b in d.get('content', []) if b.get('type') == 'text')
        return Reply(text or None, tin, tout)

    @staticmethod
    def bad_request(e: Exception) -> bool:
        """送り方の誤り（文の頭に 400・401・403・404・413 があり、残高切れではない）か。やり直しても同じ結果になるので、送り直さない"""
        head = str(e)[:HEAD]
        return any(code in head for code in BAD_REQUEST_CODES) and not AnthropicSender.quota_exhausted(e)

    @staticmethod
    def quota_exhausted(e: Exception) -> bool:
        """残高切れ・使う額の上限に当たった（文の頭が 402、使う額・残高の言葉がある、429 で retry-after が無い）か。その日はもう送らない"""
        s = str(e)
        head = s[:HEAD]
        if any(code in head for code in QUOTA_CODES):
            return True
        if not isinstance(e, AnthropicError):
            return False
        return any(w in s.lower() for w in QUOTA_WORDS) or ('429' in head and NO_RETRY_AFTER in s)


def _error(r: 'httpx.Response') -> AnthropicError:
    """断られた答えを「番号 種類: 文」の1行の AnthropicError にする。本文が JSON の決まった形でなければ本文の頭200文字。
    429 で retry-after が無いときは、その印を足す（月の使う額の上限の見分けに使う）。数の待ち秒があれば持たせる"""
    d = r.json() if r.headers.get('content-type', '').startswith('application/json') else None
    err = d.get('error') if isinstance(d, dict) else None
    if isinstance(err, dict):
        text = f'{r.status_code} {err.get("type", "")}: {err.get("message", "")}'
    else:
        text = f'{r.status_code} {r.text[:200]}'
    wait = 0.0
    if r.status_code == 429:
        after = r.headers.get('retry-after')
        if after is None:
            text += f'（{NO_RETRY_AFTER}）'
        elif after.strip().isdigit():  # 日時の形などは待ち秒に使わない（回数の制限としては扱う）
            wait = float(after)
    return AnthropicError(text, wait)
