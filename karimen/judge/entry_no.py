"""照合の後半2：整理番号の桁落ち・2回の読みの食い違いを、枠の読み直しと3人目の読み手（Tesseract）で確かめる（2026-10-08 構成の作り直しで照合から分けた。中身は1文字も変えていない）"""

import cv2
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.job import PdfJob
    from ocr.reread.reader import Rereader


def run(rows: 'list[dict[str, Any]]', reader: 'Rereader', job: 'PdfJob') -> None:
    """rows（選手の行）の整理番号・整理番号の注意（_swhy）・整理番号の決め方を書き換える。
    reader：読み直しの部品（Rereader。3人目の読み手の Tesseract を使う）。job：PDF1本の入れ物（向きをそろえた画像）"""
    # 桁落ちの疑い：最初の2回の読みが一致していても、枠の読み直し（2通り）が一致して、それより長い番号（その番号を含む）を読んでいたら確定にしない。
    # 候補は元の番号のまま印だけ付け、AIの読みが元の番号か長いほうのどちらかと一致したときだけ確定（judge/ai/check.py）。
    # 混ぜたPDFで、ペンの線が重なった「54」を2回とも「4」と読み、確定した 2026-10-03。枠の読み直しは隣の数字を拾って長く読むこともある（38→138）ので、長いほうを正としない
    for r in rows:
        cell_joined, cell_each = r.get('_cell', ('', ''))
        s1 = r['整理番号']
        if s1 and r['_seiri2'] == s1 and cell_joined and cell_joined == cell_each and len(cell_joined) > len(s1) and s1 in cell_joined:
            r['_swhy'].append(f'整理番号の桁落ちの疑い({s1}/{cell_joined})')
    # 整理番号の2回の読みが食い違う行：枠の読み直し（2通り）が一致し、しかも最初の2回のどちらかと同じなら、その番号に決める
    # （枠の読み直し単独では使わない：220行の試験で、単独だと12行誤り。最初の読みと一致したときは172行すべて正しかった）
    for r in rows:
        cell_joined, cell_each = r.get('_cell', ('', ''))
        # ただし、選ぶ番号がもう一方の読みの一部（「5」と「55」、「1」と「19」）のときは決めない：間を空けて印刷された「5 5」の片方を、
        # 2回目の読みと枠の読み直しが同じように落とした（2026-10-03 いわき平4R1番車、55を5で確定にした誤り。どちらも同じ部品の読みで、独立した確認にならない）
        other = r['_seiri2'] if cell_joined == r['整理番号'] else r['整理番号']
        # この止めは、枠の読み直しが2回目の読み（同じ部品）と一致したときだけ。最初の読み（ページ全体の読み）と一致したときは、
        # 別々の読み手2つの一致なので決めてよい（2026-10-04 松山：最初74・枠74・2回目741（右の登録番号の「1」を拾った）で、きれいな紙の3行が人に回った）
        if cell_joined and other and cell_joined != other and cell_joined != r['整理番号'] and len(cell_joined) < len(other) and all(ch in other for ch in cell_joined):
            continue
        if any('2回の読みが違う' in x for x in r['_swhy']) and cell_joined and cell_joined == cell_each and cell_joined in (r['整理番号'], r['_seiri2']):
            r['整理番号'] = cell_joined
            r['_swhy'] = [x for x in r['_swhy'] if '2回の読みが違う' not in x]
            r['整理番号の決め方'] = '枠の読み直しで決定'
    # 3人目の読み手（2026-10-06）：最初の2回の読み（どちらもRapidOCR）が割れて、枠の読み直しでも決まらなかった行だけ、別の部品（Tesseract）に
    # 整理番号の所を読ませる。Tesseractがどちらか一方と同じ番号を読めば、別々の部品2つの一致としてその番号に決める（AIの返事待ちと料金を減らす）。
    # ただし選ぶ番号がもう一方の一部（「5」と「55」）のときは決めない（片方の字を落とした読みに、もう1人も同じく落として合わせることがある）
    tq = [r for r in rows if any('2回の読みが違う' in x for x in r['_swhy']) and r.get('_gbox') and r['整理番号'] and r['_seiri2']]
    if tq:
        crops, gi = [], {}
        for r in tq:
            if r['_img'] not in gi:
                im_ = job.color(r['_img'])
                gi[r['_img']] = cv2.cvtColor(im_, cv2.COLOR_BGR2GRAY) if im_ is not None else None
        # 向きをそろえた画像が無い行は、3人目の読み手を使わない（要確認のまま人に回る。2026-10-09。前は PDF 1本ごと「読み取りに失敗」になった）
        tq = [r for r in tq if gi[r['_img']] is not None]
        for r in tq:
            b_, m_ = r['_gbox'], r['_ah']
            crops.append(gi[r['_img']][max(0, int(b_[1] - 0.25 * m_)) : int(b_[3] + 0.25 * m_), max(0, int(b_[0] - 0.6 * m_)) : int(b_[2] + 0.6 * m_)])
        for r, t in zip(tq, reader.tess.digits(job, crops)):
            t = t.lstrip('0')
            cs = {r['整理番号'], r['_seiri2']}
            if not t or t not in cs:
                continue
            other = next((x for x in cs if x != t), '')
            if other and len(t) < len(other) and all(ch in other for ch in t):
                continue
            r['整理番号'] = t
            r['_swhy'] = [x for x in r['_swhy'] if '2回の読みが違う' not in x]
            r['整理番号の決め方'] = 'Tesseractと一致で決定'
