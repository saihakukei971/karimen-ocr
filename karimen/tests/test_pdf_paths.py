"""PDF1本の処理と照合・AIの確かめの、2026-10-10 に足した動きの試験。読み取りの部品と本物のAIは使わない（身代わりにする）。
・前の結果の CSV が読めないとき：上書きせず指紋付きの別名にし、記録に「注意」（prev_result_unreadable）
・ページの照合の失敗：照合（PageMatcher）が呼び出しの道筋（どの行で起きたか）を残し、見張りの記録の trace に入る（page_error）。
  控えから出したページの失敗も errors に入り、記録には PDF1本の中で1ページ1回だけ出る（2026-10-10）
・AI の送れなかった問い合わせ：種類ごとの最後のエラーの文（fail_detail）が記録の jsonl に入る。送る回数・やり直しの間隔は設定のとおり
・確かめ読みの控え（ページの読み）が読めないとき：事実と違う「数字が取れなかった」ではなく「控えが読めない」と書く
・設定.json に出した運用の数字（見張り6項目・AI 2項目・Tesseract の待ち）が、設定から読まれ、書かなければ前と同じ既定の値になる"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import contextlib
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch import process_pdf  # noqa: E402
from watch.base.ledger import sha  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402


class _Pages:
    """ページを読む部品の身代わり。load_pages は pages を返し、ocr_image は目印の数 n を返す"""

    def __init__(self, pages: list[tuple[str, Any]], n: int = 0) -> None:
        """返すページの一覧と目印の数を覚える"""
        self.pages, self.n = pages, n

    def load_pages(self, pdf: str, key: str) -> tuple[list[tuple[str, Any]], str]:
        """覚えたページの一覧を返す"""
        return self.pages, '直接'

    def ocr_image(self, *a: Any) -> int:
        """目印の数を返す（読まない）"""
        return self.n


class _Header:
    """見出しの読み直しの身代わり（何もしない）"""

    def run_dir(self, *a: Any, **k: Any) -> None:
        """何もしない"""


class _Judge:
    """照合の入口の身代わり。main は rows を返し、errors に照合の失敗を入れておける"""

    def __init__(self, rows: list[dict[str, str]], errors: list[tuple[str, str, str, str]]) -> None:
        """返す行と、照合の失敗の一覧を覚える"""
        self.rows, self._errors = rows, errors
        self.errors: list[tuple[str, str, str, str]] = []
        self.reader = type('Rd', (), dict(tess=type('T', (), dict(fails={}))()))()
        self.tess_fail_trace = ''  # take_tess_fails と同時に入れ替わる道筋の身代わり（2026-10-19）
        self.mediation_pages: dict[Any, Any] = {}  # 整理番号のマスタと照らした数の身代わり（2026-10-22 足した。期待は変えていない）
        self.schedule_pages: dict[Any, Any] = {}  # 予定表と照らしたページの記録の身代わり（2026-10-26 足した。期待は変えていない）

    def take_tess_fails(self) -> dict[str, int]:
        """Tesseract の失敗の数の身代わり（失敗なし）"""
        return {}

    def run(self, dirs: list[str], out: str, status: str, quiet: bool, job: Any, assen: str = '') -> list[dict[str, str]]:
        """照合の身代わり：失敗の一覧を errors に入れ、覚えた行を結果の CSV（out）に書いて返す"""
        import csv

        self.errors.extend(self._errors)
        if self.rows:
            with open(out, 'w', encoding='utf-8-sig', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(self.rows[0]))
                w.writeheader()
                w.writerows(self.rows)
        return self.rows


def _proc(tmp_path: Path, pages: _Pages, judge: _Judge) -> tuple[process_pdf.PdfProcessor, Said, Any]:
    """身代わりの部品で PdfProcessor を作り、(処理, 記録の身代わり, 見張りの設定) を返す"""
    cfg = make_cfg(tmp_path)
    for d in (cfg.out_dir, cfg.recv_dir, cfg.cache_dir, cfg.book_dir):
        os.makedirs(d, exist_ok=True)
    rec = Said()
    ai = type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))()
    return process_pdf.PdfProcessor(cfg, pages, _Header(), judge, ai, rec), rec, cfg  # type: ignore[arg-type]


def _pdf(tmp_path: Path) -> tuple[str, str]:
    """未分類フォルダに小さな PDF を置き、(場所, 指紋) を返す"""
    p = tmp_path / 'in' / '仮メン.pdf'
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b'%PDF-1.4\n%%EOF\n')
    return str(p), sha(str(p))


def test_unreadable_previous_result_goes_to_fingerprinted_name(tmp_path: Path) -> None:
    """同じ名前の前の結果の CSV が読めない（UTF-8 でない）とき、記録に「注意」と理由を出し、前の CSV を上書きせず指紋付きの別名に置くことを確かめる"""
    pdf, h = _pdf(tmp_path)
    row = dict(元ファイル='x', ページ='p01', 車番='1', 判定='確定')
    proc, rec, cfg = _proc(tmp_path, _Pages([('p01', None)], n=7), _Judge([row], []))
    prev = os.path.join(cfg.out_dir, '仮メン.csv')
    open(prev, 'wb').write(b'\xff\xfe\x00broken')
    res = proc.process(pdf, h)
    msg, kubun, _, kw = rec.one('prev_result_unreadable')
    assert kubun == '注意' and '指紋付きの別名' in msg and 'UnicodeDecodeError' in msg
    assert kw['out'] == prev
    assert open(prev, 'rb').read() == b'\xff\xfe\x00broken'  # 前の CSV はそのまま
    assert res['結果ファイル'] == os.path.join(cfg.out_dir, f'仮メン__{h[:8]}.csv')


def test_page_error_trace_reaches_the_record(tmp_path: Path) -> None:
    """照合がページの失敗（呼び出しの道筋つき）を返したとき、見張りの記録に「異常」で出て、trace に呼び出しの道筋が入ることを確かめる"""
    pdf, h = _pdf(tmp_path)
    tb = 'Traceback (most recent call last):\n  File "match/page_race.py", line 99, in run\nValueError: 試しの失敗'
    proc, rec, _ = _proc(tmp_path, _Pages([('p01', None)], n=7), _Judge([], [('x', 'p01', 'ValueError: 試しの失敗', tb)]))
    proc.process(pdf, h)
    msg, kubun, _, kw = rec.one('page_error')
    assert kubun == '異常' and 'ValueError: 試しの失敗' in msg and kw['trace'] == tb


def test_page_matcher_keeps_traceback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """照合の前半（PageMatcher）でページの処理が例外になると、そのページを人に回し、errors に (PDF, ページ, 種類と文, どの行で起きたかの道筋) の4つを残し、
    画面に loguru で「注意」を出すことを確かめる"""
    from loguru import logger
    from match import page_loop

    d = tmp_path / 'pdf1'
    d.mkdir()
    (d / 'p01.json').write_text('{}')

    def boom(pc: Any) -> bool:
        """1段目の身代わり：必ず失敗する"""
        raise ValueError('試しの失敗')

    monkeypatch.setattr(page_loop, 'anchors', boom)
    got: list[str] = []
    sink = logger.add(lambda m: got.append(m.record['level'].name + ' ' + m.record['message']), level='DEBUG')
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。with を出るときに出し先を外す
        done.callback(logger.remove, sink)
        m = page_loop.PageMatcher(None, None, None)  # pyright: ignore[reportArgumentType]  1段目を身代わりにするので、名簿・マスタ・読み直しの部品は使わない
        rows: list[dict[str, Any]] = []
        unread: list[dict[str, Any]] = []
        m.run(None, [str(d)], '', rows, unread, False)  # type: ignore[arg-type]
    assert len(m.errors) == 1
    pdf, page, e, tb = m.errors[0]
    assert (pdf, page, e) == ('pdf1', 'p01', 'ValueError: 試しの失敗')
    assert 'Traceback' in tb and 'page_loop.py' in tb and 'boom' in tb and len(tb) <= 2000
    assert unread == [dict(元ファイル='pdf1', ページ='p01', 名簿の番号の数=99, 失敗='試しの失敗')]
    assert any(g.startswith('WARNING ページの処理で失敗') for g in got)


def test_page_matcher_cache_hit_keeps_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """失敗したページを控え（cache）から出す2回目の照合でも、errors に同じ失敗が入り、読み取れなかったページの行も同じで、1段目はもう呼ばないことを確かめる
    （2026-10-10。前は2回目から errors に足さなかった）"""
    from match import page_loop

    d = tmp_path / 'pdf1'
    d.mkdir()
    (d / 'p01.json').write_text('{}')
    calls: list[str] = []

    def boom(pc: Any) -> bool:
        """1段目の身代わり：呼ばれた数を数えて、必ず失敗する"""
        calls.append(pc.page)
        raise ValueError('試しの失敗')

    monkeypatch.setattr(page_loop, 'anchors', boom)
    m = page_loop.PageMatcher(None, None, None)  # pyright: ignore[reportArgumentType]  1段目を身代わりにするので、名簿・マスタ・読み直しの部品は使わない
    got = []
    for _ in range(2):
        m.errors.clear()  # 見張りと同じく、照合の前に空にする
        unread: list[dict[str, Any]] = []
        m.run(None, [str(d)], '', [], unread, True)  # type: ignore[arg-type]
        got.append((list(m.errors), unread))
    assert calls == ['p01']  # 2回目は控えから出す
    assert len(got[0][0]) == 1 and got[1][0] == got[0][0] and got[1][1] == got[0][1]
    assert got[1][0][0][:3] == ('pdf1', 'p01', 'ValueError: 試しの失敗')


def test_page_error_recorded_once_per_pdf(tmp_path: Path) -> None:
    """照合が、控えから出した同じページの失敗をページごとの照合のたびに返しても、見張りの記録の page_error は PDF1本の中で1回だけ（最初に失敗した回）であることを確かめる"""
    pdf, h = _pdf(tmp_path)
    tb = 'Traceback (most recent call last):\nValueError: 試しの失敗'
    proc, rec, _ = _proc(tmp_path, _Pages([('p01', None), ('p02', None), ('p03', None)], n=7), _Judge([], [('x', 'p01', 'ValueError: 試しの失敗', tb)]))
    proc.process(pdf, h)
    msg, kubun, _, kw = rec.one('page_error')
    assert kubun == '異常' and kw['ページ'] == '1/3' and kw['trace'] == tb


def test_ailog_adds_fail_detail(tmp_path: Path) -> None:
    """AI の記録の行に、送った行の数（ai_rows）と、送れなかった種類ごとの最後のエラーの文（fail_detail）が入ることを確かめる"""
    proc, rec, _ = _proc(tmp_path, _Pages([]), _Judge([], []))
    from judge.ai.check import AiNote

    proc.ai.fail_detail = {'通信の失敗': 'ConnectionError: connect failed'}
    proc.ailog(AiNote('AIに3行を送った（2.0秒）・送れなかった問い合わせ 通信の失敗3', '注意'))
    _, kubun, _, kw = rec.one('ai')
    assert kubun == '注意' and kw['ai_rows'] == 3 and kw['fail_detail'] == {'通信の失敗': 'ConnectionError: connect failed'}
    rec.lines.clear()
    proc.ai.fail_detail = {}
    proc.ailog('AIに2行を送った（1.0秒）')
    _, kubun, _, kw = rec.one('ai')
    assert kubun == '正常' and 'fail_detail' not in kw


def test_ai_ask_records_fail_detail_and_uses_settings(tmp_path: Path) -> None:
    """AI への送りが通信の失敗を続けたとき、設定の「AIの送る回数」だけ送り、種類ごとの最後のエラーの文（先頭200字）を fail_detail に残すことを確かめる"""
    import test_ai_send
    from judge.ai import check as ai_check

    fake = test_ai_send.Fake(error=ConnectionError('connect failed ' + 'x' * 300))
    ai = ai_check.AiChecker(
        ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), model='身代わり', tries=2, retry_wait_sec=0.01),
        test_ai_send.ROSTER,
        fake,
    )
    assert ai.ask(b'png') is None
    assert fake.calls == 2
    assert ai.fails == {'通信の失敗': 2}
    d = ai.fail_detail['通信の失敗']
    assert d.startswith('ConnectionError: connect failed') and len(d) == len('ConnectionError: ') + 200


def test_race_no_note_when_page_json_is_unreadable(tmp_path: Path) -> None:
    """確かめ読みの控え（ページの読み）が無い・壊れているとき、事実と違う文ではなく「控えが読めない（理由）」と返すことを確かめる"""
    assert process_pdf.race_no_note(str(tmp_path), 'p01', '7') == 'R番号は見出しの読みで決めた（確かめ読みの控えが読めない: FileNotFoundError）'
    (tmp_path / 'p02.json').write_text('{壊れた')
    assert process_pdf.race_no_note(str(tmp_path), 'p02', '7') == 'R番号は見出しの読みで決めた（確かめ読みの控えが読めない: JSONDecodeError）'
    (tmp_path / 'p03.json').write_text(json.dumps(dict(race_no=[dict(no='07')])))
    assert process_pdf.race_no_note(str(tmp_path), 'p03', '7') == 'R番号は見出しの読みと確かめ読みが一致'
    assert process_pdf.race_no_note(str(tmp_path), 'p01', '') == 'R番号が決まらない（人が確かめる）'


NEW_KEYS = {
    '見張りの書き込み待ち_秒': ('write_wait_sec', 3.0, 4.5),
    '見張りの終わりの印の待ち_回数': ('eof_tries', 3, 5),
    '見張りの読み直し_回数': ('fail_tries', 3, 2),
    '見張りの読んだ直後の間隔_秒': ('after_read_sec', 1.0, 0.5),
    '名簿が読めないときの作り直しの間隔_秒': ('roster_retry_sec', 60.0, 30.0),
    '名簿が古いと知らせる日数': ('roster_old_days', 3.0, 7.0),
}


def test_watch_settings_from_json() -> None:
    """設定.json に出した見張りの6項目が WatchConfig に入り、書かなければ前の直書きと同じ既定の値になることを確かめる"""
    from common.config import Settings
    from watch.base.config import WatchConfig

    base = dict(未分類フォルダ='/i', 読取結果フォルダ='/o', 受付控えフォルダ='/r', 台帳フォルダ='/b')
    mk = lambda raw: Settings(path='', roster_file='/名簿.csv', venue_master='', tesseract='', win_tmp='', ai_key_file='', work_db='', raw=raw)  # noqa: E731
    default = WatchConfig.from_settings(mk(base), '/k', '/c')
    custom = WatchConfig.from_settings(mk(dict(base, **{k: v[2] for k, v in NEW_KEYS.items()})), '/k', '/c')
    for k, (attr, old, new) in NEW_KEYS.items():
        assert getattr(default, attr) == old, k
        assert getattr(custom, attr) == new, k


def test_ai_settings_from_json(tmp_path: Path) -> None:
    """設定.json の「AIの送る回数」「AIのやり直しの間隔_秒」が AiSettings に入り、書かなければ前と同じ3回・2秒になることを確かめる"""
    from judge.ai.check import AiSettings

    d = AiSettings.from_conf({}, str(tmp_path))
    c = AiSettings.from_conf({'AIの送る回数': 5, 'AIのやり直しの間隔_秒': 0.5}, str(tmp_path))
    assert (d.tries, d.retry_wait_sec) == (3, 2.0)
    assert (c.tries, c.retry_wait_sec) == (5, 0.5)


def test_tess_timeout_reaches_both_entrances(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """「Tesseractの待ち_秒」が、見張り（Settings.load）と、一括の入口の別の処理の段（環境変数から作る Settings.from_env）の両方で TessReader の待ちの秒になり、書かなければ10秒であることを確かめる"""
    from common import config
    from judge import result
    from ocr.reread import reader as reread

    full = {k: f'/x/{i}' for i, k in enumerate(config.NEEDED)}
    p = tmp_path / '設定.json'
    monkeypatch.delenv('OCR_TESS_TIMEOUT', raising=False)
    p.write_text(json.dumps(full, ensure_ascii=False), encoding='utf-8-sig')
    assert config.Settings.load(str(p)).tess_timeout == 10.0 and config.Settings.from_env().tess_timeout == 10.0
    p.write_text(json.dumps(dict(full, Tesseractの待ち_秒=3.5), ensure_ascii=False), encoding='utf-8-sig')
    s = config.Settings.load(str(p))
    assert s.tess_timeout == 3.5 and os.environ['OCR_TESS_TIMEOUT'] == '3.5'
    e = config.Settings.from_env()
    assert e.tess_timeout == 3.5
    monkeypatch.setattr(reread, 'make_rec', lambda: None)  # 読み直しの部品は立ち上げない
    seen: dict[str, Any] = {}
    monkeypatch.setattr(result, 'Judge', lambda roster, venues, reader, mediation=None, schedule=None: seen.setdefault('reader', reader))
    import data.roster
    import data.venues

    monkeypatch.setattr(data.roster, 'Roster', lambda p: None)
    monkeypatch.setattr(data.venues, 'VenueMaster', lambda p: None)
    result.build(e)
    assert seen['reader'].tess.timeout == 3.5


def test_render_fails_loudly_without_script(tmp_path: Path) -> None:
    """描き直しの台本を写したあとも PDF を画像にできない（PDF でないファイル）とき、PowerShell が終了コード0を返しても、
    画像が0枚なら理由（PowerShell の日本語の文）を付けて失敗にすることを確かめる（前は0ページの PDF として黙って進んだ。画面は開かない）"""
    import shutil
    from ocr import pages

    if not shutil.which('powershell.exe'):
        pytest.skip('Windows の部品（powershell.exe）が無い')
    (tmp_path / 'x.pdf').write_bytes(b'not a pdf')
    with pytest.raises(RuntimeError, match=r'PDFを画像にできません（PowerShell の終了コード 0・できた画像0枚）: .*例外'):
        pages.render(str(tmp_path), str(tmp_path / 'x.pdf'), 'k')
    assert (tmp_path / 'render.ps1').read_bytes() == open(pages.SCRIPT_SRC, 'rb').read()  # 台本はプログラムの置き場から写してある
