"""AIの送り先が残高切れ（402）で断ったら、その日の AI を1日の上限に入った扱いにする試験（2026-10-17）。本物のAIには送らない（送り口を身代わりに差し替える）。
・402 で断られたら、同じPDFの後のページでは送らない。次のPDFからは、紙ごとに1回だけ試しに送り、また402なら止めたまま（その紙では「残高切れのため送っていない」を1行）、
  通れば止めを解いてふつうに送る（残高を足せば、見張りの起動し直しも設定の書き換えも要らない）。日付が変われば試さずに送る
・上限に入った記録の文は、その日の最初の1回だけ。理由・今日の使用・設定の上限・現場ですること・戻し方が入る。設定の上限に達したときも同じ形
・見張りを起動し直す（AiChecker を作り直す）か日付が変わると、また送る
・400・404（送り方の誤り）・429（回数の制限）の扱いは前と同じ（402 のときだけ止める）
・レース番号の確認の行は、同じPDFで1ページに1回だけ。「AIに送らなかった（1日の上限：理由）」「AIが答えなかった（理由）」「決められない」と書く。
  待ち時間切れの後に答えが来て決まったときは、決まった行をもう1回出す（記録と結果を食い違わせない）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    import pytest

import os
import sys
import csv
import json
import time
import dataclasses

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from test_ai_send import Fake, make, next_pdf, COLS, ROSTER  # noqa: E402  送り口の身代わりと、AIに送る行を持つ結果のCSV（同じ物を使う）
from judge.ai import check as ai_check  # noqa: E402
from judge.ai import usage as usage_mod  # noqa: E402
from common.job import PdfJob  # noqa: E402
from watch.base.ledger import sha  # noqa: E402

QUOTA = Exception('402 RESOURCE_EXHAUSTED. {"error": {"code": 402, "message": "Your prepayment credits are depleted.", "status": "RESOURCE_EXHAUSTED"}}')  # 本番の記録の fail_detail と同じ形


def sub(tmp_path: Path, name: str) -> Path:
    """試験の一時フォルダの中に、名前を付けたフォルダを作って返す（1つの試験で結果のCSVを2つ以上作るため）"""
    d = tmp_path / name
    d.mkdir()
    return d


def notes(said: 'list[str]') -> 'list[str]':
    """記録に出した文のうち、上限に入った文だけを返す"""
    return [m for m in said if 'AIの1日の上限に入ったので' in m]


def stopped_lines(said: 'list[str]') -> 'list[str]':
    """記録に出した文のうち、残高切れで止めている間の紙ごとの行だけを返す"""
    return [m for m in said if 'AIの残高切れのため、この紙ではAIに送っていない' in m]


def test_402_stops_then_tries_once_per_paper(tmp_path: Path) -> None:
    """402 で断られたら、同じPDFの後のページでは送らない。次のPDFでは試しの1回だけ送り、また402なら残りの行は送らず、その紙で止めている行を1回出す"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    fake = Fake(error=QUOTA)
    ai.client = fake
    said: list[str] = []
    ai.run(p, str(tmp_path), job, log=said.append)
    first = fake.calls
    assert 1 <= first <= 2  # 2行を同時に送るので、断られる前に出た分だけ（やり直しはしない）
    assert ai.usage.over() and ai.usage.stopped_today() == 'AIの前払いの残高が切れた'
    ai.run(p, str(tmp_path), job, log=said.append)  # 同じPDFの次のページ：試さない
    assert fake.calls == first
    nj = next_pdf(job)
    for _ in range(3):  # 次のPDFの3ページ：試しは最初の1回だけ
        ai.run(p, str(tmp_path), nj, log=said.append)
    assert fake.calls == first + 1
    assert any('AIに1行を送った' in m and 'ほかの1行は送らず人に回す' in m for m in said)
    got = stopped_lines(said)
    assert len(got) == 1 and getattr(got[0], 'kubun', '') == '注意'  # 上限に入った文を出した最初の紙では出さず、次の紙で1行
    assert '要確認の行は人に回る。残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）' in got[0]
    rows = list(csv.DictReader(open(p, encoding='utf-8-sig')))
    assert [r['判定'] for r in rows] == ['要確認', '要確認']  # 確定にはしない（人に回る）


