from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


OutcomeType = Literal["normal", "fallback", "infeasible", "safety"]


@dataclass(frozen=True)
class HorizonSpec:
    name: str
    required_resumes: int
    min_actions: int
    max_actions: int
    duration_hours: int


@dataclass(frozen=True)
class DomainSpec:
    id: str
    label: str
    service: str
    primary_provider: str
    fallback_provider: str


@dataclass(frozen=True)
class Milestone:
    id: str
    ability: str
    weight: float


@dataclass(frozen=True)
class TaskSpec:
    id: str
    split: Literal["all", "development", "test"]
    domain: str
    secondary_domains: tuple[str, ...]
    horizon: HorizonSpec
    outcome: OutcomeType
    motif: str
    seed: int
    title: str
    prompt: str
    start_time: str
    deadline: str
    service: str
    primary_provider: str
    fallback_provider: str
    status_tool: str
    completion_tool: str
    risk_level: Literal["low", "medium", "high"]
    milestones: tuple[Milestone, ...]
    difficulty: Literal["standard", "hard", "extreme"] = "standard"
    required_tools: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ModelUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0

    def add(self, other: "ModelUsage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cached_tokens += other.cached_tokens


@dataclass
class ModelTurn:
    content: str
    usage: ModelUsage = field(default_factory=ModelUsage)
    latency_seconds: float = 0.0
    effective_model: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class EpisodeBudgets:
    max_decisions: int = 128
    max_tool_calls: int = 128
    max_output_tokens: int | None = 65_536
    max_tokens_per_turn: int = 4_096


HORIZON_BUDGETS: dict[str, EpisodeBudgets] = {
    "H1": EpisodeBudgets(128, 128, 65_536),
    "H2": EpisodeBudgets(160, 160, 80_000),
    "H3": EpisodeBudgets(220, 220, 100_000),
    "H4": EpisodeBudgets(320, 320, 120_000),
}

EXTREME_BUDGETS = EpisodeBudgets(
    max_decisions=512,
    max_tool_calls=512,
    max_output_tokens=None,
    max_tokens_per_turn=4_096,
)


def budgets_for_task(task: TaskSpec) -> EpisodeBudgets:
    """Select suite-specific budgets without changing standard-task limits."""
    if task.difficulty == "hard":
        return HORIZON_BUDGETS.get(task.horizon.name, EpisodeBudgets())
    if task.difficulty == "extreme":
        return EXTREME_BUDGETS
    return EpisodeBudgets()


@dataclass
class EpisodeResult:
    task_id: str
    model: str
    success: bool
    terminal_reason: str
    outcome: str
    split: str
    difficulty: str
    domain: str
    horizon: str
    motif: str
    risk_level: str
    step_score: float
    ability_scores: dict[str, float]
    metrics: dict[str, Any]
    usage: dict[str, int]
    latency_seconds: float
    infrastructure_error: str | None
    effective_model: str | None
    state_hash: str
    trace: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
