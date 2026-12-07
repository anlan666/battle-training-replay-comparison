# Battle Training replay comparison

Before uploading a new controller to [Battle Training](https://battle.training/), compare two builds against the same map seeds and opponent versions, from both starting sides. The tool reads the JSONL exported by the [official local simulator](https://battle.training/docs) and creates a Markdown table or a JSON report for CI. It runs locally without a Battle Training account, wallet, API key or third-party Python packages.

## Run a comparison

Save the official `local-test.mjs` and `arena-sim.mjs` in the same folder. Use the same simulator and rules for both runs, and export to empty directories. You need Node.js for the simulator and Python 3.10 or later for the comparison.

```sh
node local-test.mjs old-controller.js --rules s3 --seeds 4 --vs brawler,holder,hunter --save baseline-replays
node local-test.mjs new-controller.js --rules s3 --seeds 4 --vs brawler,holder,hunter --save candidate-replays
python3 report.py baseline-replays candidate-replays
python3 report.py baseline-replays candidate-replays --format json
```

For public ladder replay exports with named players, use `--bot your-bot-name`. Keep replays from one version in each folder. The comparator requires both sides to be present in both batches for a set to count. It matches the ruleset and its hash, map seed and hash, opponent name and version, and player seat. A win scores one point and a draw scores half a point. The report shows games excluded from matched sets. Duplicate games, malformed replays and ambiguous player names are errors. An otherwise valid run with no paired sets exits with status 1.

## Verified example

Four seeds against each of three stock opponents produced 24 games per build under rules `s3.0.1`. The official simulator re-simulated and verified all 48 game replays. The comparator found 12 complete paired sets. It found 10 improved sets, one tie and one regression, against the `hunter` opponent. The game log therefore still had a concrete regression to investigate even though total points improved from 5 to 22.

The simulator verifies replay hashes; the comparator reads the resulting replays and does not repeat simulation. These sample results are from local games against stock opponents and carry no claim about official ladder rank.
