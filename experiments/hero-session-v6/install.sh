#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 1 ]]
stage=$(realpath -- "$1")
root=/srv/wispsy/training
target="$root/runtime/session-06"
unit=wispsy-hero@session-06.service
dropin="/etc/systemd/system/$unit.d/continue.conf"
cd "$stage"
sha256sum --quiet -c deployment.sha256
exec 9>/run/lock/wispsy-hero-launch.lock
flock -n 9
[[ -z "$(systemctl list-units 'wispsy-hero@*.service' --state=running,activating,reloading,deactivating --no-legend --plain)" ]]
[[ ! -e "$root/state/session-06/session.json" && ! -e "$dropin" ]]
[[ "$(stat -c %U:%G "$root/runtime")" == root:wispsy-training ]]
case "$(systemctl show --property=Slice --value "$unit")" in
    wispsytraining.slice)
        [[ "$(systemctl show --property=CPUWeight --value wispsytraining.slice)" == 10 ]]
        [[ "$(systemctl show --property=IOWeight --value wispsytraining.slice)" == 10 ]]
        ;;
    wispsy-training.slice)
        [[ "$(cat /sys/fs/cgroup/wispsy.slice/cpu.weight)" == 10 ]]
        [[ "$(cat /sys/fs/cgroup/wispsy.slice/io.weight)" == 'default 10' ]]
        ;;
    *) echo "Unexpected HERO training slice." >&2; exit 1 ;;
esac
[[ "$(awk '/MemAvailable:/ { print $2 }' /proc/meminfo)" -ge 4194304 ]]
[[ "$(df -Pk "$root" | awk 'NR == 2 { print $4 }')" -ge 8388608 ]]
systemctl is-active --quiet wispsy-ubuntu-pilot.service
systemctl is-active --quiet libvirtd.service
[[ "$(virsh -c qemu:///system domstate win2k25)" == running ]]
install -d -o root -g wispsy-training -m 0750 "$target"
install -T -o root -g wispsy-training -m 0640 launch.py "$target/launch.py"
install -T -o root -g wispsy-training -m 0640 selection.json "$target/selection.json"
cd /tmp
runuser -u wispsy-training -- "$root/runtime/venv/bin/python" -I -B -u "$target/launch.py" "$root" --preflight
install -D -m 0644 "$stage/continue.conf" "$dropin"
systemd-analyze verify "$unit"
systemctl daemon-reload
systemctl enable "$unit"
systemctl start --no-block "$unit"
