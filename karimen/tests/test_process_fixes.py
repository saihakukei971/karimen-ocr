"""照合と AI の確かめの、2026-10-10 開発の基準との照合で直した動きの試験（照合の口・AIの記録の区分・結果を置けないとき）。本物の AI には送らない（送り口は身代わり）。読み取りの部品も使わない。
・A2：AIの確かめが例外になっても、PDF1本を失敗にせず、「異常」と呼び出しの道筋を記録して機械の結果を置く
・C4：照合を Judge.run（引数の形を組み立てない口）で呼び、Tesseract の失敗は take_tess_fails で受け取り、AIの記録の区分は値で渡す
・結果の CSV を置けない（ほかのソフトで開いている）ときは、やり直してからだめなら次の回に同じ名前で置き直す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import collections
import csv
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'tests'))
from test_ai_send import Fake, make  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402
from judge.ai import check as ai_check  # noqa: E402
from watch import process_pdf  # noqa: E402
from watch.base.ledger import sha  # noqa: E402

ANSWER = dict(整理番号='10', 登録番号='15000', 期='', 姓名='', 級班='', 年齢='', 読めない項目=[])  # 身代わりのAIが返す答え


# ---- C4：照合の口・Tesseract の失敗・AIの記録の区分 ----


class _Tess:
    """Tesseract の身代わり（失敗の数 fails と、最初の失敗の道筋 first_trace（2026-10-19）を持つ）"""

    def __init__(self) -> None:
        """失敗の数と道筋を空にする"""
        self.fails: collections.Counter[str] = collections.Counter()
        self.first_trace = ''


class _Reader:
    """読み直しの部品の身代わり（Tesseract の身代わりだけを持つ）"""

    def __init__(self) -> None:
        """Tesseract の身代わりを作る"""
        self.tess = _Tess()


def test_judge_take_tess_fails_and_main_calls_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """take_tess_fails が失敗の数を返して空にし、main が引数の形を読み解いて run に同じ値を渡すことを確かめる"""
    from judge import result

    rd = _Reader()
    j = result.Judge(None, None, rd)  # pyright: ignore[reportArgumentType]  照合の前半は動かさないので、名簿・マスタは使わない
    rd.tess.fails['時間切れ'] += 2
    assert j.take_tess_fails() == {'時間切れ': 2} and rd.tess.fails == {}
    assert j.take_tess_fails() == {}
    seen: list[tuple[Any, ...]] = []
    monkeypatch.setattr(j, 'run', lambda *a: seen.append(a) or [])
    job = object()
    j.main(['d1', 'd2', '-o', 'out.csv', '--assen', 'a.csv', '--status', '読み取り中(1/3)', '--quiet'], job)  # type: ignore[arg-type]
    j.main(['d1', '-o', 'out.csv'], job)  # type: ignore[arg-type]
    assert seen == [(['d1', 'd2'], 'out.csv', '読み取り中(1/3)', True, job, 'a.csv'), (['d1'], 'out.csv', '', False, job, '')]


def test_ai_log_kubun_is_a_value(tmp_path: Path) -> None:
    """AIの記録の区分が、文の言葉でなく値（AiNote）で決まることを確かめる（ふだんの送りは「正常」、人に回す行があれば「注意」）"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    ai.client = Fake(answer=ANSWER)
    said: list[Any] = []
    ai.run(p, str(tmp_path), job, log=said.append)
    sent = [m for m in said if 'AIに2行を送った' in m]
    assert len(sent) == 1 and sent[0].kubun == '正常' and sent[0].ev == 'ai'
    other = tmp_path / 'b'  # 答えが返らない場合は別の場所で（控えに答えが無い状態から）
    other.mkdir()
    p2, job2, ai2 = make(other, n=2, wait_sec=5)
    ai2.client = Fake(error=Exception('400 INVALID_ARGUMENT'))
    said2: list[Any] = []
    ai2.run(p2, str(other), job2, log=said2.append)
    assert [m.kubun for m in said2 if 'AIに2行を送った' in m] == ['注意']


