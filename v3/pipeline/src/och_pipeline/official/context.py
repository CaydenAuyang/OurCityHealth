"""What every official adapter's build step shares: dates, gates, cities and issues."""

from __future__ import annotations

from dataclasses import dataclass, field

from .. import config, gazetteer


def city_parts() -> dict[str, str]:
    """Gazetteer entries that are parts of another city: part id -> city id. The list is the
    one the news thread keeps (``config/news_city_parts.yml``), so every voice agrees."""
    return config.load("news_city_parts")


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
        parts = city_parts()
        return cls(
            as_of=str(release["as_of"]),
            gates=config.load("gates"),
            # a borough or district of another city is not a city of its own (Brooklyn is in
            # New York): it gets no official files and no place in baseline.json
            cities=tuple(c for c in gazetteer.load() if c.id not in parts),
            study_ids=study,
            issues=config.issues(),
        )

    def issue_name(self, issue: str) -> str:
        return next(i["name"] for i in self.issues if i["id"] == issue)

    def official_issues(self) -> list[str]:
        return [i["id"] for i in self.issues if "official" in i["voices"]]
