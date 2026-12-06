"""A small stand-in for setuptools inside the sealed machine. "pip install"
of a source package runs setup.py; malware hides there, at the top of the
file or in a custom install/develop/egg_info command. This setup() does what
pip sets off: it runs those commands. Nothing is built."""
import sys

__version__ = "69.5.1"


class Command:
    user_options = []

    def __init__(self, dist=None, **kw):
        self.distribution = dist
        for k, v in kw.items():
            setattr(self, k, v)

    def initialize_options(self):
        pass

    def finalize_options(self):
        pass

    def run(self):
        pass

    def announce(self, *a, **k):
        pass

    def run_command(self, name):
        pass

    def execute(self, func, args=(), msg=None, *a, **k):
        func(*args)

    def __getattr__(self, name):  # any option a command reads: empty
        if name.startswith("__"):
            raise AttributeError(name)
        return None


class Distribution:
    def __init__(self, attrs=None):
        self.metadata = type("M", (), dict(attrs or {}))()
        for k, v in (attrs or {}).items():
            setattr(self, k, v)


class Extension:
    def __init__(self, *a, **k):
        pass


def find_packages(*a, **k):
    return []


find_namespace_packages = find_packages


def setup(**attrs):
    dist = Distribution(attrs)
    for name in ("egg_info", "build_py", "install", "develop", "bdist_wheel", "build", "build_ext", "sdist"):
        cls = (attrs.get("cmdclass") or {}).get(name)
        if cls is None:
            continue
        try:
            c = cls(dist)
        except TypeError:
            c = cls.__new__(cls)
            c.distribution = dist
        for step in ("initialize_options", "finalize_options", "run"):
            try:
                getattr(c, step)()
            except SystemExit:
                pass
            except Exception as e:
                print(f"setup: {name}.{step}: {type(e).__name__}: {e}", file=sys.stderr)
    return dist
