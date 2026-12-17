"""Latency of the brain's own code, headless, no network, no model, no screen. Linux container numbers (not Windows).

A) instant.match() alone: text -> intent, microseconds.
B) end to end through the real WebSocket server in this process (the same Hub the app talks to), dry-run mode:
   client sends `input.text.append` -> brain matches the instant grammar, plans the lines, runs the safety gate,
   sends `computer.commands` -> we stop the clock. This is the "instant command" path of the README.
C) the model path with a scripted fake planner that answers at once: how much time the brain itself adds
   (frame ring, prompt build, line parser, gate, dispatch) when the model costs zero.
Usage: run_in_env.sh /ev/latency.py
"""
import asyncio, statistics as st, sys, time
from unittest import mock

sys.path.insert(0, "/work/repo/tests")
from freefall import instant
from freefall.providers.fake import FakeProvider
from test_instant import client, send, until, ack  # upstream test helpers: in-process Hub + fake frame


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def line(name, xs):
    print(f"  {name:34} n={len(xs):4}  median {st.median(xs):8.3f} ms   p95 {pct(xs, .95):8.3f}   p99 {pct(xs, .99):8.3f}   max {max(xs):8.3f}")


PHRASES = ["scroll down", "scroll up 2", "next tab", "previous tab", "zoom in", "go back", "reload", "new tab",
           "open Notepad", "press ctrl+l", "page down", "undo"]


def part_a():
    print("A) instant.match() alone (pure Python function, 20000 calls per phrase)")
    for p in PHRASES:
        xs = []
        for _ in range(20000):
            t = time.perf_counter()
            instant.match(p, platform="windows")
            xs.append((time.perf_counter() - t) * 1000)
        print(f"  {p:16} median {st.median(xs) * 1000:7.1f} us   p99 {pct(xs, .99) * 1000:7.1f} us")
    for p in ["find the cheapest flight to Paris", "open the settings and turn on dark mode", "type a reply to Anna"]:
        xs = []
        for _ in range(20000):
            t = time.perf_counter()
            r = instant.match(p, platform="windows")
            xs.append((time.perf_counter() - t) * 1000)
        assert r is None
        print(f"  (miss -> goes to model) {p[:36]:36} median {st.median(xs) * 1000:7.1f} us")


async def part_b():
    print("\nB) end to end over the WebSocket, dry-run mode, in-process Hub, no network: text -> computer.commands received")
    async with client("dry-run") as (ws, s):
        allx = []
        # go back, reload, new tab work only when the frontmost app is a known browser: not testable headless
        for p in ["scroll down", "scroll up 2", "next tab", "previous tab", "zoom in", "page down", "undo"]:
            xs = []
            for _ in range(40):
                t0 = time.perf_counter()
                await send(ws, "input.text.append", text=p)
                c = (await until(ws, "computer.commands"))["cmds"][0]
                xs.append((time.perf_counter() - t0) * 1000)
                await ack(ws, c)
                await until(ws, "clock.report", cmd_id=c["cmd_id"])
                await until(ws, "computer.label.updated", label="Listening")
                await asyncio.wait_for(s.job, 2)
            line(p, xs)
            allx += xs
        line("ALL instant phrases", allx)


async def part_c():
    print("\nC) model path with a scripted fake planner that answers at once: brain overhead when the model costs zero")
    planner = FakeProvider(script=[["click 30 20", 'done "ok"']] * 100)
    with mock.patch("freefall.server.session.get_provider", lambda *_: planner):
        async with client("dry-run") as (ws, s):
            xs = []
            for i in range(30):
                t0 = time.perf_counter()
                await send(ws, "input.text.append", text=f"find the cheapest flight {i}")
                c = (await until(ws, "computer.commands"))["cmds"][0]
                xs.append((time.perf_counter() - t0) * 1000)
                await ack(ws, c)
                await asyncio.wait_for(s.job, 5)
            line("text -> first computer.commands", xs)


part_a()
asyncio.run(part_b())
try:
    asyncio.run(part_c())
except BaseException as e:  # keep A and B even if C needs different wiring
    print("C failed:", type(e).__name__, str(e)[:300])
