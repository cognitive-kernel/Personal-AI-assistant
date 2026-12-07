from app.modules.cloud_resources import MIGRATIONS


def test_cloud_resources_schema_migrations_are_public_package_contract():
    assert MIGRATIONS
    assert [migration.version for migration in MIGRATIONS] == list(
        range(1, len(MIGRATIONS) + 1)
    )
