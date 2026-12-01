"""AIの確かめの設定（設定.json の「AI…」の項目と料金の既定）と、AIの確かめの記録の1行（AiNote）。
2026-10-10 開発の基準との照合で judge/ai/check.py から分けた（行数の決まり 350行を超えたため。中身は変えていない）"""

import os
import dataclasses
import unicodedata
from match.page_race import RACE_WAIT_RNONE, RACE_WAIT_SPLIT
from judge.ai.send import DEFAULT_SENDER, NAMES, unknown_text
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

# 料金（2026-10-10 開発の基準との照合で、直書きから設定.json へ出した。既定の値は前の直書きと同じ）。
# 既定の単価は、その単価を決めたモデル（DEFAULT_MODEL）のときだけ使う（モデルを替えたのに前の単価で数えると、1日の上限の円がずれるため）
DEFAULT_MODEL = 'gemini-3.8-flash'
DEFAULT_PRICE_IN_USD = 0.75
DEFAULT_PRICE_OUT_USD = 3.75
# 2026-10-19 送り先ごとの既定のモデルと、モデルごとの既定の単価（100万トークンあたりのドル）。
# 現場は「AIの送り先」の1語を替えるだけで、モデルと単価は送り先に合う物になる（モデル・単価を書き直させない）。
# claude-haiku-5-5（Anthropic）の単価は公式の料金の表（platform.claude.com/docs/en/about-claude/pricing、2026-10-19 確かめた。送る中身が10万トークンまでの値）
DEFAULT_MODELS = {'gemini': DEFAULT_MODEL, 'anthropic': 'claude-haiku-5-5'}
# モデルの名前に入る、送り先ごとの印（「AIのモデル」がほかの送り先のモデルかを見分ける）
MODEL_MARKS = {'gemini': 'gemini', 'anthropic': 'claude'}
DEFAULT_PRICES_USD = {DEFAULT_MODEL: (DEFAULT_PRICE_IN_USD, DEFAULT_PRICE_OUT_USD), 'claude-haiku-5-5': (0.10, 0.50)}
DEFAULT_YEN_PER_USD = 160.0
PRICE_UNIT_TOKENS = 1e6

# 縦書きのレース番号（「⑫」だけが手がかり）など、レース番号の部分をAIにも読ませる行の理由
# （手がかり1つ：前後のページ・発走時刻で確かめられなかったページ（1枚だけのFAX等）2026-10-06）
# （Rなし：Rの字が読めず数字だけ読めたページ。並び・時刻で決まらないときだけ、PDFの最後のページの後に聞く 2026-10-16）
# （割れ：手がかりが2つの番号に割れて R が空のページ。前後のページ・発走時刻で埋まらないときだけ、PDFの最後のページの後に聞く 2026-10-22）
RACE_PENDING_REASONS = ('R番号の確認待ち(縦書き)', 'R番号の確認待ち(1か2)', 'R番号の確認待ち(手がかり1つ)', RACE_WAIT_RNONE, RACE_WAIT_SPLIT)

# 割れたページを、片側1枚だけの決まったページとの並び・時刻で決めるときに見る、1レースの発走の間隔の幅（分）（2026-10-22）。
# 手元DB nvis_race_result_programs.rhtime（2025/01〜2026/08 の全場）で1レース分40,034件・2レース分35,503件、2レース分の最小が27分なので20〜26分（決めたこと.md 9-26）。
# 両側に決まったページがある・2つ以上あるときは judge/file_race.py の RACE_INTERVAL_MIN・MAX（12〜50分）のまま
SPLIT_ONE_PARTNER_INTERVAL_MIN = 20
SPLIT_ONE_PARTNER_INTERVAL_MAX = 26

# レース番号を AI で決められなかった行の理由の頭（後ろに「機械の読み/AIの読み)」。割れは「候補1か候補2/AIの読み)」。2026-10-22 直書きの3か所を1つにした）
RACE_AI_NG = 'R番号が機械とAIで食い違う('

CACHE_NAME = 'ai_cache.json'
# 送り先ごとのキーのファイルの項目（2026-10-19）。gemini は前からの「AIのキーのファイル」（必須の項目。起動の入口から場所を渡す）。
# 両方のキーを置いておき、現場は「AIの送り先」の1語を替えるだけで切り替える
ANTHROPIC_KEY_ITEM = 'AIのキーのファイル_Anthropic'
# Anthropic のキーの頭（貼り間違い・ほかの送り先のキーを貼った、を起動のときに見分ける）
ANTHROPIC_KEY_HEAD = 'sk-ant-'
# 起動のときに見つけたら、AIを止める問題（読み取りは続ける）
STOP_EVS = ('ai_sender_unknown', 'ai_key_missing', 'ai_key_bad')


