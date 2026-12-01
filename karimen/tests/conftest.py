"""pytest の準備（2026-10-09）：試験の道具の場所を読み込めるようにし、部品を読み込む前に、試験の場所を部品が読む場所の設定に入れる"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testcfg  # noqa: E402

testcfg.set_env()
