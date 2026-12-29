import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os
PKG = T.SRC
sys.path.insert(0, os.path.join(PKG, "python"))
import buddy_core as C
data = C.load_data(os.path.join(PKG, "exile_buddy_data.txt"))
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "   got %r want %r" % (got, want)))

check("97 route steps", len(data.route), 97)
check("steps per act", [len(C.route_for_act(data, a)) for a in range(1, 7)], [18, 18, 17, 17, 18, 9])
check("norm zone", (C.norm_zone("The Grelwood"), C.norm_zone("Utzaal (Past)"), C.norm_zone(" Keth ")), ("grelwood", "utzaal", "keth"))
# every reward sits on a route step (so it shows in the checklist)
rr = C.route_rewards(data)
placed = {r["id"] for rs in rr.values() for r in rs}
check("every reward placed on a route step", sorted(r["id"] for r in data.rewards if r["id"] not in placed), [])
check("rewards only on first visit", "a1s7" in rr, False)
notes = {st["zone"]: st["note"] for st in data.route if st["act"] >= 5}
check("Act 5 optional bosses say so", [z for z in ("Slums of Theopolis", "Plaza of Patrons", "Eternal Pantheon",
      "The Hallowed Tombs") if "optional" not in notes[z]], [])
check("Act 5 needed steps", ["Innocence" in notes["Eternal Pantheon"], "busts" in notes["Estate of the High Templar"]],
      [True, True])
check("Act 6 dreams mention the cocoon", ["cocoon" in notes[z + "'s Dream"] for z in ("Asala", "Doryani", "Tavakai")],
      [True] * 3)
check("last book is at the Ziggurat Refuge", [r["id"] for r in rr.get(data.route[-1]["id"], [])], ["a6_pts2"])
# every zone in the route is a known zone (catches typos)
known = {C.norm_zone(z) for a in data.acts.values() for z in a["zones"]}
check("route zones are known zone names", sorted({st["zone"] for st in data.route if st["key"] not in known}), [])

# ---- XP
check("safe band lvl 13", C.xp_safe(13), 3)
check("safe band lvl 60", C.xp_safe(60), 6)
check("full inside band", C.xp_multiplier(13, 16), 1.0)
m = C.xp_multiplier(13, 35)
check("22 levels under is severe", (round(m, 3), C.xp_colour_key(m)), (0.01, "severe"))
m = C.xp_multiplier(24, 29)   # poewiki example: eff diff 1 at level 24
check("one level outside band", round(m, 4), round(((29.0) / (29.0 + 1)) ** 1.5, 4))
check("colour mild", C.xp_colour_key(C.xp_multiplier(30, 36)), "mild")
check("full range", C.full_xp_range(24), (20, 28))
check("unknown level", C.xp_multiplier(0, 20), None)

# ---- route tracker
t = C.RouteTracker(data)
seq = [("The Riverbank", 1), ("Clearfell Encampment", 1), ("Clearfell", 1), ("The Grelwood", 1), ("The Red Vale", 1),
       ("Clearfell Encampment", 1), ("The Grelwood", 1), ("The Grim Tangle", 1)]
for z, a in seq:
    t.on_area(z, a)
step = lambda sid: next(s for s in data.route if s["id"] == sid)
check("pos follows second Grelwood visit to Grim Tangle", data.route[t.pos]["zone"], "The Grim Tangle")
check("town revisit doesn't move back", t.status(step("a1s2")), "done")
check("skipped optional Mud Burrow", t.status(step("a1s4")), "skipped")
check("first Grelwood done", t.status(step("a1s5")), "done")
check("current step", t.status(step("a1s8")), "here")
check("upcoming", t.status(step("a1s9")), "todo")
t.toggle(step("a1s4"))
check("click marks skipped step done", t.status(step("a1s4")), "done")
t.toggle(step("a1s4"))
check("click again unmarks", t.status(step("a1s4")), "todo")
# zone without act info and with 'The' differences
t.on_area("Cemetery of the Eternals", 1)
t.on_area("Tomb of the Consort", 1); t.on_area("Mausoleum of the Praetor", 1); t.on_area("Cemetery of the Eternals", 1)
check("second cemetery visit", data.route[t.pos]["id"], "a1s12")
# no zone names in the log: act alone jumps to the start of a later act
t2 = C.RouteTracker(data)
t2.on_area("", 3)
check("act-only start", data.route[t2.pos]["id"], "a3s1")
t2.on_area("", 2)
check("act never moves backwards", data.route[t2.pos]["id"], "a3s1")
check("earlier act steps count as done", t2.status(step("a2s5")), "done")
check("earlier optional unvisited = skipped", t2.status(step("a1s4")), "skipped")
# save / load
t3 = C.RouteTracker(data); t3.load(t.to_dict())
check("round trip", (t3.pos, t3.visited == t.visited, t3.manual), (t.pos, True, t.manual))
# log events feed in order
st = C.LogState(data)
for line in ['x [DEBUG Client 1] Generating level 21 area "G2_4_1" with seed 1',
             'x [INFO Client 1] : You have entered Keth.',
             'x [DEBUG Client 1] Generating level 22 area "G2_4_2" with seed 1',
             'x [INFO Client 1] [SCENE] Set Source [The Lost City]']:
    st.feed(line)
check("events in order", st.events, [("", 2), ("Keth", 2), ("", 2), ("The Lost City", 2)])
st.feed('x [DEBUG Client 1] Generating level 15 area "G1_town" with seed 1')
st.feed('x [INFO Client 1] : You have entered Clearfell Encampment.')
check("town detected", st.is_town_or_hideout(), True)
print("\nFAILURES:", fails)