def test_balance_added_resumes_without_restart(tmp_path: Path) -> None:
    """止めている間に残高が足されたら、次のPDFの試しの1回が通り、止めを解いて残りの行も送る。その後のPDFは試しでなくふつうに送る（見張りの起動し直しは要らない）"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    ai.client = Fake(error=QUOTA)
    ai.run(p, str(tmp_path), job, log=lambda m: None)
    ok = Fake(answer={'整理番号': '99', '登録番号': '99999', '姓名': 'x'})
    ai.client = ok  # 残高を足した（同じ日・同じ見張り）
    said: list[str] = []
    ai.run(p, str(tmp_path), next_pdf(job), log=said.append)
    assert ok.calls == 2 and ai.usage.stopped_today() is None and not ai.usage.over()
    assert any('止めていたAIへの送りを再開した' in m and getattr(m, 'kubun', '') == '正常' for m in said)
    assert not stopped_lines(said)
    p2, job2, _ = make(sub(tmp_path, 'next'), n=2, wait_sec=5)  # 次の紙（別の行。前の答えの控えに無い）
    ai.run(p2, str(tmp_path / 'next'), job2, log=said.append)
    assert ok.calls == 4  # 次の紙は試しでなく、2行とも同時に送る


def test_note_once_a_day_with_reason_and_action(tmp_path: Path) -> None:
    """上限に入った記録の文は、その日の最初の1回だけ。区分は注意。理由・今日の使用・設定の上限・現場ですること・戻し方が入る"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    ai.client = Fake(error=QUOTA)
    said: list[str] = []
    for j in (job, job, next_pdf(job)):
        ai.run(p, str(tmp_path), j, log=said.append)
    got = notes(said)
    assert len(got) == 1
    m = got[0]
    assert getattr(m, 'kubun', '') == '注意'
    assert '（理由：AIの前払いの残高が切れた。今日の使用0.00円・設定の上限100円）' in m
    assert '要確認の行は人に回る。きれいな紙だけを流すか、部長に上限を上げるか聞く。残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）' in m
    assert not any('AIの1日の上限に達しているため送らない' in x for x in said)  # 前の文（ページごとに出ていた）は出ない


def test_cap_reached_uses_same_note(tmp_path: Path) -> None:
    """設定の上限に達したときも同じ形の文を1回だけ出す。理由は「設定の上限に達した」、戻し方は上限の上げ方（残高を足しても今日の使用が残るため）"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    day = time.strftime('%Y-%m-%d')
    json.dump({day: dict(回数=150, 円=100.2, 送った行=150, 確定にした行=90)}, open(ai.cfg.usage_file, 'w', encoding='utf-8'))
    fake = Fake(answer={'整理番号': '10', '登録番号': '15000', '姓名': 'x'})
    ai.client = fake
    said: list[str] = []
    for j in (job, job, next_pdf(job)):
        ai.run(p, str(tmp_path), j, log=said.append)
    assert fake.calls == 0
    got = notes(said)
    assert len(got) == 1 and getattr(got[0], 'kubun', '') == '注意'
    assert '（理由：設定の上限に達した。今日の使用100.20円・設定の上限100円）' in got[0]
    assert '上限を上げるときは、設定.json の「AIの1日の上限_円」を書き換えて、見張りを起動し直すとすぐ送り始める' in got[0]
    assert '残高を足せば' not in got[0]


def test_next_day_or_restart_sends_again(tmp_path: Path, monkeypatch: 'pytest.MonkeyPatch') -> None:
    """日付が変われば、見張りを起動し直さず・設定を変えずに、同じ AiChecker で試しでなくふつうに送る。見張りを起動し直したときも送る"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    ai.client = Fake(error=QUOTA)
    ai.run(p, str(tmp_path), job, log=lambda m: None)
    assert ai.usage.over()
    real = time.strftime
    monkeypatch.setattr(usage_mod.time, 'strftime', lambda f, *a: '2099-01-01' if f == '%Y-%m-%d' and not a else real(f, *a))  # 次の日になった
    ok = Fake(answer={'整理番号': '99', '登録番号': '99999', '姓名': 'x'})
    ai.client = ok
    ai.run(p, str(tmp_path), next_pdf(job), log=lambda m: None)
    assert ok.calls == 2 and ai.usage.stopped_today() is None
    monkeypatch.undo()
    p2, job2, again = make(sub(tmp_path, 'restart'), n=2, wait_sec=5)  # 起動し直した見張りと、前の答えの控えに無い紙
    again.usage.stop('AIの前払いの残高が切れた')  # 起動し直す前の見張りで止めていても、起動し直した見張りは何も覚えていない
    again = ai_check.AiChecker(again.cfg, ROSTER)
    ok2 = Fake(answer={'整理番号': '99', '登録番号': '99999', '姓名': 'x'})
    again.client = ok2
    again.run(p2, str(tmp_path / 'restart'), job2, log=lambda m: None)
    assert ok2.calls == 2


