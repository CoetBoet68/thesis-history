"""Fixed within-pair comparison. Variations of wording are related measurements."""

import hashlib
import json
import random
from pathlib import Path


def plan():
    groups = {
        "select": [
            "Show the {} one",
            "Can we look at the {} item?",
            "Open the {} issue please",
            "I'd like to see the {} one.",
            "Bring up the {} task on that list.",
        ],
        "group": [
            "Group them by status",
            "How many of those are in each status?",
            "Could you split that list by status?",
            "Group these tasks by their status.",
            "Break those down by status for me.",
        ],
        "comments": [
            "Read its comments",
            "What did people say on that ticket?",
            "Can we see the comments on it?",
            "Show its comments, please.",
            "Read the comments for that issue.",
        ],
        "draft": [
            "PR#{}",
            "I meant pull request number {}.",
            "It's PR #{}.",
            "Use pull request #{} please",
            "The number is {}.",
        ],
    }
    rng = random.Random(6312)
    tasks = [
        "List Jira tasks",
        "Can you list the Jira tasks?",
        "Show me our Jira tasks.",
        "Which tasks are in Jira?",
        "Get the list of Jira tasks for this project.",
    ]
    result = []
    for group, forms in groups.items():
        for i, template in enumerate(forms):
            for j in range(5):
                if group == "comments":
                    arg = f"KAN-{28 + i * 5 + j}"
                    seed = f"What is the status of {arg}?"
                elif group == "draft":
                    arg = ["bert", "api", "fe", "llm", "mappers"][j]
                    arg = "thesis-" + arg
                    seed = f"Comment on {arg} that we should review the changes"
                else:
                    arg, seed = (
                        ["first", "second", "third", "fourth", "fifth"][j],
                        tasks[j],
                    )
                q = template.format(arg if group == "select" else 1)
                result.append(
                    dict(
                        group=group,
                        form=i,
                        variant=j,
                        seed=seed,
                        q=q,
                        arg=arg,
                        empty_first=rng.choice([True, False]),
                    )
                )
    rng.shuffle(result)
    return result


def encoded():
    return json.dumps(plan(), indent=2, ensure_ascii=False).encode() + b"\n"


if __name__ == "__main__":
    data = encoded()
    p = Path(__file__).with_name("plan.json")
    if p.exists():
        assert p.read_bytes() == data
    else:
        p.write_bytes(data)
    print(hashlib.sha256(data).hexdigest())
