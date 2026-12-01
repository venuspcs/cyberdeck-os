#!/bin/bash
# Two AIME nodes ("laptop", "rig") + two mock Ollamas on one host; checks discovery, model sharing,
# per-project model choice, Open WebUI-style /v1 calls, the agent model, and job hand-off.
set -e; cd "$(dirname "$0")/.."; T=$(mktemp -d); trap 'kill $(jobs -p) 2>/dev/null; rm -rf $T' EXIT
node test/mock-ollama.mjs 21434 gpt-oss:20b qwen2.5-coder:7b & node test/mock-ollama.mjs 21435 qwen3-coder:30b qwen2.5-coder:14b &
mkdir -p $T/c1 $T/c2
# Paired on the one TLS port. No UDP. The fixture is 64 hex so the peer port opens. It is not sent to the peer.
KEY=$(printf 'a%.0s' $(seq 1 64))
echo "{\"apiKey\":\"$KEY\",\"peer\":{\"enabled\":true,\"remoteJobs\":true,\"port\":28767},\"peers\":{\"allow\":[\"https://127.0.0.1:28768\"]},\"dsh\":{\"bin\":\"fake-dsh\"},\"router\":{\"marginGB\":0,\"kvGB\":0},\"plan\":{\"delaySec\":3},\"catalog\":{\"enabled\":true}}" > $T/c1/config.json
echo "{\"apiKey\":\"$KEY\",\"peer\":{\"enabled\":true,\"remoteJobs\":true,\"port\":28768},\"peers\":{\"allow\":[\"https://127.0.0.1:28767\"]},\"dsh\":{\"bin\":\"fake-dsh\"},\"router\":{\"marginGB\":0,\"kvGB\":0},\"plan\":{\"delaySec\":3},\"catalog\":{\"enabled\":false}}" > $T/c2/config.json
echo '{"models":[{"name":"qwen3-coder","tags":["code","tools"],"sizes":[["60b",60,0.1]]}]}' > $T/c1/catalog.json
mkdir -p $T/d1; echo "{\"fetchedAt\":$(date +%s)000,\"models\":[]}" > $T/d1/catalog-online.json
mkdir -p $T/r1/aime $T/r2/aime
env AIME_CATALOG_ONLINE=1 AIME_NODE_NAME=laptop AIME_PORT=28765 AIME_OLLAMA_URL=http://127.0.0.1:21434/v1 AIME_CONFIG_DIR=$T/c1 AIME_DATA_DIR=$T/d1 HOME=$T/h1 XDG_RUNTIME_DIR=$T/r1 PATH=$PWD/test:$PATH node src/server.mjs > $T/n1.log 2>&1 &
env AIME_NODE_NAME=rig AIME_PORT=28766 AIME_OLLAMA_URL=http://127.0.0.1:21435/v1 AIME_CONFIG_DIR=$T/c2 AIME_DATA_DIR=$T/d2 HOME=$T/h2 XDG_RUNTIME_DIR=$T/r2 PATH=$PWD/test:$PATH node src/server.mjs > $T/n2.log 2>&1 &
sleep 8
pass(){ echo "PASS $1"; }; fail(){ echo "FAIL $1"; cat $T/n1.log $T/n2.log; exit 1; }
A=http://127.0.0.1:28765; B=http://127.0.0.1:28766
TA=$(tr -d '\n' < $T/r1/aime/api-token); TB=$(tr -d '\n' < $T/r2/aime/api-token)
curl(){ command curl -H "Authorization: Bearer $TA" "$@"; }
for i in 1 2 3 4 5 6 7 8; do curl -sf $A/api/status | grep -q '"name":"rig"' && break; sleep 2; done
curl -s $A/api/status | grep -q '"name":"rig"' && pass "laptop paired with rig on the peer port" || fail pairing
curl -s $A/v1/models | grep -q 'peer:rig/qwen3-coder:30b' && pass "rig's models listed on laptop /v1/models" || fail models
curl -s $A/v1/chat/completions -d '{"model":"ollama/gpt-oss:20b","messages":[{"role":"user","content":"hi"}]}' | grep -q 'mock@21434 answered as gpt-oss:20b' && pass "local model proxy" || fail local
curl -s $A/v1/chat/completions -d '{"model":"peer:rig/qwen3-coder:30b","stream":true,"messages":[{"role":"user","content":"hi"}]}' | grep -q 'mock@21435 answered as qwen3-coder:30b' && pass "streamed chat through peer rig's GPU model" || fail peerchat
curl -s $A/api/projects -d '{"name":"site-clone","model":{"provider":"peer:rig","model":"qwen3-coder:30b"}}' >/dev/null
grep -q 'qwen3-coder:30b' $T/h1/AIME-Projects/site-clone/.aime/project.json && pass "per-project model saved in .aime/project.json" || fail project
R=$(curl -s --max-time 60 $A/v1/chat/completions -d '{"model":"aime-agent/site-clone","messages":[{"role":"user","content":"build it"}]}')
if echo "$R" | grep -q 'Waiting for you'; then
  R=$(curl -s --max-time 60 $A/v1/chat/completions -d '{"model":"aime-agent/site-clone","messages":[{"role":"user","content":"go"}]}')
