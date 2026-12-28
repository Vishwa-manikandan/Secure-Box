"""Reading package lists of every supported kind."""

from __future__ import annotations

import json

import pytest

from app.scanners.packages import read_packages, without_locked_manifests

NPM_LOCK = json.dumps(
    {
        "lockfileVersion": 3,
        "packages": {
            "": {"name": "app"},
            "packages/ui": {"version": "1.0.0"},
            "node_modules/ui": {"resolved": "packages/ui", "link": True},
            "node_modules/lodash": {"version": "4.17.15"},
            "node_modules/a/node_modules/@s/b": {"version": "2.0.0-rc.1"},
            "node_modules/alias": {"name": "real", "version": "3.0.0"},
        },
    },
    indent=2,
)
NPM_LOCK_V1 = json.dumps(
    {"dependencies": {"a": {"version": "1.0.0", "dependencies": {"b": {"version": "2.0.0"}}}}}
)

CASES: list[tuple[str, str, str, set[tuple[str, str]]]] = [
    (
        "package-lock.json",
        NPM_LOCK,
        "npm",
        {("lodash", "4.17.15"), ("@s/b", "2.0.0-rc.1"), ("real", "3.0.0")},
    ),
    ("package-lock.json", NPM_LOCK_V1, "npm", {("a", "1.0.0"), ("b", "2.0.0")}),
    (
        "yarn.lock",
        '# yarn lockfile v1\n\n"@babel/core@^7.0.0", "@babel/core@^7.1.0":\n  version "7.1.0"\n'
        '\nms@2.0.0:\n  version "2.0.0"\n  dependencies:\n    x "1"\n'
        '\n"old@npm:new@^1.0.0":\n  version "1.2.0"\n',
        "npm",
        {("@babel/core", "7.1.0"), ("ms", "2.0.0"), ("new", "1.2.0")},
    ),
    (
        "yarn.lock",
        '"ms@npm:^2.0.0":\n  version: 2.1.0\n\n"app@workspace:.":\n  version: 0.0.0-use.local\n',
        "npm",
        {("ms", "2.1.0")},
    ),
    (
        "pnpm-lock.yaml",
        "importers:\n  .:\n    dependencies: {}\npackages:\n  '@s/a@1.2.3':\n    x: 1\n"
        "  b@2.0.0(react@18.0.0):\n    x: 1\n  /c/3.0.0:\n    x: 1\nsnapshots:\n  d@1.0.0:\n",
        "npm",
        {("@s/a", "1.2.3"), ("b", "2.0.0"), ("c", "3.0.0")},
    ),
    (
        "bun.lock",
        '{\n  "packages": {\n    "@s/a": ["@s/a@1.0.0", "", {}, "sha512-x"],\n'
        '    "w": ["w@workspace:w"],\n  }\n}\n',
        "npm",
        {("@s/a", "1.0.0")},
    ),
    (
        "poetry.lock",
        '[[package]]\nname = "Zope.Interface"\nversion = "5.0"\n\n[package.dependencies]\n'
        'name = "no"\n\n[metadata]\n',
        "PyPI",
        {("zope-interface", "5.0")},
    ),
    (
        "uv.lock",
        '[[package]]\nname = "app"\nversion = "1.0"\nsource = { editable = "." }\n\n'
        '[[package]]\nname = "jinja2"\nversion = "2.11.2"\nsource = { registry = "x" }\n',
        "PyPI",
        {("jinja2", "2.11.2")},
    ),
    ("Pipfile.lock", '{"default": {"flask": {"version": "==0.12"}}}', "PyPI", {("flask", "0.12")}),
    (
        "Cargo.lock",
        '[[package]]\nname = "mine"\nversion = "0.1.0"\n\n[[package]]\nname = "time"\n'
        'version = "0.1.40"\nsource = "registry+x"\n',
        "crates.io",
        {("time", "0.1.40")},
    ),
    (
        "go.mod",
        "module example.com/me\n\ngo 1.20\n\nrequire github.com/a/b v1.2.3\nrequire (\n"
        "\tgolang.org/x/text v0.3.0 // indirect\n\tgithub.com/c/d v2.0.0+incompatible\n)\n",
        "Go",
        {("github.com/a/b", "1.2.3"), ("golang.org/x/text", "0.3.0"), ("github.com/c/d", "2.0.0")},
    ),
    (
        "Gemfile.lock",
        "PATH\n  remote: .\n  specs:\n    mine (0.1.0)\n\nGEM\n  specs:\n    rails (5.0.0)\n"
        "      rack (~> 2.0)\n    nokogiri (1.10.0-x86_64-linux)\n",
        "RubyGems",
        {("rails", "5.0.0"), ("nokogiri", "1.10.0")},
    ),
    (
        "composer.lock",
        '{"packages": [{"name": "a/b", "version": "v1.0.0"}], "packages-dev": []}',
        "Packagist",
        {("a/b", "1.0.0")},
    ),
    (
        "pom.xml",
        "<project><dependency><groupId>g</groupId><artifactId>a</artifactId>"
        "<version>1.0</version></dependency><dependency><groupId>g</groupId>"
        "<artifactId>b</artifactId><version>${b.version}</version></dependency></project>",
        "Maven",
        {("g:a", "1.0")},
    ),
    (
        "requirements-dev.txt",
        "# note\n-r base.txt\nJinja2[i18n] == 2.11.2 ; python_version > '3'\nflask>=1\n",
        "PyPI",
        {("jinja2", "2.11.2")},
    ),
]


