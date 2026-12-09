#!/usr/bin/env bash
# Renders the NZTA architecture diagrams to PNG.
#   HTML sources (architecture.html, personas.html, lifecycle.html) -> PNG via headless Chrome
#   Mermaid sources (diagrams/*.mmd) -> PNG via mermaid-cli, using the local Chrome
# Usage: scripts/render-architecture.sh [html|mermaid]   (default: both)
set -euo pipefail
cd "$(dirname "$0")/.."

CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
what="${1:-all}"

# name:width:height (canvas size; width +16 so the page renders at scale 1)
html_targets=(
  "architecture:1656:1290"
  "personas:1656:940"
  "lifecycle:1656:1050"
)

if [[ "$what" == all || "$what" == html ]]; then
  for t in "${html_targets[@]}"; do
    IFS=: read -r name w h <<<"$t"
    "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
      --virtual-time-budget=4000 --window-size="${w},${h}" \
      --screenshot="$PWD/${name}.png" "file://$PWD/${name}.html" >/dev/null 2>&1
    echo "rendered ${name}.png"
  done
fi

if [[ "$what" == all || "$what" == mermaid ]]; then
  cfg="$(mktemp -t pp).json"
  printf '{"executablePath":"%s","args":["--no-sandbox"]}' "$CHROME" >"$cfg"
  for f in diagrams/*.mmd; do
    PUPPETEER_SKIP_DOWNLOAD=1 npx -y @mermaid-js/mermaid-cli@11 -p "$cfg" \
      -i "$f" -o "${f%.mmd}.png" -b white -w 1800 -s 2 >/dev/null
    echo "rendered ${f%.mmd}.png"
  done
  rm -f "$cfg"
fi
