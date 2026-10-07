"""Rolling-origin windows over the chronological partitions (plan §4).

Always chronological; the step between origins is `>= H`, so forecast periods never overlap.
Training is expanding: every month at or before the origin, never the target month.
"""

from __future__ import annotations

from dataclasses import dataclass

from .protocol import Protocol


@dataclass(frozen=True)
class Window:
    partition: str  # "development" | "validation" | "final"
    origin_month: str
    target_months: tuple[str, ...]
    train_months: tuple[str, ...]


def _month_add(month: str, delta: int) -> str:
    year, mon = int(month[:4]), int(month[4:])
    index = year * 12 + (mon - 1) + delta
    return f"{index // 12:04d}{index % 12 + 1:02d}"


def _windows_for(target_months, partition, all_months, horizon, step, expanding=True):
    windows = []
    for target in target_months:
        origin = _month_add(target, -1 * horizon)
        train = tuple(m for m in all_months if m <= origin)
        if not train:
            continue
        windows.append(
            Window(
                partition=partition,
                origin_month=origin,
                target_months=tuple(_month_add(origin, 1 + i) for i in range(horizon)),
                train_months=train,
            )
        )
    return windows


def build_windows(protocol: Protocol) -> list[Window]:
    """All development, validation and final windows, in chronological order.

    Development targets start one month after the first dev month (no origin before the panel), so
    the first dev month is training-only. The final partition yields exactly one window.
    """
    all_months = tuple(sorted(protocol.reference_months))
    dev_targets = tuple(protocol.dev_months[1:])
    windows = []
    windows += _windows_for(dev_targets, "development", all_months, protocol.horizon, protocol.step)
    windows += _windows_for(protocol.val_months, "validation", all_months, protocol.horizon, protocol.step)
    windows += _windows_for(protocol.final_months, "final", all_months, protocol.horizon, protocol.step)
    return windows


def _selfcheck() -> None:
    proto = Protocol()
    windows = build_windows(proto)
    dev = [w for w in windows if w.partition == "development"]
    val = [w for w in windows if w.partition == "validation"]
    final = [w for w in windows if w.partition == "final"]
    assert len(dev) == len(proto.dev_months) - 1, len(dev)  # 7
    assert len(val) == 3 and len(final) == 1
    # no target month ever appears in its own training set
    for window in windows:
        assert not set(window.target_months) & set(window.train_months)
        assert window.origin_month == window.train_months[-1]
        assert len(window.target_months) == proto.horizon
    # chronological and non-overlapping targets
    targets = [w.target_months[0] for w in windows]
    assert targets == sorted(targets) and len(set(targets)) == len(targets)
    # final window trains through 202511 and targets 202512
    assert final[0].origin_month == "202511"
    assert final[0].target_months == ("202512",)
    assert final[0].train_months[-1] == "202511"
    print("splits self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
