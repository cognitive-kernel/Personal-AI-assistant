from pathlib import Path

import pytest

from scripts.module_migration.test_scope import expand_module_test_scope


def _write_manifest(root: Path, module: str, content: str = "[module]\nname='test'\n") -> None:
    module_dir = root / module
    module_dir.mkdir(parents=True, exist_ok=True)
    (module_dir / "module.toml").write_text(content, encoding="utf-8")


def test_scope_includes_direct_dependencies_and_direct_consumers_only(tmp_path: Path):
    _write_manifest(
        tmp_path,
        "alpha",
        "[module]\nname='alpha'\n[optional_dependencies.storage]\ntarget_module='storage'\n",
    )
    _write_manifest(
        tmp_path,
        "storage",
        "[module]\nname='storage'\n[dependencies.learning]\noptional=true\n",
    )
    _write_manifest(tmp_path, "learning")

    assert expand_module_test_scope(
        tmp_path, ["alpha", "storage", "learning"], ["alpha"]
    ) == ["alpha", "storage"]


def test_scope_includes_direct_consumer_when_changed_module_is_its_dependency(tmp_path: Path):
    _write_manifest(
        tmp_path,
        "consumer",
        "[module]\nname='consumer'\n[optional_dependencies.storage]\ntarget_module='storage'\n",
    )
    _write_manifest(tmp_path, "storage")
    _write_manifest(tmp_path, "unrelated")

    assert expand_module_test_scope(
        tmp_path, ["consumer", "storage", "unrelated"], ["storage"]
    ) == ["consumer", "storage"]


def test_scope_is_one_hop_when_selected_module_has_multiple_neighbors(tmp_path: Path):
    _write_manifest(
        tmp_path,
        "alpha",
        "[module]\nname='alpha'\n[optional_dependencies.storage]\ntarget_module='storage'\n",
    )
    _write_manifest(
        tmp_path,
        "storage",
        "[module]\nname='storage'\n[optional_dependencies.learning]\ntarget_module='learning'\n",
    )
    _write_manifest(tmp_path, "learning")

    assert expand_module_test_scope(
        tmp_path, ["alpha", "storage", "learning"], ["alpha"]
    ) == ["alpha", "storage"]


def test_scope_does_not_expand_empty_or_unknown_selection(tmp_path: Path):
    _write_manifest(tmp_path, "alpha")
    assert expand_module_test_scope(tmp_path, ["alpha"], []) == []
    with pytest.raises(ValueError, match="Unknown selected modules"):
        expand_module_test_scope(tmp_path, ["alpha"], ["missing"])


def test_scope_fails_closed_when_any_manifest_is_missing(tmp_path: Path):
    _write_manifest(tmp_path, "alpha")
    with pytest.raises(ValueError, match="Cannot determine dependencies for beta"):
        expand_module_test_scope(tmp_path, ["alpha", "beta"], ["alpha"])
