"""AIの送り口（送り先ごとに違う所だけを持つ部品）の決まった形と、設定.json の「AIの送り先」から送り口を作る所
（2026-10-19 judge/ai/check.py・parts.py から分けた。送り先を Anthropic などへ替えるとき、送り口のファイルを1本足して設定を変えるだけで済むようにするため）。
・Reply：答えの本文と使用量（送ったトークン数・返ってきたトークン数。答えに使用量が無ければ None）
・Judge：断られた理由の見分け（quota_exhausted：残高切れか・bad_request：送り方の誤りか）。記録に出す種類（parts._kind）もこれで見分ける
・Sender：送り口の形。Judge に send（1回送る）を足した物
・make：設定の名前の送り口を作る。知らない名前は ValueError（呼んだ側の起動の処理が、AIを止めて理由を記録に出す）"""

import dataclasses
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from typing import Any

DEFAULT_SENDER = 'gemini'  # 設定.json に「AIの送り先」が無いときの送り先（2026-10-19 までと同じ）
NAMES = ('gemini', 'anthropic')  # 設定に書ける送り先の名前（anthropic は 2026-10-19 に足した）


@dataclasses.dataclass(frozen=True)
class Reply:
    """送り先から返ってきた答え。text：答えの本文（無ければ None）。tokens_in・tokens_out：送った・返ってきた（考えた分を含む）トークン数。答えに使用量が無ければどちらも None"""

    text: str | None
    tokens_in: int | None
    tokens_out: int | None


class Judge(Protocol):
    """断られた理由の見分け（送り先ごとに番号・文が違う）"""

    def quota_exhausted(self, e: Exception) -> bool:
        """送り先が前払いの残高切れで断ったか（その日はもう送らない）"""
        ...

    def bad_request(self, e: Exception) -> bool:
        """送り方の誤りか（やり直しても同じ結果になるので送り直さない）"""
        ...


class Sender(Judge, Protocol):
    """送り口の形（送り先ごとに1つのクラス）"""

    def send(self, model: str, png: bytes, prompt: str, schema: 'dict[str, Any]') -> Reply:
        """PNG の画像と指示文を1回送り、答えを決めた JSON の形（schema）で受け取る。送れなかったときは送り先の部品の例外をそのまま上げる"""
        ...


def make(name: str, key: str, wait_sec: float) -> Sender:
    """設定の名前（name）の送り口を、キー（key）と1回の待ち秒（wait_sec）で作る。知らない名前は ValueError"""
    if name == 'gemini':
        from judge.ai.send.gemini import GeminiSender

        return GeminiSender.connect(key, wait_sec)
    if name == 'anthropic':
        from judge.ai.send.anthropic import AnthropicSender

        return AnthropicSender.connect(key, wait_sec)
    raise ValueError(unknown_text(name))


def unknown_text(name: str) -> str:
    """知らない送り先の名前のときの文（make の ValueError と、起動の確かめ（AiSettings.start_problems）で同じ文を使う。2026-10-19）"""
    return f'設定.json の「AIの送り先」が「{name}」で、知らない送り先（書けるのは {"・".join(NAMES)}）'
