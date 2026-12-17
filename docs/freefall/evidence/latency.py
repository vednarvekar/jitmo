"""Latency of the brain's own code, headless, no network, no model, no screen. Linux container numbers (not Windows).

A) instant.match() alone: text -> intent, microseconds.
B) end to end through the real WebSocket server in this process (the same Hub the app talks to), dry-run mode:
   client sends `input.text.append` -> brain matches the instant grammar, plans the lines, runs the safety gate,
   sends `computer.commands` -> we stop the clock. This is the "instant command" path of the README.
C) the model path with a scripted fake planner that answers at once: how much time the brain itself adds
   (frame ring, prompt build, line parser, gate, dispatch) when the model costs zero.
Usage: run_in_env.sh /ev/latency.py
"""
import asyncio, json, statistics as st, sys, time
from unittest import mock

sys.path.insert(0, "/work/repo/tests")
from freefall import instant
from freefall.providers.fake import FakeProvider
from test_elements import client, payload  # the upstream test helpers: in-process Hub + fake frame
from test_server import send


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def line(name, xs):
    print(f"  {name:34} n={len(xs):4}  median {st.median(xs):8.3f} ms   p95 {pct(xs, .95):8.3f}   p99 {pct(xs, .99):8.3f}   max {max(xs):8.3f}")


PHRASES = ["scroll down", "scroll up 2", "next tab", "previous tab", "zoom in", "go back", "reload", "new tab",
           "open Notepad", "press ctrl+l", "page down", "undo"]


def part_a():
    print("A) instant.match() alone (pure Python function, 20000 calls per phrase)")
    allx = []
    for p in PHRASES:
        xs = []
        for _ in range(20000):
            t = time.perf_counter()
            instant.match(p, platform="windows")
            xs.append((time.perf_counter() - t) * 1000)
        allx += xs
        print(f"  {p:16} median {st.median(xs) * 1000:7.1f} us   p99 {pct(xs, .99) * 1000:7.1f} us")
    miss = []
    for p in ["find the cheapest flight to Paris", "open the settings and turn on dark mode", "type a reply to Anna"]:
        xs = []
        for _ in range(20000):
            t = time.perf_counter(); r = instant.match(p, platform="windows"); xs.append((time.perf_counter() - t) * 1000)
        assert r is None
        print(f"  (miss -> goes to model) {p[:36]:36} median {st.median(xs) * 1000:7.1f} us")


async def part_b():
    print("\nB) end to end over the WebSocket, dry-run, platform=windows: send text -> receive computer.commands")
    async with client(mode="dry-run", target=None, platform="windows") as (ws, s):
        allx = []
        for p in ["scroll down", "next tab", "zoom in", "go back", "reload", "new tab", "page down", "undo"]:
            xs = []
            for _ in range(60):
                t0 = time.perf_counter()
                await send(ws, "input.text.append", text=p, pointer=dict(x=110, y=60))
                while True:
                    ev = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    if ev["type"] == "computer.commands":
                        xs.append((time.perf_counter() - t0) * 1000)
                        c = ev["data"]["cmds"][0]
                        await send(ws, "computer.command.results", results=[dict(cmd_id=c["cmd_id"], at=1, ok=True)])
                        break
                    if ev["type"] in ("error", "task.updated") and ev["data"].get("status") == "failed":
                        raise SystemExit(f"failed: {ev}")
                # drain until the task is finished so the next request starts clean
                try:
                    while True:
                        ev = json.loads(await asyncio.wait_for(ws.recv(), 0.05))
                except asyncio.TimeoutError:
                    pass
            line(p, xs)
            allx += xs
        line("ALL instant phrases", allx)


async def part_c():
    print("\nC) model path, scripted fake planner that answers at once (brain overhead with a zero-cost model)")
    planner = FakeProvider(script=[['click 300 300', 'done "ok"']] * 400)
    with mock.patch("freefall.server.session.get_provider", lambda *_: planner):
        async with client(mode="dry-run", target=None, platform="windows") as (ws, s):
            xs = []
            for i in range(40):
                t0 = time.perf_counter()
                await send(ws, "input.text.append", text=f"find the cheapest flight {i}")
                while True:
                    ev = json.loads(await asyncio.wait_for(ws.recv(), 10))
                    if ev["type"] == "computer.commands":
                        xs.append((time.perf_counter() - t0) * 1000)
                        c = ev["data"]["cmds"][0]
                        await send(ws, "computer.command.results", results=[dict(cmd_id=c["cmd_id"], at=1, ok=True)])
                        break
                try:
                    while True:
                        await asyncio.wait_for(ws.recv(), 0.3)
                except asyncio.TimeoutError:
                    pass
            line("text -> first computer.commands", xs)


part_a()
asyncio.run(part_b())
try:
    asyncio.run(part_c())
except BaseException as e:  # keep A and B even if C needs different wiring
    print("C failed:", type(e).__name__, str(e)[:200])
