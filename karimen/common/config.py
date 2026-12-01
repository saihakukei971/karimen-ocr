"""端末ごとに変わる場所を、現場の設定.json から読んで確かめる、ただ1つの所（2026-10-09。2026-10-10 Settings にまとめた）。
・入口（見張り watcher.py・名簿づくり data/make_roster.py・一括の入口 run.py・あっせん表の道具 assen_ocr.py）が Settings.load(設定.json の場所) を呼ぶ
・読んだ場所は環境変数（OCR_…）にも入れる。別の処理として動かす名簿づくり・読み取りの各段にも、そのまま渡るようにするため
・別の処理として動いた側（python -m judge.result など）と試験の道具は、Settings.from_env() で環境変数から同じ物を作る
・直書きの既定の場所は持たない（端末が変わったら設定.json を書き換えるだけで動くように）
・足りない項目があれば、どの項目か・どう直すかを出して止める（黙って違う場所を使わない）
・読み取りの部品の調整（スレッド数・場所探しの大きさ・文字読みの最低幅・場所探しの部品）も、設定.json に書けば環境変数に入れて部品へ渡す（2026-10-10）"""

import dataclasses
import datetime
import json
import math
import os
from typing import Any
from common.catch import catch, chained

# 設定.json の項目 → 環境変数。どれも無いと動かない
NEEDED = {
    '名簿ファイル': 'OCR_ROSTER',  # 選手名簿（名簿.csv）
    '開催場マスタ': 'OCR_MASTER',  # 開催場マスタ.csv
    'Tesseractの場所': 'OCR_TESS',  # 整理番号の3人目の読み手
    'Windowsの一時フォルダ': 'OCR_WINTMP',  # Windows の部品でPDFを描き直すときの置き場（render.ps1 もここに置く）
    'AIのキーのファイル': 'OCR_AIKEY',  # AI（Gemini）のキーを書いたファイル（Git には入れない）
}
# 開発の予備だけで使う項目（名簿づくりの --workdb・あっせん表の道具）。無くても動く
EXTRA = {'名簿_手元のDB': 'OCR_WORKDB'}
# 見張りの設定の項目で、見張り以外の入口も使う物（2026-10-19 詳しい記録_日付.log を見張りと同じ台帳フォルダに書くため）。無くても動く
SHARED = {'台帳フォルダ': 'OCR_BOOK'}
KEY_OF = {v: k for k, v in {**NEEDED, **EXTRA, **SHARED}.items()}
TESS_TIMEOUT = 10.0
# あっせんの書き出したファイルの、設定.json に書かないときの名前（名簿ファイルと同じフォルダに置く。名簿書き出し_DB側.bat が書く。2026-10-22）
MEDIATION_FILE_NAME = 'あっせん_DB書き出し.tsv'
SCHEDULE_FILE_NAME = '予定表_DB書き出し.csv'  # 予定表（nvis_mediation_races の書き出し）の既定の名前（名簿ファイルと同じフォルダ。2026-10-26）
# 手元の控えから名簿を作るとき、この日以降に出走した選手を現役とみなす既定の日（設定.json の「名簿_現役とみなす出走日」。2026-10-10 コードの直書きから出した。値は前と同じ）
ACTIVE_SINCE = '2024/01/01'
# 読み取りの部品の調整（設定.json の項目 → 環境変数）。2026-10-10 前は環境変数を手で入れるしかなかった。
# 部品（ocr/engine.py・ocr/page_engine.py・ocr/reread/rec.py）は読み込むときに環境変数を読むので、入口が部品を読み込む前に入れる。
# 書かなければ環境変数に入れず、部品の中の既定の値（スレッド数8・場所探しの大きさ2000・最低幅96・場所探しは openvino）のまま
TUNING = {
    '読み取りのスレッド数': 'OCR_THREADS',
    '場所探しの大きさ': 'OCR_DET',
    '文字読みの最低幅': 'OCR_RECW',
    '照合の読み直しの文字読みの最低幅': 'OCR_RECW_X',
    '場所探しの部品': 'OCR_DET_ENGINE',
}
DET_ENGINES = ('openvino', 'onnxruntime')


