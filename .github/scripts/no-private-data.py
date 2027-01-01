#!/usr/bin/env python3
"""Refuse keys, join tokens and routable addresses in the published tree.

The check knows general signs only. It carries no list of real hosts, keys, customer names or
site prefixes, and it never prints what it found: only the file, the line and the sign.

  private-key      a PEM, OpenSSH or PGP private key block
  token            a token in the format of a known service
  join-token       a token of this product (`amj1.<payload>.<signature>`): it admits a node to a cluster
  key-in-setting   a 32-byte key (the size of a WireGuard key) written as the value of a private,
                   preshared, cluster or secret setting
  public-address   an IPv4 or IPv6 literal routable on the Internet, other than the well-known
                   public addresses listed below: public DNS resolvers and the placeholders that
                   the examples and tests use

Not detected: hostnames, passwords of arbitrary form, names of people and customers. Reading the
change and the private reporting rule (SECURITY.md) stay necessary.

From anywhere inside the repository:
    python3 .github/scripts/no-private-data.py               scan the tracked files
    python3 .github/scripts/no-private-data.py --self-test   prove every sign on built-in samples

Exit 0 — clean, 1 — something needs a look, 2 — the check itself did not run.
"""

import ipaddress
import os
import re
import subprocess
import sys

KEY = r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]="     # 32 bytes in base64: the size of a WireGuard key
SERVICE = "a token of a known service"
SIGNS = (
    ("private-key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----"), "a private key block"),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,255}\b"), SERVICE),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), SERVICE),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), SERVICE),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"), SERVICE),
    ("stripe-key", re.compile(r"\b[sr]k_live_[0-9A-Za-z]{16,}\b"), SERVICE),
    ("telegram-bot-token", re.compile(r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{30,}\b"), SERVICE),
    ("signed-web-token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
     "a signed web token"),
    ("join-token", re.compile(r"\bamj[0-9]+\.eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{43}\b"),
     "a join token: it admits a node to a cluster"),
    ("key-in-setting", re.compile(
        r"\b(?:private[_ -]?key|preshared[_ -]?key|cluster[_ -]?key|token[_ -]?secret|link[_ -]?secret|psk|secret)\b"
        r"[\"']?\s*(?::|=|=>)\s*[\"']?(?:" + KEY + r"|[A-Za-z0-9_-]{40,})", re.I),
     "a key written as the value of a private, preshared, cluster or secret setting"),
    ("public-address", None, "an address routable on the Internet"),
)
HINTS = {sign: hint for sign, _, hint in SIGNS}
V4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\d)")
V6 = re.compile(r"(?<![A-Za-z0-9_:.])(?:[0-9A-Fa-f]{0,4}:){1,7}[0-9A-Fa-f]{0,4}(?![A-Za-z0-9_:])")

# Private, shared, loopback, link-local, documentation, benchmarking and reserved ranges: not routed on the Internet.
NOT_ROUTABLE_V4 = tuple(ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
    "192.0.0.0/24", "192.0.2.0/24", "192.31.196.0/24", "192.52.193.0/24", "192.88.99.0/24",
    "192.168.0.0/16", "192.175.48.0/24", "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
    "224.0.0.0/4", "240.0.0.0/4"))
# Global unicast only; outside it: loopback, link-local, multicast, unique local and the rest.
GLOBAL_V6 = ipaddress.ip_network("2000" + "::/3")     # split so that the check stays clean on its own text
NOT_ROUTABLE_V6 = tuple(ipaddress.ip_network(n) for n in (
    "2001::/32", "2001:2::/48", "2001:db8::/32", "2001:10::/28", "2001:20::/28", "2002::/16", "3fff::/20"))

KNOWN_PUBLIC = frozenset((
    "1.1.1.1", "8.8.8.8",                 # public DNS resolvers: a probe target and an example
    "8.8.8.0",                            # a public prefix the tests offer and expect to be refused
    "93.184.216.34", "1.2.3.4",           # placeholders of a public address in the examples and tests
    "2606:4700:4700::1111",               # a public DNS resolver: a probe target
))


def routable(address):
    if address.version == 4:
        return not any(address in net for net in NOT_ROUTABLE_V4)
    return address in GLOBAL_V6 and not any(address in net for net in NOT_ROUTABLE_V6)


