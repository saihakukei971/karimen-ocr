"""例外の受け止めの共通の形（common/catch.py）の試験（2026-10-19 try/except をなくす。精髄 04 I15）。
・受け止めたとき、logger.catch 自身の記録は、一番低い細かさ（TRACE）の出し先にも出ない
・onerror に受け止めた例外が渡り、with の後の処理は今の except と同じ流れで動く
・渡した型でない例外は、今と同じく外へ上がる。reraise=True なら受け止めた後も外へ上がる
・関数の飾りとして使うと、失敗したときは default を返す"""

import os
import sys

import pytest
from loguru import logger

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common.catch import catch, chained  # noqa: E402


def _trace_sink() -> 'tuple[list[str], int]':
    """一番低い細かさ（TRACE）の出し先を足し、(届いた文の入れ物, 出し先の番号) を返す"""
    got: list[str] = []
    return got, logger.add(got.append, level='TRACE', format='{level} {message}')


def test_no_own_record_and_onerror_runs() -> None:
    """受け止めても logger.catch 自身の記録は出ず、onerror に例外が渡り、with の後で今の except の処理が動く"""
    got, sink = _trace_sink()
    caught: list[BaseException] = []
    with catch(OSError, caught.append):
        raise OSError('開けない')
    logger.remove(sink)
    assert got == [] and len(caught) == 1 and str(caught[0]) == '開けない'


def test_nothing_caught_when_no_error() -> None:
    """例外が起きなければ onerror は呼ばれない（今の else の流れ）"""
    caught: list[BaseException] = []
    with catch(OSError, caught.append):
        n = 1
    assert caught == [] and n == 1


def test_other_type_passes_through() -> None:
    """渡した型でない例外は、受け止めずに外へ上がる（今の except と同じ）"""
    caught: list[BaseException] = []
    with pytest.raises(ValueError):
        with catch(OSError, caught.append):
            raise ValueError('形が違う')
    assert caught == []


def test_reraise_after_onerror() -> None:
    """reraise=True なら、onerror を呼んだ後に外へ上がる（続けられない失敗）。onerror の中で上げ直した例外はそのまま外へ出る"""
    caught: list[BaseException] = []
    with pytest.raises(OSError):
        with catch(OSError, caught.append, reraise=True):
            raise OSError('止める')
    assert len(caught) == 1

    def stop(e: BaseException) -> None:
        """今の「raise SystemExit(1) from e」と同じ止まり方"""
        raise SystemExit(1) from e

    with pytest.raises(SystemExit) as ex:
        with catch(OSError, stop):
            raise OSError('止める')
    assert ex.value.code == 1 and isinstance(ex.value.__cause__, OSError)


def test_decorator_returns_default() -> None:
    """関数の飾りとして使うと、失敗したときは default を返し、成功したときは関数の戻り値を返す"""
    got, sink = _trace_sink()

    @catch(KeyError, default='無い')
    def pick(d: 'dict[str, str]') -> str:
        """d の「名前」を返す"""
        return d['名前']

    assert pick({}) == '無い' and pick({'名前': '山田'}) == '山田'
    logger.remove(sink)
    assert got == []


def test_chained_keeps_first_error_in_trace() -> None:
    """if caught: の中で起きた例外の道筋に、受け止めた最初の例外が「During handling」の形でつながる（今の except の中と同じ）"""
    caught: list[BaseException] = []
    with catch(ValueError, caught.append):
        raise ValueError('最初の失敗')
    with pytest.raises(OSError) as ex:
        with chained(caught[0]):
            raise OSError('後の失敗')
    assert ex.value.__context__ is caught[0]
    with pytest.raises(RuntimeError) as ex2:
        with chained(caught[0]):
            raise RuntimeError('包んだ失敗') from KeyError('奥の失敗')
    assert isinstance(ex2.value.__cause__, KeyError) and ex2.value.__cause__.__context__ is caught[0]
    with chained(caught[0]):
        n = 1
    assert n == 1
