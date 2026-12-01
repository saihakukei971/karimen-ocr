#!/bin/bash
# 試験中のメモリ見張り。30秒ごとに記録し、空きが700MB未満なら ~/ocr_test 配下で動く一番重いプロセスだけを止める。
LOG=/home/aokei/ocr_test/memwatch.log
end=$((SECONDS+4*3600))
while [ $SECONDS -lt $end ]; do
  av=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  echo "$(date +%H:%M:%S) avail=${av}MB" >> $LOG
  if [ "$av" -lt 700 ]; then
    pid=$(ps -eo pid,rss,args --sort=-rss | grep -E 'ocr_test' | grep -v -E 'grep|memwatch' | head -1 | awk '{print $1}')
    [ -n "$pid" ] && { echo "$(date +%H:%M:%S) KILL $pid $(ps -o args= -p $pid | cut -c1-150)" >> $LOG; kill -9 $pid; }
  fi
  sleep 30
done