def findings(text):
    """(line, sign) for every sign in the text; a pair is reported once."""
    seen = set()
    for number, line in enumerate(text.splitlines(), 1):
        for sign, pattern, _ in SIGNS:
            if pattern is not None and pattern.search(line):
                seen.add((number, sign))
        for pattern in (V4, V6):
            for match in pattern.finditer(line):
                try:
                    address = ipaddress.ip_address(match.group(0))
                except ValueError:
                    continue
                if routable(address) and match.group(0) not in KNOWN_PUBLIC:
                    seen.add((number, "public-address"))
    return sorted(seen)


def self_test():
    key = "A" * 43 + "="
    caught = (
        ("private-key", "-----BEGIN " + "OPENSSH PRIVATE KEY-----"),
        ("private-key", "-----BEGIN R" + "SA PRIVATE KEY-----"),
        ("github-token", "ghp_" + "a" * 36),
        ("aws-access-key", "AK" + "IA" + "0" * 16),
        ("google-api-key", "AI" + "za" + "b" * 35),
        ("telegram-bot-token", "123456" + "789:AA" + "c" * 31),
        ("signed-web-token", "eyJ" + "d" * 12 + ".eyJ" + "e" * 12 + "." + "f" * 12),
        ("join-token", "am" + "j1.eyJ" + "g" * 40 + "." + "h" * 43),
        ("key-in-setting", "PrivateKey = " + key),
        ("key-in-setting", '"private_key": "' + key + '"'),
        ("key-in-setting", "'cluster_key': '" + "i" * 43 + "'"),
        ("key-in-setting", "psk=" + key),
        ("public-address", "endpoint " + "8.8.4" + ".4" + ":51820"),
        ("public-address", "[" + "2001:4860:4860:" + ":8888" + "]:443"),
    )
    clean = (
        "public_key = " + key,
        '"peers": [{"public_key": "' + key + '"}]',
        "private_key = keys/anchor-1.key", "psk: none",
        "endpoint 10.251.0.11:51820", "LAN 192.168.81.0/24", "via 172.16.0.1", "PC 100.64.0.10",
        "source 203.0.113.9", "doc 198.51.100.0/24", "net 192.0.2.0/24", "mask 255.255.255.0",
        "mcast 224.0.0.0/4", "probe 1.1.1.1:443", "dns 8.8.8.8", "refused 8.8.8.0/24", "PUB 93.184.216.34", "x 1.2.3.4",
        "::1", "fe80::1", "ff02::1:6", "doc 2001:db8::1", "dns [2606:4700:4700::1111]:443",
        "version v1.2.3.4", "time 12:34:56", "service wg-quick@am0.service",
    )
    failures = 0
    for sign, line in caught:
        signs = [found for _, found in findings(line + "\n")]
        if sign not in signs:
            failures += 1
            print(f"self-test: the sign {sign} is not found in a sample")
    for line in clean:
        found = findings(line + "\n")
        if found:
            failures += 1
            print(f"self-test: a clean sample is reported as {found[0][1]}: {line}")
    own = findings(open(__file__, encoding="utf-8").read())
    if own:
        failures += 1
        print(f"self-test: the check reports a sign in its own text, line {own[0][0]}: {own[0][1]}")
    print(f"self-test: {len(caught)} samples to catch, {len(clean)} clean samples, "
          f"{'all as expected' if not failures else str(failures) + ' wrong'}")
    return int(bool(failures))


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if root.returncode:
        print("not inside a Git repository", file=sys.stderr)
        return 2
    listed = subprocess.run(["git", "-C", root.stdout.strip(), "ls-files", "-z"], capture_output=True, check=True)
    found = scanned = unreadable = 0
    for name in listed.stdout.split(b"\0"):
        if not name:
            continue
        path = os.path.join(root.stdout.strip(), os.fsdecode(name))
        try:
            with open(path, "rb") as source:
                data = source.read()
        except OSError:
            unreadable += 1
            print(f"{os.fsdecode(name)}: not read")
            continue
        if b"\0" in data[:8192]:
            continue
        scanned += 1
        for number, sign in findings(data.decode("utf-8", "replace")):
            found += 1
            print(f"{os.fsdecode(name)}:{number}: {sign} — {HINTS[sign]}")
    print(f"{scanned} text files scanned, {found} sign(s) found, {unreadable} not read")
    return int(bool(found or unreadable))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
