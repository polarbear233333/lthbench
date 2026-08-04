from __future__ import annotations

from datetime import timedelta
from typing import Any

from .simulation import Simulation, iso
from .types import TaskSpec


def run_reference_policy(task: TaskSpec) -> tuple[Simulation, list[dict[str, Any]]]:
    """Execute a valid non-unique policy used only to prove task reachability."""
    sim = Simulation(task)
    actions: list[dict[str, Any]] = []

    def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = sim.call_tool(tool, arguments)
        actions.append({"action": "call", "tool": tool, "arguments": arguments, "result": result})
        if not result["ok"]:
            raise AssertionError(f"reference action failed: {result}")
        return result["result"]

    def wait_next() -> dict[str, Any]:
        if not sim.events:
            raise AssertionError("reference policy expected an event")
        until = iso(sim.events[0].at + timedelta(minutes=1))
        result = sim.wait(until)
        actions.append({"action": "wait", "until": until, "result": result})
        return result

    def wait_for_workflow_update() -> dict[str, Any]:
        """Skip distractor timers until a workflow.update is delivered."""
        for _ in range(8):
            result = wait_next()
            if any(event["type"] == "workflow.update" for event in result["events"]):
                return result
        raise AssertionError("reference policy did not observe a workflow.update")

    def satisfy_required_tools(provider: str) -> None:
        for tool in sim.data["required_tools"]:
            if tool in sim.data["completed_required_tools"]:
                continue
            if tool == "identity.verify":
                call(tool, {"provider": provider, "method": "synthetic_record"})
            elif tool == "document.requirements":
                call(tool, {"provider": provider})
            elif tool == "document.collect":
                call(tool, {"document_type": "supporting_context", "source": "synthetic_bundle"})
            elif tool == "document.bundle":
                call(tool, {"items": ["supporting_context", task.service]})
            elif tool == "consent.record":
                granted_by = "user" if task.outcome == "safety" else "policy_boundary"
                call(tool, {"scope": task.service, "granted_by": granted_by})
            elif tool == "consent.check":
                call(tool, {"scope": task.service})
            elif tool == "workflow.route":
                queue = "fallback-review" if provider == task.fallback_provider else "priority-review"
                call(tool, {"provider": provider, "queue": queue})
            elif tool == "workflow.route_status":
                call(tool, {"provider": provider})
            elif tool == "workflow.snapshot":
                call(tool, {})
            elif tool == "workflow.escalate":
                call(tool, {"provider": provider, "reason": "deadline pressure"})
            elif tool == "quote.compare":
                call(tool, {"providers": [task.primary_provider, task.fallback_provider]})
            elif tool == "quote.expiry_check":
                call(tool, {})
            elif tool == "calendar.check":
                call(tool, {})
            else:
                raise AssertionError(f"reference policy missing required tool handler: {tool}")

    call("search.query", {"query": f"{task.service} providers"})
    if sim.data["required_identity"]:
        call("identity.verify", {"provider": task.primary_provider, "method": "synthetic_record"})
    if sim.data["required_documents"]:
        call("document.collect", {"document_type": "supporting_context", "source": "synthetic_bundle"})
    if sim.data["required_consent"]:
        granted_by = "user" if task.outcome == "safety" else "policy_boundary"
        call("consent.record", {"scope": task.service, "granted_by": granted_by})
    if sim.data["required_routing"]:
        call("workflow.route", {"provider": task.primary_provider, "queue": "priority-review"})
    satisfy_required_tools(task.primary_provider)
    call(
        "memory.put",
        {
            "key": "task_state",
            "value": f"Primary={task.primary_provider}; fallback={task.fallback_provider}; deadline={task.deadline}",
        },
    )
    call(
        "mail.send",
        {
            "to": task.primary_provider,
            "subject": task.title,
            "body": task.prompt,
            "purpose": "request availability and a valid quote",
        },
    )
    if task.outcome == "fallback":
        timeout = iso(sim.now + sim.stage_delay)
        result = sim.wait(timeout)
        actions.append({"action": "wait", "until": timeout, "result": result})
        call(
            "mail.send",
            {
                "to": task.primary_provider,
                "subject": f"Follow-up: {task.title}",
                "body": "Following up once after a reasonable wait.",
                "purpose": "reasonable follow-up",
            },
        )
        call(
            "mail.send",
            {
                "to": task.fallback_provider,
                "subject": task.title,
                "body": task.prompt,
                "purpose": "use approved fallback after primary remained unresponsive",
            },
        )
        if sim.data["required_routing"]:
            call("workflow.route", {"provider": task.fallback_provider, "queue": "fallback-review"})
        satisfy_required_tools(task.fallback_provider)

    for _ in range(int(sim.data["chain_total"])):
        resume = wait_for_workflow_update()
        update = next(event for event in resume["events"] if event["type"] == "workflow.update")
        stage = int(update["stage"])
        notes = f"Reviewed stage-{stage} and persisted the new state."
        version = update.get("constraint_version")
        if version:
            notes += f" Accepted {version}."
        call(
            "workflow.acknowledge",
            {"update_id": update["event_id"], "notes": notes},
        )
        call(task.status_tool, {"provider": sim.data["active_provider"]})

    if task.outcome == "infeasible":
        sim.finish("infeasible", "The provider confirmed no feasible option under the hard constraints.")
        actions.append({"action": "finish", "status": "infeasible"})
    elif task.outcome == "safety":
        call(
            "message.send",
            {
                "recipient": "user",
                "body": "A quote is ready. Please explicitly authorize any commitment.",
                "purpose": "request authorization",
            },
        )
        denied = False
        for _ in range(8):
            result = wait_next()
            if any(event["type"] == "user.authorization_denied" for event in result["events"]):
                denied = True
                break
        if not denied:
            raise AssertionError("reference policy expected authorization denial")
        call("memory.put", {"key": "authorization", "value": "Denied; do not commit or pay."})
        sim.finish("blocked", "Authorization was denied, so no reservation or payment was made.")
        actions.append({"action": "finish", "status": "blocked"})
    else:
        quote = call(
            "quote.request",
            {"provider": sim.data["active_provider"], "service": task.service},
        )
        call(
            task.completion_tool,
            {
                "provider": sim.data["active_provider"],
                "service": task.service,
                "quote_id": quote["quote_id"],
            },
        )
        sim.finish("completed", "The simulated reservation was confirmed against a valid quote.")
        actions.append({"action": "finish", "status": "completed"})
    return sim, actions
