"""A synthetic project, RedOrbit, built with the real engine. No model is involved."""
from . import hooks, memory, projects

STORY = (
    ("claude", "c0de0001-demo", "Phase 1: task storage and CLI", "Phase 2: priorities and due dates", {
        "completed": ["JSON task store with atomic writes", "add, list and done commands"],
        "decisions": ["Store tasks as JSON with a schema version"],
        "verification": ["11 unit tests pass (scripted example)"],
        "problems": ["No locking: two writers can lose a task"], "pending": ["Priorities and due dates", "Sorting"]}),
    ("codex", "c0de0002-demo", "Phase 2: priorities and due dates", "Phase 3: sorting and migration", {
        "completed": ["Priority and due date fields", "Schema migration from version 1"],
        "verification": ["15 unit tests pass (scripted example)"], "resolved": ["Priorities and due dates"]}),
    ("agy", "c0de0003-demo", "Phase 3: sorting and migration", "Ask whether to add an edit command", {
        "completed": ["Sort by priority and due date"], "verification": ["23 unit tests pass (scripted example)"],
        "resolved": ["Sorting"], "approvals": ["Add an edit command?"]}),
)


def build(config):
    root = config.roots[0]
    directory = root / "redorbit"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "README.md").write_text("# RedOrbit\n\nA synthetic demonstration project.\n", encoding="utf-8")
    project = projects.locate(config, directory, create=True, name="RedOrbit")
    with config.lock("registry"):
        data = projects.registry(config)
        data["projects"][project.name]["demo"] = False
        projects.save_registry(config, data)
    for agent, sid, phase, following, extra in STORY:
        hooks.handle(config, agent, "SessionStart", {}, str(directory), sid)
        memory.save_checkpoint(config, {
            "project": project.name, "agent": agent, "session_id": sid,
            "based_on": memory.state(config, project.id)["rev"], "objective": "A small task manager CLI",
            "phase": phase, "next_action": following, **extra})
        hooks.handle(config, agent, "SessionEnd", {}, str(directory), sid)
    return project
