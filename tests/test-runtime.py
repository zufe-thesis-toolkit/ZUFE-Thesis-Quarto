"""Check the project image, editor startup, and installed runtime receipt."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path("/opt/zufe")
BASE_IMAGE = next(
    line.split("=", 1)[1] for line in (ROOT / ".docker/Dockerfile.local").read_text().splitlines()
    if line.startswith("ARG BASE_IMAGE=")
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(RUNTIME.is_dir(), "Requires the Quarto verification image")
class RuntimeMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        metadata = RUNTIME / "runtime.json"
        if not metadata.is_file():
            raise RuntimeError("Runtime build metadata is missing; rebuild the verification image")
        cls.receipt = json.loads(metadata.read_text())

    def test_recorded_tool_versions_match_executables(self):
        self.assertEqual(self.receipt["schema_version"], 1)
        for tool in ("quarto", "quarto typst", "uv", "python3"):
            with self.subTest(tool=tool):
                actual = subprocess.check_output(
                    [*tool.split(), "--version"], text=True, stderr=subprocess.STDOUT).strip()
                self.assertEqual(self.receipt["versions"][tool], actual)
        self.assertEqual(self.receipt["versions"]["quarto typst"].split()[1], "0.15.1")
        for tool in ("git", "ps", "pdftoppm"):
            self.assertIsNotNone(shutil.which(tool), f"Missing editor or Word tool: {tool}")
        for tool in ("xelatex", "biber", "latexmk", "kpsewhich"):
            self.assertIsNone(shutil.which(tool), f"Unexpected TeX dependency: {tool}")
        self.assertEqual(self.receipt["tools"]["quarto"]["version"],
                         self.receipt["versions"]["quarto"])
        self.assertTrue(self.receipt["versions"]["uv"].startswith(
            "uv " + self.receipt["tools"]["uv"]["version"]))

    def test_preview_runtime_can_initialize_its_cache_as_workspace_owner(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "probe.ts"
            script.write_text('console.log("preview ready")\n')
            output = subprocess.check_output(["quarto", "run", str(script)], text=True)
            self.assertIn("preview ready", output)

    def test_editor_manifest_matches_pinned_base_and_build_inputs(self):
        folder = ROOT / ".docker"
        self.assertEqual((RUNTIME / "editor/quarto.sh").read_bytes(), (folder / "quarto.sh").read_bytes())
        manifest = RUNTIME / f"inputs-{BASE_IMAGE.split('@')[-1]}.sha256"
        self.assertIn(str(manifest), self.receipt["files_sha256"])
        entries = {line.split("  ", 1)[1] for line in manifest.read_text().splitlines()}
        self.assertEqual(entries, {"Dockerfile.local", "prefetch.py", "quarto.sh", "fonts.conf",
                                   "fonts/setup.py", "fonts/sources.json",
                                   "fonts/README.md", "fonts/licenses/corefonts.txt"})
        subprocess.run(["sha256sum", "--check", "--status", str(manifest)], cwd=folder, check=True)

    def test_runtime_sources_match_receipt(self):
        recorded = self.receipt["files_sha256"]
        required = {
            "/opt/zufe/Dockerfile.local", "/opt/zufe/debian-packages.txt",
            "/opt/zufe/tool-downloads.json", "/etc/fonts/conf.d/99-zufe-fonts.conf",
        }
        required.update(str(path) for folder in (RUNTIME / "fonts", Path("/fonts"))
                        for path in folder.rglob("*")
                        if path.is_file() and "__pycache__" not in path.parts)
        self.assertTrue(required <= recorded.keys(), f"Unrecorded runtime files: {required - recorded.keys()}")
        for name, expected in recorded.items():
            with self.subTest(file=name):
                self.assertEqual(digest(Path(name)), expected)
        self.assertEqual(json.loads((RUNTIME / "tool-downloads.json").read_text()), self.receipt["tools"])

    def test_verification_dependencies_match_lock(self):
        expected = subprocess.check_output([
            "uv", "export", "--offline", "--script", "scripts/verify.py", "--locked",
            "--format", "requirements.txt", "--no-header", "--no-annotate",
        ], cwd=ROOT, text=True)
        self.assertEqual((ROOT / ".docker/requirements.txt").read_text(), expected)
        lock = tomllib.loads((ROOT / "scripts/verify.py.lock").read_text())
        for package in lock["package"]:
            with self.subTest(package=package["name"]):
                self.assertEqual(importlib.metadata.version(package["name"]), package["version"],
                                 "Verification dependencies changed; rebuild the verification image")

    def test_fontconfig_finds_original_and_latin_modern_faces(self):
        listing = subprocess.check_output(
            ["fc-list", "--format=%{file}\t%{postscriptname}\n"], text=True)
        installed = {Path(filename): name for line in listing.splitlines()
                     for filename, name in [line.split("\t", 1)] if filename.startswith("/fonts/")}
        self.assertEqual(set(installed.values()), {
            "SimSun", "SimHei", "KaiTi", "FangSong", "LiSu", "TimesNewRomanPSMT",
            "TimesNewRomanPS-BoldMT", "TimesNewRomanPS-ItalicMT", "TimesNewRomanPS-BoldItalicMT",
            "LMMono9-Regular", "LMMono12-Regular", "LMSans10-Regular", "LatinModernMath-Regular",
        })
        self.assertEqual(len(installed), 13)
        self.assertFalse(Path("/fonts").stat().st_mode & 0o222)
        for path in installed:
            with self.subTest(font=path.name):
                self.assertFalse(path.stat().st_mode & 0o222)
                self.assertTrue(os.access(path, os.R_OK))
                self.assertEqual(digest(path), self.receipt["files_sha256"][str(path)])
        self.assertEqual(set(Path("/fonts").iterdir()), set(installed))

    def test_embedded_typst_resolves_fonts_with_or_without_project_font_paths(self):
        self.assertEqual(os.environ["TYPST_FONT_PATHS"], "/fonts")
        expected = {"SimSun", "SimHei", "KaiTi", "FangSong", "LiSu", "Times New Roman",
                    "Latin Modern Math", "Latin Modern Mono 9", "Latin Modern Mono 12",
                    "Latin Modern Sans"}
        # Quarto may replace TYPST_FONT_PATHS with the extension's font directory.
        with tempfile.TemporaryDirectory() as empty:
            for directory, args in [("/fonts", ["--ignore-system-fonts"]), (empty, [])]:
                with self.subTest(directory=directory):
                    listing = subprocess.check_output(
                        ["quarto", "typst", "fonts", *args], text=True, stderr=subprocess.STDOUT,
                        env={**os.environ, "TYPST_FONT_PATHS": directory})
                    missing = expected - set(listing.splitlines())
                    self.assertFalse(missing, f"Typst cannot find {sorted(missing)}")

    def test_debian_package_inventory_matches_installed_runtime(self):
        inventory = RUNTIME / "debian-packages.txt"
        actual = subprocess.check_output(["dpkg-query", "-W"])
        self.assertEqual(actual, inventory.read_bytes())
        self.assertFalse(list(Path("/var/cache/apt/archives").glob("*.deb")),
                         "Downloaded packages must stay outside the runtime image")
        self.assertFalse(list(Path("/var/lib/apt/lists").glob("*_Packages*")),
                         "APT indexes must stay outside the runtime image")
        self.assertFalse(Path("/usr/bin/aria2c").exists(),
                         "The build-only downloader must stay outside the runtime image")


class ComposeBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import yaml

        cls.configuration = yaml.safe_load((ROOT / ".docker/compose.yaml").read_text())
        cls.services = cls.configuration["services"]

    def test_compose_builds_locally_and_mounts_only_the_workspace(self):
        self.assertEqual(set(self.services), {"render"})
        render = self.services["render"]
        self.assertEqual(render["image"], "${ZUFE_QUARTO_IMAGE:-zufe-quarto:local}")
        self.assertEqual(render["pull_policy"], "never")
        context = ROOT / ".docker" / render["build"]["context"]
        self.assertEqual((context / render["build"]["dockerfile"]).resolve(), ROOT / ".docker/Dockerfile.local")
        self.assertNotIn(render["user"], ("root", "0", 0))
        self.assertEqual(render["command"][:2], ["quarto", "render"])
        self.assertEqual(render["working_dir"], "/work")
        self.assertNotIn("volumes", self.configuration)
        self.assertEqual(len(render["volumes"]), 1)
        project_mount = render["volumes"][0]
        self.assertEqual((project_mount["type"], project_mount["target"]), ("bind", "/work"))
        self.assertFalse(project_mount["bind"]["create_host_path"])
        self.assertFalse(project_mount.get("read_only", False))

    def test_editor_builds_local_image_and_uses_its_installed_fonts(self):
        editor = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())
        self.assertEqual(editor["initializeCommand"], '"${localWorkspaceFolder}/.docker/build.cmd" --editor')
        self.assertEqual(editor["image"], "zufe-quarto:editor")
        self.assertFalse(editor.get("mounts"), "Image fonts must not be hidden by a volume")
        self.assertEqual(editor["workspaceMount"], "source=${localWorkspaceFolder},target=/work,type=bind")
        self.assertEqual(editor["workspaceFolder"], "/work")
        self.assertNotIn(editor["remoteUser"], ("root", "0", 0))
        self.assertEqual(editor["postAttachCommand"], ["sh", "/opt/zufe/editor/quarto.sh"])
        self.assertNotIn("extensions", editor["customizations"]["vscode"])


class RegistryBootstrapTests(unittest.TestCase):
    REGISTRIES = ("ghcr.io", "ghcr.nju.edu.cn", "m.daocloud.io/ghcr.io")
    DRIVER = r'''
import json, os, sys
from pathlib import Path

tool, *args = sys.argv[1:]
config_file = Path(os.environ['ZUFE_MOCK_CONFIG'])
config = json.loads(config_file.read_text(encoding='utf-8'))
cached = config.setdefault('cached', {})
with Path(os.environ['ZUFE_MOCK_LOG']).open('a', encoding='utf-8') as log:
    log.write(json.dumps({'tool': tool, 'args': args, 'image': os.getenv('ZUFE_QUARTO_IMAGE'),
                          'builder': os.getenv('BUILDX_BUILDER'), 'context': os.getenv('DOCKER_CONTEXT')}) + '\n')
if tool == 'curl':
    status = config.get('probes', {}).get(args[-1].split('/')[2], 503)
    if status < 0:
        sys.exit(-status)
    print(status, end='')
elif args[0] == 'version':
    if config.get('engine_down'):
        sys.exit(1)
    print('linux/arm64')
elif args == ['compose', 'version']:
    sys.exit(config.get('compose_exit', 0))
elif args[0] == 'run':
    sys.exit(config.get('verify_exit', 0))
elif args[:2] == ['image', 'inspect']:
    if args[-1] not in cached:
        sys.exit(1)
    print(cached[args[-1]])
elif args[0] == 'pull':
    if args[-1] in config.get('pull_fail', []):
        sys.exit(1)
    cached[args[-1]] = args[args.index('--platform') + 1]
elif args[0] == 'tag':
    if config.get('tag_exit'):
        sys.exit(config['tag_exit'])
    cached[args[2]] = cached[args[1]]
    if not config.get('classic_store'):
        cached[args[2] + '@' + args[1].split('@')[-1]] = cached[args[1]]
elif args[:2] == ['image', 'rm']:
    del cached[args[-1]]
elif args[0] == 'build':
    if os.getenv('BUILDX_BUILDER'):
        sys.exit(91)
    sys.exit(config.get('build_exit', 0))
elif args[0] != 'compose':
    sys.exit(99)
config_file.write_text(json.dumps(config), encoding='utf-8')
'''

    def setUp(self):
        self.workspace = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="zufe registry 空格 ")))
        docker_files = self.workspace / ".docker"
        docker_files.mkdir()
        for name in ("build.cmd", "build.sh", "Dockerfile.local", "registries.txt"):
            shutil.copy2(ROOT / ".docker" / name, docker_files / name)
        self.entry = docker_files / "build.cmd"
        self.assertRegex(BASE_IMAGE, r"^ghcr\.io/zufe-thesis-toolkit/zufe-quarto-base@sha256:[0-9a-f]{64}$")
        self.base = BASE_IMAGE.removeprefix("ghcr.io/")
        self.local_base = "zufe-quarto-base:local@" + self.base.split("@")[-1]
        self.bin = self.workspace / "bin"
        self.bin.mkdir()
        (self.bin / "driver.py").write_text(self.DRIVER, encoding="utf-8")
        for tool in ("docker", "curl"):
            if os.name == "nt":
                shim = self.bin / f"{tool}.cmd"
                shim.write_text(f'@echo off\n@"%ZUFE_MOCK_PYTHON%" "%~dp0driver.py" {tool} %*\n'
                                '@exit /b %errorlevel%\n', encoding="ascii")
            else:
                shim = self.bin / tool
                shim.write_text(f'#!/bin/sh\nexec "$ZUFE_MOCK_PYTHON" "$(dirname "$0")/driver.py" {tool} "$@"\n',
                                encoding="utf-8")
                shim.chmod(0o755)

    def select_base(self, value):
        path = self.workspace / ".docker/Dockerfile.local"
        lines = path.read_text().splitlines()
        path.write_text("\n".join(f"ARG BASE_IMAGE={value}" if line.startswith("ARG BASE_IMAGE=")
                                  else line for line in lines) + "\n")

    def run_bootstrap(self, config, *, arguments=(), environment=None):
        config_file, log_file = self.workspace / "config.json", self.workspace / "calls.jsonl"
        config_file.write_text(json.dumps(config), encoding="utf-8")
        log_file.write_text("", encoding="utf-8")
        env = {key: value for key, value in os.environ.items()
               if key not in {"DOCKER_DEFAULT_PLATFORM", "ZUFE_BASE_REGISTRY", "ZUFE_QUARTO_IMAGE"}}
        env.update(PATH=str(self.bin) + os.pathsep + env.get("PATH", ""),
                   ZUFE_MOCK_PYTHON=sys.executable, ZUFE_MOCK_CONFIG=str(config_file),
                   ZUFE_MOCK_LOG=str(log_file), PYTHONIOENCODING="utf-8")
        env.update(environment or {})
        command = ([env.get("COMSPEC", "cmd.exe"), "/d", "/c", str(self.entry), *arguments]
                   if os.name == "nt" else ["sh", "-c", shlex.join([str(self.entry), *arguments])])
        result = subprocess.run(command, cwd=self.workspace, env=env, text=True,
                                encoding="utf-8", errors="replace", capture_output=True, timeout=30)
        self.calls = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
        for call in self.calls:
            args = call["args"]
            if call["tool"] == "curl":
                self.assertEqual(args[args.index("--connect-timeout") + 1], "6")
                self.assertEqual(args[args.index("--max-time") + 1], "6")
                self.assertEqual(args[args.index("--write-out") + 1], "%{http_code}")
            elif args[0] in {"pull", "build"}:
                self.assertFalse({"--connect-timeout", "--max-time"}.intersection(args))
        return result

    def commands(self, command):
        return [call["args"] for call in self.calls
                if call["tool"] == ("curl" if command == "curl" else "docker")
                and (command == "curl" or call["args"][0] == command)]

    def assert_selected(self, registry, image="zufe-quarto:local", *, keep_reference=False):
        builds = self.commands("build")
        self.assertEqual(len(builds), 1)
        args = builds[0]
        expected_base = f"{registry}/{self.base}" if keep_reference else self.local_base
        self.assertEqual(args[args.index("--build-arg") + 1], f"BASE_REF={expected_base}")
        self.assertEqual(args[args.index("--tag") + 1], image)
        target = "editor" if image == "zufe-quarto:editor" else "local"
        self.assertEqual(args[args.index("--target") + 1], target)
        self.assertEqual(args[args.index("--file") + 1], ".docker/Dockerfile.local")
        self.assertEqual(args[args.index("--platform") + 1], "linux/arm64")
        selected = f"{registry}/{self.base}" if registry else self.local_base
        self.assertEqual(self.commands("tag"), [["tag", selected, "zufe-quarto-base:local"]])
        removed = [args for args in self.commands("image") if args[1] == "rm"]
        self.assertEqual(removed, [["image", "rm", f"{registry}/{self.base}"]]
                         if registry and not keep_reference else [])

    def test_engine_is_required_even_with_platform_override(self):
        for env in ({}, {"DOCKER_DEFAULT_PLATFORM": "linux/amd64"}):
            with self.subTest(env=env):
                result = self.run_bootstrap({"engine_down": True}, environment=env)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Cannot reach Docker", result.stderr)
                self.assertEqual([call["args"][0] for call in self.calls], ["version"])

    def test_source_stage_build_skips_registry_and_renders(self):
        self.select_base("base")
        result = self.run_bootstrap({}, arguments=("--render",), environment={"BUILDX_BUILDER": "external"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["args"][0] for call in self.calls], ["version", "compose", "build", "compose"])
        self.assertIn("BASE_REF=base", self.commands("build")[0])
        args = self.commands("build")[0]
        self.assertEqual(args[args.index("--target") + 1], "local")
        self.assertEqual(self.commands("compose")[-1], ["compose", "-f", ".docker/compose.yaml", "run", "--rm", "render"])

    def test_source_stage_reuses_verified_editor(self):
        self.select_base("base")
        result = self.run_bootstrap({"cached": {"zufe-quarto:editor": "linux/arm64"}}, arguments=("--editor",))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["args"][0] for call in self.calls], ["version", "image", "run"])
        self.assertEqual(self.commands("run")[0][-1], "/opt/zufe/inputs-base.sha256")

    def test_editor_does_not_reuse_or_replace_the_render_image(self):
        self.select_base("base")
        result = self.run_bootstrap({"cached": {"zufe-quarto:local": "linux/arm64"}}, arguments=("--editor",))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.commands("run"), [])
        args, = self.commands("build")
        self.assertEqual(args[args.index("--target") + 1], "editor")
        self.assertEqual(args[args.index("--tag") + 1], "zufe-quarto:editor")

    def test_unpinned_remote_reference_is_rejected_before_download(self):
        self.select_base("zufe-thesis-toolkit/zufe-quarto-base:latest")
        result = self.run_bootstrap({})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([call["args"][0] for call in self.calls], ["version"])

    def test_missing_compose_only_blocks_render_before_any_download(self):
        config = {"compose_exit": 1, "cached": {self.local_base: "linux/arm64"}}
        result = self.run_bootstrap(config, arguments=("--render",))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Compose is required", result.stderr)
        self.assertEqual([call["args"][0] for call in self.calls], ["version", "compose"])
        for args in ((), ("--editor",)):
            result = self.run_bootstrap(config, arguments=args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.commands("compose"), [])

    def test_cached_digest_skips_probes_and_pulls(self):
        registry = self.REGISTRIES[1]
        result = self.run_bootstrap({"cached": {f"{registry}/{self.base}": "linux/arm64"}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.commands("curl"), [])
        self.assertEqual(self.commands("pull"), [])
        self.assert_selected(registry)

    def test_verified_local_digest_retags_alias_without_downloads(self):
        result = self.run_bootstrap({"cached": {self.local_base: "linux/arm64",
                                               "zufe-quarto-base:local": "linux/amd64"}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.commands("curl"), [])
        self.assertEqual(self.commands("pull"), [])
        self.assert_selected(None)

    def test_external_builder_does_not_override_the_current_daemon(self):
        result = self.run_bootstrap({"cached": {self.local_base: "linux/arm64"}},
                                    environment={"BUILDX_BUILDER": "unavailable-external-builder",
                                                 "DOCKER_CONTEXT": "desktop-linux"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_selected(None)
        build = next(call for call in self.calls if call["args"][0] == "build")
        self.assertIsNone(build["builder"])
        self.assertEqual(build["context"], "desktop-linux")
        self.assertNotIn("--builder", build["args"])

    def test_stale_or_wrong_platform_alias_is_replaced(self):
        for platform, reference in [("linux/arm64", "zufe-quarto-base:local@sha256:" + "0" * 64),
                                    ("linux/amd64", self.local_base)]:
            with self.subTest(platform=platform):
                result = self.run_bootstrap({"cached": {reference: platform}, "probes": {"ghcr.io": 200}})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(self.commands("pull")), 1)
                self.assert_selected("ghcr.io")

    def test_classic_store_retains_the_reference_needed_to_prove_its_digest(self):
        result = self.run_bootstrap({"classic_store": True, "probes": {"ghcr.io": 200}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_selected("ghcr.io", keep_reference=True)

    def test_failed_retag_keeps_the_download_and_never_builds(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": 200}, "tag_exit": 1})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands("build"), [])
        self.assertFalse(any(args[1] == "rm" for args in self.commands("image")))

    def test_wrong_architecture_cache_still_pulls_the_requested_platform(self):
        reference = f"ghcr.io/{self.base}"
        result = self.run_bootstrap({"cached": {reference: "linux/amd64"}, "probes": {"ghcr.io": 200}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(self.commands("curl")), 1)
        self.assertEqual(self.commands("pull"), [["pull", "--platform", "linux/arm64", reference]])
        self.assert_selected("ghcr.io")

    def test_ghcr_accepts_registry_success_and_auth_challenge(self):
        for status in (200, 401):
            with self.subTest(status=status):
                result = self.run_bootstrap({"probes": {"ghcr.io": status}})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(self.commands("curl")), 1)
                self.assertEqual([args[-1] for args in self.commands("pull")], [f"ghcr.io/{self.base}"])
                self.assert_selected("ghcr.io")

    def test_probe_timeout_and_http_failure_advance_to_third_registry(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": -28, "ghcr.nju.edu.cn": 503, "m.daocloud.io": 401}})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([args[-1] for args in self.commands("curl")],
                         [f"https://{registry.split('/')[0]}/v2/" for registry in self.REGISTRIES])
        self.assertEqual([args[-1] for args in self.commands("pull")], [f"{self.REGISTRIES[2]}/{self.base}"])
        self.assert_selected(self.REGISTRIES[2])

    def test_failed_pull_tries_the_next_registry(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": 401, "ghcr.nju.edu.cn": 200},
                                     "pull_fail": [f"ghcr.io/{self.base}"]})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([args[-1] for args in self.commands("pull")],
                         [f"{registry}/{self.base}" for registry in self.REGISTRIES[:2]])
        self.assertEqual(len(self.commands("curl")), 2)
        self.assert_selected(self.REGISTRIES[1])

    def test_unavailable_registries_never_start_a_build(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": 503, "ghcr.nju.edu.cn": -28, "m.daocloud.io": 403}})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.commands("curl")), 3)
        self.assertEqual(self.commands("pull"), [])
        self.assertEqual(self.commands("build"), [])

    def test_explicit_registry_allows_one_engine_pull_after_probe_failure(self):
        registry = self.REGISTRIES[2]
        image = f"{registry}/{self.base}"
        for fails in ([], [image]):
            with self.subTest(fails=fails):
                result = self.run_bootstrap({"probes": {"m.daocloud.io": -28}, "pull_fail": fails},
                                            environment={"ZUFE_BASE_REGISTRY": registry})
                self.assertEqual(result.returncode == 0, not fails)
                self.assertIn("Registry probe failed", result.stderr)
                self.assertEqual(self.commands("pull"), [["pull", "--platform", "linux/arm64", image]])
                if fails:
                    self.assertIn("could not pull", result.stderr)
                    self.assertEqual(self.commands("build"), [])
                else:
                    self.assert_selected(registry)

    def test_font_build_failure_does_not_switch_registry_or_render(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": 200}, "build_exit": 47}, arguments=("--render",))
        self.assertEqual(result.returncode, 47, result.stdout + result.stderr)
        self.assertEqual(len(self.commands("curl")), 1)
        self.assertEqual(len(self.commands("pull")), 1)
        self.assert_selected("ghcr.io")
        self.assertEqual(self.commands("compose"), [["compose", "version"]])

    def test_forced_registry_and_custom_image_are_used_for_render(self):
        result = self.run_bootstrap({"probes": {"ghcr.nju.edu.cn": 200}}, arguments=("--render",),
                                    environment={"ZUFE_BASE_REGISTRY": "ghcr.nju.edu.cn",
                                                 "ZUFE_QUARTO_IMAGE": "zufe-custom:preview"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        remote_inspects = [args[-1] for args in self.commands("image")
                           if args[1] == "inspect" and args[-1] != self.local_base]
        self.assertEqual(remote_inspects, [f"ghcr.nju.edu.cn/{self.base}"])
        self.assertEqual([args[-1] for args in self.commands("curl")], ["https://ghcr.nju.edu.cn/v2/"])
        self.assert_selected("ghcr.nju.edu.cn", "zufe-custom:preview")
        self.assertEqual(self.commands("compose"), [["compose", "version"],
                                                  ["compose", "-f", ".docker/compose.yaml", "run", "--rm", "render"]])
        self.assertEqual(self.calls[-1]["image"], "zufe-custom:preview")

    def test_verified_editor_needs_no_base_or_network(self):
        image = "zufe-quarto:editor"
        result = self.run_bootstrap({"cached": {image: "linux/arm64"}}, arguments=("--editor",))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c["args"][0] for c in self.calls], ["version", "image", "run"])
        verify = self.commands("run")[0]
        self.assertEqual(verify[verify.index("--network") + 1], "none")
        self.assertEqual(verify[verify.index("--pull") + 1], "never")
        self.assertTrue(verify[verify.index("--mount") + 1].endswith("target=/inputs,readonly"))
        self.assertIn(image, verify)
        self.assertEqual(verify[-1], f"/opt/zufe/inputs-{self.base.split('@')[1]}.sha256")

    def test_editor_rebuilds_after_changed_inputs_or_wrong_architecture(self):
        for arch in ("linux/arm64", "linux/amd64"):
            with self.subTest(arch=arch):
                result = self.run_bootstrap({"cached": {"zufe-quarto:editor": arch, self.local_base: "linux/arm64"},
                                             "verify_exit": 1}, arguments=("--editor",))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(self.commands("run")), int(arch == "linux/arm64"))
                self.assert_selected(None, "zufe-quarto:editor")

    def test_editor_keeps_its_configured_image_when_cli_override_is_set(self):
        result = self.run_bootstrap({"probes": {"ghcr.io": 200}}, arguments=("--editor",),
                                    environment={"ZUFE_QUARTO_IMAGE": "zufe-custom:preview"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_selected("ghcr.io", "zufe-quarto:editor")
        self.assertEqual(self.commands("compose"), [])


if __name__ == "__main__":
    unittest.main()
