#!/usr/bin/env bash
# 端到端 smoke：走 Java 网关（:8080）→ Python AI（:9090）
set -euo pipefail

BASE="${BASE:-http://localhost:8080}"
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

cat > "$TMPDIR/faq.json" <<'EOF'
{"session_id":"s1","question":"我的积分怎么查询"}
EOF

cat > "$TMPDIR/flow.json" <<'EOF'
{"session_id":"s1","question":"帮我开通日本漫游，号码 13800001111"}
EOF

cat > "$TMPDIR/unknown.json" <<'EOF'
{"session_id":"s1","question":"。"}
EOF

echo "=== Gateway 首页 ==="
curl -s -o /dev/null -w "HTTP %{http_code}\n" "$BASE/"

echo
echo "=== FAQ 路径（经 Java）==="
curl -s -X POST "$BASE/api/chat" -H 'Content-Type: application/json; charset=utf-8' --data-binary "@$TMPDIR/faq.json"; echo

echo
echo "=== flow 路径（开通漫游，经 Java）==="
curl -s -X POST "$BASE/api/chat" -H 'Content-Type: application/json; charset=utf-8' --data-binary "@$TMPDIR/flow.json"; echo

echo
echo "=== unknown 路径（经 Java）==="
curl -s -X POST "$BASE/api/chat" -H 'Content-Type: application/json; charset=utf-8' --data-binary "@$TMPDIR/unknown.json"; echo

echo
echo "=== SSE 流式（GET，URL 参数；前 10 行）==="
# 控制器是 @GetMapping("/api/chat/stream") -> 用查询参数
Q="我的积分怎么查询"
curl -sN -G "$BASE/api/chat/stream" --data-urlencode "session_id=s1" --data-urlencode "question=$Q" \
  -m 10 2>/dev/null | head -10 || true
echo
echo "--- done ---"
