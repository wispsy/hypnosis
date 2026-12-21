#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 1 ]] || { echo "Run as root with the verified staging directory." >&2; exit 2; }
stage=$(realpath -- "$1")
root=/srv/wispsy/training
target="$root/runtime/session-04"
cd "$stage"
sha256sum --quiet -c deployment.sha256
if systemctl is-active --quiet wispsy-hero@session-03.service || systemctl is-active --quiet wispsy-hero@qualification.service; then
    echo "A previous training service is running." >&2
    exit 1
fi
[[ ! -e "$root/state/session-04/session.json" ]]
[[ "$(stat -c %U:%G "$root/runtime")" == root:wispsy-training ]]
install -d -o root -g wispsy-training -m 0750 "$target"
install -T -o root -g wispsy-training -m 0640 launch.py "$target/launch.py"
install -T -o root -g wispsy-training -m 0640 controller.py "$target/controller.py"
runuser -u wispsy-training -- "$root/runtime/venv/bin/python" -I -B -u "$target/launch.py" "$root" --preflight
install -D -m 0644 continue.conf /etc/systemd/system/wispsy-hero@session-04.service.d/continue.conf
systemd-analyze verify wispsy-hero@session-04.service
systemctl daemon-reload
systemctl enable wispsy-hero@session-04.service
systemctl start --no-block wispsy-hero@session-04.service
echo "HERO-SESSION-04 is queued in systemd."
