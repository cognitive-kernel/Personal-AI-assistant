from self_improvement import GovernanceError, validate_patch_format


def _patch(path="app/sample.py"):
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        "@@ -1 +1 @@\n"
        "-value = 1\n"
        "+value = 2\n"
    )


def test_valid_patch_returns_bounded_metadata():
    result = validate_patch_format(_patch())
    assert result["files"] == ["app/sample.py"]
    assert result["file_count"] == 1
    assert result["bytes"] > 0
    assert len(result["sha256"]) == 64


def test_patch_validation_rejects_traversal_and_non_allowlisted_paths():
    for path in ("../outside.py", ".env", "app/secrets.txt", "app/../outside.py"):
        try:
            validate_patch_format(_patch(path))
        except GovernanceError:
            pass
        else:
            raise AssertionError(f"unsafe path was accepted: {path}")


def test_patch_validation_rejects_binary_and_deletion_patches():
    for patch in ("GIT binary patch", "diff --git a/app/a.py b/app/a.py\nindex abcdef..0000000"):
        try:
            validate_patch_format(patch)
        except GovernanceError:
            pass
        else:
            raise AssertionError("unsafe patch was accepted")


def test_patch_validation_rejects_empty_patch():
    try:
        validate_patch_format("")
    except GovernanceError:
        pass
    else:
        raise AssertionError("empty patch was accepted")
