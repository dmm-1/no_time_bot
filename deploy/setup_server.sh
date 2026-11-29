#!/usr/bin/env bash
# Role: one-shot setup of the registration watcher on a fresh Debian 12 server.
# Usage (as root, after cloning the repository to /opt/registration-watcher):
#   bash /opt/registration-watcher/deploy/setup_server.sh
# The script never asks for, stores or prints any secret.

set -euo pipefail

readonly SERVICE_NAME="registration-watcher"
readonly SERVICE_USER="registration-watcher"
readonly APPLICATION_DIRECTORY="/opt/${SERVICE_NAME}"
readonly STATE_DIRECTORY="/var/lib/${SERVICE_NAME}"
readonly BROWSERS_DIRECTORY="${APPLICATION_DIRECTORY}/browsers"
readonly VIRTUAL_ENVIRONMENT_DIRECTORY="${APPLICATION_DIRECTORY}/.venv"
readonly ENVIRONMENT_FILE="/etc/${SERVICE_NAME}.env"
readonly UNIT_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
readonly SWAP_FILE="/swapfile"
readonly SWAP_SIZE_MEGABYTES=1024
readonly LOW_MEMORY_THRESHOLD_MEGABYTES=1500

log_step() {
  echo "==> $1"
}

ensure_running_as_root() {
  if [[ "$(id -u)" -ne 0 ]]; then
    echo "This script must run as root (use: sudo -i)." >&2
    exit 1
  fi
}

ensure_application_is_present() {
  if [[ ! -f "${APPLICATION_DIRECTORY}/requirements.txt" ]]; then
    echo "Clone the repository to ${APPLICATION_DIRECTORY} first." >&2
    exit 1
  fi
}

install_system_packages() {
  log_step "Installing system packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y python3 python3-venv python3-pip git unattended-upgrades
  # Security updates are applied automatically (the service restarts at boot).
  dpkg-reconfigure -f noninteractive unattended-upgrades
}

ensure_swap_space() {
  local total_memory_megabytes
  total_memory_megabytes="$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)"
  if [[ -n "$(swapon --show --noheadings)" ]] || (( total_memory_megabytes >= LOW_MEMORY_THRESHOLD_MEGABYTES )); then
    return
  fi
  log_step "Adding ${SWAP_SIZE_MEGABYTES} MB of swap (low-memory server)"
  fallocate -l "${SWAP_SIZE_MEGABYTES}M" "${SWAP_FILE}"
  chmod 600 "${SWAP_FILE}"
  mkswap "${SWAP_FILE}"
  swapon "${SWAP_FILE}"
  echo "${SWAP_FILE} none swap sw 0 0" >> /etc/fstab
}

create_service_user() {
  if id "${SERVICE_USER}" >/dev/null 2>&1; then
    return
  fi
  log_step "Creating the unprivileged service user"
  useradd --system --home-dir "${STATE_DIRECTORY}" --no-create-home \
    --shell /usr/sbin/nologin "${SERVICE_USER}"
}

install_python_dependencies() {
  log_step "Installing Python dependencies"
  python3 -m venv "${VIRTUAL_ENVIRONMENT_DIRECTORY}"
  "${VIRTUAL_ENVIRONMENT_DIRECTORY}/bin/pip" install --upgrade pip
  "${VIRTUAL_ENVIRONMENT_DIRECTORY}/bin/pip" install -r "${APPLICATION_DIRECTORY}/requirements.txt"
}

audit_dependencies() {
  log_step "Checking dependencies for known vulnerabilities"
  "${VIRTUAL_ENVIRONMENT_DIRECTORY}/bin/pip" install pip-audit
  # A finding is shown but does not stop the setup: read the report before going live.
  "${VIRTUAL_ENVIRONMENT_DIRECTORY}/bin/pip-audit" -r "${APPLICATION_DIRECTORY}/requirements.txt" \
    || echo "WARNING: pip-audit reported a problem. Review it above."
}

install_browser() {
  log_step "Installing Chromium and its system libraries"
  PLAYWRIGHT_BROWSERS_PATH="${BROWSERS_DIRECTORY}" \
    "${VIRTUAL_ENVIRONMENT_DIRECTORY}/bin/python" -m playwright install --with-deps chromium
  chmod -R a+rX "${BROWSERS_DIRECTORY}"
}

install_service_unit() {
  log_step "Installing the systemd service"
  install -m 644 "${APPLICATION_DIRECTORY}/deploy/${SERVICE_NAME}.service" "${UNIT_FILE}"
  systemctl daemon-reload
}

prepare_environment_file() {
  if [[ -f "${ENVIRONMENT_FILE}" ]]; then
    return
  fi
  log_step "Creating the secret settings file (readable by root only)"
  install -m 600 -o root -g root \
    "${APPLICATION_DIRECTORY}/deploy/${SERVICE_NAME}.env.example" "${ENVIRONMENT_FILE}"
}

print_next_steps() {
  cat <<MESSAGE

Setup finished. Next steps:
  1. nano ${ENVIRONMENT_FILE}      (fill in TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
  2. systemctl enable --now ${SERVICE_NAME}
  3. journalctl -u ${SERVICE_NAME} -f      (watch the cycles; Ctrl+C leaves the view only)
MESSAGE
}

main() {
  ensure_running_as_root
  ensure_application_is_present
  install_system_packages
  ensure_swap_space
  create_service_user
  install_python_dependencies
  audit_dependencies
  install_browser
  install_service_unit
  prepare_environment_file
  print_next_steps
}

main "$@"
