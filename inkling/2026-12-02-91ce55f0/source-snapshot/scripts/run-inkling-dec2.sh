#!/usr/bin/env bash
set -euo pipefail
R=/home/sawan/loom
cd "$R"
O="$R/results/inkling-91ce55f0-20261202"
P="$R/models/inkling-91ce55f0-200k"
S="$R/vendor/loom-skills/skills/loom-benchmark/scripts"
U="$R/vendor/loom-skills/skills/loom-setup/scripts"
T="$R/runtime/.tools/bin/python"
W="$R/scripts/repo-default-run.py"
export INKLING_OUT="$O" INKLING_PACKAGE="$P" INKLING_PI_OUT="$R/results/pi-inkling-91ce55f0-20261202" INKLING_REVISION=91ce55f03d890a39896787e714807c0610d0d8fd
export LOOM_PARAMETER_MODE=file INKLING_UNDRAFTED_MAX=200000
export VENV="$R/runtime/.venv-qwen030" LOOM_SKILL_DIR="$R/vendor/loom-skills/skills/loom-benchmark" LOOM_NO_AUDIT=1 LOOM_KIT="$R/scripts/inkling-kit" LOOM_SERVE_STATE="$O/state" LOOM_SAMPLING_AUDIT="$O/sampling-audit.jsonl"
"$T" "$R/scripts/inkling-dec2-telemetry.py" &
telemetry_pid=$!
cleanup(){ bash "$U/stop.sh" inkling-refresh || true; }
finish(){ cleanup; touch "$O/telemetry-stop"; wait "$telemetry_pid" || true; }
trap finish EXIT
stage(){ date -Is; echo "$*"; }
stage 'Start pinned latest Inkling dev, adaptive DSpark'
bash "$U/serve.sh" inkling-refresh 8160 amdgpu none "$P/model.json" -- --preset=bench200k --pool_backing=fixed --parameter_mode=file > "$O/start.log" 2>&1
curl -fsS http://127.0.0.1:8160/v1/status > "$O/status.json"
stage 'Sampled functional tool loops'
for mode in on off; do
 "$T" "$W" "$S/agent_golden.py" "$P" http://127.0.0.1:8160 --thinking "$mode" --out "$O/agent-$mode.json" > "$O/agent-$mode.log" 2>&1 || echo "sampled tool probe $mode failed" >> "$O/failures.txt"
done
stage 'Standard template-default thinking performance'
for trial in 1 2 3; do
 "$T" "$W" "$S/perf.py" http://127.0.0.1:8160 "inkling-refresh-$trial" --model Inkling-2-Mini --thinking template --repeats 3 --no-campaign --log "$O/perf.jsonl" > "$O/perf-short-$trial.log" 2>&1
 "$T" "$W" "$S/perf.py" http://127.0.0.1:8160 "inkling-refresh-long-$trial" --model Inkling-2-Mini --thinking template --long --repeats 3 --no-campaign --log "$O/perf.jsonl" > "$O/perf-long-$trial.log" 2>&1
done
stage 'Matched historical short realistic tasks, recommended sampling'
"$T" -u "$W" "$R/scripts/inkling-dec1-realistic.py" "$(cat "$LOOM_SERVE_STATE/inkling-refresh.pid")" > "$O/realistic-short.log" 2>&1
stage 'Default-thinking prose/code tasks: three trials through64k, including36k/38k drafter boundary'
test -s "$O/prose-code-manifest.json"
for trial in 1 2 3; do
 "$T" -u "$W" "$R/scripts/inkling-refresh-prose-code.py" run --label current --trial "$trial" > "$O/prose-code-$trial.log" 2>&1
done
stage 'Varied code/math maximum decode search and longer confirmations'
"$T" -u "$W" "$R/scripts/inkling-dec2-maxdecode.py" > "$O/max-decode.log" 2>&1
stage 'Separate low-effort code/math throughput diagnostic, recommended sampler'
INKLING_MAX_EFFORT=low "$T" -u "$W" "$R/scripts/inkling-dec2-maxdecode.py" > "$O/max-decode-low-effort.log" 2>&1
stage 'Speculative depth sweep and repeatability probes'
"$T" -u "$R/scripts/inkling-dec2-spec.py" on > "$O/spec-on.log" 2>&1
stage 'Default-thinking prose/code tasks: 128k and near200k'
"$T" -u "$W" "$R/scripts/inkling-refresh-prose-code.py" run --label current --large > "$O/prose-code-large.log" 2>&1
stage 'Long-prefix seeded replay follow-up, speculation enabled'
"$T" -u "$R/scripts/inkling-dec2-reuse.py" on > "$O/reuse-on.log" 2>&1
stage 'Pi two-stage project session, remaining-context output budget'
test -s "$R/results/pi-inkling-91ce55f0-20261202/manifest.json"
"$T" -u "$R/scripts/run-pi-inkling-refresh.py" > "$O/pi.log" 2>&1
stage 'Four-stream throughput'
for trial in 1 2 3; do
 warm=0; if [[ $trial == 1 ]]; then warm=6; fi
 "$T" "$W" "$S/c4_steady.py" http://127.0.0.1:8160 4 --model Inkling-2-Mini --thinking template --warmup-passes "$warm" > "$O/c4-$trial.log" 2>&1
done
cp "$LOOM_SERVE_STATE/inkling-refresh.log" "$O/server-drafted.log"
cleanup
stage 'Deployment maximum depth3 diagnostic controls'
bash "$U/serve.sh" inkling-refresh 8160 amdgpu none "$P/model.json" -- --preset=bench200k-depth3 --pool_backing=fixed --parameter_mode=file > "$O/start-depth3.log" 2>&1
"$T" -u "$R/scripts/inkling-dec2-spec.py" depth3 > "$O/spec-depth3.log" 2>&1
cp "$LOOM_SERVE_STATE/inkling-refresh.log" "$O/server-depth3.log"
cleanup
stage 'Speculation-disabled full context controls' 
bash "$U/serve.sh" inkling-refresh 8160 amdgpu none "$P/model.json" -- --preset=bench200k-nodraft --pool_backing=fixed --parameter_mode=file > "$O/start-undrafted.log" 2>&1
"$T" -u "$R/scripts/inkling-dec2-spec.py" off > "$O/spec-off.log" 2>&1
"$T" -u "$R/scripts/inkling-dec2-reuse.py" off > "$O/reuse-off.log" 2>&1
for trial in 1 2 3; do
 INKLING_UNDRAFTED_REPEAT_MAX=2000 "$T" -u "$W" "$R/scripts/inkling-refresh-prose-code.py" run --label undrafted --trial "$trial" > "$O/undrafted-$trial.log" 2>&1
done
"$T" -u "$W" "$R/scripts/inkling-refresh-prose-code.py" run --label undrafted --large > "$O/undrafted-large.log" 2>&1
for trial in 1 2 3; do
 "$T" "$W" "$S/c4_steady.py" http://127.0.0.1:8160 4 --model Inkling-2-Mini --thinking template --warmup-passes 3 > "$O/c4-undrafted-$trial.log" 2>&1
done
cp "$LOOM_SERVE_STATE/inkling-refresh.log" "$O/server-undrafted.log"
cleanup
stage COMPLETE
touch "$O/complete"