class AiNote(str):
    """AIの確かめの記録の1行。文に、記録の区分（kubun：正常・注意）と記録の種類（ev）を値で持たせる（2026-10-10 開発の基準との照合で足した。
    前は見張りが文の中の言葉（人に回す・上限など）で区分を決めていたので、文を直すと区分が変わり、いつも付ける部分に使える言葉も縛られていた）。"""

    kubun: str
    ev: str

    def __new__(cls, text: str, kubun: str = '正常', ev: str = 'ai') -> 'AiNote':
        """文と、記録の区分・記録の種類から作る"""
        note = super().__new__(cls, text)
        note.kubun = kubun
        note.ev = ev
        return note


def _as_is(v: 'Any') -> 'Any':
    """設定.json の値をそのまま使う（真偽・文字の項目）"""
    return v


def _sender_name(v: 'Any') -> str:
    """「AIの送り先」の書き揺れ（全角・大文字・前後の空白）をそろえる（現場が1語を手で打ち替えても止まらないように。2026-10-19）"""
    return unicodedata.normalize('NFKC', str(v)).strip().lower()


# 設定.json の項目名 → (AiSettings の欄, 値の形)。書いていない項目は AiSettings の既定の値になる
# （2026-10-10 開発の基準との照合で直した。前は既定の値を、欄の既定と from_conf の両方に2重に書いていた）
CONF_KEYS: 'dict[str, tuple[str, Callable[[Any], Any]]]' = {
    'AIで読み直す': ('use', _as_is),
    'AIの送り先': ('sender', _sender_name),
    'AIのモデル': ('model', _as_is),
    'AIの1日の上限_円': ('cap_yen', float),
    'AIの1日の上限_回数': ('cap_count', int),
    'AIの待ち時間_秒': ('wait_sec', float),
    'AIの同時に送る数': ('concurrency', int),
    'AIの1回の見込み_円': ('est_yen', float),
    'AIの送る回数': ('tries', int),
    'AIのやり直しの間隔_秒': ('retry_wait_sec', float),
    'AIの単価_入力_100万トークン_ドル': ('price_in_usd', float),
    'AIの単価_出力_100万トークン_ドル': ('price_out_usd', float),
    'AIの為替_円': ('yen_per_usd', float),
}