def _proc(tmp_path: Path, judge: Any, ai: Any) -> tuple[process_pdf.PdfProcessor, Said, Any]:
    """身代わりの部品で PdfProcessor を作り、(処理, 記録の身代わり, 見張りの設定) を返す"""
    cfg = make_cfg(tmp_path)
    for d in (cfg.out_dir, cfg.recv_dir, cfg.cache_dir, cfg.book_dir):
        os.makedirs(d, exist_ok=True)
    pages = type('P', (), dict(load_pages=lambda self, pdf, key: ([('p01', None)], '直接'), ocr_image=lambda self, *a: 7))()
    header = type('H', (), dict(run_dir=lambda self, *a, **k: None))()
    rec = Said()
    return process_pdf.PdfProcessor(cfg, pages, header, judge, ai, rec), rec, cfg  # type: ignore[arg-type]


class _Judge:
    """照合の入口の身代わり。run は覚えた行を結果の CSV に書いて返し、take_tess_fails は覚えた失敗を1回だけ返す"""

    def __init__(self, rows: list[dict[str, str]], tess: dict[str, int] | None = None) -> None:
        """返す行と、Tesseract の失敗を覚える"""
        self.rows, self.tess = rows, dict(tess or {})
        self.tess_fail_trace = ''  # take_tess_fails と同時に入れ替わる道筋の身代わり（2026-10-19）
        self.mediation_pages: dict[Any, Any] = {}  # 整理番号のマスタと照らした数の身代わり（2026-10-22 足した。期待は変えていない）
        self.schedule_pages: dict[Any, Any] = {}  # 予定表と照らしたページの記録の身代わり（2026-10-26 足した。期待は変えていない）
        self.errors: list[tuple[str, str, str, str]] = []
        self.calls: list[tuple[Any, ...]] = []

    def run(self, dirs: list[str], out: str, status: str, quiet: bool, job: Any) -> list[dict[str, str]]:
        """照合の身代わり：呼ばれた引数を残し、覚えた行を out に書いて返す"""
        self.calls.append((dirs, out, status, quiet))
        with open(out, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(self.rows[0]))
            w.writeheader()
            w.writerows(self.rows)
        return [dict(r) for r in self.rows]

    def take_tess_fails(self) -> dict[str, int]:
        """覚えた失敗を返して空にする"""
        t, self.tess = self.tess, {}
        return t


def _pdf(tmp_path: Path) -> tuple[str, str]:
    """未分類フォルダに小さな PDF を置き、(場所, 指紋) を返す"""
    p = tmp_path / 'in' / '仮メン.pdf'
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b'%PDF-1.4\n%%EOF\n')
    return str(p), sha(str(p))


ROW = dict(元ファイル='x', ページ='p01', 車番='1', 判定='要確認', 理由='整理番号が怪しい', R='1', 場='松山')


def test_process_uses_judge_run_and_tess_fails(tmp_path: Path) -> None:
    """PdfProcessor が照合を Judge.run（引数の形を組み立てない口）で呼び、Tesseract の失敗を take_tess_fails で受け取って「異常」（tess_fail）を出すことを確かめる"""
    pdf, h = _pdf(tmp_path)
    j = _Judge([ROW], {'時間切れ': 1})
    proc, rec, _ = _proc(tmp_path, j, type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))())
    proc.process(pdf, h)
    dirs, out, status, quiet = j.calls[0]
    assert len(dirs) == 1 and out.endswith('result.csv') and status == '完了' and quiet is True
    msg, kubun, _, kw = rec.one('tess_fail')
    assert kubun == '異常' and kw['fails'] == {'時間切れ': 1} and '時間切れ1回' in msg


