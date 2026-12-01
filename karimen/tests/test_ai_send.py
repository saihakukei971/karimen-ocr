"""AIへの送り方（judge/ai/check.py の AiChecker.run・ask）の試験（2026-10-09）。本物のAIには送らない（送り口を身代わりに差し替える）。
・待つのをやめた後は、裏でやり直しを送らない（前は最大3回送り続けて料金が足された）
・答えが返らなかった行は控え（ai_cache.json）に入れず、「送った行」にも数えず、次のPDF・入れ直しのときにもう一度送る
・同じPDFを読んでいる間は、答えが返らなかった問い合わせを次のページの照合で聞き直さない（AIが落ちているときも、ページごとに待ちと料金の回数を増やさない）
・送るとき、関数を自動で呼ぶ機能（AFC）を切り、部品（google-genai）の英語の注意を見張りの画面に出さない（2026-10-19）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from pathlib import Path
    import pytest

import os
import sys
import csv
import json
import time
import threading

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import testcfg  # noqa: E402

os.environ.setdefault('OCR_ROSTER', testcfg.get('名簿'))
import numpy as np  # noqa: E402
from judge.ai import check as ai_check  # noqa: E402
from judge.ai.send.gemini import GeminiSender  # noqa: E402
from data.roster import Roster  # noqa: E402

ROSTER = Roster(os.environ['OCR_ROSTER'])  # 名簿（AIが読んだ名前を照らす。本番と同じく作って渡す）
from common.job import PdfJob  # noqa: E402
from google.genai import types  # noqa: E402,F401  送る前に読み込んでおく（初回の読み込みに時間がかかり、待ちの秒を食うため）

COLS = ['元ファイル', 'ページ', '場', '日目', 'R', '車番', '整理番号', '登録番号', '選手名', '判定', '入力に使う番号', '理由', '整理番号の注意', '裏付け']


class Fake(GeminiSender):
    """AIの送り口の身代わり。Gemini の送り口（GeminiSender）の、google-genai の送り先の所だけを自分にする（答えの読み替え・見分けは本物を通す。2026-10-19）。
    answer が None なら、wait 秒待ってから通信の失敗を起こす"""

    def __init__(self, wait: float = 0.0, answer: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        """答える前に待つ秒（wait）・返す答え（answer）・起こす例外（error。None なら通信の失敗）を覚え、呼ばれた回数（calls）を0にする"""
        super().__init__(self)
        self.models = self
        self.calls = 0
        self.wait = wait
        self.answer = answer
        self.error = error
        self.lock = threading.Lock()

    def generate_content(self, **k: Any) -> object:
        """呼ばれた回数を数え、wait 秒待つ。answer があれば、使用量と本文（answer を JSON にした文）を持つ答えを返し、無ければ例外を起こす"""
        with self.lock:
            self.calls += 1
        time.sleep(self.wait)
        if self.answer is None:
            raise self.error or ConnectionError('connect failed')

        class U:
            """答えの使用量の身代わり（送った分1000・返ってきた分50・考えた分0）"""

            prompt_token_count = 1000
            candidates_token_count = 50
            thoughts_token_count = 0

        class R:
            """答えの身代わり（使用量と本文を入れる）"""

            usage_metadata: object
            text: str
            pass

        r = R()
        r.usage_metadata = U()
        r.text = json.dumps(self.answer, ensure_ascii=False)
        return r


def make(tmp_path: Path, n: int = 2, wait_sec: float = 0.5) -> tuple[str, PdfJob, ai_check.AiChecker]:
    """要確認でAIに送る条件に合う行を n 行持つ結果のCSVと、行の場所（.rows.json）を作る。画像はPDF1本の入れ物（PdfJob）のメモリに置く。(CSVの場所, 入れ物, AIの確かめ（送り先はまだ無い）) を返す"""
    img = str(tmp_path / 'p01.png')
    g = np.full((400, 400), 255, np.uint8)
    for i in range(n):
        g[20 + i * 40 : 30 + i * 40, 10 + i * 7 : 60 + i * 7] = 0  # 行ごとに違う切り抜き（同じ問い合わせにならないように）
    job = PdfJob()  # 新しいPDFを読み始めた状態から
    job.images[img] = g
    rows = [
        dict(
            元ファイル='a.pdf',
            ページ='p01',
            場='松山',
            日目='1',
            R='1',
            車番=str(i + 1),
            整理番号=str(10 + i),
            登録番号=f'1500{i}',
            選手名='',
            判定='要確認',
            入力に使う番号='',
            理由='整理番号が怪しい（2回の読みが違う）',
            整理番号の注意='',
            裏付け='',
        )
        for i in range(n)
    ]
    p = str(tmp_path / 'result.csv')
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    json.dump([dict(行=i, img=img, box=[0, 10 + i * 40, 400, 40 + i * 40]) for i in range(n)], open(p + '.rows.json', 'w'))
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), model='身代わり', cap_yen=100.0, cap_count=2000, wait_sec=wait_sec, concurrency=8), ROSTER)
    return p, job, ai


def next_pdf(job: PdfJob) -> PdfJob:
    """次のPDF（同じPDFの入れ直しを含む）の入れ物。画像は同じ物をメモリに置く（前の入れ物の答えなしの覚えは持ち越さない）"""
    nj = PdfJob()
    nj.images.update(job.images)
    return nj


def test_no_retry_after_giving_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """待ちの秒（0.5秒）で待つのをやめて戻り、その後も裏でやり直しを送らない（送ったのは2行の1回ずつだけ）ことを確かめる"""
    p, job, ai = make(tmp_path, n=2, wait_sec=0.5)
    fake = Fake(wait=0.3)
    ai.client = fake
    t0 = time.time()
    ai.run(p, str(tmp_path), job, log=lambda m: None)
    assert time.time() - t0 < 2.0  # 待ちの秒0.5のあと戻る。パソコンが混んでいても落ちないよう余裕を持たせた（前の作りは、待つのをやめた後も送り続けて戻るのが数秒〜最長約90秒遅れた）
    at_return = fake.calls
    time.sleep(2.8)  # 前の作りなら、この間に2秒あけてやり直しを送っていた（1行あたり最大3回）
    assert fake.calls == at_return == 2


def test_failed_answer_is_not_kept_and_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """答えが返らなかった行は控えに入れず、送った行にも数えず（料金の回数には数える）、次のPDFではもう一度送って答えを控えに入れ、その後は控えから使って送らないことを確かめる"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    said = []
    # 1回目：答えが返らない（送り方の誤りはやり直さないので、すぐ「答えなし」で戻る）
    fake = Fake(error=Exception('400 INVALID_ARGUMENT'))
    ai.client = fake
    ai.run(p, str(tmp_path), job, log=said.append)
    cache = json.load(open(tmp_path / 'ai_cache.json', encoding='utf-8'))
    use = json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8'))[time.strftime('%Y-%m-%d')]
    assert fake.calls == 2 and cache == {}  # 答えなしを控えに入れない
    assert use['送った行'] == 0 and use['回数'] == 2  # 送った行に数えない（料金の回数には数える）
    assert '2行は答えが無く人に回す' in said[-1]
    # 2回目：次のPDF（入れ直し）として、同じ行をもう一度送り、答えを控えに入れる
    job = next_pdf(job)
    fake2 = Fake(answer=dict(整理番号='10', 登録番号='15000', 期='', 姓名='', 級班='', 年齢='', 読めない項目=[]))
    ai.client = fake2
    ai.run(p, str(tmp_path), job, log=said.append)
    cache = json.load(open(tmp_path / 'ai_cache.json', encoding='utf-8'))
    use = json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8'))[time.strftime('%Y-%m-%d')]
    assert fake2.calls == 2 and len(cache) == 2 and use['送った行'] == 2
    # 3回目：控えにあるので送らない
    ai.run(p, str(tmp_path), job, log=said.append)
    assert fake2.calls == 2


