"""Şablonlardaki her {% url %} adını ve parametre sayısını backend urls.py ile karşılaştırır.
Kullanım: python frontend_checks/check_links.py <urls.py yolu>"""
import pathlib, re, sys

src = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
prefix = re.search(r'^C = "(.*)"', src, re.M).group(1)
routes = {}
for c, route, name in re.findall(r'path\((C \+ |C(?=,))?(?:"([^"]*)")?, v\.\w+, name="(\w+)"', src):
    routes[name] = ((prefix if c else "") + route).count("<int:")

root = pathlib.Path(__file__).resolve().parents[1] / "03_Source_Code" / "templates"
errors, total = [], 0
for f in root.rglob("*.html"):
    for name, args in re.findall(r"{% url '(\w+)'(.*?)%}", f.read_text(encoding="utf-8")):
        total += 1
        if routes.get(name) != len(args.split()):
            errors.append(f"{f.name}: {name} {args.strip()}")
print("\n".join(errors) or f"OK: {total} link/form adresi urls.py ile uyumlu.")
sys.exit(bool(errors))
