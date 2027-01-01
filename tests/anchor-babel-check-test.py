#!/usr/bin/env python3
"""anchor-babel check --standby: kernel route lines with a route type.

When a neighbour disappears, babeld keeps a withdrawn site prefix as
"unreachable 192.168.82.0/24 proto babel metric 512"; an older parser took "unreachable" for the prefix, failed
with ValueError and the standby check turned red because of another site. The test feeds a babeld dump and
`ip route` output and checks the verdicts; control — the version before the fix (the frozen copy
tests/anchor-babel-before-route-types, or a file argument) passes on the normal kernel and fails on the unreachable
line. Without a working old version the control fails, it is never skipped.
Run: python3 tests/anchor-babel-check-test.py [old_anchor-babel]   (exit 0 — all PASS)."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
NEW = os.path.join(ROOT, "node", "anchor-babel")
ALLOW = "10.100.0.4/32,192.168.81.0/24,10.100.0.5/32,192.168.82.0/24"
DUMP = ["add neighbour 1 address fe80::4 if wg0 reach ffff cost 96",
        "add route 2 prefix 192.168.81.0/24 from ::/0 installed no id x metric 96 refmetric 0 via fe80::4 if wg0"]
ok = fail = 0

# The verdict texts below are the Russian node messages: render the ru `node` catalog (core + site settings, if
# present) the same way provision-anchor puts it on the node, and point anchor-babel at it.
sys.path.insert(0, os.path.join(ROOT, "lib"))
import anchor_i18n  # noqa: E402
_roots = [ROOT] + [r for r in [os.environ.get("ANCHOR_SITE") or os.path.expanduser("~/.config/anchor-core/site")]
                   if os.path.isdir(r)]
anchor_i18n.setup(_roots, "ru")
_msgs = tempfile.NamedTemporaryFile("w", suffix="-messages.json", delete=False, encoding="utf-8")
json.dump(anchor_i18n.domain("node"), _msgs, ensure_ascii=False)
_msgs.close()
os.environ["ANCHOR_MESSAGES_JSON"] = _msgs.name


def load(path):
    loader = importlib.machinery.SourceFileLoader("ab_" + str(abs(hash(path))), path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


def run(mod, v4, v6=(), argv=None):
    mod.dump = lambda port: list(DUMP)
    table = {"-4": "\n".join(v4), "-6": "\n".join(v6)}
    mod.subprocess = types.SimpleNamespace(
        run=lambda a, **kw: types.SimpleNamespace(stdout=table[a[1]] + "\n", returncode=0))
    out = io.StringIO()
    argv = argv or ["anchor-babel", "check", "--standby", "512", "--allow", ALLOW]
    try:
        with contextlib.redirect_stdout(out):
            rc = mod.main(argv)
    except Exception as ex:          # старая версия падает трассой — для сторожа это тот же провал
        return 99, f"{type(ex).__name__}: {ex}"
    return rc, out.getvalue().strip()


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"PASS {name}")
    else:
        fail += 1
        print(f"FAIL {name} {extra}")


NORMAL = ["10.100.0.4 via inet6 fe80::4 dev wg0 src 10.100.0.11 metric 512 onlink",
          "192.168.81.0/24 via inet6 fe80::4 dev wg0 src 10.100.0.11 metric 512 onlink"]
HELD = NORMAL + ["unreachable 192.168.82.0/24 proto babel metric 512",
                 "unreachable 10.100.0.5 proto babel metric 512"]

m = load(NEW)
rc, o = run(m, NORMAL)
check("штатное ядро — standby: ok", rc == 0 and o.startswith("standby:"), o)
rc, o = run(m, HELD)
check("отозванный префикс площадки (unreachable, метрика 512) — ok, без трассы", rc == 0 and o.startswith("standby:")
      and "отозванных" in o, o)
rc, o = run(m, NORMAL, ["unreachable fd00::/64 proto babel metric 512"])
check("unreachable не из списка — нарушение", rc == 1 and "не из списка" in o, o)
rc, o = run(m, NORMAL + ["unreachable 192.168.82.0/24 proto babel metric 256"])
check("unreachable с метрикой < 512 — нарушение", rc == 1 and "метрика < 512" in o, o)
rc, o = run(m, NORMAL + ["default via inet6 fe80::4 dev wg0 metric 512 onlink"])
check("default — нарушение", rc == 1 and "не из списка" in o, o)
rc, o = run(m, NORMAL + ["blackhole default proto babel metric 512"])
check("blackhole default — нарушение", rc == 1 and "не из списка" in o, o)
rc, o = run(m, NORMAL + ["10.250.9.0/24 via inet6 fe80::4 dev wg0 metric 512 onlink"])
check("чужой префикс — нарушение", rc == 1 and "не из списка" in o, o)
rc, o = run(m, NORMAL + ["192.168.81.0/24 via inet6 fe80::4 dev wg0 onlink"])
check("без метрики — нарушение", rc == 1 and "метрика" in o, o)
rc, o = run(m, NORMAL + ["мусор"])
check("неразборная строка — нарушение с текстом, не трасса", rc == 1 and "не разобрать" in o, o)
rc, o = run(m, HELD, argv=["anchor-babel", "check"])
check("режим наблюдения: unreachable в ядре — по-прежнему провал", rc == 1 and o.startswith("Babel ставит"), o)
rc, o = run(m, [], argv=["anchor-babel", "check"])
check("режим наблюдения: пусто — ok", rc == 0 and o.startswith("наблюдение:"), o)

# babeld кластера рядом с ядром (свой порт, интерфейсы am0*): его маршруты proto babel — не маршруты ядра (T-20261121-68)
CLUSTER = ["10.100.110.4 via 10.100.110.4 dev am0l4 src 10.100.110.1 metric 512 onlink"]
DUMP_IF = DUMP + ["add interface wg0 up true ipv6 fe80::11 ipv4 10.100.0.11"]
DUMP, _d = DUMP_IF, DUMP
rc, o = run(m, NORMAL + CLUSTER)
check("standby: маршрут babeld кластера на am0l4 не судится проверкой ядра", rc == 0 and o.startswith("standby:"), o)
rc, o = run(m, CLUSTER, argv=["anchor-babel", "check"])
check("наблюдение: маршрут babeld кластера на am0l4 не валит проверку ядра", rc == 0 and o.startswith("наблюдение:"), o)
rc, o = run(m, NORMAL + ["10.9.9.0/24 via inet6 fe80::4 dev wg0 metric 512 onlink"])
check("standby: чужой префикс на интерфейсе ядра — по-прежнему нарушение", rc == 1 and "не из списка" in o, o)
rc, o = run(m, ["10.100.0.4 via inet6 fe80::4 dev wg0 metric 512 onlink"], argv=["anchor-babel", "check"])
check("наблюдение: маршрут на интерфейсе ядра — по-прежнему провал", rc == 1 and o.startswith("Babel ставит"), o)
DUMP = _d
rc, o = run(m, NORMAL + CLUSTER)
check("дамп без строк интерфейсов (старый babeld) — проверка строгая, как раньше", rc == 1 and "не из списка" in o, o)

# контроль: версия до правки на строке unreachable не даёт «standby:» (так и молчал сторож 14:10). Версия до правки —
# замороженная копия tests/anchor-babel-before-route-types (аргумент командной строки подменяет её). Коммит до правки
# брали из истории git; в опубликованном репозитории истории с ним нет, `git show` давал пустой файл, и пустой
# «старый» модуль проходил обе проверки вхолостую. Теперь файла нет или он не работает — контроль провален.
old = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tests", "anchor-babel-before-route-types")
check("контроль: файл старой версии на месте", os.path.isfile(old), old)
if os.path.isfile(old):
    mo = load(old)
    check("контроль: старая версия без ROUTE_TYPES", not hasattr(mo, "ROUTE_TYPES"))
    rc, o = run(mo, NORMAL)
    check("контроль: старая версия на штатном ядре даёт «standby:» (она работоспособна)", rc == 0 and o.startswith("standby:"), o)
    rc, o = run(mo, HELD)
    check("контроль: старая версия на unreachable валит проверку", rc != 0 and not o.startswith("standby:"), o)
os.unlink(_msgs.name)

print(f"итог: {ok}/{ok + fail}")
sys.exit(1 if fail else 0)
