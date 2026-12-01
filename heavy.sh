#!/bin/bash
# 重いOCRを1つずつ実行するための入口。使い方: ~/ocr_test/heavy.sh <コマンド...>
# ・同時に動くのは1つだけ（ロックで順番待ち）
# ・空きメモリが2.5GB未満なら空くまで待つ
# ・スレッド数を4に制限、1回の実行は最大40分
exec 9>/home/aokei/ocr_test/heavy.lock
flock 9
while [ "$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)" -lt 2500 ]; do sleep 5; done
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 FLAGS_num_threads=4
exec timeout 2400 nice -n 5 "$@"
