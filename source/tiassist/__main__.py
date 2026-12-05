"""Command line entry point.

    python3 -m tiassist watch     # follow the save folder, serve the web view
    python3 -m tiassist digest    # print the digest for the newest save
    python3 -m tiassist changes   # print what moved since the last snapshot
    python3 -m tiassist alerts    # print ranked alerts (--send to push them)
    python3 -m tiassist brief     # print one briefing and exit
    python3 -m tiassist history   # list recorded campaigns and snapshot counts
    python3 -m tiassist mcp       # serve the campaign over MCP on stdio
    python3 -m tiassist doctor    # check paths, saves, and the assistant backend
"""

import argparse
import socket
import sys
from pathlib import Path

from . import diff as diff_mod
from . import digest as digest_mod
from . import parse, saves, server
from .history import SnapshotStore, campaign_id
from .config import Config, CONFIG_PATH, api_key
from .llm import Assistant
from .notify import Notifier
from .names import Names
from .session import Session, Watcher


def _load_newest(cfg):
    path = saves.newest_save(cfg.save_dir)
    if not path:
        sys.exit(f"No saves found in {cfg.save_dir}")
    names = Names(cfg.localization_dir)
    state = parse.extract(parse.Save(saves.read_save(path)), names, cfg.log_lines)
    return path, state


def _lan_address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.168.1.1", 1))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def cmd_digest(cfg, args):
    path, state = _load_newest(cfg)
    print(f"# save: {path.name}\n")
    print(digest_mod.render(state))


def cmd_brief(cfg, args):
    path, state = _load_newest(cfg)
    text = digest_mod.render(state)
    print(Assistant(cfg).brief(text, _changes_for(state, cfg=cfg)))


def _changes_for(state, record=False, path=None, cfg=None):
    """Change report for a state against the last stored snapshot of its campaign."""
    store = SnapshotStore(cfg.db_path) if cfg and cfg.db_path else SnapshotStore()
    campaign = campaign_id(state)
    previous = store.previous(campaign, state.get("days_in_campaign") or 0)
    changes = diff_mod.diff_states(previous["state"] if previous else None, state)
    if record and path is not None:
        store.record(state, save_name=path.name, save_mtime=path.stat().st_mtime)
    store.close()
    return diff_mod.render(changes)


def cmd_changes(cfg, args):
    path, state = _load_newest(cfg)
    print(f"# save: {path.name}\n")
    print(_changes_for(state, cfg=cfg))


def cmd_alerts(cfg, args):
    path, state = _load_newest(cfg)
    store = SnapshotStore(cfg.db_path) if cfg.db_path else SnapshotStore()
    previous = store.previous(campaign_id(state), state.get("days_in_campaign") or 0)
    changes = diff_mod.diff_states(previous["state"] if previous else None, state)
    store.close()
    found = diff_mod.alerts(changes, state)
    if not found:
        print("Nothing needs your attention.")
    for alert in found:
        why = f" — {alert['why']}" if alert["why"] else ""
        print(f"[{alert['level']:>4}] {alert['what']}{why}")
    if getattr(args, "send", False):
        used = Notifier(cfg).dispatch(f"{state['faction']['name']} — {state['date']}", found)
        print(f"\nsent via: {', '.join(used) if used else 'nothing (no channel matched)'}")


def cmd_mcp(cfg, args):
    """Serve the campaign over the Model Context Protocol on stdio."""
    from . import mcp_server
    mcp_server.run(cfg)


def cmd_history(cfg, args):
    store = SnapshotStore(cfg.db_path) if cfg.db_path else SnapshotStore()
    campaigns = store.campaigns()
    if not campaigns:
        print("No snapshots recorded yet.")
    for entry in campaigns:
        print(f"{entry['campaign']}")
        print(f"    {entry['snapshots']} snapshots · latest day {entry['last_day']} "
              f"({entry['last_date']})")
    store.close()