@dataclasses.dataclass(frozen=True)
class Settings:
    """現場の設定.json の中身。起動のときに1回だけ作り、要る部品へ渡す（作った後は書き換えない）。
    寿命：起動から終わりまで
    ・roster_file など場所の項目は、設定.json の必須の項目（NEEDED）と開発の予備の項目（EXTRA）
    ・raw は設定.json の中身そのもの（見張りの間隔・AIの上限など、場所でない項目はここから読む）"""

    path: str  # 設定.json の場所（環境変数から作ったときは OCR_CONF。無ければ空）
    roster_file: str  # 名簿ファイル（名簿.csv）
    venue_master: str  # 開催場マスタ.csv
    tesseract: str  # Tesseract の場所
    win_tmp: str  # Windows の一時フォルダ
    ai_key_file: str  # AIのキーのファイル
    work_db: str  # 名簿_手元のDB（開発の予備。無ければ空）
    tess_timeout: float = TESS_TIMEOUT
    active_since: str = ACTIVE_SINCE
    book_dir: str = ''  # 台帳フォルダ（詳しい記録_日付.log の置き場。2026-10-19。設定.json に無ければ空）
    schedule_file: str = ''  # 予定表_置き場のファイル（2026-10-26。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv。無いうちは照らさない＝今と同じ）
    mediation_file: str = ''  # あっせん_置き場のファイル（2026-10-22。書かなければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv。無いうちは照らさない＝今と同じ）
    raw: dict[str, Any] = dataclasses.field(default_factory=dict, compare=False)  # 設定.json の中身そのもの

    @classmethod
    def load(cls, path: str) -> 'Settings':
        """設定.json を読み、場所の項目を環境変数に入れて返す。読めない・項目が足りない・値の形が違うときは止める。"""
        if not path or not os.path.isfile(path):
            raise SystemExit(f'設定.json が見つからない（{path!r}）。対処: 起動の bat に書いた設定.json の場所を確かめる')
        caught: list[BaseException] = []
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            c = json.load(open(path, encoding='utf-8-sig'))
        if caught:
            e = caught[0]
            with chained(e):
                raise SystemExit(f'設定.json が読めない（{path}）: {e}。対処: カンマ・かっこ・引用符の抜けを直す')
        miss = [k for k in NEEDED if not c.get(k)]
        if miss:
            # 見出しの名前を README の実際の見出し「設定.json の全項目」に合わせた（2026-10-10。前は「設定.json の項目」で探せなかった）
            raise SystemExit(f'設定.json（{path}）に項目が無い: {"・".join(miss)}。対処: 設定.json に足す（項目の説明は README の「設定.json の全項目」）')
        tuning = _tuning(c, path)
        active_since = _active_since(c, path)
        tess_timeout = _tess_timeout(c, path)
        for k, e in {**NEEDED, **EXTRA, **SHARED}.items():
            if c.get(k):
                os.environ[e] = str(c[k])
        for e, v in tuning.items():
            os.environ.setdefault(e, v)
        os.environ['OCR_CONF'] = os.path.abspath(path)
        os.environ['OCR_MEDIATION'] = mediation_path(str(c.get('あっせん_置き場のファイル') or ''), str(c['名簿ファイル']))  # 別の処理として動かす照合の段にも渡す（2026-10-22）
        os.environ['OCR_SCHEDULE'] = schedule_path(str(c.get('予定表_置き場のファイル') or ''), str(c['名簿ファイル']))  # 別の処理として動かす照合の段にも渡す（2026-10-26）
        os.environ['OCR_TESS_TIMEOUT'] = str(tess_timeout)
        return cls(
            path=os.path.abspath(path),
            roster_file=str(c['名簿ファイル']),
            venue_master=str(c['開催場マスタ']),
            tesseract=str(c['Tesseractの場所']),
            win_tmp=str(c['Windowsの一時フォルダ']),
            ai_key_file=str(c['AIのキーのファイル']),
            work_db=str(c.get('名簿_手元のDB') or ''),
            tess_timeout=tess_timeout,
            active_since=active_since,
            book_dir=str(c.get('台帳フォルダ') or ''),
            mediation_file=mediation_path(str(c.get('あっせん_置き場のファイル') or ''), str(c['名簿ファイル'])),
            schedule_file=schedule_path(str(c.get('予定表_置き場のファイル') or ''), str(c['名簿ファイル'])),
            raw=c,
        )

    @classmethod
    def from_env(cls) -> 'Settings':
        """入口が環境変数に入れた場所から作る（別の処理として動いた各段・試験の道具が使う）。足りなければ止める"""
        return cls(
            path=os.environ.get('OCR_CONF', ''),
            roster_file=need('OCR_ROSTER'),
            venue_master=need('OCR_MASTER'),
            tesseract=need('OCR_TESS'),
            win_tmp=need('OCR_WINTMP'),
            ai_key_file=need('OCR_AIKEY'),
            work_db=os.environ.get('OCR_WORKDB', ''),
            tess_timeout=float(os.environ.get('OCR_TESS_TIMEOUT', TESS_TIMEOUT)),
            book_dir=book_dir_from_env(),
            mediation_file=mediation_path(os.environ.get('OCR_MEDIATION', ''), need('OCR_ROSTER')),
            schedule_file=schedule_path(os.environ.get('OCR_SCHEDULE', ''), need('OCR_ROSTER')),
        )


