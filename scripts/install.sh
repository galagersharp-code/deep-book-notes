#!/usr/bin/env bash
# Install deep-book-notes into every AI agent's skill-discovery path.
# Prefers symlinks (one source of truth, no drift); falls back to a copy.
#
# Usage:
#   bash scripts/install.sh             # install for all detected agents
#   bash scripts/install.sh --dry-run   # show what would be done
#   bash scripts/install.sh --copy      # force copy instead of symlink

set -u

SKILL_NAME="deep-book-notes"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY_RUN=0
FORCE_COPY=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --copy) FORCE_COPY=1 ;;
    --help|-h)
      echo "Usage: bash scripts/install.sh [--dry-run] [--copy]"
      echo "  --dry-run  print actions without doing them"
      echo "  --copy     copy files instead of symlinking"
      exit 0 ;;
  esac
done

# (label, target directory). Personal/global paths. Project-local paths are
# intentionally NOT touched here — clone into <project>/.agents/skills/ for that.
TARGETS=(
  "Claude Code          |$HOME/.claude/skills/$SKILL_NAME"
  "Codex/Cursor/Gemini  |$HOME/.agents/skills/$SKILL_NAME"
  "OpenAI Codex         |$HOME/.codex/skills/$SKILL_NAME"
  "Cursor               |$HOME/.cursor/skills/$SKILL_NAME"
  "Gemini CLI           |$HOME/.gemini/skills/$SKILL_NAME"
  "GitHub Copilot       |$HOME/.copilot/skills/$SKILL_NAME"
  "Windsurf             |$HOME/.codeium/windsurf/skills/$SKILL_NAME"
  "WorkBuddy            |$HOME/.workbuddy/skills/$SKILL_NAME"
  "ZCode (user)         |$HOME/.zcode/skills/$SKILL_NAME"
  "ZCode (agents)       |$HOME/.agents/skills/$SKILL_NAME"
  "TRAE (user)          |$HOME/.trae/skills/$SKILL_NAME"
  "Antigravity          |$HOME/.agents/skills/$SKILL_NAME"
)

install_one() {
  local label="$1" target="$2"
  local parent
  parent="$(dirname "$target")"
  # Never install onto the source itself (e.g. running from ~/.workbuddy/skills).
  if [ "$(cd "$target" 2>/dev/null && pwd -P)" = "$(cd "$SRC" && pwd -P)" ]; then
    [ "$DRY_RUN" -eq 1 ] && printf '  %-22s %s (source itself, skip)\n' "$label" "$target"
    echo "  $label: this IS the source, skip"
    return
  fi
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '  %-22s %s\n' "$label" "$target"
    return
  fi
  mkdir -p "$parent" || return 1
  if [ -L "$target" ] || [ -e "$target" ]; then
    if [ -L "$target" ] && [ "$(readlink "$target" | tr -d '\\')" = "$SRC" ]; then
      echo "  $label: already linked"
      return
    fi
    local bak="$target.bak.$(date +%s)"
    mv "$target" "$bak" 2>/dev/null || { echo "  $label: cannot replace $target"; return 1; }
    echo "  $label: backed up -> $bak"
  fi
  if [ "$FORCE_COPY" -eq 0 ] && ln -s "$SRC" "$target" 2>/dev/null; then
    echo "  $label: linked -> $target"
  else
    if cp -R "$SRC" "$target" 2>/dev/null; then
      echo "  $label: copied -> $target"
    else
      echo "  $label: FAILED -> $target"
      return 1
    fi
  fi
}

echo "Source: $SRC"
echo "Installing personal/global skill paths for all agents:"
for entry in "${TARGETS[@]}"; do
  install_one "${entry%%|*}" "${entry#*|}"
done
echo "Done. Restart each agent so it rediscovers skills."
echo "For project-local install, clone/copy into <project>/.agents/skills/$SKILL_NAME/"