def test_old_empty_answers_are_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """前の作りで控えに入った「答えなし」（null）は、覚えていない扱いにしてもう一度送る"""
    p, job, ai = make(tmp_path, n=1, wait_sec=5)
    fake = Fake(error=Exception('400 INVALID_ARGUMENT'))
    ai.client = fake
    ai.run(p, str(tmp_path), job, log=lambda m: None)
    import hashlib

    h = hashlib.sha1(ai_check._crop(json.load(open(p + '.rows.json'))[0], job.images)).hexdigest()  # pyright: ignore[reportArgumentType]  試験の紙の画像はあるので切り抜きは必ず返る
    json.dump({h: None}, open(tmp_path / 'ai_cache.json', 'w'))
    job = next_pdf(job)  # 次のPDF（入れ直し）として読む
    fake.calls = 0
    ai.run(p, str(tmp_path), job, log=lambda m: None)
    assert fake.calls == 1


def _rq(tmp_path: Path, p: str) -> None:
    """結果のCSVの1行目を、縦書きのレース番号でAIに確かめる行にする（レース番号の欄の場所 rbox を足す）"""
    rows = list(csv.DictReader(open(p, encoding='utf-8-sig')))
    rows[0]['理由'] = 'R番号の確認待ち(縦書き)'
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    b = json.load(open(p + '.rows.json'))
    b[0]['rbox'] = [300, 0, 380, 60]
    json.dump(b, open(p + '.rows.json', 'w'))


