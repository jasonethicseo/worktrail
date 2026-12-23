"""공개 트리는 allowlist 밖의 새 파일을 자동으로 싣지 않는다."""
from __future__ import annotations

import pytest

from tools.public_manifest import build_manifest


def test_허용한_파일과_폴더만_가고_예외는_다시_빠진다():
    tracked = [
        "README.md",
        "casebook/core/worktrail.py",
        "casebook/private_note.py",
        "tests/test_worktrail.py",
        "tools/hooks/install_git_hook.sh",
        "tools/deploy.sh",
        "new-private-file.txt",
    ]
    includes = ["README.md", "casebook/", "tests/", "tools/hooks/"]
    excludes = ["casebook/private_note.py"]

    assert build_manifest(tracked, includes, excludes) == [
        "README.md",
        "casebook/core/worktrail.py",
        "tests/test_worktrail.py",
        "tools/hooks/install_git_hook.sh",
    ]


def test_추적되지_않은_allowlist_항목은_오타로_보고_거절한다():
    with pytest.raises(ValueError, match="missing/"):
        build_manifest(["README.md"], ["README.md", "missing/"], [])


def test_소개와_광고만_공개에서_빠진다():
    from pathlib import Path

    from tools.public_manifest import read_rules

    root = Path(__file__).resolve().parents[1]
    prefix = "web/landing/film/"
    private = ["index.html", "worktrail-intro.mp4", "poster.jpg",
               "promo.html", "worktrail-promo.mp4", "promo-poster.jpg"]
    public = ["restore.html", "worktrail-restore.mp4", "restore-poster.jpg",
              "live.html", "worktrail-live.mp4", "live-poster.jpg"]
    tracked = [prefix + name for name in private + public]
    rules = read_rules(root / "deploy/public-exclude.txt")
    assert build_manifest(tracked, ["web/landing/"], rules) == [prefix + name for name in public]
    assert all((root / prefix / name).is_file() for name in public)
    has_sources = (root / "tools/film_render.mjs").is_file()
    for name in private:
        assert (root / prefix / name).is_file() == has_sources, name
