from och_pipeline import config


def test_issue_ids_unique_and_ordered():
    ids = [i["id"] for i in config.issues()]
    assert len(ids) == len(set(ids))
    assert ids[0] == "safety"


def test_governance_is_attention_only():
    gov = next(i for i in config.issues() if i["id"] == "governance")
    assert "official" not in gov["voices"]


def test_every_other_issue_has_an_official_voice():
    for issue in config.issues():
        if issue["id"] != "governance":
            assert "official" in issue["voices"], issue["id"]


def test_issue_list_is_final_and_has_nine_issues():
    from och_pipeline.config import load

    assert load("issues")["final"] is True
    assert [i["id"] for i in config.issues()] == [
        "safety",
        "economy",
        "housing",
        "transport",
        "environment",
        "health",
        "education",
        "cost_of_living",
        "governance",
    ]