@pytest.mark.parametrize(("name", "text", "ecosystem", "expected"), CASES)
def test_reads_names_and_versions(
    name: str, text: str, ecosystem: str, expected: set[tuple[str, str]]
) -> None:
    content = read_packages(f"app/{name}", text)
    assert content is not None
    assert {(item.name, item.version) for item in content.packages} == expected
    assert {item.ecosystem for item in content.packages} == {ecosystem}


def test_lines_point_at_the_package() -> None:
    content = read_packages("package-lock.json", NPM_LOCK)
    assert content is not None
    lodash = next(item for item in content.packages if item.name == "lodash")
    assert "node_modules/lodash" in NPM_LOCK.splitlines()[lodash.line - 1]

    text = '[project]\nname = "x"\ndependencies = [\n  "a>=1",\n  "jinja2==2.0",\n]\n'
    content = read_packages("pyproject.toml", text)
    assert content is not None
    assert [(item.name, item.line) for item in content.packages] == [("jinja2", 5)]
    assert content.unpinned == 1


def test_ranges_are_a_guess_and_open_ranges_are_not_checked() -> None:
    text = '{"dependencies": {"a": "^1.2.3", "b": "2.0.0", "c": "*", "d": "github:x/y"}}'
    content = read_packages("package.json", text)
    assert content is not None
    assert {(item.name, item.version, item.exact) for item in content.packages} == {
        ("a", "1.2.3", False),
        ("b", "2.0.0", True),
    }
    assert content.unpinned == 2


@pytest.mark.parametrize("name", ["package-lock.json", "pyproject.toml", "composer.lock"])
@pytest.mark.parametrize("text", ["{", "[]", '{"packages": 3}', '{"dependencies": [1]}'])
def test_broken_files_never_stop_a_scan(name: str, text: str) -> None:
    content = read_packages(name, text)
    assert content is not None
    assert content.packages == ()


def test_a_lockfile_replaces_the_manifests_below_it() -> None:
    def item(path: str, text: str):  # type: ignore[no-untyped-def]
        content = read_packages(path, text)
        assert content is not None
        return path, content

    kept = without_locked_manifests(
        [
            item("package.json", '{"dependencies": {"a": "^1.0.0"}}'),
            item("package-lock.json", NPM_LOCK_V1),
            item("packages/ui/package.json", '{"dependencies": {"c": "1.0.0"}}'),
            item("api/pyproject.toml", '[project]\nname="x"\ndependencies=["d==1.0"]\n'),
            item("api/requirements.txt", "e==1.0\n"),
        ]
    )
    assert {package.name for content in kept for package in content.packages} == {
        "a",
        "b",
        "d",
        "e",
    }


def test_other_files_are_not_package_lists() -> None:
    assert read_packages("app.py", "import x") is None
