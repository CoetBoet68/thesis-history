# Conversation history

## Repeat the calculations

Use Git and Python 3.12 with pip and venv. Run these commands in a terminal on macOS or Linux. If you have already checked out `thesis-v1`, start at the third command in the repository root.

```sh
git clone -b thesis-v1 https://github.com/CoetBoet68/thesis-history.git
cd thesis-history
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r evaluation/requirements-test.txt
python -B evaluation/reproduce.py
```

[The dependency list](requirements-test.txt) applies to these checks only. After installation the check runs locally on the saved observations. No other repository, provider account, model download or running service is required. The script verifies [the checksums](SHA256SUMS) before scoring. A successful run ends with `All checks passed.` This means the calculations agree with the recorded results. Individual methods may still miss a performance target.

## Check the results

[The paired conversations](conversations/paired.jsonl) compare the same follow-up with and without a previous turn. The script repeats the analysis by group and checks [the resulting estimates](conversations/results.json). With context 96 of 100 requests were resolved. In empty chats none were resolved. [The shorter ablation](history/context-bridge.jsonl) separately tests the effect of the previous issue.

For the cost of saving a turn, subtract `sink` from `history` for each of the 24 pairs in [the timing record](history/history.jsonl). The final record marks completion. The median difference was 53.4 ms (95% bootstrap interval 50.2–55.0 ms, two-sided sign test p < 0.001).
