"""11/05 の紙の4つの読み違いの直し（送り元の組・期の英字）を壊しにいく試験（2026-11-06）。
直す前（main 9b8a91a）では確定しなかった物が、直した後に間違って確定する形を、最小の入力で再現する。
ここの試験は「誤確定しないこと」を期待値に書いてある。落ちた物が見つかった穴。"""

from karimen.judge import file_race, race_group
from karimen.match.page_loop import loose_anchor

def _row(pg, sfx, r='', rc='', weak=''):
    return {'元ファイル': 'F.pdf', '場': '小倉', '送り元FAX': sfx, 'ページ': pg, 'R': r,
            '理由': '' if r else 'R番号が読めない', 'R番号の決め方': '', '_weakR': weak, '_rc': rc}

# 1. 送り元の組：別の送り（後から中継を通した送り直し）が、番号1つの重なりで前の送りとつながり、
#    前の送りの R の並び（1R,2R）から、送り直しの1枚（本当は 7R、候補に 3 と 7）を 3R と埋める
def test_resend_via_relay_not_filled_from_other_send():
    rows = [_row('p01', '0939222550', '1'), _row('p02', '0939222550', '2'),
            _row('p03', '0533234200;0939222550', '', rc='3,7')]
    file_race._fill_from_neighbors(rows)
    assert rows[2]['R'] == '', f"送り直しのページが前の送りの並びから R={rows[2]['R']} で埋まった"

# 2. 送り元の組：同じ中継（0533234200）を通った、別の2つの送り元（0111111111 と 0222222222）が1つの組になる
def test_two_origins_through_same_relay_stay_apart():
    rows = [_row('p01', '0533234200;0111111111', '1'), _row('p02', '0533234200;0111111111', '2'),
            _row('p03', '0533234200;0222222222', '', rc='3,7')]
    file_race._fill_from_neighbors(rows)
    assert rows[2]['R'] == '', f"別の送り元のページが R={rows[2]['R']} で埋まった"

# 3. 送り元の組：つながりが鎖で伸びる（A;B・B;C・C）。A と C は番号が1つも重ならないのに同じ組になる
def test_chain_does_not_join_unrelated_numbers():
    mine = [_row('p01', '0111111111;0222222222'), _row('p02', '0222222222;0333333333'), _row('p03', '0333333333')]
    assert race_group.sender_key(mine, '0111111111;0222222222') != race_group.sender_key(mine, '0333333333')

# 4. 期の英字直し：箱「1234 10B期」（本当は 103期・登録番号 12345 の1字抜け）。B を 8 と直し、
#    108期の名簿で1字足しで当たる別人（12340）を目印にする
def test_ki_letter_fix_does_not_pick_other_ki_player():
    active = {12345: {'ki': 103}, 12340: {'ki': 108}}
    got = loose_anchor('1234 10B期', active, (60, 125))
    assert got != ('12340', '108'), '期の英字直しで別の期の別人を目印にした'

# 5. 期の英字直し：S を 5 と直すため、本当は 98期の箱の「98」の後ろに付いたごみの S（「12345 98S期」）を 985 にせず、
#    2桁の期の割り方で「12345 / 98」…ではなく「123459 / 85」（6字）で 85期の名簿の1字違いの別人に当てないか
def test_ki_letter_fix_resplit_six_digit_reg():
    active = {12349: {'ki': 85}, 12345: {'ki': 98}}
    got = loose_anchor('123459 8S期', active, (60, 125))
    assert got not in {('12349', '85')}, f'割り直しで別人 {got} を目印にした'

# 6. 本物の紙：奈良 10/05 12:49（_2026_10_05_12_53_35_212284.pdf）。1〜5枚目は出走表で送り元 0661670556・R 1〜5、
#    6枚目は先頭誘導選手通報書で、古い送りの印字が2段目に残り「0661670556;0742402011」。R の手がかりは食い違い（1,2,4,5,6,7）・Rの左は無し
def test_nara_notice_page_not_filled_from_race_pages():
    rows = [_row(f'p0{i}', '0661670556', str(i)) for i in range(1, 6)] + [_row('p06', '0661670556;0742402011', '', rc='1,2,4,5,6,7')]
    file_race.run(rows)
    assert rows[5]['R'] == '', f"通報書のページが出走表の並びから R={rows[5]['R']} で埋まった"


# 7. 小倉 11/05 23:32 の形：送りの1枚目だけ転送の印字が2段（0533234200;0939222550）、2枚目から 0939222550。
#    1枚目は Rの左が次のページより1つ小さい番号のときだけ、すぐ隣のページから埋まる（直したかった形を落とさない）
def test_kokura_first_page_filled_when_weak_mark_agrees():
    rows = [_row('p01', '0533234200;0939222550', '', weak='2'), _row('p02', '0939222550', '3'), _row('p03', '0939222550', '4')]
    file_race.run(rows)
    assert rows[0]['R'] == '2' and rows[0]['R番号の決め方'] == '前後のページから'