def test_same_pdf_does_not_ask_again_after_no_answer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AIが毎回すぐ失敗する障害：同じPDFの3ページ分の照合（run を3回）で、問い合わせは1ページ目の分だけ。
    次のPDF（新しい入れ物）では、もう一度聞く。控えには入れない"""
    p, job, ai = make(tmp_path, n=3, wait_sec=5)
    _rq(tmp_path, p)  # 行の問い合わせ2行（1行目は縦書きのレース番号の問い合わせにした）＋レース番号の問い合わせ1つ
    fake = Fake(error=Exception('400 INVALID_ARGUMENT'))
    ai.client = fake
    said = []
    per_page = []
    orig = open(p, encoding='utf-8-sig').read()  # 照合の結果（本番では、1ページ読むごとに照合が作り直す）
    for _ in range(3):  # 1ページ読むごとに、それまでの全ページで照合し直す
        open(p, 'w', encoding='utf-8-sig').write(orig)
        before = fake.calls
        ai.run(p, str(tmp_path), job, log=said.append)
        per_page.append(fake.calls - before)
    assert per_page == [3, 0, 0], per_page
    assert json.load(open(tmp_path / 'ai_cache.json', encoding='utf-8')) == {}
    assert any('前に答えが無かった2行' in m for m in said)
    job = next_pdf(job)  # 次のPDF（同じPDFの入れ直しを含む）
    open(p, 'w', encoding='utf-8-sig').write(orig)
    ai.run(p, str(tmp_path), job, log=said.append)
    assert fake.calls == 6


def test_cap_counts_requests_in_flight(tmp_path: Path) -> None:
    """料金の上限（2026-10-09）：同時に送っている途中の分も見込みで数え、上限を超える送りは始めない。
    前は使った額だけを見ていたので、使った額0円のうちに同時に8件送り出し、上限を超えることがあった"""
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), model='身代わり', cap_yen=1.0, cap_count=2000, wait_sec=5, concurrency=8, est_yen=0.6), ROSTER)
    fake = Fake(wait=0.3, answer={'整理番号': '1'})
    ai.client = fake
    ts = [threading.Thread(target=ai.ask, args=(b'x',)) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    use = json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8'))
    u = next(iter(use.values()))
    assert fake.calls == 1  # 見込み0.6円の2件目は 1.2円 > 上限1.0円 なので送らない
    assert u['円'] <= 1.0
    assert ai.usage.pending == {'円': 0.0, '回数': 0}  # 送り終わったら見込みを戻す


def test_answer_without_usage_or_text(tmp_path: Path) -> None:
    """使用量や本文の無い答え（2026-10-09）：例外にせず、使用量が無ければ見込み額で数え、本文が無ければ答えなしとして送り直さない"""
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), model='身代わり', cap_yen=100.0, cap_count=2000, wait_sec=5, concurrency=8, est_yen=0.6), ROSTER)

    class Empty:
        """使用量も本文も無い答えを返す、AIの送り口の身代わり（呼ばれた回数を calls に数える）"""

        def __init__(self) -> None:
            """送り口（models）を自分にし、呼ばれた回数（calls）を0にする"""
            self.models = self
            self.calls = 0

        def generate_content(self, **k: Any) -> object:
            """呼ばれた回数を数え、使用量も本文も None の答えを返す"""
            self.calls += 1

            class R:
                """使用量も本文も無い答え"""

                usage_metadata = None
                text = None

            return R()

    fake = Empty()
    ai.client = GeminiSender(fake)
    assert ai.ask(b'x') is None
    assert fake.calls == 1  # 送り直さない
    u = next(iter(json.load(open(tmp_path / 'AI使用量.json', encoding='utf-8')).values()))
    assert u['回数'] == 1 and u['円'] == 0.6
    assert ai.fails['答えが空'] == 1


def test_afc_is_off_and_no_english_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    """AIに送るとき、関数を自動で呼ぶ機能（AFC）を切っている（2026-10-19）。本物の部品（google-genai）の送り口を通し、英語の注意が出ないこと・答えが受け取れることを確かめる（通信だけ身代わりにする）"""
    import logging
    from google import genai
    from google.genai import models as genai_models

    sent: list[Any] = []

    class R:
        """答えの身代わり（使用量と本文）"""

        usage_metadata = None
        text = '{"整理番号": "10"}'

    def fake_send(self: object, *, model: str, contents: Any, config: Any) -> object:
        """通信の身代わり：渡された設定を覚え、答えを返す"""
        sent.append(config)
        return R()

    monkeypatch.setattr(genai_models.Models, '_generate_content', fake_send)
    monkeypatch.setattr(genai_models.Models, '_logged_afc_warning', False)  # 部品は最初の1回だけ注意を出すので、毎回はじめの状態にする
    ai = ai_check.AiChecker(ai_check.AiSettings(usage_file=str(tmp_path / 'AI使用量.json'), model='身代わり', cap_yen=100.0, cap_count=2000, wait_sec=5, concurrency=8, est_yen=0.6), ROSTER)
    ai.client = GeminiSender(genai.Client(api_key='試験のため送らない'))
    with caplog.at_level(logging.INFO, logger='google_genai'):
        assert ai.ask(b'x') == {'整理番号': '10'}
    assert len(sent) == 1 and sent[0].automatic_function_calling.disable is True
    assert not [r for r in caplog.records if 'AFC' in r.getMessage()]  # 切る前は「Direct use of automatic function calling (AFC) …」の注意が出ていた
