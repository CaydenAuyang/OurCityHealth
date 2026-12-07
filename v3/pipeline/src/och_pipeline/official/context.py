"""What every official adapter's build step shares: dates, gates, cities and issues."""

from __future__ import annotations

from dataclasses import dataclass, field

from .. import config, gazetteer


@dataclass
class Ctx:
    as_of: str
    gates: dict
    cities: tuple  # gazetteer.City
    study_ids: set[str]
    issues: list[dict] = field(default_factory=list)

    @classmethod
    def load(cls) -> Ctx:
        release = config.load("release")
        study = {c["id"] for c in config.load("cities")["cities"]}
        return cls(
            as_of=str(release["as_of"]),
            gates=config.load("gates"),
            cities=gazetteer.load(),
            study_ids=study,
            issues=config.issues(),
        )

    def issue_name(self, issue: str) -> str:
        return next(i["name"] for i in self.issues if i["id"] == issue)

    def official_issues(self) -> list[str]:
        return [i["id"] for i in self.issues if "official" in i["voices"]]