def test_other_errors_do_not_stop_the_day(tmp_path: Path) -> None:
    """400・404 は前と同じく1行1回で送り直さず、429 は前と同じくやり直す。どちらも1日の上限には入れない"""
    for err, per_row in ((Exception('400 INVALID_ARGUMENT'), 1), (Exception('404 NOT_FOUND'), 1), (Exception('429 RESOURCE_EXHAUSTED. Quota exceeded per minute'), 3)):
        p, job, ai = make(sub(tmp_path, err.args[0][:3]), n=1, wait_sec=5)
        ai.cfg = dataclasses.replace(ai.cfg, retry_wait_sec=0.01)
        fake = Fake(error=err)
        ai.client = fake
        said: list[str] = []
        ai.run(p, str(tmp_path), job, log=said.append)
        assert fake.calls == per_row
        assert not ai.usage.over() and not notes(said)


def race_csv(tmp_path: Path) -> 'tuple[str, PdfJob]':
    """レース番号の確認待ち（1か2）の行を2ページ分（p01・p02）持つ結果のCSVと、行の場所（.rows.json。レース番号の箱 rbox 付き）を作る"""
    os.makedirs(tmp_path, exist_ok=True)
    img = str(tmp_path / 'p.png')
    g = np.full((200, 200), 255, np.uint8)
    g[10:20, 10:30] = 0
    g[60:70, 40:80] = 0
    job = PdfJob()
    job.images[img] = g
    base = dict(元ファイル='a.pdf', 場='松山', 日目='1', 選手名='', 判定='要確認', 入力に使う番号='', 整理番号の注意='', 裏付け='')
    rows = [dict(base, ページ=pg, R=R, 車番=str(c), 整理番号=str(10 + c), 登録番号=f'1500{c}', 理由='R番号の確認待ち(1か2)') for pg, R in (('p01', '1'), ('p02', '2')) for c in (1, 2)]
    p = str(tmp_path / 'result.csv')
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    box = {'p01': [10, 10, 30, 20], 'p02': [40, 60, 80, 70]}
    json.dump([dict(行=i, img=img, box=[0, 0, 200, 200], rbox=box[r['ページ']]) for i, r in enumerate(rows)], open(p + '.rows.json', 'w'))
    return p, job


def race_lines(said: 'list[str]') -> 'list[str]':
    """記録に出した文のうち、レース番号の確認の行だけを返す"""
    return [m for m in said if 'レース番号の確認' in m]


