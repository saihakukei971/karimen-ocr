"""型付けで動きが変わっていないかの確かめ（2026-10-09）：版A（git の版）と作業中のファイルを、型の部分を外した構文の木で比べる。
外す物：引数・戻り値の型の注釈、変数の型の注釈（値のある物は代入として残す。値の無い物は消す）、if TYPE_CHECKING: の中身とその import。
使い方: python tools/ast_notypes.py 版A [ファイル...]（ファイルを省くと karimen の .py 全部）。同じなら終了コード0"""

import ast
import subprocess
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))
from loguru import logger
from common.logsetup import setup_tool

setup_tool()


class Strip(ast.NodeTransformer):
    """構文の木から型の部分（引数・戻り値・変数の注釈、if TYPE_CHECKING: とその import）を外す"""

    def visit_FunctionDef(self, n: ast.FunctionDef) -> ast.AST:
        """関数の戻り値・引数の型の注釈と、型の引数を外す"""
        self.generic_visit(n)
        n.returns = None
        for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs + [x for x in (n.args.vararg, n.args.kwarg) if x]:
            a.annotation = None
        n.type_params = []
        return n

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_AnnAssign(self, n: ast.AnnAssign) -> ast.AST | None:
        """値の無い型の注釈は消し、値のある物は代入にする"""
        if n.value is None:
            return None
        return ast.copy_location(ast.Assign(targets=[n.target], value=n.value), n)

    def visit_If(self, n: ast.If) -> ast.AST | None:
        """if TYPE_CHECKING: の塊を消す"""
        t = n.test
        if (isinstance(t, ast.Name) and t.id == 'TYPE_CHECKING') or (isinstance(t, ast.Attribute) and t.attr == 'TYPE_CHECKING'):
            return None
        return self.generic_visit(n)

    def visit_ImportFrom(self, n: ast.ImportFrom) -> ast.AST | None:
        """from typing import の TYPE_CHECKING を外す（全部外れたら import ごと消す）"""
        if n.module == 'typing':
            n.names = [a for a in n.names if a.name != 'TYPE_CHECKING']
            if not n.names:
                return None
        return n


def tree(src: str) -> str:
    """型の部分を外した構文の木を、比べられる文字で返す"""
    return ast.dump(Strip().visit(ast.parse(src)), include_attributes=False)


rev = sys.argv[1]
files = sys.argv[2:] or subprocess.run(['git', 'ls-files', 'karimen/*.py', 'karimen/**/*.py'], capture_output=True, text=True).stdout.split()
bad = 0
for f in sorted(set(files)):
    old = subprocess.run(['git', 'show', f'{rev}:{f}'], capture_output=True).stdout.decode('utf-8')
    new = open(f, encoding='utf-8').read()
    if tree(old) != tree(new):
        bad += 1
        logger.warning(f'違う: {f}')
logger.info(f'型を外して同じ {len(set(files)) - bad} 本・違う {bad} 本')
sys.exit(1 if bad else 0)
