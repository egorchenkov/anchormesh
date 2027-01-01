# AnchorMesh

[![Checks](https://github.com/egorchenkov/anchormesh/actions/workflows/ci.yml/badge.svg)](https://github.com/egorchenkov/anchormesh/actions/workflows/ci.yml)

**Self-hosted WireGuard site-to-site networking with automatic failover for Linux and OpenWrt.**

Connect two LANs through servers you control, called *anchors*. WireGuard carries the traffic.
Babel selects a route for each destination. If one anchor fails, both sites need a working path
through another anchor to stay connected.

[Project site](https://anchormesh.generalbrain.net/) · [English guide](README.en.md) · [Руководство на русском](README.ru.md) · [Releases](https://github.com/egorchenkov/anchormesh/releases) · [Apache-2.0](LICENSE)

## Try a failure on one Linux machine

Run two anchors, a Debian site, an OpenWrt site and a client on each LAN in six containers.
No VPS or physical router required.

Use a **disposable Linux VM** with WireGuard support, Bash, Python 3, Git and a local Docker
Engine that permits `NET_ADMIN` in containers. The first build downloads images and packages.
The script tries `sudo -n docker` if Docker is inaccessible. Use an unused prefix and run one
lab at a time. The test removes matching demo containers and networks at startup and on completion.

```bash
git clone --branch 0.13.0 --single-branch https://github.com/egorchenkov/anchormesh.git
cd anchormesh
export AMDEMO_PREFIX=am-lab-01
demo/anchormesh-demo test
```

1. The clients cannot reach each other until the lab grants access in both directions.
2. The lab stops `anchor-1` during a continuous ping. Both sites switch to `anchor-2`
   and the lab tests traffic in both directions.
3. The lab restarts `anchor-1`, checks the return route and cleans up.

Look for **`== result: PASS`** and exit code **0**. If interrupted, run `demo/anchormesh-demo down`
in the same shell with the same prefix. Docker images stay cached.
[Run each step yourself](demo/README.md) · [Troubleshoot](TROUBLESHOOTING.md)

**Trust boundary.** Anchors forward decrypted traffic between WireGuard links. Use trusted
anchors and application encryption where needed. This container exercise uses token enrollment
and UDP. It does not establish a recovery time for your application.
[Threat model](THREAT-MODEL.md) · [Optional management](MANAGEMENT.md)

## Share your result

[Report a successful or failed run](https://github.com/egorchenkov/anchormesh/issues/new?template=demo.yml)
with the host OS, CPU architecture, Docker version and first point of friction. English and Russian
are welcome. Leave out credentials, addresses and raw logs. [Report security issues privately](SECURITY.md).

If the lab helped, a star makes the project easier to find.
Want to help improve it? [Pick a first issue](https://github.com/egorchenkov/anchormesh/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
or [read the contribution guide](CONTRIBUTING.md).

**По-русски** · [Как повторить опыт](README.ru.md) · [Если что-то не работает](TROUBLESHOOTING.ru.md) · [Сообщить результат](https://github.com/egorchenkov/anchormesh/issues/new?template=demo.yml)
