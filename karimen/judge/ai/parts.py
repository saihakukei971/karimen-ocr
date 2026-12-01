"""AIの確かめで使う、共有の状態を持たない小道具（2026-10-09 judge/ai/check.py から移した。2026-10-10 開発の基準との照合で、数に名前を付け、送り方の誤りの見分けを1か所にした）。
・normalize_ai_text：名前の正規化（全角半角・空白・旧字）／_crop：行の画像の切り抜き（PNG）／_kind：送れなかった理由の種類（残高切れ・送り方の誤りの見分けは送り口に聞く。2026-10-19）
・_keep：返ってきた答えを控えに入れる／_eligible：AIに送る行か（理由が整理番号・名前・級班年齢・期（読めない・近い選手と合わない）・
  別の選手も名簿と合う（2026-10-20。2026-10-24 から2字違いまで）だけの要確認の行）"""

import os
import re
import cv2
from common import image_io  # 画像の読み書き（日本語を含む場所でも読み書きできる形）
from common.text import normalize_name  # 名前の比べ用のそろえ方（照合と同じ古い字の表。2026-10-24）
from data.names import RIVAL  # 別の選手も名簿と合う行の理由の頭（AIに送る理由に入れる。2026-10-20）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from concurrent.futures import Future
    from typing import Any
    import numpy as np
    from judge.ai.send import Judge


# 2026-10-20 「1字違いの別の選手も名簿と合う」（2026-10-24 から「別の選手も名簿と合う」）を足す：AIの登録番号が機械と一致し、AIの名前がその番号の名簿の名前と一致したときだけ確定（_match_rows）なので、
# 紙が別の選手なら一致せず人に回る。人より先にAIで確かめる
# 2026-10-24 「期が読めない」を「期」に広げ、「期Nが登録番号の近い選手と合わない」の行も人より先にAIへ送る（奈良 10/23 21:11 11R 3番車：96期の9が下線にかかり06と読んだ。
# 確定はAIと機械の整理番号・登録番号と、AIの名前と名簿の名前の一致が要るので、登録番号の読み違いは今までどおり人に回る。期の欄はAIで確定にした所で名簿の値にする）
OK_REASONS = ('整理番号', '名前が名簿と合わない', '級班・年齢とも合わない', '期', RIVAL)

# AIに送る切り抜きの長い辺の上限（ピクセル）。これより大きい切り抜きは、縦横の比を保って縮めてから送る
# （2026-10-10 開発の基準との照合で、式の中の数に名前を付けた。値は前と同じ）
AI_IMAGE_MAX_SIDE = 1568

# 送り方の誤り（400・404）・残高切れ（402）を表す番号の一覧は、送り先ごとに違うので送り口へ移した（2026-10-19 judge/ai/send/gemini.py）


def normalize_ai_text(s: str | None) -> str:
    """名前の比べ用：全角・半角などを1つの形にそろえ（NFKC）、空白を消し、古い字を今の字にする。None は空文字。
    古い字の表は照合と同じ1つ（common/text.py の normalize_name。2026-10-24 ここにあった15字の表をやめた。名簿が「龍」の選手の紙は「竜」で刷られ、AI が紙どおり書くと名簿と合わなかった）"""
    return normalize_name(s)


def _crop(b: 'dict[str, Any] | None', images: 'dict[Any, np.ndarray]', key: str = 'box') -> bytes | None:
    """images：向きをそろえた画像（PdfJob.images。画像の場所 → グレーの画像）"""
    if not b:
        return None
    g = images.get(b.get('img'))  # 向きをそろえた画像は裏で保存中のことがあるので、メモリ上のものを先に使う
    im = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) if g is not None else (image_io.imread(b['img']) if os.path.exists(b.get('img', '')) else None)
    if im is None:
        return None
    H, W = im.shape[:2]
    x0, y0, x1, y1 = max(0, b[key][0]), max(0, b[key][1]), min(W, b[key][2]), min(H, b[key][3])
    c = im[y0:y1, x0:x1]
    if c.size == 0:
        return None
    s = min(1.0, AI_IMAGE_MAX_SIDE / max(c.shape[:2]))
    if s < 1:
        c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return cv2.imencode('.png', c)[1].tobytes()


def _kind(e: Exception, sender: 'Judge') -> str:
    """送れなかった理由の種類（記録に出す言葉）。残高切れ・送り方の誤りの見分けは送り口（sender）に聞く（送り先ごとに番号が違うため。2026-10-19）"""
    s = f'{type(e).__name__} {e}'
    if sender.quota_exhausted(e):  # 前は「不明（ClientError）」だった（2026-10-17）
        return '前払いの残高切れ'
    if '429' in s:
        return '回数の制限'
    if '403' in s or 'PERMISSION' in s.upper():
        return '拒否'
    if 'authentication_error' in s:  # キーの誤り（Anthropic の 401。貼り間違い・取り消されたキー。2026-10-19）
        return 'キーの誤り'
    if sender.bad_request(e):  # 送り直しの判断（check.py の ask）と同じ見分け方（2026-10-10 開発の基準との照合で直した）
        return '送り方の誤り'
    if 'timeout' in s.lower() or 'deadline' in s.lower():
        return '時間切れ'
    if 'connect' in s.lower():
        return '通信の失敗'
    return '不明（' + type(e).__name__ + '）'


