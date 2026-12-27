#!/bin/bash
# Local harness (no Forgejo): bare repo + the hook, pusher identity faked via GITEA_PUSHER_NAME.
set -u
export PUSH_SCOPE_OWNER=owner
H="$(cd "$(dirname "$0")/.." && pwd)"   # folder holding the hook and the example map
T=$(mktemp -d /tmp/pushscope.XXXXXX)
cd "$T" || exit 1
git init -q --bare srv.git
mkdir -p srv.git/hooks/pre-receive.d
cp $H/push-scope srv.git/hooks/pre-receive.d/
cp $H/push-scope.example.map srv.git/hooks/push-scope.map
sed -i 's/\r$//' srv.git/hooks/pre-receive.d/push-scope srv.git/hooks/push-scope.map
chmod +x srv.git/hooks/pre-receive.d/push-scope; chmod 644 srv.git/hooks/push-scope.map
# dispatcher stand-in (same shape as Forgejo's): read stdin once, feed each add-on
cat > srv.git/hooks/pre-receive <<'EOF'
#!/usr/bin/env bash
data=$(cat); ec=0
for h in ${GIT_DIR:-$(dirname $0)/..}/hooks/pre-receive.d/*; do
  test -x "$h" && test -f "$h" || continue
  echo "$data" | "$h"; r=$?; [ $r -eq 0 ] || ec=$r
done
exit $ec
EOF
chmod +x srv.git/hooks/pre-receive

git init -q -b main w && cd w
git config user.name t; git config user.email t@x
mk() { # mk <author-email> <committer-email> <msg>
  f="f$RANDOM$RANDOM.txt"; echo "$3" > "$f"; git add "$f"
  GIT_AUTHOR_EMAIL=$1 GIT_AUTHOR_NAME=a GIT_COMMITTER_EMAIL=$2 GIT_COMMITTER_NAME=c git commit -q -m "$3"
}
git remote add origin ../srv.git
pass=0; fail=0
expect() { # expect <label> <want:0|1> <pusher> [push args...]
  label=$1; want=$2; who=$3; shift 3
  out=$(GITEA_PUSHER_NAME=$who git push -q "$@" 2>&1); rc=$?
  got=0; [ $rc -ne 0 ] && got=1
  if [ $got -eq $want ]; then echo "PASS  $label"; pass=$((pass+1)); else echo "FAIL  $label (rc=$rc)"; echo "$out" | sed 's/^/      /'; fail=$((fail+1)); fi
  last="$out"
}
W=agent-a@example.com; C=agent-b@example.com; B=backup@example.com

mk $W $W "agent-a own"
expect "1 own commit passes (agent-a)"                 0 agent-a origin main
mk $C $C "agent-b own"
expect "2 foreign commit REJECTED (agent-a pushes agent-b's)" 1 agent-a origin main
echo "$last" | sed 's/^/      /' | head -6
expect "3 same commit passes for agent-b"                0 agent-b origin main
mk $C $W "agent-b authored, committer rewritten to agent-a"
expect "4 committer-rewritten trap REJECTED for agent-a (rebase trap)" 1 agent-a origin main
expect "5 ...and passes for agent-b (author is what counts)" 0 agent-b origin main
mk $W $W "w2"; mk $C $C "c2"
expect "6 mixed batch REJECTED for agent-a"            1 agent-a origin main
expect "7 mixed batch REJECTED for agent-b"              1 agent-b origin main
expect "8 operator may push the mixed batch (bypass)"   0 owner origin main
mk $B $B "snap"
expect "9 unknown account REJECTED"                     1 stranger origin main
expect "10 empty pusher identity REJECTED (fail closed)" 1 "" origin main
expect "11 backup pushes backup's commit"               0 backup origin main
# merge commit: branch of agent-b commits merged by agent-b; then pushed by agent-b
git checkout -q -b side; mk $C $C "side c"; git checkout -q main; mk $C $C "main c"
GIT_AUTHOR_EMAIL=$C GIT_COMMITTER_EMAIL=$C git merge -q --no-ff side -m "merge side" 2>/dev/null
expect "12 merge commit + its branch pass for agent-b"   0 agent-b origin main
# new branch: only new commits judged, not history already on the server
git checkout -q -b feat; mk $W $W "feat w"
expect "13 new branch with one own commit (agent-a)"   0 agent-a origin feat
git checkout -q main; git checkout -q -b feat2; mk $C $C "feat2 c"
expect "14 new branch carrying foreign commit REJECTED" 1 agent-a origin feat2
# branch deletion
expect "15 branch deletion carries no commits"          0 agent-a origin --delete feat
# force push (rewrite): new tip commit authored by someone else
git checkout -q main; git reset -q --hard HEAD~1; mk $W $W "rewritten tip"
expect "16 force push of foreign tip REJECTED for agent-b" 1 agent-b -f origin main
expect "17 force push of own tip passes for agent-a"   0 agent-a -f origin main
# team case: a colleague shares a branch, another account merges it and pushes
git checkout -q main; git checkout -q -b share; mk $C $C "shared by b"
GITEA_PUSHER_NAME=agent-b git push -q origin share 2>/dev/null
git checkout -q main; mk $W $W "a work"
GIT_AUTHOR_EMAIL=$W GIT_COMMITTER_EMAIL=$W git merge -q --no-ff share -m "merge shared branch" 2>/dev/null
expect "18 merging a colleague's already-shared branch passes" 0 agent-a origin main
# map missing -> fail closed
mv ../srv.git/hooks/push-scope.map ../srv.git/hooks/push-scope.map.off
mk $W $W "w3"
expect "19 missing map file REJECTS (fail closed)"      1 agent-a origin main
expect "20 missing map: the OPERATOR is still let through (no denial of self)" 0 Owner origin main
mk $B $B "w4"
expect "21 missing map: a service account is still refused (fail closed)" 1 backup origin main
echo; echo "result: $pass passed, $fail failed"; echo "tmp: $T"
rm -rf "$T"
[ $fail -eq 0 ]
