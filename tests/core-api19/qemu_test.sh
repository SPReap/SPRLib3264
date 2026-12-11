#!/bin/bash
# usage: qemu_test.sh <family> <name> ; runs the ARM (GOARM=7) binary with qemu-user on the runner.
# This proves the ARM build starts and works as a Linux program; it is not an Android test.
NAME="$2"
OUT="out/$NAME-arm"; mkdir -p "$OUT"
R="$OUT/results.txt"
if [ ! -f core-arm ]; then echo "RESULT $NAME arm-qemu | NO BINARY (the build failed)" | tee "$R"; exit 0; fi
sudo apt-get update -qq && sudo apt-get install -y -qq qemu-user-static > /dev/null
chmod +x core-arm
file core-arm > "$OUT/file.txt"; cat build-info.txt >> "$OUT/file.txt"
qemu-arm-static ./core-arm version > "$OUT/version.txt" 2>&1
RC=$?
STARTS=NO; [ $RC = 0 ] && grep -qi 'xray\|sing-box' "$OUT/version.txt" && STARTS=YES

run_check() {  # $1 config  $2 port  $3 log name
  qemu-arm-static ./core-arm run -c "cfg/$1" > "$OUT/$3.log" 2>&1 &
  local PID=$!
  sleep 8
  local CODE; CODE=$(curl -s -o /dev/null -m 40 -w '%{http_code}' --socks5 "127.0.0.1:$2" http://1.1.1.1/)
  kill $PID 2>/dev/null
  case "$CODE" in 200|301|302) echo PASS ;; *) echo FAIL ;; esac
}
SOCKS=$(run_check c1.json 10808 socks)
VLESS=$(run_check c2.json 10818 vless)
REALITY=$(run_check c3.json 10828 reality)
echo "RESULT $NAME arm-qemu | starts=$STARTS socks=$SOCKS vless=$VLESS reality=$REALITY" | tee "$R"
for f in "$OUT"/*.log; do echo "--- $f"; head -12 "$f"; done
