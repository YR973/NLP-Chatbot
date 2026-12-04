"""Command-line chatbot (test case T10: starts and answers offline).

  .venv/bin/python cli.py                       # interactive
  .venv/bin/python cli.py --assert-offline      # block all non-loopback network calls while running
  .venv/bin/python cli.py --config configs/exp_k3.yaml -q "How long is each half?"
"""
import argparse


def main():
    """Parse arguments, load the chatbot and run one question (-q) or an interactive session ('quit' to leave)."""
    ap = argparse.ArgumentParser(description="Local football-rules chatbot (IFAB Laws of the Game 2026/27)")
    ap.add_argument("--config", nargs="*", default=[])
    ap.add_argument("--assert-offline", action="store_true")
    ap.add_argument("-q", "--question", default=None, help="ask one question and exit")
    a = ap.parse_args()
    from src.chatbot import offline
    if a.assert_offline:
        offline.install()
    from src.chatbot.config import load_config
    from src.chatbot.pipeline import Chatbot, Session
    bot = Chatbot(load_config(*a.config))
    net = "offline guard ON (all outside connections blocked)" if a.assert_offline else f"network off: {offline.network_is_off()}"
    print(f"[config: {bot.cfg['name']} | {len(bot.chunks)} passages | {net} | log: {bot.log_path}]")
    sess = Session()
    qs = [a.question] if a.question else None
    while True:
        try:
            q = qs.pop(0) if qs else (None if a.question else input("\nYou> ").strip())
        except (EOFError, KeyboardInterrupt):
            break
        if not q or q.lower() in {"quit", "exit"}:
            break
        out = bot.ask(q, sess)
        print(f"\nBot [{out['behaviour']}, {out['seconds']:.2f}s]> {out['answer']}")
        if out["behaviour"] == "answer":
            print("  retrieved:", ", ".join(r["chunk_id"] for r in out["retrieved"]))
        if a.question:
            break


if __name__ == "__main__":
    main()
