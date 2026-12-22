import argparse
from src.pipeline import events

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("question", nargs="?")
    cli.add_argument("--mode", choices=["M0","M1","M2"], default="M2")
    cli.add_argument("--corpus", choices=["geo","xquad"], default="geo")
    cli.add_argument("--encoder", choices=["concept","e5"], default="concept")
    cli.add_argument("--retrieve-only", action="store_true")
    args = vars(cli.parse_args())
    single = args.pop("question")
    while True:
        q = single or input("> ").strip()
        if not q or q == "/quit":
            break
        for x in events(q, **args):
            if "retrieval" in x:
                for i, d in enumerate(x["retrieval"]["evidence"], 1):
                    print(f"[{i}] {d['text']}")
            if "token" in x:
                print(x["token"], end="", flush=True)
            if "result" in x:
                print(f"\n{x['result']['elapsed_s']:.2f}s")
        if single:
            break
