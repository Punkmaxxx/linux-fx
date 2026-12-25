"""Command line control for FxSound for Linux."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine_ctl import Controller, engine_status, start_engine, stop_engine, restart_engine
from .shm import EFFECT_NAMES

EFFECT_ALIASES = {
    "fidelity": 0, "clarity": 0, "0": 0,
    "ambience": 1, "1": 1,
    "surround": 2, "spacious": 2, "2": 2,
    "dynamic": 3, "dynamic-boost": 3, "dynamicboost": 3, "dynamic_boost": 3, "boost": 3, "3": 3,
    "bass": 4, "4": 4,
}


def _make_ctl(args) -> Controller:
    cfg_dir = Path(args.config_dir) if getattr(args, "config_dir", None) else None
    shm = Path(args.shm) if getattr(args, "shm", None) else None
    return Controller(config_directory=cfg_dir, shm_path=shm)


def cmd_status(args):
    ctl = _make_ctl(args)
    st = ctl.status()
    fb = ctl.feedback() or {}
    data = {
        "engine": st,
        "power": ctl.settings["power"],
        "preset": ctl.settings["preset"],
        "modified": ctl.settings["modified"],
        "effects": dict(zip(EFFECT_NAMES, [round(v * 10, 2) for v in ctl.settings["effects"]])),
        "eq_on": ctl.settings["eq"]["on"],
        "eq": [(round(f, 1), round(g, 2)) for f, g in zip(ctl.settings["eq"]["freqs"], ctl.settings["eq"]["gains"])],
        "shm": str(ctl.writer.path),
        "plugin": str(ctl.status and __import__("fxsound_linux.engine_ctl", fromlist=["plugin_path"]).plugin_path()),
        "feedback": {"peak": [fb.get("peak_left"), fb.get("peak_right")], "frames": fb.get("frames")},
    }
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        eng = st["running"]
        print(f"Engine : {'running' if eng else 'stopped'} ({st['mode']})"
              + (f", sink node #{st['node']['capture_id']}" if eng else ""))
        print(f"Power  : {'ON' if ctl.settings['power'] else 'OFF (bypass)'}")
        print(f"Preset : {ctl.settings['preset'] or '(custom)'}"
              + (" *" if ctl.settings["modified"] else ""))
        print("Effects: " + ", ".join(
            f"{n} {ctl.settings['effects'][i] * 10:.1f}" for i, n in enumerate(EFFECT_NAMES)))
        print(f"EQ     : {'on' if ctl.settings['eq']['on'] else 'off'} "
              + " ".join(f"{f:.0f}Hz:{g:+.0f}dB" for f, g in zip(ctl.settings["eq"]["freqs"],
                                                                ctl.settings["eq"]["gains"])))
        if fb:
            print(f"Level  : L {fb.get('peak_left', 0):.2f} R {fb.get('peak_right', 0):.2f} "
                  f"({fb.get('frames', 0)} frames processed)")
    ctl.close()
    return 0


def cmd_power(args):
    ctl = _make_ctl(args)
    cur = ctl.settings["power"]
    if args.state == "on":
        new = True
    elif args.state == "off":
        new = False
    else:
        new = not cur
    ctl.set_power(new)
    print(f"power: {'ON' if new else 'OFF (bypass)'}")
    ctl.close()
    return 0


def cmd_preset(args):
    ctl = _make_ctl(args)
    if args.action == "list":
        groups = ctl.all_presets()
        for gname, items in groups.items():
            print(f"[{gname}]")
            for p in items:
                mark = " *" if p.name == ctl.settings["preset"] else ""
                print(f"  {p.name}{mark}")
    elif args.action == "set":
        if ctl.select_preset(args.name):
            print(f"preset: {args.name}")
        else:
            print(f"preset not found: {args.name}", file=sys.stderr)
            ctl.close()
            return 2
    elif args.action == "save":
        path = ctl.save_user_preset(args.name)
        print(f"saved: {path}")
    elif args.action == "delete":
        if ctl.delete_user_preset(args.name):
            print(f"deleted: {args.name}")
        else:
            print(f"user preset not found: {args.name}", file=sys.stderr)
            ctl.close()
            return 2
    ctl.close()
    return 0


def cmd_effect(args):
    ctl = _make_ctl(args)
    key = args.effect.strip().lower()
    idx = EFFECT_ALIASES.get(key)
    if idx is None:
        print(f"unknown effect '{args.effect}'. Use: fidelity, ambience, surround, dynamic-boost, bass",
              file=sys.stderr)
        ctl.close()
        return 2
    val = max(0.0, min(10.0, args.value))
    ctl.set_effect(idx, val / 10.0)
    print(f"{EFFECT_NAMES[idx]}: {val:.1f}")
    ctl.close()
    return 0


def cmd_eq(args):
    ctl = _make_ctl(args)
    band = args.band - 1
    if args.gain is None and args.freq is None:
        eq = ctl.settings["eq"]
        for i, (f, g) in enumerate(zip(eq["freqs"], eq["gains"]), 1):
            print(f"  band {i:2d}: {f:8.1f} Hz  {g:+5.1f} dB")
    if args.gain is not None:
        ctl.set_eq_gain(band, args.gain)
        print(f"band {args.band}: {ctl.settings['eq']['gains'][band]:+.1f} dB")
    if args.freq is not None:
        ctl.set_eq_freq(band, args.freq)
        print(f"band {args.band}: {ctl.settings['eq']['freqs'][band]:.1f} Hz")
    ctl.close()
    return 0


def cmd_eq_on(args):
    ctl = _make_ctl(args)
    ctl.set_eq_on(args.value)
    print(f"EQ: {'on' if args.value else 'off'}")
    ctl.close()
    return 0


def cmd_eq_reset(args):
    ctl = _make_ctl(args)
    ctl.reset_eq()
    print("EQ gains reset to 0 dB")
    ctl.close()
    return 0


def cmd_engine(args):
    if args.action == "status":
        st = engine_status()
        print(json.dumps(st, indent=2))
        return 0
    if args.action == "start":
        ok = start_engine()
        print("engine started" if ok else "engine failed to start")
        return 0 if ok else 1
    if args.action == "stop":
        ok = stop_engine()
        print("engine stopped" if ok else "engine still present")
        return 0 if ok else 1
    if args.action == "restart":
        ok = restart_engine()
        print("engine restarted" if ok else "engine failed to restart")
        return 0 if ok else 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fxsound-linux-ctl",
                                description="Control the FxSound Linux audio engine")
    p.add_argument("--config-dir", help="override config directory")
    p.add_argument("--shm", help="override shared-memory state file")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("status", help="show engine + current settings")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("power", help="turn processing on/off (off = bypass)")
    s.add_argument("state", choices=["on", "off", "toggle"])
    s.set_defaults(func=cmd_power)

    s = sub.add_parser("preset", help="list/set/save/delete presets")
    s.add_argument("action", choices=["list", "set", "save", "delete"])
    s.add_argument("name", nargs="?", default="")
    s.set_defaults(func=cmd_preset)

    s = sub.add_parser("effect", help="set an effect slider (0-10)")
    s.add_argument("effect")
    s.add_argument("value", type=float)
    s.set_defaults(func=cmd_effect)

    s = sub.add_parser("eq", help="show/set EQ band")
    s.add_argument("band", type=int, nargs="?", default=1)
    s.add_argument("--gain", type=float)
    s.add_argument("--freq", type=float)
    s.set_defaults(func=cmd_eq)

    s = sub.add_parser("eq-on", help="enable graphic EQ")
    s.set_defaults(func=cmd_eq_on, value=True)
    s = sub.add_parser("eq-off", help="disable graphic EQ")
    s.set_defaults(func=cmd_eq_on, value=False)
    s = sub.add_parser("eq-reset", help="reset all EQ gains to 0 dB")
    s.set_defaults(func=cmd_eq_reset)

    s = sub.add_parser("engine", help="manage the engine service")
    s.add_argument("action", choices=["start", "stop", "restart", "status"])
    s.set_defaults(func=cmd_engine)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