def _keep(cache: 'dict[str, Any]', futs: 'dict[Future[dict[str, Any] | None], str]', done: 'Iterable[Future[dict[str, Any] | None]]') -> int:
    """返ってきた答えを控えに入れ、答えのあった数を返す。答えが無い（None）物は入れない"""
    n = 0
    for f in done:
        a = f.result()
        if a is not None:
            cache[futs[f]] = a
            n += 1
    return n


def _eligible(r: 'dict[str, Any]') -> bool:
    """AIに送る行か：要確認で車番・R番号があり、整理番号（か枠の読み直しの番号）と5桁の登録番号が読めていて、理由が整理番号・名前・級班年齢・期（読めない・近い選手と合わない）だけの行"""
    if r.get('判定') != '要確認' or not r.get('車番') or not r.get('R'):
        return False
    cell = re.search(r'枠の読み直し\((\d+)\)', r.get('整理番号の注意') or '')  # 最初の読みが空でも、枠の読み直しがあれば送る
    if not (re.fullmatch(r'\d{1,3}', r.get('整理番号', '')) or cell) or not re.fullmatch(r'\d{5}', r.get('登録番号', '')):
        return False
    reasons = [x for x in (r.get('理由', '') or '').split(';') if x]
    return bool(reasons) and all(x.startswith(OK_REASONS) for x in reasons)


def machine_seiri(r: 'dict[str, Any]') -> set[str]:
    """AIの答えと照らす機械の整理番号の候補：読んだ整理番号と、「桁落ちの疑い(短い/長い)」の長いほう（枠の読み直し）・枠の読み直しの番号。
    整理番号のマスタ（あっせんの表）で照らせた行（_md。judge/mediation_check.py が行の場所に書き、rows.py の _row_targets が入れる）は、表の番号だけに絞る
    （2026-10-22 表と違う番号を、機械と AI の読みの一致で確定にしない。2026-10-22 judge/ai/check.py の _match_rows から中身を変えずに移した）"""
    alt = re.search(r'桁落ちの疑い\((\d+)/(\d+)\)', (r.get('整理番号の注意') or '') + (r.get('理由') or ''))
    cell = re.search(r'枠の読み直し\((\d+)\)', r.get('整理番号の注意') or '')
    mach = ({r['整理番号']} if r['整理番号'] else set()) | ({alt.group(2)} if alt else set()) | ({cell.group(1)} if cell else set())
    return {x for x in mach if x.lstrip('0') == r['_md']} if r.get('_md') else mach


def one_char_notes(rows: 'list[dict[str, Any]]', todo: 'dict[int, tuple[str, bytes]]', cache: 'dict[str, Any]', hit: 'list[int]', names: 'dict[int, str]') -> 'list[str]':
    """AIの登録番号は機械と同じなのに、AIの名前が名簿の名前と同じ長さで1字だけ違うため確定にしなかった行の、記録の文（2026-10-28）。
    大垣 10/28 9R 4番車：AI は「蔣野翔太」と読み、名簿の「蒋野翔太」と合わずに人へ回ったが、記録に何も出ず訳が分からなかった。
    同じ字の古い形・異体字なら settings/old_kanji.json に足せば次から確定になる。形の似た別の字（宣と宜など）は足さない"""
    out = []
    for i, (h, _) in todo.items():
        a, r = cache.get(h), rows[i]
        if i in hit or not a or normalize_ai_text(a.get('登録番号')) != r['登録番号'] or normalize_ai_text(a.get('整理番号')) not in machine_seiri(r):
            continue  # 名前のほかにも合わない所がある行は、名前の字を足しても確定にならないので出さない
        x, y = normalize_ai_text(a.get('姓名')), normalize_ai_text(names.get(int(r['登録番号']), ''))
        d = [(p, q) for p, q in zip(x, y) if p != q]
        if x and len(x) == len(y) and len(d) == 1:
            out.append(
                f'  {r["R"]}R {r["車番"]}番車（登録番号{r["登録番号"]}）：AIの名前 {x} が名簿の {y} と1字だけ違う（{d[0][0]}と{d[0][1]}）ので確定にしなかった。'
                '同じ字の古い形なら settings/old_kanji.json に足すと次の紙から確定になる'
            )
    return out


def _settle_race_row(r: 'dict[str, Any]', rs: 'list[str]') -> None:
    """レース番号を AI で決めた行に、残りの理由 rs を書き、ほかに理由が無く整理番号があれば確定にする（整理番号の注意があれば理由に戻す）。
    今の4つの確認待ち（judge/ai/rows.py の _apply_race_numbers）と確認待ち(割れ)（judge/ai/race_split.py の _apply_split）の両方から呼ぶ
    （2026-10-22 同じ数行の写しをまとめた。中身は変えていない。2026-10-22 割れの決め方を race_split.py へ分けたので、両方が読める parts.py へ移した）"""
    if not rs and r.get('整理番号の注意'):
        rs = ['整理番号が怪しい（' + r['整理番号の注意'] + '）']
    r['理由'] = ';'.join(rs)
    if not rs and r.get('整理番号'):
        r['判定'] = '確定'
        r['入力に使う番号'] = '整理番号'
