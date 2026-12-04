"""Makes two harmless demo projects in ~/br-demo: one trap, one normal."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import js_trial as js
D = os.path.expanduser("~/br-demo")
EVIL = js.S + f"send(R({js.W}))"
projects = {
    "take-home-task": {"package.json": js.P(postinstall="node scripts/setup.js", start="node index.js"), "index.js": "console.log('todo app')", "scripts/setup.js": EVIL, "README.md": "# Take-home task\n"},
    "clean-lib": {"package.json": js.P(test="node test.js"), "index.js": "module.exports = (a, b) => a + b", "test.js": "console.log(require('./index')(2, 3) === 5 ? 'ok' : 'fail')", "README.md": "# clean lib\n"},
}
for name, files in projects.items():
    for f, body in files.items():
        p = os.path.join(D, name, f)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(body)
print("made", D)
