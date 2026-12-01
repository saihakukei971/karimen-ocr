"""Gemini（google-genai の部品）の送り口（2026-10-19 judge/ai/check.py の setup・ask と parts.py の番号の一覧から移した。送る中身・答え・見分け方は前と同じ）"""

from judge.ai.send import Reply
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

# 送り方の誤りを表す番号（400＝送った中身の誤り・404＝モデルが無い）と、エラーの文の頭の何文字の中で探すか。
# やり直しても同じ結果になるので、送り直さない（2026-10-10 開発の基準との照合で直した。前は送り直しの判断が頭の5文字、
# 記録に出す種類が「種類名＋文」の頭の40文字で探していて、同じエラーでも食い違うことがあった。送り直しの判断に合わせて1か所にした）
BAD_REQUEST_CODES = ('400', '404')
BAD_REQUEST_HEAD = 5

# 送り先がその日の分を使い切ったことを表す番号（402＝前払いの残高切れ。Gemini は「402 RESOURCE_EXHAUSTED … prepayment credits are depleted」）。
# 送り方の誤りと同じく文の頭で見る。429（1分あたりの回数の制限。同じ RESOURCE_EXHAUSTED の文が付く）は一時的なので入れない（2026-10-17）
QUOTA_CODES = ('402',)


class GeminiSender:
    """Gemini の送り口。client：google-genai の送り先（Client。試験では身代わり）"""

    def __init__(self, client: 'Any') -> None:
        """google-genai の送り先を覚える"""
        self.client = client

    @classmethod
    def connect(cls, key: str, wait_sec: float) -> 'GeminiSender':
        """キーと1回の待ち秒（ミリ秒にして渡す）で google-genai の送り先を作る"""
        from google import genai
        from google.genai import types

        return cls(genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(wait_sec * 1000))))

    def send(self, model: str, png: bytes, prompt: str, schema: 'dict[str, Any]') -> Reply:
        """画像と指示文を1回送る。答えは JSON で答えの形に従わせ、temperature=0 で答えのぶれを一番小さくする。
        関数を自動で呼ぶ機能（AFC）は使わないので切る（2026-10-19。入れたままだと部品が英語の注意を見張りの画面に出していた）"""
        from google.genai import types

        r = self.client.models.generate_content(
            model=model,
            contents=[types.Part.from_bytes(data=png, mime_type='image/png'), prompt],
            config=types.GenerateContentConfig(
                response_mime_type='application/json', response_json_schema=schema, temperature=0, automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
            ),
        )
        u = r.usage_metadata
        if u is None:  # 使用量の無い答え（止められた答えなど）
            return Reply(r.text, None, None)
        return Reply(r.text, u.prompt_token_count or 0, (u.candidates_token_count or 0) + (u.thoughts_token_count or 0))

    @staticmethod
    def bad_request(e: Exception) -> bool:
        """送り方の誤り（エラーの文の頭に 400・404 がある）か。やり直しても同じ結果になるので、送り直さない"""
        head = str(e)[:BAD_REQUEST_HEAD]
        return any(code in head for code in BAD_REQUEST_CODES)

    @staticmethod
    def quota_exhausted(e: Exception) -> bool:
        """送り先がその日の分を使い切った（エラーの文の頭に 402 がある）か。その日はもう送らない（2026-10-17）"""
        head = str(e)[:BAD_REQUEST_HEAD]
        return any(code in head for code in QUOTA_CODES)
