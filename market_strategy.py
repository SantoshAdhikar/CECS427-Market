
from __future__ import annotations

import argparse
import sys
import os
from typing import Dict, List, Set, Tuple, Optional
import math
from pathlib import Path
from datetime import datetime

import networkx as nx
import matplotlib.pyplot as plt

# ---------- Helpers ----------

VALUATION_KEYS = ("valuation", "value", "weight")

def err(msg: str, exit_code: int = 2) -> None:
    print(f"[error] {msg}", file=sys.stderr)
    sys.exit(exit_code)

def warn(msg: str) -> None:
    print(f"[warn] {msg}", file=sys.stderr)

def read_gml_or_die(path: str) -> nx.Graph:
    if not os.path.exists(path):
        err(f"File not found: {path}")
    try:
        G = nx.read_gml(path)
    except Exception as e:
        err(f"Failed to read GML file '{path}': {e}")
    if len(G) == 0:
        err("Input graph is empty.")
    return G

def infer_bipartition(G: nx.Graph) -> Tuple[Set, Set]:
    # Priority 1: explicit 'set' attribute
    A = {u for u, d in G.nodes(data=True) if str(d.get("set", "")).upper() == "A"}
    B = {u for u, d in G.nodes(data=True) if str(d.get("set", "")).upper() == "B"}
    if A or B:
        if len(A) == 0 or len(B) == 0:
            err("When using node attribute 'set', both partitions A and B must be non-empty.")
        return A, B

    # Priority 2: bipartite labels
    bip0 = {u for u, d in G.nodes(data=True) if d.get("bipartite", None) == 0}
    bip1 = {u for u, d in G.nodes(data=True) if d.get("bipartite", None) == 1}
    if bip0 and bip1:
        try:
            min0 = min(map(int, bip0))
            min1 = min(map(int, bip1))
            A, B = (bip0, bip1) if min0 <= min1 else (bip1, bip0)
        except:
            A, B = bip0, bip1
        return set(A), set(B)

    # Priority 3: 0..2n-1 split
    try:
        ids = sorted(map(int, G.nodes()))
    except Exception:
        err("Nodes must be integers or provide set='A'/'B' attributes.")
    n2 = len(ids)
    if n2 % 2 != 0:
        warn("Odd number of nodes; splitting by floor(n/2) for A and the rest for B.")
    n = n2 // 2
    A = set(range(ids[0], ids[0] + n))
    B = set(range(ids[0] + n, ids[0] + 2 * n))
    if not (A | B) <= set(ids):
        err("Could not infer A/B by id; label nodes with set=\"A\" or set=\"B\".")
    return A, B

def get_initial_prices(G: nx.Graph, A: Set) -> Dict:
    p = {}
    for a in A:
        price = 0.0
        if "price" in G.nodes[a]:
            try:
                price = float(G.nodes[a]["price"])
            except Exception:
                warn(f"Seller {a} has non-numeric 'price'; defaulting to 0.")
        p[a] = float(price)
    return p

def get_valuation(G: nx.Graph, b, a) -> float:
    if not G.has_edge(b, a):
        raise KeyError(f"No edge between {b} and {a}.")
    data = G.get_edge_data(b, a)
    if G.is_multigraph():
        data = list(data.values())[0]
    for k in VALUATION_KEYS:
        if k in data:
            try:
                return float(data[k])
            except Exception:
                raise ValueError(f"Edge ({b},{a}) has non-numeric valuation at key '{k}'.")
    raise KeyError(f"Edge ({b},{a}) lacks a valuation attribute (expected one of {VALUATION_KEYS}).")

# ---------- Core DGS ----------

def preferred_seller_graph(G: nx.Graph, A: Set, B: Set, prices: Dict) -> nx.DiGraph:
    H = nx.DiGraph()
    H.add_nodes_from(G.nodes(data=True))
    for b in B:
        best_val = -math.inf
        best_sellers = []
        for a in G.neighbors(b):
            if a not in A:
                continue
            v = get_valuation(G, b, a)
            surplus = v - prices[a]
            if surplus > best_val + 1e-12:
                best_val = surplus
                best_sellers = [a]
            elif abs(surplus - best_val) <= 1e-12:
                best_sellers.append(a)
        for a in best_sellers:
            H.add_edge(b, a, surplus=best_val)
    return H

def max_matching_on_preference(H: nx.DiGraph, A: Set, B: Set) -> Dict:
    UG = nx.Graph()
    for u, v, d in H.edges(data=True):
        UG.add_edge(u, v, **d)
    M = nx.algorithms.bipartite.matching.hopcroft_karp_matching(UG, top_nodes=B)
    return {b: a for b, a in M.items() if b in B}