def cmd_watch(cfg, args):
    session = Session(cfg)
    watcher = Watcher(session)
    watcher.start()
    httpd = server.serve(session, cfg.host, cfg.port)
    where = _lan_address() if cfg.host == "0.0.0.0" else cfg.host
    print(f"Watching {cfg.save_dir}")
    print(f"Open http://{where}:{cfg.port}/  (also http://127.0.0.1:{cfg.port}/)")
    status = session.assistant.status()
    if not status["available"]:
        print(f"Assistant off: {status['error']} — the state digest still updates live.")
    else:
        print(f"Assistant: {status['backend']} / {status['model']}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        watcher.stop()
        httpd.shutdown()


def cmd_doctor(cfg, args):
    ok = True

    def check(label, good, detail=""):
        nonlocal ok
        ok = ok and good
        print(f"  [{'ok' if good else '--'}] {label}{': ' + detail if detail else ''}")

    print("Paths")
    check("game directory", bool(cfg.game_dir) and Path(cfg.game_dir).is_dir(), cfg.game_dir)
    check("localization", cfg.localization_dir.is_dir(), str(cfg.localization_dir))
    check("save directory", bool(cfg.save_dir) and Path(cfg.save_dir).is_dir(), cfg.save_dir)

    print("Saves")
    found = saves.list_saves(cfg.save_dir)
    check("save files present", bool(found), f"{len(found)} found")
    if found:
        newest = found[0]
        try:
            state = parse.extract(parse.Save(saves.read_save(newest)), Names(cfg.localization_dir))
            check("newest save parses", True,
                  f"{newest.name} — {state['faction']['name']}, {state['date']}")
        except Exception as exc:  # noqa: BLE001
            check("newest save parses", False, f"{type(exc).__name__}: {exc}")

    print("Assistant")
    status = Assistant(cfg).status()
    check(f"backend {status['backend']}", status["available"], status["error"] or status["model"])
    if cfg.backend == "claude-code" and not status["available"]:
        print("      install the Claude Code CLI, or switch backend to "
              "\"anthropic\" and set an API key")
    if cfg.backend == "anthropic" and not api_key():
        print("      set ANTHROPIC_API_KEY, or write the key to "
              "~/.config/tiassist/anthropic_key")

    print("Alerts")
    for channel in Notifier(cfg).status():
        check(f"channel {channel['name']}", channel["available"],
              channel["error"] or f"levels: {cfg.notify_levels}")

    print("Interfaces")
    try:
        import mcp  # noqa: F401
        check("mcp package", True, "the `tiassist mcp` server can start")
    except ImportError:
        check("mcp package", False, "pip install mcp — needed for `tiassist mcp`")

    print("History")
    store = SnapshotStore(cfg.db_path) if cfg.db_path else SnapshotStore()
    total = store.count()
    check("snapshot database", True, f"{store.path} — {total} snapshots")
    for entry in store.campaigns()[:3]:
        print(f"      {entry['snapshots']:3d} snapshots · {entry['campaign']}")
    store.close()

    print("Config")
    check("config file", CONFIG_PATH.exists(), str(CONFIG_PATH))
    print(f"\n{'All good.' if ok else 'Some checks failed (see above).'}")
    return 0 if ok else 1


def _add_options(parser):
    """Shared flags, accepted either side of the subcommand."""
    parser.add_argument("--port", type=int, help="override the web view port")
    parser.add_argument("--save-dir", help="override the save directory")
    parser.add_argument("--backend",
                        choices=["claude-code", "anthropic", "openai-compatible", "none"])
    parser.add_argument("--model", help="override the model id")
    parser.add_argument("--no-auto-brief", action="store_true",
                        help="load saves but only brief when asked")


def main(argv=None):
    # SUPPRESS keeps an unset flag out of the namespace, so the subcommand copy
    # never clobbers a value given before the subcommand.
    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    _add_options(common)

    parser = argparse.ArgumentParser(prog="tiassist", description=__doc__, parents=[common],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command")
    for name, func in (("watch", cmd_watch), ("digest", cmd_digest),
                       ("changes", cmd_changes), ("brief", cmd_brief),
                       ("alerts", cmd_alerts), ("history", cmd_history),
                       ("mcp", cmd_mcp), ("doctor", cmd_doctor)):
        parser_for = sub.add_parser(name, parents=[common])
        parser_for.set_defaults(func=func)
        if name == "alerts":
            parser_for.add_argument("--send", action="store_true",
                                    help="also push them through the notify channels")
    args = parser.parse_args(argv)

    cfg = Config.load()
    if getattr(args, "port", None):
        cfg.port = args.port
    if getattr(args, "save_dir", None):
        cfg.save_dir = args.save_dir
    if getattr(args, "backend", None):
        cfg.backend = args.backend
    if getattr(args, "model", None):
        cfg.model = args.model
    if getattr(args, "no_auto_brief", False):
        cfg.auto_brief = False

    func = getattr(args, "func", cmd_watch)
    return func(cfg, args)


if __name__ == "__main__":
    sys.exit(main() or 0)
