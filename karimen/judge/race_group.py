"""同じ送りのページの組（同じファイル・同じ場・同じ送り元の番号）を作る所（2026-11-06 judge/file_race.py が350行を超えたので分けた。中身は動かしていない）。
judge/file_race.py の R番号の並び・前後のページから埋める段、AI の確かめの割れの決め方 judge/ai/race_split.py、発走時刻 judge/result.py、
予定表との照らし judge/schedule_check.py が使う"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


def group_rows(rows: 'list[dict[str, Any]]', f: str, plc: str, sfx: str) -> 'list[dict[str, Any]]':
    """同じファイル・同じ場・同じ送り元の番号の行（組を作る条件のただ1つの所。AI の確かめの割れの決め方 judge/ai/race_split.py と、
    行の場所の発走時刻 judge/result.py も使う。2026-10-22 写しを1つにまとめた）。2026-11-06 番号がそのまま同じページだけ（2段の番号のページはつながない。
    つなぐと並びの確かめ・予定表・AI の割れの決め方まで別の送りのページを混ぜ、鬼テストで誤確定の道が7つ出た。2段の番号のページは judge/two_tier.py だけが見る）"""
    return [r for r in rows if r['元ファイル'] == f and r['場'] == plc and r.get('送り元FAX', '') == sfx]


# 2026-11-06 2段に刷られた送り元の番号のページが、どの番号だけで刷られたページと同じ送りかを決める（judge/two_tier.py が使う。組はつながない）。
# 小倉 11/05 23:32：転送の印字が2段になり、同じ送りの4ページが「0533234200;0939222550」「0939222550」「0939222551」「空」の4つに割れ、
# 1ページ目が1枚だけの組になって前後のページから R を決められず、6人が人に回った。重ならない番号（別の送り元）と空はこれまでどおり別の組
# 組そのもの（group_rows）はつながない。つなぐと、並びの確かめ・予定表・AI の割れの決め方まで別の送りのページを混ぜ、鬼テストで誤確定の道が7つ出た
# （中継の送り直しを前の送りの続き番号で埋める・正しく読めた R を並びの確かめで空けて別の番号で埋める・中継の番号だけのページで別々の送り元をつなぐ ほか）
def sender_key(mine: 'list[dict[str, Any]]', sfx: str) -> str:
    """同じファイル・同じ場の行（mine）で、送り元の番号 sfx のページが同じ送りとみなせる、1つだけで刷られた番号。sfx が空なら空。
    番号が2つ以上並ぶページは、同じ紙のほかのページに1つだけで刷られた番号がちょうど1つ含まれるときだけ、その番号。それ以外は自分の並びのまま"""
    if not sfx:
        return ''
    # 2026-11-06 鬼テストで直した：「1つでも重なれば同じ組」の鎖（A;B・B;C・C）で重ならない A と C までつながり、
    # 同じ中継の番号（0533234200;0111111111 と 0533234200;0222222222）で別の送り元どうしがつながっていた。
    # 1つだけで刷られた番号（その送りの本当の送り元）だけを返す。小倉 11/05 23:32 の「0533234200;0939222550」は 0939222550 を返す（組そのものはつながない）
    alone = {s_ for s_ in {r.get('送り元FAX', '') for r in mine} if s_ and ';' not in s_}
    hit = sorted(set(sfx.split(';')) & alone)
    return hit[0] if ';' in sfx and len(hit) == 1 else sfx


def group_pages(rows: 'list[dict[str, Any]]', f: str, plc: str, sfx: str) -> 'list[str]':
    """同じファイル・同じ場・同じ送り元の番号のページ（並べた物。2026-10-22 ほかのファイルからも使うので、名前の頭の _ を外した）"""
    return sorted({r['ページ'] for r in group_rows(rows, f, plc, sfx)})