fi
echo "$R" | grep -q 'build it' && pass "Open WebUI agent model ran dsh job" || { curl -s $A/api/jobs | head -c 300; J0=$(curl -s $A/api/jobs | sed "s/.*\"id\":\"\([^\"]*\)\".*/\1/"); curl -s $A/api/jobs/$J0; fail agent; }
grep -q 'baseURL: http://127.0.0.1:28765/llm/site-clone/peer%3Arig/v1' $T/h1/AIME-Projects/site-clone/.aime/dsh.patch.yml && pass "dsh patch points at peer endpoint" || fail patch
J=$(curl -s $A/api/jobs -d '{"project":"handoff","task":"make hello.py","runOn":"rig"}' | sed 's/.*"id":"\([^"]*\)".*/\1/'); sleep 9
curl -s $A/api/jobs/$J | grep -q '"status":"done"' && curl -s $A/api/jobs/$J | grep -q 'h2/AIME-Projects/handoff' && pass "job handed off to rig and ran in rig's workspace" || fail "handoff $(curl -s $A/api/jobs/$J)"
curl -s $A/api/route -d '{"task":"hello, what can you do?"}' | grep -q '"type":"chat"' && curl -s $A/api/route -d '{"task":"fix the bug in main.py"}' | grep -q '"type":"code"' && pass "auto router classifies and picks (incl. peer models)" || fail route
curl -s $A/v1/models | grep -q 'aime-agent/auto' && pass "aime-agent/auto exposed" || fail auto
# ---- plan / suggestions / consent / STOP / exclude (streaming /v1) ----
ask(){ curl -sN -m 60 $A/v1/chat/completions -d "{\"model\":\"aime-agent/auto\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"$1\"}]}"; }
S1=$(ask "fix the bug in main.py")
echo "$S1" | grep -q 'Model plan' && echo "$S1" | grep -q 'qwen3-coder:60b' && echo "$S1" | grep -q 'would download' && echo "$S1" | grep -q 'Installed models I will use' && pass "plan lists suggested downloads first, then installed models" || fail "plan: $S1"
echo "$S1" | awk '/Suggested downloads/{a=NR} /Installed models I will use/{b=NR} END{exit !(a&&b&&a<b)}' && pass "suggestions are listed before installed models" || fail order
echo "$S1" | grep -q 'Waiting for you' && echo "$S1" | tail -3 | grep -q 'DONE' && ! echo "$S1" | grep -q 'Downloading' && pass "paused for consent, nothing downloaded, stream ended with [DONE]" || fail consent
S2=$(ask "download 1")
echo "$S2" | grep -q 'Downloading' && echo "$S2" | grep -q 'installed' && echo "$S2" | grep -q 'Starting the job' && pass "download only after the user's go-ahead, then job starts" || fail "download: $S2"
ask "add tests to main.py" > $T/s3.txt & P=$!; sleep 1.5
S4=$(ask "STOP"); wait $P
echo "$S4" | grep -q 'Stopped job' && tail -3 $T/s3.txt | grep -q DONE && pass "STOP cancels the waiting job and the first stream already ended" || fail "stop: $S4 / $(cat $T/s3.txt)"
ask "add tests to main.py" > $T/s5.txt & P=$!; sleep 1.5
S6=$(ask "exclude gpt-oss"); wait $P
echo "$S6" | grep -q 'Excluded for this job: gpt-oss' && ! echo "$S6" | sed -n '/Installed models I will use/,$p' | head -4 | grep -q 'gpt-oss:20b' && pass "exclude <model> re-plans the pending job without it" || fail "exclude: $S6"
# ---- root requests: filed, listed, never executed by the daemon ----
curl -s $A/api/root-requests -d '{"job":"x","tool":"sudo","argv":["touch","/tmp/aime-should-not-exist"]}' | grep -q '"ok":true' && curl -s $A/api/root-requests | grep -q 'sudo touch /tmp/aime-should-not-exist' && [ ! -e /tmp/aime-should-not-exist ] && pass "root request is only recorded for the user to approve (daemon runs nothing)" || fail rootreq
RID=$(curl -s $A/api/root-requests | sed 's/.*"id":"\([^"]*\)".*/\1/'); curl -s $A/api/root-requests/$RID/result -d '{"status":"denied"}' | grep -q '"status":"denied"' && [ -z "$(curl -s $A/api/root-requests | tr -d '[] \n')" ] && pass "denied request leaves the pending list" || fail rootdeny
curl -s $A/api/deps/install -d '{"consent":true,"step":{"cmd":"sudo touch /tmp/aime-should-not-exist"}}' | grep -q 'unknown step' && pass "installer API only accepts planned steps" || fail depsstep
echo ALL PASSED
