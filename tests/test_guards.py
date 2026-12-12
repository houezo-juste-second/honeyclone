"""Decisions of the guards, checked without the sealed machine: which command
is tested and which goes straight to its tool, the project fingerprint, the
witnesses' answer, the agents' command lines. Run: python3 -m unittest tests/test_guards.py
(Linux or WSL: the guards import the machine's code, which needs Linux)."""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_guard, changes, light, npm_guard as g, run_guard, vm  # noqa: E402


def put(path, text, mode="w"):
    with open(path, mode) as f:
        f.write(text)


def project(files):
    d = tempfile.mkdtemp()
    for name, body in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
        put(os.path.join(d, name), body)
    return d


def what(tool, args, here):
    """The guard's decision in words: straight, ask, or test <what>."""
    p = run_guard.plan(tool, args, here)
    if p is None:
        return "straight"
    if isinstance(p, str):
        return "ask"
    shutil.rmtree(p[2], ignore_errors=True)
    return "test " + p[1]


class Decisions(unittest.TestCase):
    def setUp(self):
        self.d = project({"package.json": "{}", "Cargo.toml": "", "go.mod": "", "foundry.toml": "", "Makefile": "", "requirements.txt": "", "pyproject.toml": ""})

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_tested(self):
        for tool, args, expect in [
            ("npx", ["cowsay"], "test the package cowsay and its program"),
            ("yarn", [], "test this project"), ("yarn", ["add", "lodash"], "test the package lodash"),
            ("pnpm", ["add", "-D", "vitest"], "test the package vitest"), ("pnpm", ["dlx", "cowsay"], "test the package cowsay and its program"),
            ("pip", ["install", "requests==2.32.3"], "test the Python package requests==2.32.3"),
            ("pip", ["install", "-r", "requirements.txt"], "test this project"), ("pip", ["install", "-e", "."], "test this project"),
            ("uv", ["add", "requests"], "test the Python package requests"), ("uvx", ["ruff"], "test the Python package ruff"),
            ("uv", ["sync"], "test this project"), ("cargo", ["build"], "test this project"), ("go", ["test", "./..."], "test this project"),
            ("forge", ["test"], "test this project"), ("make", [], "test this project"),
            ("pip", ["install", "git+https://github.com/psf/requests.git@v2.32.3"], "test the repository https://github.com/psf/requests.git (v2.32.3)"),
            ("cargo", ["install", "--git", "https://github.com/x/y", "--tag", "1.0"], "test the repository https://github.com/x/y (1.0)"),
        ]:
            with self.subTest(tool=tool, args=args):
                self.assertEqual(what(tool, args, self.d), expect)

    def test_straight_or_ask(self):
        for tool, args, expect in [
            ("yarn", ["info", "lodash"], "straight"), ("pnpm", ["ls"], "straight"), ("pip", ["list"], "straight"),
            ("cargo", ["fmt"], "straight"), ("go", ["build"], "straight"), ("uv", ["lock"], "straight"),
            ("pip", ["install", "https://example.com/x.tar.gz"], "ask"),
        ]:
            with self.subTest(tool=tool, args=args):
                self.assertEqual(what(tool, args, self.d), expect)

    def test_npm_split(self):
        self.assertEqual(g.split(["install", "-D", "vitest", "--registry", "https://r.example"]), ("install", ["vitest"], False))
        self.assertEqual(g.split(["i", "-g", "x"]), ("i", ["x"], True))


