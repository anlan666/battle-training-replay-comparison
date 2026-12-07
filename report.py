#!/usr/bin/env python3
"""Compare two Battle Training builds using side-swapped, matched replays."""

import argparse
import html
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, order=True)
class Match:
    rules: str
    rules_hash: str
    seed: int
    map_hash: int
    opponent: str
    opponent_version: str
    seat: int


def read_replay(path, bot):
    header, final = None, None
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError(f"line {line_number} is not an object")
            kind = record.get("type")
            if line_number == 1:
                if kind != "header":
                    raise ValueError("first line is not a replay header")
                header = record
            elif final is not None:
                raise ValueError("records follow the final result")
            elif kind == "result":
                final = record
            elif kind != "tick":
                raise ValueError(f"unexpected record type on line {line_number}: {kind!r}")

    if header is None or final is None:
        raise ValueError("incomplete replay")
    players = header["bots"]
    if not isinstance(players, list) or len(players) != 2 or not all(isinstance(p, dict) for p in players):
        raise ValueError("expected two players with names and versions")
    seats = [index for index, player in enumerate(players) if player.get("name") == bot]
    if len(seats) != 1:
        raise ValueError(f"expected exactly one player named {bot!r}")

    seat = seats[0]
    opponent = players[1 - seat]
    winner = final["winner"]
    valid_winner = winner is None or (type(winner) is int and winner in {0, 1})
    if not valid_winner or final.get("reason") == "running":
        raise ValueError("expected a completed match with seat 0, seat 1, or a draw")

    rules, rules_hash = header["rulesVersion"], header["rulesHash"]
    seed, map_hash = header["seed"], header["mapHash"]
    name, version = opponent["name"], opponent["version"]
    if not all(isinstance(field, str) and field for field in (rules, rules_hash, name, version)):
        raise ValueError("expected text rules, rules hash, opponent, and opponent version")
    if type(seed) is not int or type(map_hash) is not int:
        raise ValueError("expected integer seed and map hash")

    score = 0.5 if winner is None else float(winner == seat)
    match = Match(rules, rules_hash, seed, map_hash, name, version, seat)
    return match, score


def load_batch(directory, bot):
    matches = {}
    for path in sorted(directory.glob("*.jsonl")):
        try:
            match, score = read_replay(path, bot)
            if match in matches:
                raise ValueError("duplicate game for the same rules, map, opponent, and seat")
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{path}: {error}") from error
        matches[match] = score
    if not matches:
        raise ValueError(f"{directory} contains no .jsonl replays")
    return matches


def compare(baseline, candidate):
    groups = {}
    common = baseline.keys() & candidate.keys()
    for m in sorted(common):
        if m.seat != 0:
            continue
        swapped = Match(m.rules, m.rules_hash, m.seed, m.map_hash, m.opponent, m.opponent_version, 1)
        if swapped not in common:
            continue
        key = (m.rules, m.rules_hash, m.opponent, m.opponent_version)
        row = groups.setdefault(key, {"sets": 0, "baseline": 0.0, "candidate": 0.0,
                                     "better": 0, "unchanged": 0, "worse": 0})
        a = baseline[m] + baseline[swapped]
        b = candidate[m] + candidate[swapped]
        row["sets"] += 1
        row["baseline"] += a
        row["candidate"] += b
        row["better" if b > a else "worse" if b < a else "unchanged"] += 1

    rows = [{"rules": k[0], "rules_hash": k[1], "opponent": k[2], "version": k[3], **row}
            for k, row in sorted(groups.items())]
    sets = sum(row["sets"] for row in rows)
    return {"baseline_games": len(baseline), "candidate_games": len(candidate),
            "paired_sets": sets, "unpaired_baseline_games": len(baseline) - 2 * sets,
            "unpaired_candidate_games": len(candidate) - 2 * sets, "groups": rows}


def markdown(result):
    lines = ["# Battle Training replay comparison", "",
             f"Complete paired sets: {result['paired_sets']}",
             f"Excluded games: {result['unpaired_baseline_games']} baseline, "
             f"{result['unpaired_candidate_games']} candidate", "",
             "| Rules | Opponent | Sets | Baseline points | Candidate points | Improved | Tied | Regressed |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in result["groups"]:
        rules = escape_cell(f"{row['rules']} ({row['rules_hash']})")
        opponent = escape_cell(f"{row['opponent']} {row['version']}")
        lines.append(f"| {rules} | {opponent} | {row['sets']} | {row['baseline']:g} | {row['candidate']:g} | "
                     f"{row['better']} | {row['unchanged']} | {row['worse']} |")
    return "\n".join(lines)


def escape_cell(value):
    return html.escape(" ".join(value.splitlines())).replace("|", "\\|")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="directory of baseline .jsonl replays")
    parser.add_argument("candidate", type=Path, help="directory of candidate .jsonl replays")
    parser.add_argument("--bot", default="you", help="your name in replay headers (default: you)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    try:
        result = compare(load_batch(args.baseline, args.bot), load_batch(args.candidate, args.bot))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2) if args.format == "json" else markdown(result))
    return 0 if result["paired_sets"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
