# Audited Hero Nano continuation

The Session 05 operator bundle uses the existing Session 04 Ubuntu runtime
and controller. It runs only after the Session 04 native checkpoints,
staged copies, continuation chain, fixed windows and curves reverify in the
installed Python runtime. Record the full audit privately under the operator's
account. Only the aggregate comparison and named numerical boundaries go
into experiment reports.

The selection rule minimizes general validation loss for Hero and coding
validation loss for Hero Coding among the measured boundaries, with the
later step breaking exact ties. The selected prior checkpoints keep their
native optimizer state. Both prior final checkpoints stay available.

Stage these four files on the existing Ubuntu host. Verify the staged
bundle hashes against a manifest generated from the reviewed files before
running the installer. The installer creates a separate root-owned
operations directory and uses the same locked Python installation,
training account and systemd resource policy. It refuses to start if a
previous training unit is active.

```sh
sha256sum audit.py launch.py continue.conf audited-start.sh > deployment.sha256
sudo bash audited-start.sh "$PWD"
systemctl status wispsy-hero@session-05.service
journalctl -fu wispsy-hero@session-05.service
```

The original start and deadline are persisted before the first numerical
job. A separate process reopens the first durable checkpoint during the
run. The launch bundle targets the existing host's training-only parent
cgroup, with CPU and I/O weights of 10 at the shared hierarchy boundary.

The [experiment record](https://github.com/wispsy/hypnosis/issues/79)
follows the real run. The [shared-host record](https://github.com/wispsy/hypnosis/issues/80)
follows the native Ubuntu and Windows guest qualification intervals.
