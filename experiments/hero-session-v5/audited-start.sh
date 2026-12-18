#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 1 ]]
stage=$(realpath -- "$1")
root=/srv/wispsy/training
target="$root/runtime/session-05"
unit=wispsy-hero@session-05.service
cd "$stage"
sha256sum --quiet -c deployment.sha256
exec 9>/run/lock/wispsy-hero-session-05.lock
flock -n 9
for candidate in qualification session-03 session-04 session-05; do
    if systemctl is-active --quiet "wispsy-hero@$candidate.service"; then
        echo "A training service is already active." >&2
        exit 1
    fi
done
[[ ! -e "$root/state/session-05/session.json" ]]
[[ ! -e /etc/systemd/system/wispsy-hero@session-05.service.d/continue.conf ]]
[[ "$(stat -c %U:%G "$root/runtime")" == root:wispsy-training ]]
[[ "$(cat /sys/fs/cgroup/wispsy.slice/cpu.weight)" == 10 ]]
[[ "$(cat /sys/fs/cgroup/wispsy.slice/io.weight)" == 'default 10' ]]
systemctl is-active --quiet wispsy-ubuntu-pilot.service
systemctl is-active --quiet libvirtd.service
[[ "$(virsh -c qemu:///system domstate win2k25)" == running ]]

install -d -o root -g wispsy-training -m 0750 "$target"
for name in audit.py launch.py; do
    install -T -o root -g wispsy-training -m 0640 "$name" "$target/$name"
done
install -T -o root -g wispsy-training -m 0640 "$root/runtime/session-04/launch.py" "$target/convergence.py"
install -T -o root -g wispsy-training -m 0640 "$root/runtime/session-04/controller.py" "$target/controller.py"
report=$(mktemp /tmp/wispsy-hero04-aggregate.XXXXXX.json)
echo "Reopening both prior and final trajectories, staged backups and fixed curves."
runuser -u wispsy-training -- "$root/runtime/venv/bin/python" -I -B -u "$target/audit.py" > "$report"
chmod 0644 "$report"
printf 'Sanitized audit report %s\n' "$report"
runuser -u wispsy-training -- "$root/runtime/venv/bin/python" -I -B -u "$target/launch.py" "$root" --preflight
install -D -m 0644 continue.conf /etc/systemd/system/wispsy-hero@session-05.service.d/continue.conf
systemd-analyze verify "$unit"
systemctl daemon-reload
systemctl enable "$unit"
systemctl start --no-block "$unit"
echo "HERO-SESSION-05 is queued in systemd."
