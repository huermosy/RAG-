#!/usr/bin/env bash
# 端到端 smoke：直接打 Python 服务 :9090（绕过 Java，便于无 Java 时验证）
# Windows Git Bash 下，curl 单引号会被 mintty 改字符编码，因此用 --data-binary @文件 方式。
set -euo pipefail

BASE="${BASE:-http://localhost:9090}"
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

# 写入 UTF-8 JSON 文件（here-doc 保证字节原样）
cat > "$TMPDIR/faq.json" <<'EOF'
{"session_id":"s1","question":"我的积分怎么查询"}
EOF

cat > "$TMPDIR/flow.json" <<'EOF'
{"session_id":"s1","question":"帮我开通日本漫游，号码 13800001111"}
EOF

cat > "$TMPDIR/unknown.json" <<'EOF'
{"session_id":"s1","question":"。"}
EOF

echo "=== Health ==="
curl -s "$BASE/healthz"; echo

echo
echo "=== FAQ 路径 ==="
curl -s -X POST "$BASE/ai/chat" \
  -H 'Content-Type: application/json; charset=utf-8' \
  --data-binary "@$TMPDIR/faq.json"
echo

echo
echo "=== flow 路径（开通漫游）==="
curl -s -X POST "$BASE/ai/chat" \
  -H 'Content-Type: application/json; charset=utf-8' \
  --data-binary "@$TMPDIR/flow.json"
echo

echo
echo "=== unknown 路径 ==="
curl -s -X POST "$BASE/ai/chat" \
  -H 'Content-Type: application/json; charset=utf-8' \
  --data-binary "@$TMPDIR/unknown.json"
echo
