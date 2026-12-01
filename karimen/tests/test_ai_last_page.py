"""AIの確かめを最後のページで1回だけ呼ぶ動きの試験（2026-10-28）。読み取りの部品と本物のAIは使わない（身代わりにする）。
・何ページの紙でも、AIの確かめは状態が完了の照合の後に1回だけ呼ばれ、途中のページでは呼ばれない
・最後のページが出走表でない（目印0）ページでも、前のページに行があればAIの確かめは1回呼ばれる
・1ページ目の結果は、AIを待たずに置かれる（仮メン入力は完了の結果しか読まないので、途中の結果にAIの確かめは要らない）
・AIで確定にした行は、置いた結果の CSV に入る"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path

import csv
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch import process_pdf  # noqa: E402
from watch.base.ledger import sha  # noqa: E402
from test_watch_checks import Said, make_cfg  # noqa: E402

ROW = dict(元ファイル='x', ページ='p01', 車番='1', 判定='要確認', 理由='整理番号が怪しい', R='1', 場='松山', 整理番号='10', 登録番号='15000', 裏付け='')  # AI に送る行の形


class _Pages:
    """ページを読む部品の身代わり。load_pages はページの一覧を返し、ocr_image はページの順に目印の数 ns を返す"""

    def __init__(self, ns: list[int]) -> None:
        """ページごとの目印の数を覚える（ページの数は ns の数）"""
        self.ns, self.i = ns, 0

    def load_pages(self, pdf: str, key: str) -> tuple[list[tuple[str, Any]], str]:
        """p01〜pNN の一覧を返す"""
        return [(f'p{k:02d}', None) for k in range(1, len(self.ns) + 1)], '直接'

    def ocr_image(self, *a: Any) -> int:
        """次のページの目印の数を返す（読まない）"""
        self.i += 1
        return self.ns[self.i - 1]


class _Header:
    """見出しの読み直しの身代わり（何もしない）"""

    def run_dir(self, *a: Any, **k: Any) -> None:
        """何もしない"""


class _Judge:
    """照合の入口の身代わり。run は覚えた行に状態の欄を付けて結果の CSV に書き、返す"""

    def __init__(self, rows: list[dict[str, str]]) -> None:
        """返す行を覚える"""
        self.rows = rows
        self.errors: list[tuple[str, str, str, str]] = []
        self.tess_fail_trace = ''
        self.mediation_pages: dict[Any, Any] = {}
        self.schedule_pages: dict[Any, Any] = {}

    def take_tess_fails(self) -> dict[str, int]:
        """Tesseract の失敗の数の身代わり（失敗なし）"""
        return {}

    def run(self, dirs: list[str], out: str, status: str, quiet: bool, job: Any) -> list[dict[str, str]]:
        """照合の身代わり：覚えた行に状態（読み取り中(k/N)／完了）を付けて out に書いて返す"""
        rows = [dict(r, 状態=status) for r in self.rows]
        with open(out, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return rows


class _Ai:
    """AIの確かめの身代わり。呼ばれたときの結果の CSV の状態を覚え、要確認の行を確定にして書き戻す"""

    fail_detail: dict[str, str] = {}

    def __init__(self, rec: Said | None = None, enabled: bool = False, confirm: bool = True) -> None:
        """呼ばれた回の状態の一覧と、最初に呼ばれた時点の記録の行の数を空にする。enabled：AI を使う設定の身代わり。confirm：行を確定にするか"""
        self.seen: list[str] = []
        self.rec, self.lines_at_call = rec, -1
        self.enabled, self.confirm = enabled, confirm

    def run(self, csv_path: str, cache_dir: str, job: Any, log: Any) -> int:
        """結果の CSV の状態を覚え、行を確定にして書き戻し（confirm のとき）、確定にした数を返す"""
        rows = list(csv.DictReader(open(csv_path, encoding='utf-8-sig')))
        self.seen.append(rows[0]['状態'])
        if self.lines_at_call < 0:  # 最初に呼ばれた時点だけ覚える
            self.lines_at_call = len(self.rec.lines) if self.rec else -1
        if not self.confirm:
            return 0
        for r in rows:
            r['判定'] = '確定'
            r['裏付け'] = 'AI一致'
            r['理由'] = ''
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return len(rows)


def _run(tmp_path: Path, ns: list[int], enabled: bool = False, confirm: bool = True) -> tuple[_Ai, Said, Any]:
    """身代わりの部品で ns のページ数の紙を1本読み、(AIの身代わり, 記録の身代わり, 見張りの設定) を返す"""
    cfg = make_cfg(tmp_path)
    for d in (cfg.out_dir, cfg.recv_dir, cfg.cache_dir, cfg.book_dir):
        os.makedirs(d, exist_ok=True)
    rec = Said()
    ai = _Ai(rec, enabled, confirm)
    proc = process_pdf.PdfProcessor(cfg, _Pages(ns), _Header(), _Judge([ROW]), ai, rec)  # type: ignore[arg-type]
    p = tmp_path / 'in' / '仮メン.pdf'
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b'%PDF-1.4\n%%EOF\n')
    proc.process(str(p), sha(str(p)))
    return ai, rec, cfg


def test_ai_called_once_on_last_page(tmp_path: Path) -> None:
    """3ページの紙で、AIの確かめは1回だけ、状態が完了の結果に対して呼ばれ、置いた結果の CSV に AI で確定にした行が入ることを確かめる"""
    ai, _, cfg = _run(tmp_path, [7, 7, 7])
    assert ai.seen == ['完了']
    placed = list(csv.DictReader(open(os.path.join(cfg.out_dir, '仮メン.csv'), encoding='utf-8-sig')))
    assert [r['判定'] for r in placed] == ['確定'] and placed[0]['状態'] == '完了'


def test_ai_called_when_last_page_is_not_a_race_page(tmp_path: Path) -> None:
    """最後のページが出走表でない（目印0）ページでも、前のページに行があれば、AIの確かめは完了の結果に対して1回呼ばれることを確かめる"""
    ai, _, _ = _run(tmp_path, [7, 7, 0])
    assert ai.seen == ['完了']


def test_one_page_paper_calls_ai_once(tmp_path: Path) -> None:
    """1ページだけの紙は、そのページが最後のページなので、今までどおりAIの確かめが1回呼ばれることを確かめる"""
    ai, _, _ = _run(tmp_path, [7])
    assert ai.seen == ['完了']


def test_first_result_is_placed_before_ai(tmp_path: Path) -> None:
    """1ページ目の結果（first_result の記録）は、AIの確かめが呼ばれる前に置かれることを確かめる"""
    ai, rec, _ = _run(tmp_path, [7, 7, 7])
    firsts = [i for i, line in enumerate(rec.lines) if line[2] == 'first_result']
    assert len(firsts) == 1 and rec.lines[firsts[0]][3]['ページ'] == '1/3'
    assert firsts[0] < ai.lines_at_call


def test_page_line_counts_ai_rows_as_waiting(tmp_path: Path) -> None:
    """AI を使う設定では、途中のページの AI に送る行を「人が確かめる」でなく確かめ待ち（AIで機械の読みを確かめる）に数え、その行の「人が確かめる」の行を出さないことを確かめる"""
    _, rec, _ = _run(tmp_path, [7, 7, 7], enabled=True)
    first = [x for x in rec.lines if x[2] == 'page'][0]
    assert first[3]['ページ'] == '1/3' and first[3]['wait'] == 1 and first[1] == '正常'
    assert '確かめ待ち1人（AIで機械の読みを確かめる。PDFを読み終えたら決まる）・人が確かめる0人' in first[0]
    assert not [x for x in rec.lines if x[2] == 'row_check' and x[3]['ページ'] == '1/3']


def test_settle_line_says_ai_confirmed(tmp_path: Path) -> None:
    """最後のページの AI で確定になった行は、「R番号を…で決めた」でなく「最後のページの後のAIの確かめでn人を確定」と記録に出ることを確かめる"""
    _, rec, _ = _run(tmp_path, [7, 7, 7], enabled=True)
    settled = [x for x in rec.lines if x[2] == 'page_settled']
    assert len(settled) == 1 and '最後のページの後のAIの確かめで1人を確定 → 1人確定' in settled[0][0] and 'R番号を' not in settled[0][0]


def test_ai_left_rows_go_to_people_with_reason(tmp_path: Path) -> None:
    """AI でも確定にならなかった行は、最後のページの後に「AIの確かめで確定にならなかった（…）→ n人を人へ」と、その行の「人が確かめる」の行が出ることを確かめる"""
    _, rec, _ = _run(tmp_path, [7, 7, 7], enabled=True, confirm=False)
    checks = [x for x in rec.lines if x[2] == 'page_check' and 'AIの確かめで確定にならなかった（AIの答えが合わない・上限などで送れなかった）→ 1人を人へ' in x[0]]
    assert len(checks) == 1 and 'R番号は決まったが' not in ''.join(x[0] for x in rec.lines)
    assert [x for x in rec.lines if x[2] == 'row_check' and x[3]['ページ'] == '1/3']


def test_ai_off_counts_rows_as_people(tmp_path: Path) -> None:
    """AI を使わない設定では、途中のページでも前と同じく「人が確かめる」に数えることを確かめる"""
    _, rec, _ = _run(tmp_path, [7, 7, 7], enabled=False, confirm=False)
    first = [x for x in rec.lines if x[2] == 'page'][0]
    assert first[3]['wait'] == 0 and '確定0人・人が確かめる1人' in first[0]


def test_row_with_race_wait_and_seiri_doubt_waits_for_ai(tmp_path: Path) -> None:
    """R番号の確かめ待ちと整理番号の怪しさが重なった行も、途中のページでは「人が確かめる」でなく確かめ待ちに数え、人が確かめる行を出さないことを確かめる（西武園 10/28 13:58 の2Rの形）"""
    mixed = dict(ROW, R='', 理由='R番号の確認待ち(1か2);整理番号が怪しい（2回の読みが違う(1/48)）')
    cfg = make_cfg(tmp_path)
    for d in (cfg.out_dir, cfg.recv_dir, cfg.cache_dir, cfg.book_dir):
        os.makedirs(d, exist_ok=True)
    rec = Said()
    proc = process_pdf.PdfProcessor(cfg, _Pages([7, 7]), _Header(), _Judge([mixed]), _Ai(rec, True, False), rec)  # type: ignore[arg-type]
    p = tmp_path / 'in' / '仮メン.pdf'
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b'%PDF-1.4\n%%EOF\n')
    proc.process(str(p), sha(str(p)))
    first = [x for x in rec.lines if x[2] == 'page'][0]
    assert first[3]['wait'] == 1 and '人が確かめる0人' in first[0]
    last_page = [i for i, x in enumerate(rec.lines) if x[2] == 'page'][-1]
    assert all(i > last_page for i, x in enumerate(rec.lines) if x[2] == 'row_check')  # 人が確かめる行は、最後のページを読んだ後にだけ出る
    # 最後まで R番号が決まらないので、R番号の文で人へ回る（AI でも確定にできなかった、とは書かない）
    assert [x for x in rec.lines if x[2] == 'page_check' and 'R番号を前後のページの並び・発走時刻・AIでも決められなかった → 1人を人へ' in x[0]]
    assert not [x for x in rec.lines if 'AIの確かめで確定にならなかった' in x[0]]


def test_settle_text_ai_count_outside_quotes_and_from_race_wait() -> None:
    """R番号の確かめ待ちにした行が、後ろのページで R番号が決まり、最後の AI で確定になったときも AI の人数に数え、文はかぎかっこの外に書くことを確かめる（松阪 10/01 16:47 の2ページ目の形）"""
    from watch import check_text

    base = dict(元ファイル='_2026_10_01_16_47_50_212315__x.pdf', ページ='p02', R='2', 場='松阪', 判定='確定', 理由='', 裏付け='', R番号の決め方='前後のページと並びが合う')
    real = [dict(base, 車番=str(c)) for c in range(1, 8)]
    real[6]['裏付け'] = 'AI一致'  # 7番車は R番号の確かめ待ちから、最後の AI の確かめで確定になった
    seen = {'p02': dict(k=2, ok=0, waited={str(c) for c in range(1, 8)}, place='松阪', aiw=set())}
    out = check_text.settle(real, seen, 3, 3)
    texts = [t for _, t, _, ev, _, _ in out if ev == 'page_settled']
    assert len(texts) == 1 and 'R番号を「前後のページと並びが合う」で決めた・AIの確かめで1人 → 7人確定' in texts[0]


def test_race_left_blank_by_ai_is_not_called_decided() -> None:
    """最後の AI で R番号が食い違って空けられた行は、「R番号は決まったが」でなく「R番号を…AIでも決められなかった」で人へ回すことを確かめる（10/02 09:18 着の1ページ目の形）"""
    from watch import check_text

    base = dict(元ファイル='_2026_10_02_09_18_00_212284__x.pdf', ページ='p01', R='', 場='松山', 判定='要確認', 裏付け='', R番号の決め方='')
    real = [dict(base, 車番=str(c), 理由='R番号が機械とAIで食い違う(1/読めない)') for c in range(1, 8)]
    seen = {'p01': dict(k=1, ok=0, waited={str(c) for c in range(1, 8)}, place='松山', aiw=set())}
    texts = [t for _, t, _, _, _, _ in check_text.settle(real, seen, 2, 2)]
    assert any('R番号を前後のページの並び・発走時刻・AIでも決められなかった → 7人を人へ' in t for t in texts)
    assert not any('R番号は決まったが' in t for t in texts)
