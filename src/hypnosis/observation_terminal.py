"""Carets dashboard over the same bounded observation receipts as the CLI."""

import asyncio
from dataclasses import dataclass
import sys

from carets import (
    AppShell, CellDiffRenderer, Command, CommandErrorMsg, KeyMsg, Msg, Program,
    ShellCommand, TerminalOptions, TerminalSession, WindowSizeMsg,
)

from .observation import COHORTS, PHASES, read_experiment, verify_checkpoint
from .terminal import visible


SECTIONS = ("Progress", "Curves", "Checkpoints", "Comparison")


@dataclass(frozen=True)
class DashboardUpdate(Msg):
    report: dict


@dataclass(frozen=True)
class CheckpointVerified(Msg):
    details: dict


def sparkline(values):
    if not values:
        return "Waiting for evaluation"
    low, high = min(values), max(values)
    bars = "▁▂▃▄▅▆▇█"
    return "".join(bars[round(7 * (value - low) / (high - low))] if low != high else bars[3]
                   for value in values)


class ExperimentDashboard:
    def __init__(self, directory, *, host_log=None, qualification_log=None):
        self.directory = directory
        self.log_options = {"host_log": host_log, "qualification_log": qualification_log}
        self.report = read_experiment(directory, **self.log_options)
        self.program = None
        self.width, self.height = 80, 24
        self.section, self.selected = 0, 0
        self.verified = None
        self.error = ""
        self.shell = AppShell("Hypnosis experiments")

    async def refresh(self):
        while True:
            await asyncio.sleep(2)
            yield DashboardUpdate(await asyncio.to_thread(read_experiment, self.directory, **self.log_options))

    def update(self, message):
        if isinstance(message, WindowSizeMsg):
            self.width, self.height = message.width, message.height
        elif isinstance(message, DashboardUpdate):
            self.report = message.report
            self.selected = min(self.selected, max(0, len(self.report["checkpoints"]) - 1))
        elif isinstance(message, CheckpointVerified):
            self.verified, self.error = message.details, ""
        elif isinstance(message, CommandErrorMsg):
            self.error = "Could not reopen the selected receipt"
        elif isinstance(message, KeyMsg) and message.action != "release":
            key = message.key
            if key in ("q", "ctrl-c", "escape") or (key == "c" and "ctrl" in message.modifiers):
                self.program.stop()
            elif key in "1234" and len(key) == 1:
                self.section = int(key) - 1
            elif self.section == 2 and self.report["checkpoints"]:
                if key in ("up", "down"):
                    count = len(self.report["checkpoints"])
                    self.selected = (self.selected + (1 if key == "down" else -1)) % count
                elif key == "enter":
                    relative = self.report["checkpoints"][self.selected]["artifact"]

                    async def verify():
                        yield CheckpointVerified(await asyncio.to_thread(verify_checkpoint, self.directory, relative))

                    return Command.stream(verify)

    def progress(self):
        progress = self.report["progress"]
        throughput = self.report["throughput"]
        rate = f"{throughput['tokens_per_second']:.1f} tokens/s" if throughput else "Waiting for timed progress"
        return "\n".join((
            f"{self.report['session']} · {self.report['phase'] or 'starting'}",
            f"Optimizer step  {progress['step'] if progress['step'] is not None else 'waiting'}",
            f"Consumed tokens  {progress['tokens'] if progress['tokens'] is not None else 'waiting'}",
            f"Elapsed {self.report['elapsed_seconds']} s  ·  Remaining {self.report['remaining_seconds']} s",
            f"Heartbeat  {self.report['heartbeat_utc']}",
            rate,
        ))

    def curves(self):
        rows = []
        fields = (("training", "Training"), ("general_heldout", "General"), ("coding_heldout", "Coding"))
        for phase in PHASES:
            rows.append(phase.title())
            for key, label in fields:
                values = [row[key] for row in self.report["curves"][phase][-48:] if row[key] is not None]
                curve = sparkline(values)
                if values:
                    curve += f"  {values[0]:.3f} → {values[-1]:.3f}"
                rows.append(f"{label}  {curve}")
        return "\n".join(rows)

    def checkpoints(self):
        entries = self.report["checkpoints"]
        if not entries:
            return "Waiting for a retained checkpoint"
        begin = max(0, self.selected - 3)
        rows = [
            f"{'›' if index == self.selected else ' '} {row['model']} · {row['artifact']}"
            for index, row in enumerate(entries[begin:begin + 7], start=begin)
        ]
        if self.verified:
            rows.append(f"Verified {self.verified['model']} · step {self.verified['step']} · {self.verified['tokens']} tokens")
        return "\n".join(rows)

    def comparison(self):
        rows = []
        for model, cohorts in self.report["comparison"].items():
            for cohort in COHORTS:
                if cohort in cohorts:
                    row = cohorts[cohort]["test"]
                    rows.append(f"{model} · {cohort.removesuffix('_heldout')} test loss   "
                                f"{row['prior']['loss']:.4f} → {row['current']['loss']:.4f}")
        return "\n".join(rows) or "Waiting for comparable held-out evaluations"

    def view(self):
        body = (self.progress, self.curves, self.checkpoints, self.comparison)[self.section]()
        commands = (
            ShellCommand("views", "1–4", "view"),
            ShellCommand("choose", "↑↓", "select checkpoint", self.section == 2),
            ShellCommand("verify", "Enter", "reopen checkpoint", self.section == 2),
            ShellCommand("quit", "q", "quit"),
        )
        return self.shell.frame(
            self.width, self.height, body=visible(body), navigation=SECTIONS,
            selected=self.section, status=self.error or self.report["state"], commands=commands,
        ).buffer


async def run_dashboard(directory, *, messages=None, input_stream=None, output_stream=None,
                        host_log=None, qualification_log=None):
    input_stream = sys.stdin.buffer if input_stream is None else input_stream
    output_stream = sys.stderr if output_stream is None else output_stream
    terminal = TerminalSession(input_stream, output_stream, options=TerminalOptions(alternate_screen=True))
    if messages is None and (not terminal.capabilities.raw or not terminal.capabilities.tty):
        raise ValueError("Interactive observation requires a supported POSIX TTY")
    model = ExperimentDashboard(directory, host_log=host_log, qualification_log=qualification_log)
    model.program = Program(model, renderer=CellDiffRenderer(), terminal=terminal,
                            input_stream=input_stream, output_stream=output_stream, stream_buffer=16)
    await model.program.run(messages, stop_on_eof=True, commands=[Command.stream(model.refresh)])
    return {"status": "completed", "session": model.report["session"]}
