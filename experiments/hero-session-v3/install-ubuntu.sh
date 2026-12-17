#!/bin/bash
# Install the verified, owner-staged training payload without changing runner units.
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 1 ]] || { echo "Run as root with the verified staging directory." >&2; exit 2; }
stage=$(realpath -- "$1")
root=/srv/wispsy/training
account=wispsy-training
cd "$stage"
sha256sum --quiet -c deployment.sha256
sha256sum --quiet -c inputs.sha256
if [[ -e $root ]]; then
    if [[ ! -d $root/runtime/interpreters || -e $root/runtime/identity.json ||
          -e /etc/systemd/system/wispsy-hero@.service ||
          -n $(find "$root/state" "$root/backups" -mindepth 1 -print -quit) ]]; then
        echo "Training storage contains installed runtime or session state. Inspect it before proceeding." >&2
        exit 1
    fi
    [[ $(stat -c %U:%G:%a "$root") == root:"$account":750 ]]
fi
if ! getent passwd "$account" >/dev/null; then
    useradd --system --user-group --home-dir "$root" --shell /usr/sbin/nologin "$account"
fi
[[ $(id -Gn "$account") == "$account" ]]
install -d -m 0755 /srv/wispsy
install -d -o root -g "$account" -m 0750 "$root" "$root/runtime"
install -d -o "$account" -g "$account" -m 0700 "$root/state" "$root/backups"
cp -a inputs priors wheels inputs.sha256 "$root/"
cp -aT install-tools/python "$root/runtime/interpreters"
install -m 0640 -o root -g "$account" python-tree.sha256 "$root/runtime/"
(cd "$root/runtime/interpreters" && sha256sum --quiet -c "$root/runtime/python-tree.sha256")
install -m 0640 -o root -g "$account" requirements.lock revisions.json \
    controller.py observe.py "$root/runtime/"
install -m 0700 install-tools/uv "$root/runtime/uv"
python_path=$(find "$root/runtime/interpreters" -path '*/bin/python3.14' -type f -print -quit)
[[ -n $python_path ]]
"$root/runtime/uv" --no-cache venv --python "$python_path" "$root/runtime/venv"
"$root/runtime/uv" --no-cache pip install --python "$root/runtime/venv/bin/python" \
    --link-mode copy --offline --no-index --only-binary :all: --find-links "$root/wheels" \
    --require-hashes -r "$root/runtime/requirements.lock"
"$root/runtime/uv" --no-cache pip check --python "$root/runtime/venv/bin/python"
"$root/runtime/venv/bin/python" -I - "$root" <<'PY'
from hashlib import file_digest
from importlib.metadata import distributions
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


runtime = root / "runtime"
identity = {
    "python": sys.version.split()[0],
    "interpreter_sha256": digest(Path(sys.executable).resolve()),
    "python_tree_sha256": digest(runtime / "python-tree.sha256"),
    "controller_sha256": digest(runtime / "controller.py"),
    "inspector_sha256": digest(runtime / "observe.py"),
    "sources": json.loads((runtime / "revisions.json").read_text()),
    "packages": {item.metadata["Name"]: item.version for item in distributions()},
    "wheels": {path.name: digest(path) for path in sorted((root / "wheels").glob("*.whl"))},
    "requirements_sha256": digest(runtime / "requirements.lock"),
}
(runtime / "identity.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n")
PY
chown -R root:"$account" "$root/inputs" "$root/priors" "$root/wheels" "$root/runtime"
chmod -R g+rX,g-w,o-rwx "$root/inputs" "$root/priors" "$root/wheels" "$root/runtime"
install -d -o root -g root -m 0700 "$root/backups/approved-inputs"
cp -a "$root/inputs" "$root/priors" "$root/backups/approved-inputs/"
(
    cd "$root/backups/approved-inputs"
    awk '$2 ~ /^(inputs|priors)\//' "$stage/inputs.sha256" | sha256sum --quiet -c -
)
if id wispsy-runner >/dev/null 2>&1; then
    if runuser -u wispsy-runner -- test -r "$root/inputs/corpus/manifest.json"; then
        echo "Runner account can read training data." >&2
        exit 1
    fi
fi
runuser -u "$account" -- test -r "$root/inputs/corpus/manifest.json"
runuser -u "$account" -- test ! -w "$root/runtime/controller.py"
for unit in wispsy-training.slice wispsy-hero@.service; do
    install -T -m 0644 "$unit" "/etc/systemd/system/$unit"
done
install -D -m 0644 qualify-before-start.conf /etc/systemd/system/wispsy-hero@qualification.service.d/initial.conf
install -D -m 0644 require-qualification.conf /etc/systemd/system/wispsy-hero@session-03.service.d/qualification.conf
systemd-analyze verify wispsy-training.slice wispsy-hero@qualification.service wispsy-hero@session-03.service
systemctl daemon-reload
systemctl enable wispsy-hero@session-03.service
systemctl start --no-block wispsy-hero@qualification.service
echo "Wispsy training qualification started. Session 03 will start after a successful qualification."
