#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG_FILE="${DEPLOY_CONFIG:-$PROJECT_ROOT/.deploy.env}"

MODE="dry-run"
RUN_TESTS=1
INSTALL_DEPS=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
Usage:
  ./scripts/deploy_namecheap.sh --dry-run
  ./scripts/deploy_namecheap.sh --deploy

Options:
  --dry-run       Test and show what would be uploaded (default).
  --deploy        Upload, restart both Passenger apps, and run health checks.
  --install-deps  Reinstall requirements.txt in both Python environments.
  --skip-tests    Skip the local unit and smoke tests.
  --yes           Skip the typed production confirmation.
  -h, --help      Show this help.

Configuration is loaded from .deploy.env by default. Copy
.deploy.env.example to .deploy.env and set NAMECHEAP_HOST first.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      MODE="dry-run"
      ;;
    --deploy)
      MODE="deploy"
      ;;
    --install-deps)
      INSTALL_DEPS=1
      ;;
    --skip-tests)
      RUN_TESTS=0
      ;;
    --yes)
      ASSUME_YES=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if [[ -f "$CONFIG_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$CONFIG_FILE"
fi

NAMECHEAP_HOST="${NAMECHEAP_HOST:-}"
NAMECHEAP_USER="${NAMECHEAP_USER:-papesbdy}"
NAMECHEAP_SSH_PORT="${NAMECHEAP_SSH_PORT:-21098}"
NAMECHEAP_SSH_KEY="${NAMECHEAP_SSH_KEY:-}"
QB_APP_ROOT="${QB_APP_ROOT:-qbapp-live}"
QB_DOMAIN="${QB_DOMAIN:-qb.papercuts.school}"
QB_HEALTH_URL="${QB_HEALTH_URL:-https://qb.papercuts.school/bank/CSAS}"
REVIEW_APP_ROOT="${REVIEW_APP_ROOT:-reviewapp}"
REVIEW_DOMAIN="${REVIEW_DOMAIN:-review.papercuts.school}"
REVIEW_HEALTH_URL="${REVIEW_HEALTH_URL:-https://review.papercuts.school/practice/CSAS}"

if [[ -z "$NAMECHEAP_HOST" || "$NAMECHEAP_HOST" == "server000.web-hosting.com" ]]; then
  echo "NAMECHEAP_HOST is not configured." >&2
  echo "Copy .deploy.env.example to .deploy.env and enter your Namecheap server hostname." >&2
  exit 2
fi

if [[ ! "$NAMECHEAP_HOST" =~ ^[A-Za-z0-9.-]+$ ]]; then
  echo "NAMECHEAP_HOST contains unsupported characters." >&2
  exit 2
fi
if [[ ! "$NAMECHEAP_USER" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "NAMECHEAP_USER contains unsupported characters." >&2
  exit 2
fi
if [[ ! "$NAMECHEAP_SSH_PORT" =~ ^[0-9]+$ ]]; then
  echo "NAMECHEAP_SSH_PORT must be numeric." >&2
  exit 2
fi
if [[ "$NAMECHEAP_SSH_KEY" == "~/"* ]]; then
  NAMECHEAP_SSH_KEY="$HOME/${NAMECHEAP_SSH_KEY#"~/"}"
fi
if [[ -n "$NAMECHEAP_SSH_KEY" && ! -f "$NAMECHEAP_SSH_KEY" ]]; then
  echo "NAMECHEAP_SSH_KEY does not exist: $NAMECHEAP_SSH_KEY" >&2
  exit 2
fi
for value in "$QB_APP_ROOT" "$REVIEW_APP_ROOT" "$QB_DOMAIN" "$REVIEW_DOMAIN"; do
  if [[ ! "$value" =~ ^[A-Za-z0-9._/-]+$ ]]; then
    echo "Deployment configuration contains unsupported characters: $value" >&2
    exit 2
  fi
done

for command_name in rsync ssh curl; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "Required command is unavailable: $command_name" >&2
    exit 2
  fi
done

PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
if [[ $RUN_TESTS -eq 1 && ! -x "$PYTHON_BIN" ]]; then
  echo "Local Python environment not found at $PYTHON_BIN" >&2
  exit 2
fi

if [[ $RUN_TESTS -eq 1 ]]; then
  echo "Running local regression tests..."
  "$PYTHON_BIN" -m unittest discover -s "$PROJECT_ROOT/tests"
  "$PYTHON_BIN" "$PROJECT_ROOT/scripts/smoke_test_apps.py"
fi

if [[ "$MODE" == "deploy" && $ASSUME_YES -ne 1 ]]; then
  echo
  echo "This will update both production applications:"
  echo "  $QB_DOMAIN ($QB_APP_ROOT)"
  echo "  $REVIEW_DOMAIN ($REVIEW_APP_ROOT)"
  read -r -p "Type DEPLOY to continue: " confirmation
  if [[ "$confirmation" != "DEPLOY" ]]; then
    echo "Deployment cancelled."
    exit 1
  fi
fi

SSH_TARGET="$NAMECHEAP_USER@$NAMECHEAP_HOST"
SSH_CONTROL_PATH="/tmp/papercuts-deploy-%C"
SSH_OPTIONS=(
  -p "$NAMECHEAP_SSH_PORT"
  -o ControlMaster=auto
  -o ControlPersist=120
  -o "ControlPath=$SSH_CONTROL_PATH"
)
RSYNC_SHELL="ssh -p $NAMECHEAP_SSH_PORT -o ControlMaster=auto -o ControlPersist=120 -o ControlPath=$SSH_CONTROL_PATH"
if [[ -n "$NAMECHEAP_SSH_KEY" ]]; then
  SSH_OPTIONS+=(-i "$NAMECHEAP_SSH_KEY" -o IdentitiesOnly=yes)
  printf -v SSH_KEY_ESCAPED '%q' "$NAMECHEAP_SSH_KEY"
  RSYNC_SHELL+=" -i $SSH_KEY_ESCAPED -o IdentitiesOnly=yes"
fi
REMOTE_HOME="/home/$NAMECHEAP_USER"
TIMESTAMP="$(date -u +%Y%m%d-%H%M%S)"
BACKUP_ROOT="$REMOTE_HOME/deploy-backups/$TIMESTAMP"

sync_app() {
  local label="$1"
  local app_root="$2"
  shift 2

  local options=(
    -rlz
    --checksum
    --itemize-changes
    --exclude-from="$PROJECT_ROOT/.deployignore"
    --exclude=/passenger_wsgi.py
    -e "$RSYNC_SHELL"
  )

  if [[ "$MODE" == "dry-run" ]]; then
    options+=(--dry-run)
  else
    options+=(--backup "--backup-dir=$BACKUP_ROOT/$label")
  fi

  echo
  if [[ "$MODE" == "dry-run" ]]; then
    echo "Previewing $label changes..."
  else
    echo "Deploying $label..."
  fi

  rsync "${options[@]}" "$@" "$PROJECT_ROOT/" "$SSH_TARGET:$REMOTE_HOME/$app_root/"
}

if [[ "$MODE" == "deploy" ]]; then
  ssh "${SSH_OPTIONS[@]}" "$SSH_TARGET" \
    "mkdir -p '$BACKUP_ROOT/question_bank' '$BACKUP_ROOT/student_practice'"
fi

sync_app "question_bank" "$QB_APP_ROOT"
sync_app "student_practice" "$REVIEW_APP_ROOT"

if [[ "$MODE" == "dry-run" ]]; then
  echo
  echo "Dry run complete. Review the file list above."
  echo "Run ./scripts/deploy_namecheap.sh --deploy when it looks correct."
  exit 0
fi

if [[ $INSTALL_DEPS -eq 1 ]]; then
  echo
  echo "Installing Python dependencies..."
  ssh "${SSH_OPTIONS[@]}" "$SSH_TARGET" \
    "cloudlinux-selector install-modules --json --interpreter python --domain '$QB_DOMAIN' --app-root '$QB_APP_ROOT' --requirements-file requirements.txt"
  ssh "${SSH_OPTIONS[@]}" "$SSH_TARGET" \
    "cloudlinux-selector install-modules --json --interpreter python --domain '$REVIEW_DOMAIN' --app-root '$REVIEW_APP_ROOT' --requirements-file requirements.txt"
fi

echo
echo "Restarting Passenger applications..."
ssh "${SSH_OPTIONS[@]}" "$SSH_TARGET" \
  "cloudlinux-selector restart --json --interpreter python --domain '$QB_DOMAIN' --app-root '$QB_APP_ROOT'"
ssh "${SSH_OPTIONS[@]}" "$SSH_TARGET" \
  "cloudlinux-selector restart --json --interpreter python --domain '$REVIEW_DOMAIN' --app-root '$REVIEW_APP_ROOT'"

echo
echo "Checking live routes..."
curl --fail --silent --show-error --location --max-time 30 --output /dev/null "$QB_HEALTH_URL"
echo "OK  $QB_HEALTH_URL"
curl --fail --silent --show-error --location --max-time 30 --output /dev/null "$REVIEW_HEALTH_URL"
echo "OK  $REVIEW_HEALTH_URL"

echo
echo "Deployment complete. Overwritten files were backed up under:"
echo "  $BACKUP_ROOT"
