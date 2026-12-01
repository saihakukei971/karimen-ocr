"""例外の受け止めを loguru の logger.catch に任せる共通の形（2026-10-19 try/except をなくす。精髄 04 I15「try/except で握りつぶさず loguru.catch に任せる」）。
・logger.catch は受け止めたとき、自分の記録（英語の文と呼び出しの道筋）を1行足す。今の記録の文・区分を変えないため、その1行の細かさを
  QUIET（0）にして、どの出し先にも届かないようにする（出し先の下限は一番低くても TRACE＝5）。記録の文は onerror で今と同じ物を出す
・受け止める型は、今の except と同じ型だけを渡す（ほかの型は今と同じく外へ上がる）
・使い方（今の try/except と同じ流れ）：
    caught: list[BaseException] = []
    with catch(OSError, caught.append):
        （今 try の中にあった処理）
    if caught:
        e = caught[0]
        with chained(e):
            （今 except の中にあった処理。何が・どこで・なぜ・どう続けたかを記録に出す。黙って捨てない）
  関数の飾り（@catch(OSError, onerror, default=…)）としても使える。続けられない失敗は reraise=True"""

from collections.abc import Callable
from typing import Any

from loguru import logger

QUIET = 0  # logger.catch 自身の記録の細かさ。どの出し先の下限よりも低いので出ない


def catch(exception: 'type[BaseException] | tuple[type[BaseException], ...]', onerror: 'Callable[[BaseException], Any] | None' = None, *, reraise: bool = False, default: Any = None) -> Any:
    """今の except と同じ型（exception）だけを受け止め、onerror(例外) を呼ぶ logger.catch を返す。with でも関数の飾りでも使える"""
    return logger.catch(exception, level=QUIET, reraise=reraise, default=default, onerror=onerror)


class chained:
    """if caught: の中で起きた例外の道筋に、受け止めた最初の例外をつなぐ（2026-10-19。今の except の中で起きたときと同じく、
    「During handling of the above exception, another exception occurred」の形で最初の失敗も道筋に残す。道筋を減らさないため）。
    使い方：if caught: の中を with chained(caught[0]): で包む。中で例外が起きなければ何もしない。例外は外へそのまま上がる"""

    def __init__(self, first: BaseException) -> None:
        """受け止めた最初の例外を覚える"""
        self.first = first

    def __enter__(self) -> BaseException:
        """受け止めた最初の例外を返す"""
        return self.first

    def __exit__(self, kind: 'type[BaseException] | None', value: 'BaseException | None', tb: Any) -> bool:
        """起きた例外のつながりをたどり、つながりの無い一番奥の例外に、最初の例外をつなぐ（もうつながっていれば何もしない）"""
        seen: set[int] = set()
        last = value
        while last is not None and id(last) not in seen and last is not self.first:
            seen.add(id(last))
            nxt = last.__cause__ or last.__context__
            if nxt is None:
                last.__context__ = self.first
                break
            last = nxt
        return False