def test_kokura_first_page_not_filled_without_weak_mark():
    rows = [_row('p01', '0533234200;0939222550', ''), _row('p02', '0939222550', '3'), _row('p03', '0939222550', '4')]
    file_race.run(rows)
    assert rows[0]['R'] == ''


# 8. 同じ番号の組（TEL と FAX の2つが全部のページに並ぶ）は前と同じ1つの組
def test_same_pair_on_every_page_stays_one_group():
    mine = [_row('p01', '0442012285;0442335765'), _row('p02', '0442012285;0442335765')]
    assert race_group.sender_key(mine, '0442012285;0442335765') == '0442012285;0442335765'


# 9. 送り直しが2枚以上（中継;X の 2R・5R）：組をつながないので、正しく読めた 2R を並びの確かめで空けて別の番号で埋めない
def test_two_page_resend_correct_read_not_overwritten():
    X, Y = '0939222550', '0533234200;0939222550'
    rows = [_row('p01', X, '1'), _row('p02', X, '2'), _row('p03', X, '3'), _row('p04', Y, '2'), _row('p05', Y, '5')]
    file_race.run(rows)
    assert rows[3]['R'] == '2', f"送り直しの正しく読めた 2R が R={rows[3]['R']}（{rows[3]['R番号の決め方']}）に書き換わった"


# 10. 中継の番号だけのページが1枚あっても、中継を通った別々の送り元をつながない
def test_relay_alone_page_does_not_join_two_origins():
    rows = [_row('p01', '0533234200', '1'),
            _row('p02', '0533234200;0111111111', '2'), _row('p03', '0533234200;0111111111', '3'),
            _row('p04', '0533234200;0222222222', '', rc='4,8'), _row('p05', '0533234200;0222222222', '5')]
    file_race.run(rows)
    assert rows[3]['R'] == '', f"別の送り元のページが R={rows[3]['R']} で埋まった"


# 11. 隣から決まる R と Rの左がそろっても、隣のページが別の送り（中継の番号）なら埋めない
def test_two_tier_needs_neighbor_of_alone_number():
    rows = [_row('p01', '0533234200', '1'), _row('p02', '0533234200;0111111111', '', weak='2'), _row('p03', '0111111111', '7')]
    file_race.run(rows)
    assert rows[1]['R'] == '', f"中継の番号と送り元の番号の両方が1つだけで刷られているのに R={rows[1]['R']} で埋まった"


# 12. 送り直し2枚（Rの左4・8R）：自分の組に読めたページがあるときは、隣の別の送りの R から決めない
def test_two_tier_not_filled_when_own_group_disagrees():
    X, Y = '0939222550', '0533234200;0939222550'
    rows = [_row('p01', X, '2'), _row('p02', X, '3'), _row('p03', Y, '', weak='4'), _row('p04', Y, '8')]
    file_race.run(rows)
    assert rows[2]['R'] == '', f"自分の組の並び(7)と食い違うのに隣の別の送りから R={rows[2]['R']} で確定した"


# 13. 埋めた・埋めなかった・期の英字を使わなかったときは、黙って捨てずに記録に1行ずつ出す
def _logs(fn):
    from loguru import logger
    got = []
    sink = logger.add(got.append, level='DEBUG', format='{message}')
    fn()
    logger.remove(sink)
    return [str(m) for m in got]


def test_two_tier_writes_log_when_not_filled():
    rows = [_row(f'p0{i}', '0661670556', str(i)) for i in range(1, 6)] + [_row('p06', '0661670556;0742402011', '', rc='1,2,4,5,6,7')]
    got = _logs(lambda: file_race.run(rows))
    assert any('R を決めない' in m and 'p06' in m and '[6]' in m for m in got), got


def test_two_tier_writes_log_when_filled():
    rows = [_row('p01', '0533234200;0939222550', '', weak='2'), _row('p02', '0939222550', '3')]
    got = _logs(lambda: file_race.run(rows))
    assert any('2R と決めた' in m and 'p01' in m for m in got), got


def test_ki_letter_reject_writes_log():
    active = {12345: {'ki': 103}, 12340: {'ki': 108}}
    got = _logs(lambda: loose_anchor('1234 10B期', active, (60, 130)))
    assert any('目印にしない' in m for m in got), got


def test_ki_letter_no_hit_writes_log():
    got = _logs(lambda: loose_anchor('9999 10B期', {12345: {'ki': 108}}, (60, 130)))
    assert any('1つに決まらないので目印にしない' in m for m in got), got


def test_split_year_log_only_for_dropped_by_new_rule():
    from types import SimpleNamespace
    from karimen.match.page_race import log_split_year
    pc = SimpleNamespace(pdf='x/小倉.pdf', page='p01', head=[{'n': '026年11月5日'}, {'n': '2026年11月5日'}, {'n': '026年11月5日 23:32'}, {'n': '11月6日'}])
    got = _logs(lambda: log_split_year(pc))  # pyright: ignore[reportArgumentType]  見出しの箱だけを持つ身代わり
    assert len(got) == 1 and '「026年11月5日」' in got[0], got
