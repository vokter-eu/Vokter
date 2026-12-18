#!/usr/bin/env python3
"""orchestrator_resilience_test.py — resilient supervision (1.4 item A, parts 1 & 3).

Hermetic. Proves the mechanisms the VM integration test then confirms on real ollama:

  PART 3 (process-group reap) — the headline, with REAL processes:
    A leader started with start_new_session=True owns a process group; its children join it. When
    the leader is SIGKILLed (ollama crashing before it can reap its llama-server runners), the
    children orphan into init but STAY in the group. _reap_group(pgid) must then kill them. This is
    exactly the leak measured in the audit (runners 2→4), reproduced without ollama.

  PART 1 (restart, bounded) — logic with fakes:
    * _restart_ok() allows up to RESTART_CAP restarts within RESTART_WINDOW_S, then refuses; old
      timestamps outside the window are forgotten (a slow trickle never trips the loop breaker).
    * _supervise_once() restarts a dead child (spawn called, proc swapped) and keeps others running;
      a child that keeps dying trips the cap and returns False (→ stop → Electron's net), instead of
      the old cascade that killed everything on the first exit.

Run:  desktop/runtime/venv/bin/python tests/orchestrator_resilience_test.py
"""
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "desktop"))
import orchestrator as orch  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def test_group_reap():
    # A leader (sh) in its own session, with two long-sleeping children in its group — the
    # llama-server shape. Grab the children's pids, SIGKILL the leader, prove they orphan and
    # survive, then _reap_group() must sweep them.
    leader = subprocess.Popen(
        ["sh", "-c", "sleep 300 & sleep 300 & echo $! ; wait"],
        start_new_session=True, stdout=subprocess.PIPE, text=True,
    )
    pgid = leader.pid
    time.sleep(0.5)
    # discover the group members (children of the leader)
    out = subprocess.run(["pgrep", "-g", str(pgid)], capture_output=True, text=True).stdout.split()
    members = [int(p) for p in out if int(p) != pgid]
    check(len(members) >= 2, f"leader's group has its sleep children ({len(members)} found)")

    os.kill(leader.pid, signal.SIGKILL)       # ollama "crashes"
    leader.wait()
    time.sleep(0.3)
    survived = [p for p in members if _alive(p)]
    check(len(survived) == len(members), f"children ORPHAN and survive the leader's SIGKILL ({len(survived)} alive) — the leak")

    orch._reap_group(pgid)                     # the fix
    time.sleep(0.4)
    still = [p for p in members if _alive(p)]
    check(still == [], f"_reap_group() sweeps the orphaned group — none survive (leftover: {still})")
    # cleanup belt-and-braces
    for p in members:
        try:
            os.kill(p, signal.SIGKILL)
        except ProcessLookupError:
            pass


def test_restart_cap():
    child = {"restarts": []}
    now = 1000.0
    allowed = [orch._restart_ok(child, now + i) for i in range(orch.RESTART_CAP)]
    check(all(allowed), f"first {orch.RESTART_CAP} restarts within the window are allowed")
    check(orch._restart_ok(child, now + orch.RESTART_CAP) is False, "the restart past the cap is refused (crash loop)")
    # a trickle: one restart now, the next AFTER the window → window cleared, allowed again
    child2 = {"restarts": []}
    orch._restart_ok(child2, 0.0)
    check(orch._restart_ok(child2, orch.RESTART_WINDOW_S + 1) is True, "a restart after the window forgets the old one (slow trickle never trips)")


class _FakeProc:
    _ctr = 9000

    def __init__(self, dead=False):
        _FakeProc._ctr += 1
        self.pid = _FakeProc._ctr
        self._dead = dead
        self.returncode = -9 if dead else None

    def poll(self):
        return self.returncode if self._dead else None


def test_supervise_once():
    orch._children.clear()
    orch._procs.clear()
    spawned = {"n": 0}

    def spawn_ok():
        spawned["n"] += 1
        return _FakeProc(dead=False)           # comes back healthy

    dead = _FakeProc(dead=True)
    orch._children["ollama"] = {"proc": dead, "pgid": dead.pid, "spawn": spawn_ok, "restarts": []}
    healthy = _FakeProc(dead=False)
    orch._children["backend"] = {"proc": healthy, "pgid": healthy.pid, "spawn": spawn_ok, "restarts": []}

    cont = orch._supervise_once()
    check(cont is True, "a single child death does NOT stop the orchestrator (no cascade)")
    check(spawned["n"] == 1, "exactly the dead child was respawned")
    check(orch._children["ollama"]["proc"].poll() is None, "the dead child was replaced with a live one")
    check(orch._children["backend"]["proc"] is healthy, "the healthy sibling was left untouched")

    # a child that keeps dying trips the cap → stop (False)
    orch._children.clear()
    orch._procs.clear()

    def spawn_dead():
        return _FakeProc(dead=True)            # never recovers

    orch._children["ollama"] = {"proc": _FakeProc(dead=True), "pgid": 1, "spawn": spawn_dead, "restarts": []}
    stopped = False
    orig_exit = orch.sys.exit
    orch.sys.exit = lambda *a: (_ for _ in ()).throw(SystemExit(a[0] if a else 0))
    try:
        for _ in range(orch.RESTART_CAP + 3):
            if orch._supervise_once() is False:
                stopped = True
                break
    except SystemExit:
        stopped = True
    finally:
        orch.sys.exit = orig_exit
    check(stopped, "a persistent crash loop makes supervision STOP (→ Electron net), not spin forever")


def main():
    test_group_reap()
    test_restart_cap()
    test_supervise_once()
    if FAILS:
        print(f"\n{len(FAILS)} FAILURE(S)")
        sys.exit(1)
    print("\nOK — crashed child restarts (bounded), a crash loop stops cleanly, and a SIGKILLed "
          "group is reaped (no orphaned runners).")


if __name__ == "__main__":
    main()
