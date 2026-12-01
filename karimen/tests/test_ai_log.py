"""AIの確かめの記録の末尾（judge/ai/check.py の AiChecker.summary・_kind）の試験（2026-10-08）。
・いつも付ける部分の文が前と同じで、人に回す・食い違い・上限・戻した・失敗・エラーの言葉が入らないこと
  （2026-10-10 から記録の区分は文の言葉でなく値（AiNote）で渡すが、ふだんの記録の文を変えないため、文の形はこのまま確かめる）
・送れなかった問い合わせの種類の分け方"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))  # 試験の道具（golden・testcfg）
import testcfg  # noqa: E402

os.environ.setdefault('OCR_ROSTER', testcfg.get('名簿'))
from judge.ai import check as ai_check  # noqa: E402
from judge.ai.send.gemini import GeminiSender  # noqa: E402

WORDS = ('人に回す', '食い違い', '上限', '戻した', '失敗', 'エラー')  # 前に watch/process_pdf.py の ailog が「注意」にしていた言葉（今は値で区分を渡す）


def _ai(tmp_path: Path) -> ai_check.AiChecker:
    """記録の末尾を見るための、AIの確かめを作る（使用量は tmp_path の AI使用量.json に書く。上限は1日100円・2000回。名簿は渡さない）"""
    return ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), cap_yen=100.0, cap_count=2000), roster=None)  # pyright: ignore[reportArgumentType]  記録の末尾だけを見るので名簿は使わない


def test_summary_has_no_warning_words(tmp_path: Path) -> None:
    """まだ使っていないときの記録の末尾が決まった文（今日の合計と1日の上限）になり、見張りが「注意」にする言葉が入らないことを確かめる"""
    s = _ai(tmp_path).summary()
    assert s == '（今日の合計 0.0円・1日 100円まで）'
    assert not any(w in s for w in WORDS)


def test_summary_shows_failures(tmp_path: Path) -> None:
    """送れなかった問い合わせ（時間切れ2回）が、記録の末尾に種類と回数で出ることを確かめる"""
    ai = _ai(tmp_path)
    ai.fails['時間切れ'] += 2
    assert '送れなかった問い合わせ 時間切れ2回' in ai.summary()


def test_kind() -> None:
    """送れなかった理由（例外の種類と文）が、時間切れ・通信の失敗・回数の制限・拒否・送り方の誤りに分かれることを確かめる。
    送り方の誤りは、文の頭に 400・404 があるときだけ（送り直しの判断と同じ見分け方。2026-10-10）"""
    assert ai_check._kind(TimeoutError('timed out'), GeminiSender(None)) == '時間切れ'
    assert ai_check._kind(ConnectionError('Connection refused'), GeminiSender(None)) == '通信の失敗'
    assert ai_check._kind(Exception('429 RESOURCE_EXHAUSTED'), GeminiSender(None)) == '回数の制限'
    assert ai_check._kind(Exception('403 PERMISSION_DENIED'), GeminiSender(None)) == '拒否'
    assert ai_check._kind(Exception('400 INVALID_ARGUMENT'), GeminiSender(None)) == '送り方の誤り'
    assert ai_check._kind(Exception('upstream said 400 bad'), GeminiSender(None)) == '不明（Exception）'  # 文の途中の400は送り方の誤りにしない（送り直しの判断と合わせた）
