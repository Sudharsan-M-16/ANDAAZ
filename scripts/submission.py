"""Offline links between the five official criteria, real footage and verified work."""

import json
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import TypedDict

SUBMISSION = Path("docs/submission")
CRITERIA = (
    "Idea and impact",
    "Built on AWS",
    "Design and usability",
    "The execution",
    "The demo video",
)


class Task(TypedDict):
    id: str
    depends_on: list[str]
    status: str
    acceptance: str
    evidence: str


class Registry(TypedDict):
    next_task: str
    tasks: list[Task]


class Mapping(TypedDict):
    criterion: str
    demonstration: str
    scenes: dict[str, float]
    tasks: list[str]
    evidence: list[str]


class Edit(TypedDict):
    shots: list[list[str | float]]
    end: float


def local_path(path: Path) -> Path:
    location = path.resolve()
    if not location.is_relative_to(Path.cwd()) or not location.exists() or path.is_symlink():
        raise ValueError(f"Broken or external local reference in {path.name}")
    return location


def verified_tasks(registry: Registry) -> set[str]:
    tasks = {task["id"]: task for task in registry["tasks"]}
    if len(tasks) != len(registry["tasks"]) or registry["next_task"] not in tasks:
        raise ValueError("Duplicate task or missing next task")
    graph = {key: set(t["depends_on"]) for key, t in tasks.items()}
    if any(not deps <= tasks.keys() for deps in graph.values()):
        raise ValueError("Unknown task dependency")
    verified: set[str] = set()
    try:
        for key in TopologicalSorter(graph).static_order():
            task = tasks[key]
            if task["status"] == "verified":
                if not graph[key] <= verified:
                    raise ValueError(f"Verified task {key} has a blocked dependency")
                if not (task["acceptance"] and task["evidence"] and task.get("result")):
                    raise ValueError(f"Missing task evidence for {key}")
                for link in re.findall(r"evidence/[a-f0-9]{64}\.txt", task["evidence"]):
                    local_path(Path(link))
                verified.add(key)
    except CycleError as exc:
        raise ValueError("Task cycle") from exc
    return verified


def judging(rows: list[Mapping], verified: set[str], edit: Edit) -> None:
    if tuple(row["criterion"] for row in rows) != CRITERIA:
        raise ValueError("Missing or duplicated official criteria")
    starts = {str(shot[1]): float(shot[0]) for shot in edit["shots"]}
    guide = (SUBMISSION / "README.md").read_text()
    for row in rows:
        if not row["demonstration"].strip() or f"| {row['criterion']} |" not in guide:
            raise ValueError("Criterion missing from reviewer guide")
        if not row["tasks"] or not set(row["tasks"]) <= verified or not row["evidence"]:
            raise ValueError("Unverified task or missing evidence")
        for name in row["evidence"]:
            if not local_path(Path(name)).is_file():
                raise ValueError("Missing evidence file")
        if not row["scenes"] or any(
            starts.get(key) != time or not 0 <= time < edit["end"]
            for key, time in row["scenes"].items()
        ):
            raise ValueError("Invalid scene or time")
    film = json.loads(Path("docs/release/film.json").read_bytes())
    aws = rows[1]
    required = {
        "src/andaaz/strands_local.py",
        "docs/release/film-proof.json",
        f"evidence/{film['command_sha256']}.txt",
    }
    if not (
        required <= set(aws["evidence"])
        and {"p2-trace", "p4-film"} <= set(aws["tasks"])
        and {"path", "call", "selected", "reverse", "success", "saved"} <= aws["scenes"].keys()
    ):
        raise ValueError("Strands requires both actual calls and a separate recorded replay")


def check() -> None:
    verified = verified_tasks(json.loads(Path("docs/tasks.json").read_bytes()))
    rows: list[Mapping] = json.loads((SUBMISSION / "judging.json").read_bytes())
    judging(rows, verified, json.loads(Path("scripts/film/edit.json").read_bytes()))
    for path in (Path("README.md"), Path("THIRD_PARTY_NOTICES.md"), *Path("docs").rglob("*.md")):
        for href in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if not href.startswith(("https://", "http://", "#")):
                local_path(path.parent / href.split("#")[0])
    writeup = (SUBMISSION / "writeup.md").read_text()
    metadata = (SUBMISSION / "youtube.txt").read_text()
    title, description = metadata.split("\n\n", 1)
    if not 0 < len(title) <= 100 or not 0 < len(description) <= 5000:
        raise ValueError("Check the upload title and description")
    for path in Path("data/sources").glob("*.json"):
        source = json.loads(path.read_bytes())
        if not all(
            item in description
            for item in (
                source["title"],
                source["creator"],
                source["commons_url"],
                source["original_url"],
                source["license"]["url"],
            )
        ):
            raise ValueError("Missing attribution in video description")
    for copy in (description, writeup):
        if not all(
            item in copy
            for item in (
                "ChatGPT",
                "Codex",
                "AWS Strands Agents",
                "Ollama",
                "CC BY 3.0",
                "independent human review",
                "winter",
            )
        ):
            raise ValueError("Missing credit, qualification or AI disclosure")
    print("All five judging criteria match the film timeline, verified tasks and local evidence.")
    print(
        "Local documents and source credits checked. Owner eligibility and public links are separate."
    )


if __name__ == "__main__":
    check()