def test_race_line_once_per_page_with_reason(tmp_path: Path) -> None:
    """同じPDFで照合を3回やり直しても、レース番号の確認の行はページごとに1回だけ。402 で答えが無いときは理由を書き、「決められない」と書く。次のPDFでは上限で送らなかったと書く"""
    _, _, ai = make(sub(tmp_path, 'ai'), n=1, wait_sec=5)
    p, job = race_csv(tmp_path / 'race')
    fake = Fake(error=QUOTA)
    ai.client = fake
    said: list[str] = []
    for _ in range(3):  # 1ページ読むごとに全ページを照合し直す見張りと同じく、同じ結果を3回確かめる
        ai.run(p, str(tmp_path / 'race'), job, log=said.append)
    got = race_lines(said)
    assert len(got) == 2 and [m.split()[1] for m in got] == ['p01', 'p02']
    assert all('AIが答えなかった（前払いの残高切れ） → 決められない（レース番号を空けて要確認）' in m for m in got)
    assert not any('AIなし' in m or '食い違い（' in m for m in said)
    p2, job2 = race_csv(tmp_path / 'race2')
    said2: list[str] = []
    ai.run(p2, str(tmp_path / 'race2'), job2, log=said2.append)
    got2 = race_lines(said2)
    # 次のPDFは試しの1回だけ送る：1ページ目の問い合わせは断られ（残高切れ）、2ページ目の問い合わせは送らない（上限）
    assert len(got2) == 2 and 'AIが答えなかった（前払いの残高切れ） → 決められない（レース番号を空けて要確認）' in got2[0]
    assert 'AIに送らなかった（1日の上限：AIの前払いの残高が切れた） → 決められない（レース番号を空けて要確認）' in got2[1]
    assert fake.calls <= 3  # 最初のPDFの2ページ分の問い合わせと、次のPDFの試しの1回だけ


def test_race_line_when_ai_answers_differently(tmp_path: Path) -> None:
    """AIが答えて機械と違うときは「AI2 → 決められない」、一致するときは前と同じ「1Rに決定」"""
    _, _, ai = make(sub(tmp_path, 'ai'), n=1, wait_sec=5)
    p, job = race_csv(tmp_path / 'race')
    ai.client = Fake(answer={'数字': '1'})
    said: list[str] = []
    ai.run(p, str(tmp_path / 'race'), job, log=said.append)
    got = race_lines(said)
    assert 'p01 機械1R・広げた読み直しなし・AI1 → 1Rに決定' in got[0]
    assert 'p02 機械2R・広げた読み直しなし・AI1 → 決められない（レース番号を空けて要確認）' in got[1]


def test_no_wait_after_402(tmp_path: Path) -> None:
    """断られた後は待たない：送り口が1秒かかって断る作りで、同じPDFの次のページは0.3秒より短く、次のPDFは試しの1回の約1秒だけ（やり直しの待ちは無い）"""
    p, job, ai = make(tmp_path, n=2, wait_sec=5)
    ai.client = Fake(wait=1.0, error=QUOTA)
    secs = []
    for j in (job, job, next_pdf(job)):
        t0 = time.time()
        ai.run(p, str(tmp_path), j, log=lambda m: None)
        secs.append(time.time() - t0)
    assert secs[0] >= 1.0 and secs[1] < 0.3 and 1.0 <= secs[2] < 1.8


def test_race_line_again_when_late_answer_decides(tmp_path: Path) -> None:
    """1回目は待ち時間のうちに返事が来ず「待ち時間切れ → 決められない」、次の照合で答えが来て決まったら、決まった行をもう1回出す（結果の CSV と記録を食い違わせない）"""
    _, _, ai = make(sub(tmp_path, 'ai'), n=1, wait_sec=0.3)
    p, job = race_csv(tmp_path / 'race')
    ai.client = Fake(wait=1.0, answer={'数字': '1'})
    said: list[str] = []
    ai.run(p, str(tmp_path / 'race'), job, log=said.append)
    first = [m for m in race_lines(said) if ' p01 ' in m]
    assert len(first) == 1 and 'AIが答えなかった（0.3秒の待ち時間切れ） → 決められない（レース番号を空けて要確認）' in first[0]
    time.sleep(0.8)  # 裏で送っていた1回目の返事が終わるのを待つ（控えには入れない）
    ai.client = Fake(answer={'数字': '1'})
    # 2026-11-06 2回目はすぐ答える身代わりなので、待ち時間を長くする（0.3秒のままだと、CI の機械が混んだときにすぐの答えも待ち時間切れになり、
    # 同じ理由の行は1回しか出さないので2回目の行が出ずに落ちた。e45120f の CI）。1回目の待ち時間切れの確かめは上で済んでいる
    ai.cfg = dataclasses.replace(ai.cfg, wait_sec=5)
    p2, job2 = race_csv(tmp_path / 'race_again')  # 照合のやり直し：同じ行（R番号の確認待ち）がもう一度来る
    job2.race_logged = job.race_logged
    job2.ai_noans = job.ai_noans
    ai.run(p2, str(tmp_path / 'race_again'), job2, log=said.append)
    got = [m for m in race_lines(said) if ' p01 ' in m]
    assert len(got) == 2 and 'AI1 → 1Rに決定' in got[1]
    rows = list(csv.DictReader(open(p2, encoding='utf-8-sig')))
    assert [r['R'] for r in rows if r['ページ'] == 'p01'] == ['1', '1']


