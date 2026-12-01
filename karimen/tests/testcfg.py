"""試験の道具が使う場所を test_config.json から読む小道具（2026-10-08 リファクタリングPR1）。
目的：試験の道具に場所を直書きしない（写しのフォルダや別の端末でも、test_config.json を直すだけで流せるようにする）。
使い方
・Pythonから：import testcfg; testcfg.get('試験のデータの置き場')
・シェルから：部品のpython testcfg.py 試験のデータの置き場   → 値を1行で出す（リストは1行に1つ）。表示は loguru の「ほかの道具が読む出力」の形（本文だけ）。
  loguru の入っていない python（システムの python3）では動かない。run_all.sh・guard.sh は「部品のpython」だけを grep で読み、残りをその python で読む
・シェルから：部品のpython testcfg.py --現場の設定 未分類フォルダ   → 現場の設定.json の項目の値を出す（guard.sh が本番の未分類フォルダを知るのに使う）
・環境変数 KARIMEN_TEST_CONFIG に別の test_config.json の場所を入れると、そちらを読む"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import json
import os
import sys

# 既定は、この小道具と同じフォルダの test_config.json
PATH = os.environ.get('KARIMEN_TEST_CONFIG') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_config.json')


def load() -> dict[str, Any]:
    """test_config.json を丸ごと読む。入力：なし。出力：dict。無い・壊れているときは例外で止める（黙って既定の場所で流さない）"""
    with open(PATH, encoding='utf-8-sig') as f:
        return json.load(f)


def get(key: str) -> Any:
    """1項目を読む。入力：項目名。出力：値。項目が無いときは KeyError で止める（打ち間違いを見逃さない）"""
    c = load()
    if key not in c:
        raise KeyError(f'test_config.json に「{key}」がありません（{PATH}）')
    return c[key]


def site(key: str) -> Any:
    """現場の設定.json（test_config.json の「現場の設定」）の1項目を読む。入力：項目名。出力：値。無いときは KeyError で止める"""
    with open(get('現場の設定'), encoding='utf-8-sig') as f:
        return json.load(f)[key]


# 試験の場所の一覧の項目 → 部品が読む場所の設定（common/config.py と同じ環境変数）
ENV_OF = {
    '名簿': 'OCR_ROSTER',
    '開催場マスタ': 'OCR_MASTER',
    'Tesseractの場所': 'OCR_TESS',
    'Windowsの一時フォルダ': 'OCR_WINTMP',
    'AIのキーのファイル': 'OCR_AIKEY',
    '名簿_手元のDB': 'OCR_WORKDB',
}


def set_env() -> None:
    """部品を読み込む前に、試験の場所（名簿・開催場マスタは固定した写し）を部品が読む場所の設定に入れる（2026-10-09）。
    本番は入口が設定.json を読んで入れる（common/config.py）。試験はこの一覧から同じ環境変数に入れる"""
    c = load()
    for k, e in ENV_OF.items():
        if c.get(k):
            os.environ[e] = str(c[k])


def page_image(json_path: str, img: str) -> str:
    """ページの読み（p*.json）が指す画像を、その JSON と同じフォルダの同じ名前の画像の場所にして返す（2026-10-15）。
    固定した試験のデータ（cache）のページの読みの「画像の場所」は、写す前の本番の作業フォルダ（~/ocr_test/karimen/cache）を指したままで、
    前はそこに置いたシンボリックリンク（別の場所のフォルダを指す、名前だけの特別なファイル。10/9）で固定データへつないでいた。試験の道具がこの場所を使えば、シンボリックリンクが無くても固定データの画像を読む"""
    return os.path.join(os.path.dirname(os.path.abspath(json_path)), os.path.basename(img))


def stage_pages(src: str, dst: str) -> str:
    """固定データのページのフォルダ src のページの読み（p*.json）を dst へ写し、画像の場所を src の中の画像（page_image）に書き替える（2026-10-15）。
    照合は dst を読む。画像は写さず固定データのものを読み、固定データは書き替えない。dst を返す"""
    import glob

    os.makedirs(dst, exist_ok=True)
    for j in sorted(glob.glob(os.path.join(src, 'p*.json'))):
        with open(j, encoding='utf-8') as f:
            J = json.load(f)
        J['img'] = page_image(j, J['img'])
        with open(os.path.join(dst, os.path.basename(j)), 'w', encoding='utf-8') as f:
            json.dump(J, f, ensure_ascii=False)
    return dst


def missing_images(data: Any = None) -> list[str]:
    """照合の試験とわざと壊す試験が読む画像のうち、無い物の場所を返す（2026-10-09。2026-10-15 から cache は page_image の場所を見る）。
    画像が無いと照合が画像を読めず、全ページ「ページの処理で失敗」の結果になる（試験の失敗ではなく、黙って違う結果が出る）。
    cache（本番の紙・わざと壊す試験）：ページの読みと同じフォルダの画像。cache_bench（正解の表の照合・わざと壊す試験）：ページの読みが指す場所のまま"""
    import glob
    import testlog  # 受け止めの形（catch）だけを使う（読み込んだだけでは表示の出し先を変えない）
    from loguru import logger

    data = data or get('試験のデータの置き場')
    out = []
    # 照合の試験（本番の紙）とわざと壊す試験が読む所だけを見る（名前に __ の無い古い試しのフォルダは使っていない）
    js = [(j, True) for j in glob.glob(os.path.join(data, 'cache', '*__*', 'p*.json'))]
    js += [(j, False) for j in glob.glob(os.path.join(data, 'cache_bench', 'm0_*', 'p*.json'))]
    for j, near in sorted(js):
        # 2026-10-19 try/except をなくす（精髄 04 I15）。読めないページの読み（OSError・ValueError）は catch（logger.catch）で受けて飛ばす
        caught: list[BaseException] = []
        img = ''
        with testlog.catch((OSError, ValueError), caught.append):
            img = json.load(open(j, encoding='utf-8')).get('img', '')
        if caught:  # 2026-10-19 前は黙って飛ばしていたので、場所と理由を「注意」で出す（試験のデータが壊れていると分かるように）
            logger.warning(f'ページの読みが読めないので、画像の確かめから外した: {j}。理由: {type(caught[0]).__name__}: {caught[0]}。対処: 試験のデータのこのファイルを見る')
            continue
        if img and near:
            img = page_image(j, img)
        if img and not os.path.exists(img):
            out.append(img)
    return out


def stop_if_images_missing(data: str | None = None) -> None:
    """画像が1つでも無ければ、理由と対処を出して止める"""
    miss = missing_images(data)
    if miss:
        import testlog  # 止まる理由を loguru で出す（使うときだけ読み込む。pytest の準備から読まれたときに表示の出し先を変えないように）

        testlog.stop(
            f'止めた：固定した試験のデータが指す画像が{len(miss)}個無い（例 {miss[0]}）。'
            f'対処：試験のデータ（{data or get("試験のデータの置き場")}）の cache・cache_bench に、ページの読みと同じ名前の画像があるか確かめる'
        )


if __name__ == '__main__':
    import testlog

    testlog.setup(values=True)  # bash が値として読むので、本文だけを出す（settings/logging.json の「ほかの道具が読む出力」）
    v = site(sys.argv[2]) if sys.argv[1] == '--現場の設定' else get(sys.argv[1])  # --現場の設定 項目名：現場の設定.json の項目を読む
    testlog.value('\n'.join(v) if isinstance(v, list) else v)
