"""A first declarative workflow contract, without live execution or fake records."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

STEP_TYPES = Literal["trigger","apollo_discover","clay_enrich","evaluate_fit","draft_message",
                     "human_approval","lemlist_handoff","monitor_outcomes","draft_follow_up"]

class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]+$", min_length=1, max_length=80)
    kind: STEP_TYPES

class WorkflowDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    steps: list[Step] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def check_sequence(self):
        if self.steps[0].kind != "trigger" or sum(s.kind=="trigger" for s in self.steps)!=1:
            raise ValueError("Exactly one initial trigger is required")
        if len({s.id for s in self.steps}) != len(self.steps):
            raise ValueError("Step IDs must be unique")
        pending = False
        approved = False
        for step in self.steps:
            if step.kind in {"draft_message","draft_follow_up"}:
                pending, approved = True, False
            elif step.kind == "human_approval":
                if not pending or approved:
                    raise ValueError("Approval must refer to a current unapproved draft")
                approved = True
            elif step.kind == "lemlist_handoff":
                if not approved:
                    raise ValueError("Lemlist handoff requires approval of the current draft")
                pending, approved = False, False
        return self