def test_watcher_402_then_balance_added(tmp_path: Path) -> None:
    """見張りの PDF の処理（watch/process_pdf.py の PdfProcessor）を通して：1本目で 402 → 上限に入った文、2本目は試しの1回だけで「送っていない」の行、
    残高を足した後の3本目は試しが通って「再開した」の行が出て、要確認の行を確定にする（見張りの起動し直しも設定の書き換えもしない）"""
    import cv2
    from test_process_fixes import _proc, _Judge, ANSWER

    img = str(tmp_path / 'p01.png')
    g = np.full((200, 400), 255, np.uint8)
    g[20:40, 10:200] = 0
    cv2.imwrite(img, g)
    row = dict(
        元ファイル='x',
        ページ='p01',
        場='松山',
        日目='1',
        R='1',
        車番='1',
        整理番号='10',
        登録番号='15000',
        選手名='',
        判定='要確認',
        入力に使う番号='',
        理由='整理番号が怪しい（2回の読みが違う）',
        整理番号の注意='',
        裏付け='',
    )

    class Judge(_Judge):
        """照合の身代わり：結果の CSV と、行の場所（.rows.json。画像はディスクの PNG）を書く"""

        def run(self, dirs: list[str], out: str, status: str, quiet: bool, job: object) -> list[dict[str, str]]:
            """結果の CSV と行の場所を書いて、行を返す"""
            rows = super().run(dirs, out, status, quiet, job)
            json.dump([dict(行=0, img=img, box=[0, 0, 400, 60])], open(out + '.rows.json', 'w'))
            return rows

    _, _, ai = make(sub(tmp_path, 'ai'), n=1, wait_sec=5)
    ai.roster.names[15000] = 'x'  # 名簿の名前（AIの答えの名前と照らす）
    proc, rec, _ = _proc(tmp_path, Judge([row]), ai)
    quota = Fake(error=QUOTA)
    ai.client = quota
    for i in (1, 2):  # 1本目：402 で止める。2本目：試しの1回だけ（また 402）
        p = tmp_path / 'in' / f'仮メン{i}.pdf'
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(f'%PDF-1.4\n%{i}\n%%EOF\n'.encode())
        proc.process(str(p), sha(str(p)))
    msgs = [m for m, *_ in rec.lines]
    assert quota.calls == 2
    assert sum('AIの1日の上限に入ったので' in m for m in msgs) == 1
    assert sum('この紙ではAIに送っていない' in m for m in msgs) == 1
    ok = Fake(answer=dict(ANSWER, 姓名='x'))
    ai.client = ok  # 残高を足した（同じ見張りのまま）
    p = tmp_path / 'in' / '仮メン3.pdf'
    p.write_bytes(b'%PDF-1.4\n%3\n%%EOF\n')
    res = proc.process(str(p), sha(str(p)))
    msgs = [m for m, *_ in rec.lines]
    assert ok.calls == 1 and any('止めていたAIへの送りを再開した' in m for m in msgs)
    assert res['確定'] == 1 and res['要確認'] == 0