def test_ai_error_does_not_fail_the_pdf(tmp_path: Path) -> None:
    """AIの確かめが例外になっても PDF は失敗にならず、「異常」（ai_error。工程は AI）と呼び出しの道筋（trace）を記録し、機械の結果を置くことを確かめる"""
    pdf, h = _pdf(tmp_path)

    class BoomAI:
        """run で必ず例外を起こすAIの確かめの身代わり"""

        fail_detail: dict[str, str] = {}

        def run(self, *a: Any) -> int:
            """使用量が読めない例外を起こす"""
            raise ValueError('使用量が読めない（試し）')

    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), BoomAI())
    res = proc.process(pdf, h)
    msg, kubun, _, kw = rec.one('ai_error')
    assert kubun == '異常' and kw['工程'] == 'AI' and 'ValueError: 使用量が読めない（試し）' in msg and '読み取りは続ける' in msg and '対処' in msg
    assert 'Traceback' in kw['trace']
    assert res['状態'] == '読取済' and res['要確認'] == 1
    placed = list(csv.DictReader(open(os.path.join(cfg.out_dir, '仮メン.csv'), encoding='utf-8-sig')))
    assert placed == [ROW]  # 機械の結果のまま置いた


def test_ailog_takes_kubun_and_ev_from_value(tmp_path: Path) -> None:
    """見張りの AI の記録が、文の言葉でなく AiNote の値で区分と ev を決めることを確かめる"""
    proc, rec, _ = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(fail_detail={}))())
    proc.ailog(ai_check.AiNote('人に回す・上限・失敗の言葉が入っていても値が正常なら正常', '正常'))
    proc.ailog(ai_check.AiNote('控えが読めない', '注意', 'ai_cache_bad'))
    assert [(k, e) for _, k, e, _ in rec.lines] == [('正常', 'ai'), ('注意', 'ai_cache_bad')]


# ---- 結果の CSV を置けないとき（ほかのソフトで開いている） ----


def test_busy_result_is_placed_later(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """結果の CSV を置けないとき、やり直したうえで pending_out に残して「注意」（result_busy）を1回だけ出し、
    「1ページ目の結果を置いた」は出さず、閉じた後の retry_pending で同じ名前に置いて「正常」（result_placed_later）を出して外すことを確かめる"""
    pdf, h = _pdf(tmp_path)
    monkeypatch.setattr(process_pdf, 'RESULT_WRITE_WAIT_SEC', 0.0)
    real = process_pdf.write_csv
    tries: list[str] = []
    busy = {'on': True}

    def locked(src: str, out: str) -> None:
        """開いている間は PermissionError を起こす置き方の身代わり"""
        tries.append(out)
        if busy['on']:
            raise PermissionError(13, 'ほかのソフトが使用中', out)
        real(src, out)

    monkeypatch.setattr(process_pdf, 'write_csv', locked)
    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(run=lambda self, *a: 0, fail_detail={}))())
    out = os.path.join(cfg.out_dir, '仮メン.csv')
    proc.process(pdf, h)
    assert len(tries) == process_pdf.RESULT_WRITE_RETRIES + 1  # 最初の1回＋やり直し3回
    msg, kubun, _, kw = rec.one('result_busy')
    assert kubun == '注意' and '結果の CSV を置けなかった（ほかのソフトで開いている）。閉じれば次の回に置き直す' in msg and kw['out'] == out
    assert 'first_result' not in rec.evs() and not os.path.exists(out)
    assert list(proc.pending_out) == [out]
    proc.retry_pending()  # まだ開いている：何も出さない
    assert rec.evs().count('result_busy') == 1 and 'result_placed_later' not in rec.evs()
    busy['on'] = False
    proc.retry_pending()
    _, kubun2, _, kw2 = rec.one('result_placed_later')
    assert kubun2 == '正常' and kw2['out'] == out and proc.pending_out == {}
    assert list(csv.DictReader(open(out, encoding='utf-8-sig'))) == [ROW]
    assert not any(n.endswith('.csv') and n != '仮メン.csv' for n in os.listdir(cfg.out_dir))  # 別名は作らない


def test_pending_source_gone_is_dropped(tmp_path: Path) -> None:
    """置き直す元の CSV が無くなったときは、「注意」を出して置き直しをやめることを確かめる"""
    proc, rec, cfg = _proc(tmp_path, _Judge([ROW]), type('AI', (), dict(fail_detail={}))())
    proc.pending_out[os.path.join(cfg.out_dir, 'a.csv')] = str(tmp_path / '無い.csv')
    proc.retry_pending()
    assert proc.pending_out == {} and rec.one('result_pending_gone')[1] == '注意'
