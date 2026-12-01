"""黙って捨てていた失敗を記録に出す直しの試験（2026-10-19 try/except をなくす。精髄 04 I15「握りつぶさない」）。
・名簿.csv の更新時刻が取れない：理由が変わったときだけ「注意」を1回（数秒ごとに呼ばれてもくり返さない）
・名簿の生年月日が日付として読めない現役の選手：読むたびに人数と登録番号の例を1行にまとめて「注意」
・試験のデータのページの読み（p*.json）が読めない：場所と理由を「注意」で1件ずつ
・あっせん表の道具で PDF を画像にできない：「異常」に道筋と続け方を付ける
・AI への送りの失敗：確かめ（1ページ）ごと・種類ごとに最初の1件だけ、道筋を DEBUG に残す
・あわせて、生年月日の確かめを条件に書き換えた age_on が、前の版（datetime.date が ValueError にしたら None）と同じ答えを返すことを、年・月・日の組み合わせで確かめる"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any

import csv
import datetime
import json
import os
import sys
import unicodedata

import pytest
from loguru import logger

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # karimen
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from common.catch import catch  # noqa: E402
from data import roster as rmod  # noqa: E402
from judge.ai import check as ai_check  # noqa: E402
import testcfg  # noqa: E402
import test_ai_send  # noqa: E402  名簿（ROSTER）と AI の送り口の身代わり（Fake）

DAY = datetime.date(2026, 10, 19)


@pytest.fixture
def logs() -> 'Iterator[list[Any]]':
    """試験の間に出た記録（DEBUG から上）を集める"""
    got: list[Any] = []
    hid = logger.add(lambda m: got.append(m.record), level='DEBUG', format='{message}')
    yield got
    logger.remove(hid)


def said(logs: 'list[Any]', level: str, text: str) -> 'list[Any]':
    """細かさ level で、本文に text を含む記録の一覧"""
    return [r for r in logs if r['level'].name == level and text in r['message']]


def write_roster(path: 'Path', rows: 'list[tuple[str, str, str]]') -> None:
    """名簿.csv を書く（登録番号・生年月日・年齢の組。ほかの列は試験で使わない決まった値）"""
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(rmod.COLS)
        for sc, bd, age in rows:
            w.writerow([sc, f'選手{sc}', bd, age, '100', 'A1', '1'])


def old_age_on(bdate: 'str | None', day: datetime.date) -> 'int | None':
    """直す前の age_on と同じ決め方（datetime.date が ValueError にしたら None）。比べるためだけに使う"""
    d = ''.join(ch for ch in unicodedata.normalize('NFKC', bdate or '') if ch.isdigit())
    if len(d) != 8:
        return None
    b: datetime.date | None = None
    with catch(ValueError):
        b = datetime.date(int(d[:4]), int(d[4:6]), int(d[6:]))
    if b is None:
        return None
    return day.year - b.year - ((day.month, day.day) < (b.month, b.day))


def test_age_on_same_as_before() -> None:
    """age_on が、年（0・1・閏年・9999 など）×月（0〜13）×日（0〜32）の全部の組み合わせと書き方の揺れで、前の版と同じ答えを返す"""
    n = 0
    for y in (0, 1, 4, 100, 1900, 1999, 2000, 2023, 2024, 9999):
        for mo in range(14):
            for dd in range(33):
                s = f'{y:04d}{mo:02d}{dd:02d}'
                assert rmod.age_on(s, DAY) == old_age_on(s, DAY), s
                n += 1
    for s in ('2000/02/29', '1990-01-01', '１９９０年０１月０１日', '', None, '1990010', '199001011', 'abc'):
        assert rmod.age_on(s, DAY) == old_age_on(s, DAY), s
    assert n == 10 * 14 * 33
    # 0〜9 でないのに数字と見なされる字（エチオピアの数字 ፩ U+1369）が混ざっても、前と同じく None（前は try で None、0〜9 だけを拾う直しの前は名簿の読み込みが止まった）
    for s in ('1990010፩', '፩990010１'):
        assert rmod.age_on(s, DAY) is None, s


def test_bad_birthdate_is_logged_once_per_read(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """生年月日が日付として読めない現役の選手は、年齢の列を使い（前と同じ）、人数と登録番号の例を1行の「注意」に出す。空の生年月日は数えない"""
    p = tmp_path / '名簿.csv'
    write_roster(p, [('11', '20250231', '30'), ('12', '19901301', '31'), ('13', '19900101', '9'), ('14', '', '35')])
    m, _, _ = rmod.read(str(p), DAY)
    assert (m[11]['age'], m[12]['age'], m[13]['age'], m[14]['age']) == (30, 31, 36, 35)
    w = said(logs, 'WARNING', '生年月日が日付として読めない')
    assert len(w) == 1, [r['message'] for r in logs]
    assert '2人' in w[0]['message'] and '11・12' in w[0]['message'] and str(p) in w[0]['message']


def test_good_birthdates_log_nothing(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """生年月日が全部読める（または空の）名簿では、何も足さない"""
    p = tmp_path / '名簿.csv'
    write_roster(p, [('13', '19900101', '9'), ('14', '', '35')])
    rmod.read(str(p), DAY)
    assert not said(logs, 'WARNING', '生年月日')


def test_changed_logs_reason_once(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """更新時刻が取れないときは前と同じく False（置き換わっていない）で、理由の「注意」は同じ理由なら1回だけ。取れた後にまた取れなくなれば、もう1回出す"""
    p = tmp_path / '名簿.csv'
    write_roster(p, [('13', '19900101', '9')])
    r = rmod.Roster(str(p))
    assert r.ok()
    os.remove(p)
    assert r.changed() is False and r.changed() is False
    w = said(logs, 'WARNING', '名簿.csv の更新時刻が取れない')
    assert len(w) == 1 and 'FileNotFoundError' in w[0]['message'] and str(p) in w[0]['message']
    write_roster(p, [('13', '19900101', '9')])
    os.utime(p, (r.mtime + 10, r.mtime + 10))
    assert r.changed() is True and r.mtime_error == ''
    os.remove(p)
    assert r.changed() is False
    assert len(said(logs, 'WARNING', '名簿.csv の更新時刻が取れない')) == 2


def test_reload_keeps_trace_in_debug(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """名簿が読めないときは前と同じく前の名簿のまま False・理由は error。道筋は DEBUG に残す"""
    p = tmp_path / '名簿.csv'
    write_roster(p, [('13', '19900101', '9')])
    r = rmod.Roster(str(p))
    p.write_text('登録番号\n', encoding='utf-8')
    assert r.reload() is False and r.error.startswith('ValueError: 名簿の列が足りない') and r.ok()
    d = said(logs, 'DEBUG', '名簿.csv が読めないので、前の名簿のまま使う')
    assert len(d) == 1 and d[0]['exception'] is not None


def test_missing_images_tells_broken_page(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """試験のデータのページの読みが壊れていると、前と同じく飛ばし（無い画像に数えない）、場所と理由を「注意」に出す"""
    d = tmp_path / 'cache' / '松山__abc'
    d.mkdir(parents=True)
    (d / 'p01.json').write_text('{壊れた', encoding='utf-8')
    assert testcfg.missing_images(str(tmp_path)) == []
    w = said(logs, 'WARNING', 'ページの読みが読めないので、画像の確かめから外した')
    assert len(w) == 1 and str(d / 'p01.json') in w[0]['message'] and 'JSONDecodeError' in w[0]['message']


def test_assen_render_failure_has_trace(tmp_path: 'Path', logs: 'list[Any]', monkeypatch: pytest.MonkeyPatch) -> None:
    """あっせん表の道具で PDF を画像にできないときは、前と同じく空の行で飛ばし、「異常」に道筋と続け方を付ける"""
    import assen_ocr

    def boom(*a: 'Any', **k: 'Any') -> 'list[str]':
        """描き直しの失敗の身代わり"""
        raise RuntimeError('試しの失敗')

    monkeypatch.setattr(assen_ocr, 'render', boom)
    assert assen_ocr.read_pdf(None, str(tmp_path / 'a.pdf'), str(tmp_path), {}, []) == []
    e = said(logs, 'ERROR', 'を画像にできない: 試しの失敗（このPDFは飛ばし、ほかのPDFは続ける）')
    assert len(e) == 1 and e[0]['exception'] is not None


def test_ai_send_failure_trace_once_per_kind(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """AI への送りが同じ種類で3回失敗しても、数え方・送る回数は前と同じ（3回）で、道筋の DEBUG は最初の1件だけ"""
    fake = test_ai_send.Fake(error=ConnectionError('connect failed'))
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), tries=3, retry_wait_sec=0.0), test_ai_send.ROSTER, fake)
    assert ai.ask(b'png') is None
    assert fake.calls == 3 and sum(ai.fails.values()) == 3
    d = said(logs, 'DEBUG', 'AIへの送りが失敗した')
    assert len(d) == 1 and d[0]['exception'] is not None and '1回目' in d[0]['message']
    assert json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8'))[time_key()]['回数'] == 3


def time_key() -> str:
    """AI使用量.json の今日の分の鍵（使用量の部品と同じ書き方）"""
    import time

    return time.strftime('%Y-%m-%d')


def test_roster_file_bad_encoding_keeps_reason(tmp_path: 'Path', logs: 'list[Any]') -> None:
    """名簿づくりの置き場のファイルが utf-8 でも cp932 でも読めないときは、前と同じく ValueError で止まり、
    最後に試した文字コードの読めなかった所（UnicodeDecodeError）が原因としてつながり、文字コードごとに DEBUG が1件ずつ出る"""
    from data import make_roster

    src = tmp_path / '名簿_DB書き出し.tsv'
    src.write_bytes(b'\x81\x00')
    with pytest.raises(ValueError, match='置き場のファイルの文字コードが読めない') as bad:
        make_roster.from_file({'名簿_置き場のファイル': str(src)}, str(tmp_path / '名簿.csv'), logger.info)
    assert isinstance(bad.value.__cause__, UnicodeDecodeError)
    d = said(logs, 'DEBUG', '置き場のファイルを')
    assert [('utf-8-sig' in r['message'], 'cp932' in r['message']) for r in d] == [(True, False), (False, True)]
    assert all(r['exception'] is not None and str(src) in r['message'] for r in d)
