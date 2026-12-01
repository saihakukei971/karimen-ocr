"""ページの入れ物：照合の前半の4つの段（page_loop・page_race・page_rows・page_missing）をまたぐ値を、型付きで持つ（2026-10-10。前は SimpleNamespace）。
・PageMatcher.run がページごとに1つ作り、各段が属性を入れて次の段が読む
・__slots__ で項目を決めてある（書き間違えた名前に入れようとすると、その場で止まる）。まだ入れていない項目を読むと、前の SimpleNamespace と同じく
  AttributeError になり、そのページは「ページの処理で失敗」として人に回る（既定の値は持たせない：前と動きを変えないため）"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.job import PdfJob
    from data.roster import Roster
    from data.venues import VenueMaster
    from ocr.reread.reader import Rereader


# 「名簿の番号の数」が分からない行の印（見落とした行・ページの処理で失敗した行）。照合の後半はこの値の行を「人が紙を見て打つ」にする
# （2026-10-10 名前を付けた。値は前のまま。ページの処理の失敗（1〜4段目のどこで失敗しても入る。match/page_loop.py）・4段目の見落とし（match/page_missing.py）・
#  照合の後半で選手の数に足りない分の行（judge/verdict.py）で使う。2026-10-10：前は「1段目の失敗と4段目の見落としの2か所」と書いていたのを実際に合わせた）
ROSTER_COUNT_UNKNOWN = 99
# 2026-10-20 1段目の目印の予備の道（数字＋期。page_loop.loose_anchor）で補った目印の箱に付ける印。3段目（page_rows.name_check）は、この行で期を名前の代わりにしない
LOOSE_MARK = '_loose'


class PageContext:
    """1ページの照合の入れ物。寿命：1ページの間（PageMatcher.run がページごとに作る）"""

    __slots__ = (
        'rows', 'unread', 'jf', 'pdf', 'page', 'roster', 'venues', 'reader', 'job',
        'J', 'its', 'G', 'A', 'kis', 'ah', 'pitch', 'top', 'head',
        'cand', 'rbox_', 'ralt_', 'vonly', 'one12', 'one1', 'R', 'weakR', 'place', 'faxs', 'stime', 'date', 'dayno', 'race_flags', 'head_note',
        'split_', 'split_hit', 'cue_box',
        'carcol', 'carframe', 'P',
    )  # fmt: skip

    # PageMatcher.run が入れる（作ったときに入る）
    rows: 'list[dict[str, Any]]'  # 選手の行（これまでのページの分を含む。各段が足す・直す）
    unread: 'list[dict[str, Any]]'  # 読み取れなかったページ
    jf: str  # ページの読み（JSON）の場所
    pdf: str  # PDF の名前
    page: str  # ページの名前（p01 など）
    roster: 'Roster'  # 名簿
    venues: 'VenueMaster'  # 開催場マスタ
    reader: 'Rereader'  # 照合のときの読み直しの部品
    job: 'PdfJob'  # PDF1本の入れ物（向きをそろえた画像）
    # 1段目（page_loop.anchors）が入れる
    J: 'dict[str, Any]'  # ページの読み（JSON の中身）
    its: 'list[dict[str, Any]]'  # 読んだ文字の箱
    G: 'Any'  # 向きをそろえたページのグレーの画像
    A: 'list[tuple[dict[str, Any], str, str]]'  # 目印（登録番号＋期の箱, 登録番号, 期）
    kis: 'list[dict[str, Any]]'  # 期の列の箱
    ah: float  # 目印の箱の高さ（中央値）
    pitch: float  # 行の間隔
    top: float  # 見出しの範囲の下端
    head: 'list[dict[str, Any]]'  # 見出しの範囲の箱
    # 2段目（page_race）が入れる
    cand: 'list[tuple[str, str]]'  # R番号の手がかり（どこから, 番号）
    rbox_: 'list[int] | None'  # R番号の欄の場所（AIに確かめさせるとき）
    ralt_: str  # R番号の欄を読み直した別の読み
    vonly: bool  # R番号の手がかりが縦書きの数字だけ
    one12: bool  # R番号を「1」と「12」で迷った
    # 2026-10-10：行末の説明を実際の決め方（page_race._decide_race）に合わせた（前は「1 と読んだ」と書いていた）
    one1: bool  # R番号の手がかりが1種類・番号が1つで箱がある（縦書きだけでも「1か2」でもない）。読み違いを止められないので確かめ待ちにする
    R: str  # R番号（決まらなければ空）
    weakR: str  # 読み直しだけで決めたR番号
    split_: 'list[str]'  # 手がかりが2つの番号に割れて R が空のページの、割れた候補2つ（確認待ち(割れ)にしないページは空。2026-10-22）
    cue_box: 'list[tuple[str, str, dict[str, Any]]]'  # 手がかりごとの数字の箱（種類, 番号, 箱）。同じ刷りの字を2通りに読んだ手がかりを1種類に数える（page_race._kinds。2026-10-26）
    split_hit: str  # 割れた候補のうち、番号の箱の2通りの読み直し（左の字まで含めた読み）が当たった1つ（無ければ空。2026-10-22）
    place: str  # 開催場の名前（決まらなければ空）
    faxs: 'Any'  # 紙に写った送り元のFAXの番号
    stime: 'Any'  # 発走時刻
    date: str  # 紙に書かれた日付
    dayno: str  # 開催の何日目か
    race_flags: 'list[str]'  # ページ全体の要確認の理由
    head_note: str  # 先頭の行の抜けの疑いの中身（記録の文に出す。疑いが無ければ空。2026-10-17）
    # 3段目（page_rows）が入れる
    carcol: 'tuple[float, float] | None'  # 車番の列の左右
    carframe: 'dict[str, float] | None'  # 車の列のマスの形（左右・数字の高さ・目印からのずれ・表の左端。列が決まらなければ None。2026-10-17）
    P: 'list[dict[str, Any]]'  # このページの選手の行

    def __init__(self, rows: 'list[dict[str, Any]]', unread: 'list[dict[str, Any]]', jf: str, pdf: str, page: str, roster: 'Roster', venues: 'VenueMaster', reader: 'Rereader', job: 'PdfJob') -> None:
        """PageMatcher.run が渡す値（行・読み取れなかったページ・JSONの場所・PDFとページの名前・名簿・開催場マスタ・読み直しの部品・PDF1本の入れ物）を入れる"""
        self.rows = rows
        self.unread = unread
        self.jf = jf
        self.pdf = pdf
        self.page = page
        self.roster = roster
        self.venues = venues
        self.reader = reader
        self.job = job
