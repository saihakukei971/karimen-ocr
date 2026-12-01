"""書き方だけの直しで、プログラムの意味が変わっていないかを確かめる。
版A（git の版）と作業中のファイルを、構文の木（位置の情報なし）で比べる。`import a, b` を `import a` と `import b` に分けたのは同じとみなす。
使い方: ~/ocr_test/rapid/venv/bin/python tools/ast_same.py 版A [ファイル...]（リポジトリの直下で動かす。ファイルを省くと karimen の .py 全部）
終了コード: 全部同じなら0、1本でも違えば1、使い方が違えば1（2026-10-10。前は違いがあっても0で、道具から呼んだときに違いに気づけなかった）"""

import ast
import subprocess
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))
from loguru import logger
from common.logsetup import setup_tool


def norm(src: str) -> str:
    """プログラムの文を構文の木（位置の情報なし）にして、比べられる文字で返す。import a, b は import a と import b に分けた形にそろえる"""
    t = ast.parse(src)
    for n in ast.walk(t):
        for fld in ('body', 'orelse', 'finalbody', 'handlers'):
            b = getattr(n, fld, None)
            if isinstance(b, list):
                nb = []
                for s in b:
                    if isinstance(s, ast.Import) and len(s.names) > 1:
                        nb += [ast.Import(names=[a]) for a in s.names]
                    else:
                        nb.append(s)
                setattr(n, fld, nb)
    return ast.dump(t, include_attributes=False)


def main(argv: list[str]) -> int:
    """版A（argv[0]）と作業中のファイル（argv[1:]。省くと karimen の .py 全部）を比べ、同じ・違うの本数を出す。違いがあれば1、無ければ0を返す"""
    if not argv:
        logger.error(f'使い方が違う。{__doc__}')
        return 1
    rev = argv[0]
    files = argv[1:] or subprocess.run(['git', 'ls-files', 'karimen/*.py', 'karimen/**/*.py'], capture_output=True, text=True).stdout.split()
    same = diff = 0
    for f in sorted(set(files)):
        old = subprocess.run(['git', 'show', f'{rev}:{f}'], capture_output=True).stdout.decode('utf-8')
        new = open(f, encoding='utf-8').read()
        if norm(old) == norm(new):
            same += 1
        else:
            diff += 1
            logger.warning(f'違う: {f}')
    logger.info(f'同じ {same} 本・違う {diff} 本')
    return 1 if diff else 0


if __name__ == '__main__':
    setup_tool()
    sys.exit(main(sys.argv[1:]))
