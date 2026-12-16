"""Procedural reference implementation for a small animation pipeline."""
import argparse
import csv
import json
from collections import deque
from pathlib import Path

STATES = {"todo", "in_progress", "review", "approved", "rework"}
ALLOWED = {"todo": {"in_progress"}, "in_progress": {"review"},
           "review": {"approved", "rework"}, "rework": {"in_progress"},
           "approved": set()}


def load_tasks(path):
    with open(path, encoding="utf-8", newline="") as stream:
        tasks = [dict(row, deps=row["deps"].split("|") if row["deps"] else [])
                 for row in csv.DictReader(stream)]
    return tasks


def index_tasks(tasks):
    indexed = {}
    for task in tasks:
        if not task["id"] or task["id"] in indexed:
            raise ValueError("duplicate or empty task ID")
        if task["status"] not in STATES:
            raise ValueError("unknown status")
        if len(set(task["deps"])) != len(task["deps"]):
            raise ValueError("duplicate dependency")
        indexed[task["id"]] = task
    for task in tasks:
        if any(dep not in indexed for dep in task["deps"]):
            raise ValueError("unknown dependency")
    return indexed


def topological_order(tasks):
    indexed = index_tasks(tasks)
    outgoing = {key: [] for key in indexed}
    degree = {key: len(task["deps"]) for key, task in indexed.items()}
    for task in tasks:
        for dep in task["deps"]:
            outgoing[dep].append(task["id"])
    queue = deque(key for key in indexed if degree[key] == 0)
    order = []
    while queue:
        key = queue.popleft()
        order.append(key)
        for successor in outgoing[key]:
            degree[successor] -= 1
            if degree[successor] == 0:
                queue.append(successor)
    if len(order) != len(tasks):
        raise ValueError("dependency cycle")
    return order


def ready_tasks(tasks):
    indexed = index_tasks(tasks)
    topological_order(tasks)
    return [t["id"] for t in tasks if t["status"] in {"todo", "rework"}
            and all(indexed[d]["status"] == "approved" for d in t["deps"])]


def latest_approved(versions, asset_id):
    best = None
    seen = set()
    for version in versions:
        if version["status"] not in {"review", "approved", "rejected"}:
            raise ValueError("unknown version status")
        key = (version["asset_id"], int(version["number"]))
        if key in seen or key[1] < 1:
            raise ValueError("duplicate or nonpositive version")
        seen.add(key)
        if version["asset_id"] == asset_id and version["status"] == "approved":
            if best is None or int(version["number"]) > int(best["number"]):
                best = version
    return best


def change_status(tasks, task_id, target, role):
    indexed = index_tasks(tasks)
    topological_order(tasks)
    task = indexed[task_id]
    if target not in ALLOWED[task["status"]]:
        raise ValueError("invalid status transition")
    if target in {"approved", "rework"} and role != "reviewer":
        raise PermissionError("reviewer required")
    if target not in {"approved", "rework"} and role != "artist":
        raise PermissionError("artist required")
    if target == "in_progress" and any(indexed[d]["status"] != "approved"
                                       for d in task["deps"]):
        raise ValueError("dependencies are not approved")
    task["status"] = target
    return task


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=root / "data")
    parser.add_argument("--out", type=Path, default=root / "results/snapshot.json")
    args = parser.parse_args()
    tasks = load_tasks(args.data / "tasks.csv")
    with open(args.data / "versions.csv", encoding="utf-8", newline="") as stream:
        versions = [dict(row, number=int(row["number"])) for row in csv.DictReader(stream)]
    result = {"order": topological_order(tasks), "ready": ready_tasks(tasks),
              "current": latest_approved(versions, "character"), "tasks": tasks,
              "versions": versions}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("order=" + "|".join(result["order"]))
    print("ready=" + "|".join(result["ready"]))
    print("current=" + str(result["current"]["number"] if result["current"] else "none"))


if __name__ == "__main__":
    main()
