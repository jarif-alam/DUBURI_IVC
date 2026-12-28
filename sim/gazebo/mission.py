#!/usr/bin/env python3
"""Drives the bot with the microphone away from the speaker in the corner; at every stop the speaker sends a message.
Start Gazebo first (gz sim -r pool.sdf), then: python3 mission.py out_folder
Writes track.csv (time, place, heading, thrust), sends.json (when each message goes out) and camera pictures."""
import json, math, os, sys, threading, time
from gz.msgs10.double_pb2 import Double
from gz.msgs10.image_pb2 import Image
from gz.msgs10.odometry_pb2 import Odometry
from gz.transport13 import Node
from make_world import DEPTH, HEAD, SPEAKER, at
OUT = sys.argv[1]; os.makedirs(OUT + "/cam", exist_ok=True)
HOLD = 24.0                                     # s: a 5-letter message in LOW mode, every packet twice, and the rest that keeps the exciter cool
node, st, lock = Node(), {}, threading.Lock()
pub = {n: node.advertise(f"/model/rov/joint/{n}_joint/cmd_thrust", Double) for n in ("port", "starboard", "vertical", "lateral")}
track, sends, goal = [], [], dict(d=3.0, yaw=HEAD)
wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi


def thrust(n, v):
    m = Double(); m.data = max(-15.0, min(15.0, v)); pub[n].publish(m); return m.data


def odom(m):                                    # the bot's autopilot, 50 times a second
    t = m.header.stamp.sec + m.header.stamp.nsec * 1e-9; p, q, v = m.pose.position, m.pose.orientation, m.twist
    yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
    with lock: g = dict(goal)
    gx, gy = at(g["d"]); ex, ey = gx - p.x, gy - p.y; ahead = ex * math.cos(yaw) + ey * math.sin(yaw); side = -ex * math.sin(yaw) + ey * math.cos(yaw)
    want = max(-.7, min(.7, .8 * ahead))
    surge = 18 * (want - v.linear.x) + 6 * want
    sway = 18 * (max(-.3, min(.3, .8 * side)) - v.linear.y)
    turn = 2.2 * wrap(g["yaw"] - yaw) - 1.6 * v.angular.z
    a, b = thrust("port", surge / 2 - turn / .44), thrust("starboard", surge / 2 + turn / .44)
    c = thrust("vertical", 14 * (DEPTH - p.z) - 16 * v.linear.z); s = thrust("lateral", sway)
    st.update(t=t, x=p.x, y=p.y, yaw=yaw, speed=math.hypot(v.linear.x, v.linear.y))
    track.append((t, p.x, p.y, p.z, yaw, abs(a) + abs(b) + abs(c) + abs(s)))


def cam(name):
    def f(m): open(f"{OUT}/cam/{name}_{m.header.stamp.sec * 1000 + m.header.stamp.nsec // 1000000:07d}.rgb", "wb").write(m.data)
    return f


def until(ok, limit=120):
    t0 = st["t"]
    while not ok():
        if st["t"] - t0 > limit: print("stuck:", st, goal, flush=True); os._exit(1)
        time.sleep(.01)


def away(): return math.dist((st["x"], st["y"]), SPEAKER[:2])


def go(d, yaw=HEAD):
    with lock: goal.update(d=d, yaw=yaw)
    until(lambda: math.dist((st["x"], st["y"]), at(d)) < .25 and st["speed"] < .06 and abs(wrap(st["yaw"] - yaw)) < .05)


def send(text, what):
    t = st["t"]; sends.append(dict(t=round(t, 2), text=text, what=what, d=round(away(), 1)))
    print(f"{t:6.1f} s  {sends[-1]['d']:5.1f} m  sending {text!r}  ({what})", flush=True); until(lambda: st["t"] > t + HOLD)


node.subscribe(Odometry, "/model/rov/odometry", odom)
for c in ("wide", "chase", "speakercam"): node.subscribe(Image, c, cam(c))
while not st: time.sleep(.1)
for d in map(int, os.environ.get("STOPS", "3 5 10 15 20 30 40 50").split()):
    go(d); send(f"D={d:02d}m", "holding still")
go(30); go(30, wrap(HEAD + math.pi))
with lock: goal.update(d=6.0, yaw=wrap(HEAD + math.pi))
until(lambda: st["speed"] > .4); send("MOVE!", "driving back")
json.dump(sends, open(OUT + "/sends.json", "w"), indent=1)
open(OUT + "/track.csv", "w").write("t,x,y,z,yaw,thrust\n" + "\n".join(",".join(f"{v:.4f}" for v in r) for r in track))
print("mission done", len(track)); os._exit(0)
