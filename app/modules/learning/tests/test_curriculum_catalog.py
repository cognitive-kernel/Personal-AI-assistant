from copy import deepcopy
from urllib.parse import urlsplit

from learning_module.domain.curricula import CURRICULA, get_curriculum, list_curricula


def test_curriculum_catalog_has_valid_topic_and_prerequisite_shapes():
    assert CURRICULA
    for slug, curriculum in CURRICULA.items():
        assert isinstance(slug, str) and slug.strip()
        assert isinstance(curriculum.get("title"), str) and curriculum["title"].strip()
        assert isinstance(curriculum.get("category"), str) and curriculum["category"].strip()
        prerequisites = curriculum.get("prerequisites")
        assert isinstance(prerequisites, list), slug
        assert all(isinstance(item, str) and item.strip() for item in prerequisites), slug
        topics = curriculum.get("topics")
        assert isinstance(topics, list) and topics, slug
        assert all(isinstance(topic, str) and topic.strip() for topic in topics), slug


def test_declared_curriculum_references_are_safe_https_urls():
    for slug, curriculum in CURRICULA.items():
        for reference in curriculum.get("reference_urls", []):
            assert isinstance(reference, dict), slug
            assert isinstance(reference.get("title"), str) and reference["title"].strip(), slug
            assert isinstance(reference.get("url"), str) and reference["url"].strip(), slug
            parsed = urlsplit(reference["url"])
            assert parsed.scheme == "https", (slug, reference["url"])
            assert parsed.hostname, (slug, reference["url"])
            assert parsed.username is None and parsed.password is None, (slug, reference["url"])


def test_curriculum_levels_preserve_every_topic_in_order():
    for slug, catalog_entry in CURRICULA.items():
        curriculum = get_curriculum(slug)
        assert curriculum is not None, slug
        levels = curriculum.get("levels")
        assert [level["level"] for level in levels] == ["beginner", "intermediate", "advanced"], slug
        flattened_topics = [topic for level in levels for topic in level["topics"]]
        assert flattened_topics == catalog_entry["topics"], slug


def test_get_curriculum_returns_independent_topic_collections():
    expected_topics = list(CURRICULA["sql-server"]["topics"])
    expected_prerequisites = list(CURRICULA["sql-server"]["prerequisites"])
    result = get_curriculum("sql-server")
    result["topics"].append("Additional topic")
    result["prerequisites"].append("Additional prerequisite")
    result["levels"][0]["topics"].append("Additional level topic")
    assert CURRICULA["sql-server"]["topics"] == expected_topics
    assert CURRICULA["sql-server"]["prerequisites"] == expected_prerequisites
    fresh = get_curriculum("sql-server")
    assert fresh["topics"] == expected_topics
    assert fresh["prerequisites"] == expected_prerequisites
    assert all("Additional level topic" not in level["topics"] for level in fresh["levels"])


def test_list_curricula_returns_independent_prerequisites():
    expected = list(CURRICULA["sql-server"]["prerequisites"])
    result = next(item for item in list_curricula() if item["slug"] == "sql-server")
    result["prerequisites"].append("Additional prerequisite")
    fresh = next(item for item in list_curricula() if item["slug"] == "sql-server")
    assert fresh["prerequisites"] == expected


def test_get_curriculum_does_not_expose_mutable_reference_metadata(monkeypatch):
    references = [{
        "title": "Test reference",
        "url": "https://docs.example.test/sql",
        "description": "Isolated test metadata",
        "metadata": {"license": {"name": "test-license"}},
    }]
    monkeypatch.setitem(CURRICULA["sql-server"], "reference_urls", deepcopy(references))
    result = get_curriculum("sql-server")
    result["reference_urls"][0]["url"] = "https://mutated.example.test/changed"
    result["reference_urls"][0]["metadata"]["license"]["name"] = "mutated-license"
    result["reference_urls"].append({"title": "Injected", "url": "https://mutated.example.test/"})
    assert get_curriculum("sql-server")["reference_urls"] == references


def test_list_curricula_does_not_expose_nested_reference_metadata(monkeypatch):
    references = [{
        "title": "Test reference",
        "url": "https://docs.example.test/sql",
        "description": "Isolated test metadata",
        "metadata": {"license": {"name": "test-license"}},
    }]
    monkeypatch.setitem(CURRICULA["sql-server"], "reference_urls", deepcopy(references))
    result = next(item for item in list_curricula() if item["slug"] == "sql-server")
    result["reference_urls"][0]["url"] = "https://mutated.example.test/changed"
    result["reference_urls"][0]["metadata"]["license"]["name"] = "mutated-license"
    fresh = next(item for item in list_curricula() if item["slug"] == "sql-server")
    assert fresh["reference_urls"] == references