@dataclasses.dataclass(frozen=True)
class AiSettings:
    """AIの確かめの設定（設定.json の「AI…」の項目）。寿命：起動から終わりまで（作った後は書き換えない）。既定の値はここだけで決める"""

    usage_file: str  # 使った回数と額を残す AI使用量.json（台帳フォルダ）
    use: bool = True  # AIで読み直すか（「AIで読み直す」）
    sender: str = DEFAULT_SENDER  # AIの送り先（「AIの送り先」。judge/ai/send の NAMES のどれか。2026-10-19）
    model: str = DEFAULT_MODEL  # AIのモデル（「AIのモデル」）
    cap_yen: float = 100.0  # 1日の上限の額（「AIの1日の上限_円」）
    cap_count: int = 2000  # 1日の上限の回数（「AIの1日の上限_回数」）
    wait_sec: float = 30.0  # AIにまとめて送った問い合わせの答えを待つ秒（「AIの待ち時間_秒」。AIの確かめは紙1本の最後のページで1回。2026-10-28）
    concurrency: int = 8  # 同時に送る数（「AIの同時に送る数」）
    tries: int = 3
    retry_wait_sec: float = 2.0
    est_yen: float = 0.6  # 送る前に取っておく1回分の額（「AIの1回の見込み_円」。実測 1回 0.36〜0.48円に余裕を足した）
    price_in_usd: float | None = None
    price_out_usd: float | None = None
    yen_per_usd: float = DEFAULT_YEN_PER_USD
    other_model: str | None = None  # 「AIのモデル」に送り先と合わないモデルが書いてあり、使わなかったときのその名前（起動の記録に出す。2026-10-19）
    dropped_prices: bool = False  # 「AIのモデル」の行が無く、書いてあった単価を gemini の物とみなして使わなかった（起動の記録に出す。2026-10-19）

    @classmethod
    def from_conf(cls, conf: 'dict[str, Any]', book_dir: str) -> 'AiSettings':
        """設定.json の中身から作る（書いていない項目は既定の値）。
        モデルを書いていなければ送り先の既定のモデルにする。書いたモデルがほかの送り先の物（名前にほかの送り先の印 MODEL_MARKS が入る）ときも、
        送り先の既定のモデル・単価を使い、書いた名前を other_model に残す（送り先の1語だけ替えて、モデルの行を直し忘れても動くように。2026-10-19）"""
        kw = {field: cast(conf[key]) for key, (field, cast) in CONF_KEYS.items() if key in conf}
        sender = kw.get('sender', DEFAULT_SENDER)
        default = DEFAULT_MODELS.get(sender)
        if default is not None:
            model = kw.get('model')
            if model is None:
                kw['model'] = default
                if sender != DEFAULT_SENDER and ('price_in_usd' in kw or 'price_out_usd' in kw):  # モデルの行が無い単価の行は、前からの gemini の物
                    kw.pop('price_in_usd', None)
                    kw.pop('price_out_usd', None)
                    kw['dropped_prices'] = True
            elif any(mark in str(model).lower() for other, mark in MODEL_MARKS.items() if other != sender):  # ほかの送り先のモデル。書いた単価もそのモデルの物なので使わない
                kw['model'], kw['other_model'] = default, str(model)
                kw.pop('price_in_usd', None)
                kw.pop('price_out_usd', None)
        return cls(usage_file=os.path.join(book_dir, 'AI使用量.json'), **kw)

    def token_yen(self) -> 'tuple[float, float] | None':
        """1トークンあたりの円の元になる単価 (入力, 出力)（ドル／トークン）。設定に書いた単価を使い、書いていなければ既定の単価を知っているモデルのときだけそれを使う。"""
        pin, pout = self.price_in_usd, self.price_out_usd
        known = DEFAULT_PRICES_USD.get(self.model)
        if known is not None:
            pin = known[0] if pin is None else pin
            pout = known[1] if pout is None else pout
        if pin is None or pout is None:
            return None
        return pin / PRICE_UNIT_TOKENS, pout / PRICE_UNIT_TOKENS

    def pick_key_file(self, conf: 'dict[str, Any]', gemini_key_file: str) -> str:
        """送り先のキーのファイルの場所。anthropic は設定.json の「AIのキーのファイル_Anthropic」（無ければ空）、ほかは前からの「AIのキーのファイル」"""
        if self.sender == 'anthropic':
            return str(conf.get(ANTHROPIC_KEY_ITEM) or '')
        return gemini_key_file

    @staticmethod
    def read_key(key_file: str) -> str:
        """キーのファイルの中身（頭の BOM と前後の空白・改行を除く。メモ帳で BOM 付きで保存しても送れるように。2026-10-19）。
        UTF-8 で読めない字は置き換えの字にする（半角でなくなるので、起動の確かめでキーの形が違うと出る）"""
        with open(key_file, 'rb') as f:
            return f.read().decode('utf-8-sig', errors='replace').strip()

    def start_problems(self, key_file: str) -> 'list[tuple[str, str]]':
        """起動のときに記録に出す問題 (記録の種類 ev, 文)。AIを使わない設定なら空。STOP_EVS の物が入っていたら、呼んだ側がAIを止める
        ・知らない送り先（キーを確かめる前に見る）
        ・Anthropic のキーのファイルが無い・中身が Anthropic のキーの形でない（gemini のキーが無いときは前からの通り、記録に出さずにAIを使わない）
        ・「AIのモデル」がほかの送り先のモデルで、送り先の既定のモデルを使う／モデルの行が無い単価の行を使わない（キーがあってAIを使うときだけ）"""
        stop = '。AIでの読み直しを止めた（読み取りは続ける。要確認の行はAIに送らず人に回す）'
        if not self.use:
            return []
        if self.sender not in NAMES:
            return [('ai_sender_unknown', f'{unknown_text(self.sender)}{stop}。対処: 設定.json の「AIの送り先」を直して、見張りを起動し直す')]
        has_key = bool(key_file) and os.path.exists(key_file)
        if self.sender == 'anthropic':
            redo = f'対処: 設定.json の「{ANTHROPIC_KEY_ITEM}」に書いた場所のファイルをメモ帳で開き、中身を全部消して Anthropic のキーだけを貼り、上書き保存して、見張りを起動し直す'
            if not has_key:
                where = f'場所: {key_file}' if key_file else f'設定.json に「{ANTHROPIC_KEY_ITEM}」が無い'
                return [('ai_key_missing', f'Anthropic のキーのファイルが無いので{stop[1:]}。{where}。{redo}')]
            key = self.read_key(key_file)
            if not (key.isascii() and key.startswith(ANTHROPIC_KEY_HEAD) and ' ' not in key):
                why = f'Anthropic のキーの形でない（{ANTHROPIC_KEY_HEAD} で始まる半角の1語でない。ほかの送り先のキー・余計な文字を貼った等）'
                return [('ai_key_bad', f'{why}{stop}。場所: {key_file}。{redo}')]
        out: list[tuple[str, str]] = []
        if self.other_model is not None and has_key:
            out.append(
                (
                    'ai_model_other',
                    f'設定.json の「AIのモデル」の「{self.other_model}」は、AIの送り先「{self.sender}」のモデルではないので使わず、{self.model} を使う（読み取りは続ける）。'
                    '対処: 設定.json の「AIのモデル」の行を消す（送り先に合うモデルが自動で選ばれる）',
                )
            )
        if self.dropped_prices and has_key:
            out.append(
                (
                    'ai_price_other',
                    f'設定.json の「AIの単価_…」の行は、「AIのモデル」の行が無いので {DEFAULT_SENDER} の単価とみなし、'
                    f'AIの送り先「{self.sender}」では使わず、{self.model} の既定の単価で数える（読み取りは続ける）。'
                    f'対処: {self.model} の単価を書いたのなら、「AIのモデル」の行も書いて見張りを起動し直す。{DEFAULT_SENDER} の単価なら、そのままでよい',
                )
            )
        return out