def constricted_set(H: nx.DiGraph, A: Set, B: Set, matching: Dict) -> Tuple[Set, Set]:
    unmatched_B = [b for b in B if b not in matching]
    visited_B: Set = set()
    visited_A: Set = set()
    queue: List = list(unmatched_B)

    while queue:
        b = queue.pop(0)
        if b in visited_B:
            continue
        visited_B.add(b)
        for a in H.successors(b):
            if a not in visited_A:
                visited_A.add(a)
                b2 = None
                for bb, aa in matching.items():
                    if aa == a:
                        b2 = bb
                        break
                if b2 is not None and b2 not in visited_B:
                    queue.append(b2)

    return visited_B, visited_A

def min_epsilon(G: nx.Graph, A: Set, B: Set, prices: Dict, S: Set, NS: Set) -> float:
    eps = math.inf
    tiny = 1e-6
    for b in S:
        best_in_NS = -math.inf
        for a in NS:
            if G.has_edge(b, a):
                v = get_valuation(G, b, a)
                best_in_NS = max(best_in_NS, v - prices[a])
        for a in A - NS:
            if G.has_edge(b, a):
                v = get_valuation(G, b, a)
                gap = (best_in_NS) - (v - prices[a])
                if gap >= -1e-12:
                    eps = min(eps, gap + tiny)
    if eps is math.inf or eps <= 0:
        eps = tiny
    return eps

# ---------- Plotting ----------

def draw_state(
    G: nx.Graph,
    A: Set, B: Set,
    H: nx.DiGraph,
    matching: Dict,
    prices: Dict,
    pos: Dict,
    title: str,
    save_path: Optional[Path],
    show: bool,
    dpi: int,
    font_size: int,
    buyer_size: int,
    seller_size: int
) -> None:
    plt.figure(figsize=(10.5, 7.0))
    # Nodes
    nx.draw_networkx_nodes(G, pos, nodelist=sorted(B, key=lambda x: str(x)), node_shape='o', node_size=buyer_size, alpha=0.95)
    nx.draw_networkx_nodes(G, pos, nodelist=sorted(A, key=lambda x: str(x)), node_shape='s', node_size=seller_size, alpha=0.95)

    # Labels (buyers: id; sellers: id + price)
    labels = {}
    for b in B:
        labels[b] = f"{b}"
    for a in A:
        labels[a] = f"{a}\n$p={prices[a]:.2f}$"
    nx.draw_networkx_labels(G, pos, labels=labels, font_size=font_size)

    # Preferred edges (directed)
    nx.draw_networkx_edges(H, pos, edgelist=list(H.edges()), arrows=True, arrowstyle='-|>', width=2.0)

    # Matching (thick, undirected)
    match_edges = [(b, a) for b, a in matching.items()]
    nx.draw_networkx_edges(G, pos, edgelist=match_edges, width=4.0)

    plt.title(f"Preferred-seller graph + Matching\n{title}", fontsize=font_size + 2)
    plt.axis('off')
    plt.tight_layout()

    if save_path is not None:
        plt.savefig(save_path, dpi=dpi, bbox_inches='tight')
    if show:
        plt.show()
    plt.close()

# ---------- Main iteration ----------

