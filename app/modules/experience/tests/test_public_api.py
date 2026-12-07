from app.modules.experience import (
    get_retained_knowledge_item,
    normalize_source_url,
    source_checks,
)


def test_experience_host_contracts_are_exported_from_package_api():
    assert callable(get_retained_knowledge_item)
    assert callable(normalize_source_url)
    assert callable(source_checks.refresh_experience_sources)