class Fingerprint(unittest.TestCase):
    def test_own_work_keeps_it_others_change_it(self):
        d = project({"package.json": '{"scripts":{"test":"node t.js"}}', "t.js": "x"})
        git = lambda *a, **e: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, env={**os.environ, **e})
        git("init", "-q"); git("config", "user.email", "me@example.com"); git("config", "user.name", "me")
        git("add", "-A"); git("commit", "-qm", "base")
        start = g.project_key(d)
        put(os.path.join(d, "t.js"), "y", "a")
        self.assertEqual(g.project_key(d), start, "an edit of my own code")
        git("commit", "-qam", "mine")
        self.assertEqual(g.project_key(d), start, "a commit of my own")
        put(os.path.join(d, "t.js"), "z", "a")
        git("-c", "user.email=other@example.com", "commit", "-qam", "theirs")
        other = g.project_key(d)
        self.assertNotEqual(other, start, "a commit by someone else")
        put(os.path.join(d, "package.json"), '{"scripts":{"postinstall":"node t.js"}}')
        self.assertNotEqual(g.project_key(d), other, "a file that runs code")
        shutil.rmtree(d, ignore_errors=True)


class Answers(unittest.TestCase):
    def test_same_for_honest_witnesses(self):
        a = vm.witness_answer("CAUGHT", "read:.ssh/id_ed25519,leaked:machine-name:x.example,tests-sent-to:x.example")
        b = vm.witness_answer("CAUGHT", "read:.aws/credentials,read:.ssh/id_ed25519,leaked:machine-name:x.example,sent-data-to:x.example")
        self.assertEqual(a, "caught:machine-name,secrets")
        self.assertEqual(a, b)
        self.assertEqual(vm.witness_answer("CAUGHT", "sent-data-to:x.example"), "caught:uploads")
        self.assertEqual(vm.witness_answer("NOTHING SEEN", "none"), "none")


class Agents(unittest.TestCase):
    def test_pieces(self):
        p = agent_guard.pieces("cd app && FOO=1 npm install; python3 -m pip install x | tee log")
        self.assertEqual([(t, a, h) for t, a, h in p], [("npm", ["install"], "app"), ("pip", ["install", "x"], "app"), ("tee", ["log"], "app")])

    def test_nothing_to_say_for_plain_commands(self):
        self.assertEqual(agent_guard.decide("ls -la && echo hi", tempfile.gettempdir()), (None, ""))


class Light(unittest.TestCase):
    def test_lock_packages(self):
        d = project({"package-lock.json": json.dumps({"packages": {"": {"name": "app"}, "node_modules/@s/x": {"version": "1.0.1"},
                                                                    "node_modules/a/node_modules/b": {"version": "2.0.0"}, "node_modules/ws": {"link": True}}}),
                     "requirements.txt": "requests==2.32.3\nflask>=3\nrich[extra]==13.0.0\n"})
        self.assertEqual(sorted(light.lock_packages(d)), [("PyPI", "requests", "2.32.3"), ("PyPI", "rich", "13.0.0"),
                                                          ("npm", "@s/x", "1.0.1"), ("npm", "b", "2.0.0")])
        shutil.rmtree(d, ignore_errors=True)

    def test_yarn_and_pnpm(self):
        d = project({"yarn.lock": '"@s/x@^1.0.0", "@s/x@^1.0.1":\n  version "1.0.1"\n  resolved "https://r/x.tgz"\n\nlodash@^4:\n  version "4.17.21"\n',
                     "pnpm-lock.yaml": "lockfileVersion: '9.0'\npackages:\n  '@scope/pkg@2.0.0':\n    resolution: {}\n  is-odd@3.0.1:\n    resolution: {}\n"})
        got = sorted(light.lock_packages(d))
        for want in [("npm", "@s/x", "1.0.1"), ("npm", "lodash", "4.17.21"), ("npm", "@scope/pkg", "2.0.0"), ("npm", "is-odd", "3.0.1")]:
            self.assertIn(want, got)
        shutil.rmtree(d, ignore_errors=True)


class Changes(unittest.TestCase):
    def test_files_that_run_code(self):
        self.assertTrue(changes.why("package.json"))
        self.assertTrue(changes.why(".vscode/tasks.json"))
        self.assertTrue(changes.why("tools/x.exe"))
        self.assertFalse(changes.why("src/index.js"))
        self.assertFalse(changes.why("README.md"))


if __name__ == "__main__":
    unittest.main()
