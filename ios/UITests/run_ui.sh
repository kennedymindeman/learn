#!/bin/sh
# Run FlowTests against a fresh synthetic server and save its screenshots.
# usage: ios/UITests/run_ui.sh <simulator-udid> [shots-dir] [xcodebuild options, as -only-testing:...]
# PORT and the port after it must be free (default 8791).
udid=$1
port=${PORT:-8791}
shots=${2:-/tmp/learn-ui-shots}
shift; [ $# -gt 0 ] && shift
ios=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
db=$tmp/learn.db
# The spoken answer the app sends instead of recording: the simulator may have no mic.
say -o "$tmp/answer.aiff" "Because the context manager restores the original"
afconvert -f WAVE -d LEI16@16000 -c 1 "$tmp/answer.aiff" "$tmp/answer.wav"
SIM_UDID=$udid LEARN_DB=$db uv run --project "$ios/.." python "$ios/UITests/fake_serve.py" "$port" --seed &
server=$!
trap 'kill $server' EXIT
for i in 1 2 3 4 5 6 7 8 9 10; do curl -s -o /dev/null http://127.0.0.1:$port/progress && break; sleep 1; done
mkdir -p "$shots"
find "$shots" -name '*.png' -delete
xcrun simctl boot "$udid" 2>/dev/null
xcrun simctl bootstatus "$udid" -b > /dev/null
xcrun simctl uninstall "$udid" dev.kennedymindeman.learn  # no session or draft left from a run before
# The version Settings should show; the app's own comes from project.yml's Version build phase.
vb=$("$ios/scripts/version.py")
cd "$ios" && xcodegen generate -q  # a project generated before a project.yml change tests the old app
TEST_RUNNER_BASE_URL=http://127.0.0.1:$port TEST_RUNNER_SHOTS="$shots" \
  TEST_RUNNER_CANNED_AUDIO="$tmp/answer.wav" TEST_RUNNER_VERSION="${vb% *}" xcodebuild \
  -project Learn.xcodeproj -scheme LearnUITests -destination "id=$udid" -derivedDataPath build "$@" test
