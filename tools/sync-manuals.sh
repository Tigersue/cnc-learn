#!/usr/bin/env bash
# 将私有仓库 cnc-manuals-private 中的 manual-excerpt.pdf 软链接到 .agents/skills/*/assets/
# 公开仓库从不包含 PDF；任何步骤失败都只告警，不中断（exit 0）。
set -u
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PRIVATE_NAME="cnc-manuals-private"
PRIVATE_URL="${TORNOS_MANUALS_URL:-https://github.com/Tigersue/${PRIVATE_NAME}.git}"

find_manuals() {
  local c
  for c in "${TORNOS_MANUALS_DIR:-}" "$REPO_ROOT/../$PRIVATE_NAME" "$HOME/Documents/$PRIVATE_NAME" "$HOME/$PRIVATE_NAME" "/home/antigravity/$PRIVATE_NAME" "$REPO_ROOT/.manuals/$PRIVATE_NAME"; do
    if [ -n "$c" ] && [ -d "$c/skills" ]; then (cd "$c" && pwd); return 0; fi
  done
  c=$(find "$HOME" /workspace /workspaces /home/antigravity -maxdepth 3 -type d -name "$PRIVATE_NAME" 2>/dev/null | head -n1)
  if [ -n "$c" ] && [ -d "$c/skills" ]; then echo "$c"; return 0; fi
  return 1
}

MANUALS="$(find_manuals || true)"
if [ -z "$MANUALS" ] && [ "${TORNOS_MANUALS_NO_CLONE:-0}" != "1" ]; then
  mkdir -p "$REPO_ROOT/.manuals"
  if GIT_TERMINAL_PROMPT=0 git clone --depth 1 -q "$PRIVATE_URL" "$REPO_ROOT/.manuals/$PRIVATE_NAME" 2>/dev/null; then
    MANUALS="$REPO_ROOT/.manuals/$PRIVATE_NAME"
  fi
fi
if [ -z "$MANUALS" ]; then
  echo "[sync-manuals] 未找到私有手册仓库 $PRIVATE_NAME（未关联或无权限）；仅可用文字层，render 不可用。"
  exit 0
fi

linked=0; skipped=0
for skill in "$REPO_ROOT"/.agents/skills/*/; do
  name="$(basename "$skill")"
  src="$MANUALS/skills/$name/manual-excerpt.pdf"
  dst="${skill}assets/manual-excerpt.pdf"
  [ -f "$src" ] || continue
  mkdir -p "${skill}assets"
  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$src" ]; then linked=$((linked+1)); continue; fi
  if [ -f "$dst" ] && [ ! -L "$dst" ] && ! cmp -s "$src" "$dst"; then
    echo "[sync-manuals] 跳过 $name：本地 PDF 与私有仓库不一致"; skipped=$((skipped+1)); continue
  fi
  ln -sfn "$src" "$dst" && linked=$((linked+1))
done
echo "[sync-manuals] 来源: $MANUALS ；已链接 $linked 个，跳过 $skipped 个"

if [ "$(uname)" != "Darwin" ] && ! python3 -c "import fitz" 2>/dev/null && ! python3 -c "import pypdfium2" 2>/dev/null && ! command -v pdftoppm >/dev/null 2>&1; then
  python3 -m pip install -q --user pymupdf 2>/dev/null || python3 -m pip install -q --break-system-packages pymupdf 2>/dev/null || echo "[sync-manuals] 未能安装 pymupdf，render 可能不可用"
fi
exit 0
