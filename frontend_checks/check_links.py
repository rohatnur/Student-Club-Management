"""Compares every {% url %} in templates/ with clubs/urls.py. Usage: python frontend_checks/check_links.py"""
import pathlib, re, sys

root = pathlib.Path(__file__).resolve().parents[1]
src = (root / "clubs" / "urls.py").read_text(encoding="utf-8")
prefix = re.search(r'^C = "(.*)"', src, re.M).group(1)
routes = {}
for c, route, name in re.findall(r'path\((C \+ |C(?=,))?(?:"([^"]*)")?, \w+\.\w+, name="(\w+)"', src):
    routes[name] = ((prefix if c else "") + route).count("<int:")

errors, pending, total = [], set(), 0
for f in (root / "templates").rglob("*.html"):
    for name, args in re.findall(r"{% url '(\w+)'(.*?)%}", f.read_text(encoding="utf-8")):
        total += 1
        args = args.split(" as ")[0].split()
        if name not in routes:
            pending.add(name)
        elif routes[name] != len(args):
            errors.append(f"{f.name}: {name} expects {routes[name]} argument(s)")
print("\n".join(errors) or f"OK: {total} links and forms checked, no argument mismatch.")
if pending:
    print("Waiting for the backend (Week 3-5):", ", ".join(sorted(pending)))
sys.exit(bool(errors or pending))