def mediation_path(given: str, roster_file: str) -> str:
    """あっせんの書き出したファイルの場所（2026-10-22）。設定.json の「あっせん_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv
    （名簿の「名簿_置き場のファイル」と同じ既定の置き方。取り込みが始まった日から、設定を触らずに照らし始める）"""
    return given or os.path.join(os.path.dirname(roster_file), MEDIATION_FILE_NAME)


def schedule_path(given: str, roster_file: str) -> str:
    """予定表の書き出したファイルの場所（2026-10-26）。設定.json の「予定表_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv（あっせんと同じ置き方）"""
    return given or os.path.join(os.path.dirname(roster_file), SCHEDULE_FILE_NAME)


def book_dir_from_env() -> str:
    """入口が環境変数に入れた台帳フォルダ（Settings を作らない段・道具も、詳しい記録の置き場に使う。2026-10-19）。無ければ空"""
    return os.environ.get(SHARED['台帳フォルダ'], '')


def _tuning(c: dict[str, Any], path: str) -> dict[str, str]:
    """設定.json の読み取りの部品の調整（TUNING）のうち、書いてある物を確かめ、環境変数の名前 → 入れる文字 にして返す。"""
    out: dict[str, str] = {}
    bad = []
    for k, e in TUNING.items():
        if k not in c:
            continue
        v = c[k]
        if e == 'OCR_DET_ENGINE':
            if v not in DET_ENGINES:
                bad.append(f'「{k}」は {"・".join(DET_ENGINES)} のどれか（{v!r}）')
                continue
        elif not isinstance(v, int) or isinstance(v, bool) or v < 1:
            bad.append(f'「{k}」は1以上の整数（{v!r}）')
            continue
        out[e] = str(v)
    if bad:
        raise SystemExit(f'設定.json（{path}）の値の形が違う: {"／".join(bad)}。対処: 設定.json の値を直す（項目の説明は README の「設定.json の全項目」）')
    return out


def _active_since(c: dict[str, Any], path: str) -> str:
    """設定.json の「名簿_現役とみなす出走日」（YYYY/MM/DD）を確かめて返す。書いていなければ既定の ACTIVE_SINCE。"""
    v = c.get('名簿_現役とみなす出走日', ACTIVE_SINCE)
    ok = isinstance(v, str) and len(v) == 10
    if ok:
        caught: list[BaseException] = []
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            datetime.datetime.strptime(v, '%Y/%m/%d')
        if caught:
            ok = False
    if not ok:
        raise SystemExit(f'設定.json（{path}）の「名簿_現役とみなす出走日」の形が違う（{v!r}）。対処: 2024/01/01 の形（年4桁/月2桁/日2桁）で書く')
    return v


# 2026-10-10：「Tesseractの待ち_秒」の形を確かめるようにした（前は float() で直すだけで、数でないと ValueError の例外の流れで止まり、0以下も通った）
def _tess_timeout(c: dict[str, Any], path: str) -> float:
    """設定.json の「Tesseractの待ち_秒」を確かめて秒の数で返す。書いていなければ既定の TESS_TIMEOUT。数でない・0以下なら理由と直し方で止める"""
    v = c.get('Tesseractの待ち_秒', TESS_TIMEOUT)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        raise SystemExit(f'設定.json（{path}）の「Tesseractの待ち_秒」の形が違う（{v!r}）。対処: 0より大きい数（秒。例 10）で書く（項目の説明は README の「設定.json の全項目」）')
    return float(v)


def need(name: str) -> str:
    """場所の設定を1つ受け取る（name は OCR_…）。無ければ、どの項目が足りないかを出して止める"""
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f'場所の設定 {name}（設定.json の「{KEY_OF.get(name, name)}」）が無い。対処: 入口（起動.bat・名簿更新.bat）から起動する。試験の道具なら test_config.json に書く')
    return v
