import argparse
from src.pipeline import events

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("question", nargs="?")
    cli.add_argument("--mode", choices=["M0","M1","M2","M3","M4","M5"], default="M2")
    cli.add_argument("--corpus", choices=["geo","xquad"], default="geo")
    cli.add_argument("--encoder", choices=["concept","e5"], default="concept")
    cli.add_argument("--retrieve-only", action="store_true")
    cli.add_argument("--algorithm", choices=["astar","bfs","dijkstra"], default="astar")
    cli.add_argument("--budget", type=int, default=32)
    args = vars(cli.parse_args())
    single = args.pop("question")
    while True:
        q = single or input("> ").strip()
        if not q or q == "/quit":
            break
        for x in events(q, **args):
            if "retrieval" in x:
                graph = x["retrieval"].get("graph")
                if graph:
                    print(graph["algorithm"], graph["status"], "expanded:", graph["expanded"])
                    for path in graph["paths"]:
                        print(" → ".join(n["name"] for n in path["nodes"]))
                    if graph.get("effective_question", q) != q:
                        print("Interpreted as:",graph["effective_question"])
                for i, d in enumerate(x["retrieval"]["evidence"], 1):
                    print(f"[{i}] {d['text']}")
            if "token" in x:
                print(x["token"], end="", flush=True)
            if "result" in x:
                if x["result"].get("model") is None:
                    print(x["result"]["answer"], end="")
                if "verification" in x["result"]:
                    print(" | verification:",x["result"]["verification"]["reason"],end="")
                print(f"\n{x['result']['elapsed_s']:.2f}s")
        if single:
            break
