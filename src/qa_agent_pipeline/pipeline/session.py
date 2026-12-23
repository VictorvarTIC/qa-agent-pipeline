"""Per-run state: the evolving case set, and the [NEW]/[UPD] tagging across iterations.

Feedback iterations rework only the cases the Critic flagged, so the Reflector returns just the
cases it changed or added. The session merges those back by name — an existing name is an update
(``UPD``), a new name is an addition (``NEW``) — and clears the tags at the start of each new
iteration so they always reflect the latest round.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Change, TestCase


@dataclass
class PipelineSession:
    cases: list[TestCase] = field(default_factory=list)

    def apply_reflection(self, reworked: list[TestCase]) -> None:
        """Merge the Reflector's reworked cases into the set, tagging each NEW or UPD."""
        for case in self.cases:
            case.change = Change.NONE
        index_by_name = {case.name: i for i, case in enumerate(self.cases)}
        for case in reworked:
            if case.name in index_by_name:
                case.change = Change.UPD
                self.cases[index_by_name[case.name]] = case
            else:
                case.change = Change.NEW
                self.cases.append(case)
