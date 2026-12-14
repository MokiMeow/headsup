# MCP `cross_file_context` on take-two

Recorded with the earlier graph-only version of the tool, before it switched to graph then vector; the timings
below are for that version.

Tools the server exposes: `preflight`, `cross_file_context`.

Cursor: `coordinator/loop.py` line 100, right after `self.ledger.`.
First call (indexes the repo once): 2.8 s. Next call: 13 ms.

A limit this shows: `self.ledger` is declared as `ledger: Any` in `Loop.__init__`, so no static analysis can tell its class, and the `Ledger` class is not returned. The tool falls back to definitions reached through the file's imports. On CrossCodeEval the same retriever is scored on 400 cursors, not one.

What the agent receives:

```python
# Here are some relevant code fragments from other files of the repo:

# the below code fragment can be found in:
# coordinator/constraints.py
# class Constraints(InputModel):
#     timezone: Identifier
#     script_rev: int = Field(default=1, ge=1, strict=True)
#     constraints_rev: int = Field(default=1, ge=1, strict=True)
#     people: list[Person] = Field(default_factory=list, max_length=30)
#     locations: list[Location] = Field(default_factory=list, max_length=8)
#     travel_min: dict[Identifier, Minutes] = Field(default_factory=dict, max_length=1000)
#     capabilities: dict[Identifier, FactStatus] = Field(default_factory=dict, max_length=200)
#     scenes: list[Scene] = Field(default_factory=list, max_length=20)
#     commitments: list[Commitment] = Field(default_factory=list, max_length=1000)
#     def valid_timezone(cls, value: str) -> str:
#     def unique_ids(self) -> Constraints:

# the below code fragment can be found in:
# coordinator/constraints.py
# class InputModel(BaseModel):
#     model_config = ConfigDict(extra="forbid", str_max_length=2000, str_strip_whitespace=True, validate_assignment=True)

# the below code fragment can be found in:
# coordinator/ui_models.py
# class State(WireModel):
#     production: Production
#     revisions: Revisions
#     scenes: Annotated[list[Scene], Field(max_length=200)]
#     changes: Annotated[list[Change], Field(max_length=200)]
#     jobs: Annotated[list[Job], Field(max_length=20)]
#     decision: Decision | None
#     releases: Annotated[list[Release], Field(max_length=200)]
#     crew: Annotated[list[CrewMember], Field(max_length=500)]
#     timeline: Annotated[list[TimelineItem], Field(max_length=200)]
#     def keep_required_null_decision(self, handler: SerializerFunctionWrapHandler) -> dict:

# the below code fragment can be found in:
# coordinator/duties.py
# def personal_changes(state: dict[str, Any], workflow: dict[str, Any], manifest: dict[str, Any],
#                      metadata: dict[str, Any]) -> dict[str, list[str]]:
#     result = {}
#     for person in metadata['crew']:
#         confirmed = next((r for r in sorted(state['releases'], key=lambda r: r['number'], reverse=True)
#             if any(a['person'] == person['id'] for a in r['acks']['confirmed'])), None)
#         confirmed_id = workflow.get('confirmed_releases', {}).get(person['id']) or (confirmed['release_id'] if confirmed else None)
#         envelope = workflow['releases'].get(confirmed_id, {}).get('envelope', {})
#         baseline = envelope.get('manifest')
#         prior_person = next((p for p in envelope.get('metadata', {}).get('crew', []) if p['id'] == person['id']), person)

# the below code fragment can be found in:
# coordinator/ui_models.py
# class WireModel(BaseModel):
#     model_config = ConfigDict(extra="forbid", strict=True, str_max_length=4096)
#     def valid_unicode(cls, value: Any) -> Any:

# the below code fragment can be found in:
# coordinator/cards.py
# class CardTransitions:
#     def _card(self, state: dict[str, Any], spec: dict[str, Any], *,
#               expires_at: str | None = None, reissues: int = 0) -> dict[str, Any]:
```