def dgs_market_clearing(
    G: nx.Graph, A: Set, B: Set, prices: Dict,
    plot: bool = False,
    interactive: bool = False,
    max_rounds: int = 1000,
    save_dir: Optional[Path] = None,
    show: bool = True,
    dpi: int = 150,
    font_size: int = 11,
    buyer_size: int = 800,
    seller_size: int = 1100,
    x_gap: float = 2.2
):
    round_no = 0

    # Positions (buyers left, sellers right)
    pos = None
    if plot:
        pos = {}
        by = list(sorted(B, key=lambda x: int(x) if str(x).isdigit() else str(x)))
        ay = list(sorted(A, key=lambda x: int(x) if str(x).isdigit() else str(x)))
        for i, b in enumerate(by):
            pos[b] = (0.0, -i)
        for i, a in enumerate(ay):
            pos[a] = (x_gap, -i)  # adjustable horizontal gap

    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)

    while round_no < max_rounds:
        round_no += 1
        H = preferred_seller_graph(G, A, B, prices)
        matching = max_matching_on_preference(H, A, B)

        if interactive:
            print(f"\n=== Round {round_no} ===")
            print("Prices: " + ", ".join([f"{a}:{prices[a]:.4f}" for a in sorted(A, key=lambda x: str(x))]))
            print(f"Preferred-seller edges: {list(H.edges())}")
            print(f"Matching size: {len(matching)} / {len(B)}")

        if len(matching) == len(B):
            if interactive:
                print("Perfect matching found. Market-clearing prices achieved.")
            if plot:
                save_path = None
                if save_dir is not None:
                    save_path = save_dir / f"final_round_{round_no:03d}.png"
                draw_state(G, A, B, H, matching, prices, pos,
                           title=f"Final (Round {round_no})",
                           save_path=save_path, show=show, dpi=dpi,
                           font_size=font_size, buyer_size=buyer_size, seller_size=seller_size)
            return prices, matching, round_no

        S, NS = constricted_set(H, A, B, matching)
        if interactive:
            print(f"Constricted buyers S: {sorted(S, key=lambda x: str(x))}")
            print(f"Neighbors N(S): {sorted(NS, key=lambda x: str(x))}")

        eps = min_epsilon(G, A, B, prices, S, NS)
        for a in NS:
            prices[a] += eps
        if interactive:
            print(f"Increase prices for sellers in N(S) by ε = {eps:.6f}")

        if plot:
            save_path = None
            if save_dir is not None:
                save_path = save_dir / f"round_{round_no:03d}.png"
            draw_state(G, A, B, H, matching, prices, pos,
                       title=f"Round {round_no}",
                       save_path=save_path, show=show, dpi=dpi,
                       font_size=font_size, buyer_size=buyer_size, seller_size=seller_size)

    warn(f"Reached max_rounds={max_rounds} without perfect matching; returning last state.")
    return prices, matching, round_no

# ---------- CLI ----------

def main():
    parser = argparse.ArgumentParser(description="Market clearing on bipartite graph via DGS auction (with plotting/export).")
    parser.add_argument("gml_path", type=str, help="Path to GML file encoding the market.")
    parser.add_argument("--plot", action="store_true", help="Plot preferred-seller graph and matching each round.")
    parser.add_argument("--interactive", action="store_true", help="Verbose round-by-round output.")

    # New styling/export options
    parser.add_argument("--save-dir", type=str, default=None, help="Directory to save PNGs (each round + final).")
    parser.add_argument("--no-show", action="store_true", help="Do not display figures (export only).")
    parser.add_argument("--dpi", type=int, default=180, help="Figure DPI for saved plots.")
    parser.add_argument("--font-size", type=int, default=11, help="Font size in plots.")
    parser.add_argument("--buyer-size", type=int, default=800, help="Buyer node size.")
    parser.add_argument("--seller-size", type=int, default=1100, help="Seller node size.")
    parser.add_argument("--x-gap", type=float, default=2.2, help="Horizontal gap between buyer/seller columns.")

    args = parser.parse_args()

    G = read_gml_or_die(args.gml_path)

    try:
        A, B = infer_bipartition(G)
    except Exception as e:
        err(str(e))

    # Warn if within-partition edges exist
    for u, v in G.edges():
        if (u in A and v in A) or (u in B and v in B):
            warn(f"Edge ({u},{v}) is within the same partition; expected only A-B edges.")

    prices = get_initial_prices(G, A)

    # Validate valuations for all B-A edges
    missing = []
    for b in B:
        for a in G.neighbors(b):
            if a in A:
                try:
                    _ = get_valuation(G, b, a)
                except Exception as e:
                    missing.append(f"({b},{a}): {e}")
    if missing:
        err("Some edges are missing valid valuations:\n  " + "\n  ".join(missing))

    save_dir = Path(args.save_dir) if args.save_dir else None
    prices, matching, rounds = dgs_market_clearing(
        G, A, B, prices,
        plot=args.plot,
        interactive=args.interactive,
        save_dir=save_dir,
        show=not args.no_show,
        dpi=args.dpi,
        font_size=args.font_size,
        buyer_size=args.buyer_size,
        seller_size=args.seller_size,
        x_gap=args.x_gap
    )

    print("\n=== RESULT ===")
    print(f"Rounds: {rounds}")
    print("Seller prices:")
    for a in sorted(A, key=lambda x: str(x)):
        print(f"  {a}: {prices[a]:.4f}")
    print("Matching (buyer -> seller):")
    for b in sorted(matching, key=lambda x: str(x)):
        print(f"  {b} -> {matching[b]}")

if __name__ == "__main__":
    main()
