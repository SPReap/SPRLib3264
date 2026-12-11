#!/bin/bash
# usage: emulator_test.sh <family> <name> <api> ; expects core-386 and cfg/*.json in the current folder
FAMILY="$1"; NAME="$2"; API="$3"
OUT="out/$NAME-$API"; mkdir -p "$OUT"
R="$OUT/results.txt"
if [ ! -f core-386 ]; then echo "RESULT $NAME api=$API | NO BINARY (the build failed)" | tee "$R"; exit 0; fi

adb wait-for-device
{ echo "sdk: $(adb shell getprop ro.build.version.sdk | tr -d '\r')"
  adb shell cat /proc/version | tr -d '\r'; cat build-info.txt; } > "$OUT/device.txt"
adb push core-386 /data/local/tmp/core > /dev/null
adb shell chmod 755 /data/local/tmp/core
for c in cfg/*.json; do adb push "$c" "/data/local/tmp/$(basename "$c")" > /dev/null; done

adb shell "/data/local/tmp/core version; echo EXIT=\$?" | tr -d '\r' > "$OUT/version.txt"
STARTS=NO; grep -q '^EXIT=0' "$OUT/version.txt" && STARTS=YES

mkdir -p www; echo sparrow-ok > www/hello.txt
python3 -m http.server 8000 --bind 0.0.0.0 --directory www > "$OUT/http.log" 2>&1 &
HTTP=$!
sleep 2

run_check() {  # $1 config  $2 port  $3 local|ip|dns  $4 log name
  adb shell "/data/local/tmp/core run -c /data/local/tmp/$1" > "$OUT/$4.log" 2>&1 &
  local PID=$!
  sleep 7
  adb forward "tcp:$2" "tcp:$2" > /dev/null
  local OK=0 CODE
  case "$3" in
    local) [ "$(curl -s -m 20 --socks5 "127.0.0.1:$2" http://10.0.2.2:8000/hello.txt)" = sparrow-ok ] && OK=1 ;;
    ip)    CODE=$(curl -s -o /dev/null -m 30 -w '%{http_code}' --socks5 "127.0.0.1:$2" http://1.1.1.1/)
           case "$CODE" in 200|301|302) OK=1 ;; esac ;;
    dns)   CODE=$(curl -s -o /dev/null -m 30 -w '%{http_code}' --socks5-hostname "127.0.0.1:$2" http://example.com/)
           case "$CODE" in 200|301|302) OK=1 ;; esac ;;
  esac
  kill $PID 2>/dev/null
  [ $OK = 1 ] && echo PASS || echo FAIL
}

SOCKS=$(run_check c1.json 10808 local socks)
DNSDEF=$(run_check c4.json 10848 dns dns-default)
VLESS=$(run_check c2.json 10818 ip vless)
REALITY=$(run_check c3.json 10828 ip reality)
DNSEXP=$(run_check c5.json 10838 dns dns-explicit)
kill $HTTP 2>/dev/null

TUN=SKIP
if [ "$FAMILY" = singbox ] && [ -f cfg/c6.json ]; then   # experimental: only checks that a tun interface can be opened
  adb root > /dev/null 2>&1; sleep 4; adb wait-for-device
  adb shell ls -l /dev/tun /dev/net/tun 2>&1 | tr -d '\r' > "$OUT/tun-dev.txt"
  # Android keeps the tun device at /dev/tun, a Linux build of sing-box looks for /dev/net/tun
  adb shell "mkdir /dev/net 2>/dev/null; ln -s /dev/tun /dev/net/tun 2>/dev/null; ls -l /dev/net/tun" 2>&1 | tr -d '\r' >> "$OUT/tun-dev.txt"
  adb shell /data/local/tmp/core run -c /data/local/tmp/c6.json > "$OUT/tun.log" 2>&1 &
  TPID=$!
  sleep 8
  adb shell ls /sys/class/net 2>&1 | tr -d '\r' > "$OUT/net-interfaces.txt"
  grep -q '^tun0' "$OUT/net-interfaces.txt" && TUN=PASS || TUN=FAIL
  kill $TPID 2>/dev/null
fi

echo "RESULT $NAME api=$API | starts=$STARTS socks=$SOCKS vless=$VLESS reality=$REALITY dns-default=$DNSDEF dns-explicit=$DNSEXP tun-open=$TUN" | tee "$R"
for f in "$OUT"/*.log; do echo "--- $f"; head -12 "$f"; done
