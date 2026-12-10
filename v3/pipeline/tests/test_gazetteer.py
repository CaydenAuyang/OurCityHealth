from och_pipeline import config, gazetteer


def test_ids_are_unique_and_follow_the_rule():
    cities = gazetteer.load()
    assert len(cities) == 1000
    ids = [c.id for c in cities]
    assert len(set(ids)) == len(ids)
    assert all(gazetteer.CITY_ID_RE.match(i) for i in ids)


def test_examples():
    assert gazetteer.slug("Xi’an") == "xian"
    assert gazetteer.slug("Bogotá") == "bogota"
    assert gazetteer.slug("N'Djamena") == "ndjamena"
    assert gazetteer.slug("Łódź") == "lodz"
    assert gazetteer.slug("Diyarbakır") == "diyarbakir"
    assert gazetteer.slug("Wrocław") == "wroclaw"
    assert gazetteer.slug("Großzschocher") == "grosszschocher"
    by = gazetteer.by_id()
    assert by["barcelona-es"].country_code == "ES"
    assert by["barcelona-ve"].country_code == "VE"
    assert by["hyderabad-in"].name == "Hyderābād"
    assert by["hyderabad-pk"].country_code == "PK"
    assert {"suzhou-cn", "suzhou-cn-2"} <= set(by)
    assert by["leipzig"].name == "Leipzig" and "grosszschocher" not in by
    assert by["suzhou-cn"].population > by["suzhou-cn-2"].population


def test_published_ids_are_kept():
    by = gazetteer.by_id()
    for city in config.load("cities")["cities"]:
        assert city["id"] in by, city["id"]
        g = by[city["id"]]
        assert (g.lat, g.lon) == (city["coordinates"]["lat"], city["coordinates"]["lon"])
