# Hero Nano convergence session

HERO-SESSION-04 continues the audited session 03 Hero and Hero Coding
checkpoints independently. Both keep the previous native optimizer state,
recipe, tokenizer, corpus and order. Hero Coding keeps its existing Hero
parent. The session uses the same six-hour Hero, three-and-a-half-hour coding
and thirty-minute evaluation allocations, under a single persisted deadline.

Each completed job adds validation and test measurements to `curves.json`.
Both trajectories include the reloaded starting checkpoint and a deterministic
training-window probe with a fixed denominator. Compare the resulting curves
to examine diminishing returns and check for training loss improving while
validation loss worsens. Treat the short held-out samples as measurements of
this run.

On Ubuntu, the service uses the installed runtime and the existing training
slice. The installer stages the controller beside the frozen runtime and
preflights both audited checkpoints before enabling the service. The first
retained checkpoint is reopened in a separate process and logged.

```sh
systemctl status wispsy-hero@session-04.service
journalctl -fu wispsy-hero@session-04.service
```

The prior session, current state, evaluation samples and native weights remain
private on the training host. [Experiment task](https://github.com/wispsy/hypnosis/issues/74)
