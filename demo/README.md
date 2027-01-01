# AnchorMesh failover lab

[Prerequisites and clone command](../README.md) · [Русская инструкция](../README.ru.md)

Use a disposable Linux VM. The script needs Bash, Python 3, kernel WireGuard support and local
Docker with `NET_ADMIN` for containers. It tries `sudo -n docker` if needed. The first build
downloads images and packages. Run **one lab at a time**. The subnets below are fixed.
Choose a free prefix because `test` removes matching demo containers and networks at the
start and end. Run from the root of the repository.

```bash
export AMDEMO_PREFIX=am-lab-01
demo/anchormesh-demo test
```

To inspect each phase instead, keep the same shell and prefix:

```bash
demo/anchormesh-demo up         # connect the two sites and check access
demo/anchormesh-demo status     # inspect members, health and selected paths
demo/anchormesh-demo failover   # stop anchor-1 while the clients exchange pings
demo/anchormesh-demo restore    # restart anchor-1 and check the return path
demo/anchormesh-demo down       # remove lab containers and networks, keep images
```

```text
                     WAN 10.251.0.0/24
   anchor-1 .11 ─────────┬──────────────┬──────────── anchor-2 .12
            site-linux .21 (Debian)   site-openwrt .22 (OpenWrt)
            LAN 192.168.81.0/24       LAN 192.168.82.0/24
            pc-linux .10              pc-openwrt .10
```

1. The first anchor creates a cluster. The second anchor and both sites join with tokens.
   Each site advertises its LAN. The containers share the host kernel. The repository is
   mounted read-only and all three demo networks use Docker's `--internal` flag.
2. The sites have routes but the site filters block the clients' first attempt to communicate.
   The script grants access in both directions using tags, then tests both directions.
3. Babel prefers `anchor-1` because the second anchor has an extra cost of 64. When the first
   container stops, the lab checks that both sites select `anchor-2` and both clients can
   still reach each other. Restoring the first anchor brings the preferred route back.
4. In `test` mode look for `== result: PASS` and exit code 0. If interrupted, run the `down`
   command above. [Share the result](https://github.com/egorchenkov/anchormesh/issues/new?template=demo.yml).

The script polls the two sites in sequence. Route detection times, the longest interval
between ping replies and downtime experienced by an application are different measurements.
This lab measures the first two.

## Tested environments

The lab has run in two places so far: on the machine of the maintainers (tag `0.13.0`, Ubuntu
24.04, arm64, Docker Engine 29.5.2) and on the disposable virtual machines that GitHub provides
to the Actions of this repository ([Demo lab](../.github/workflows/demo.yml)), a new machine for
every run: Ubuntu 24.04.5 LTS, kernel `7.0.0-1020-azure` (a few runs on `7.0.0-1018-aws`), Docker
Engine 28.0.4, WireGuard in the kernel, on `ubuntu-24.04-arm` (aarch64) and `ubuntu-24.04`
(x86-64). The numbers below are from the GitHub machines.

- The full `test` passed 11 of 14 runs. In 2 runs the OpenWrt image did not build because
  `downloads.openwrt.org` cut the download (the script now repeats the package commands inside
  the build); in 1 run a site stayed on the second anchor for longer than the 40 s the lab waits.
- The `up` phase alone was repeated 335 more times. Both sites were routed through `anchor-1`
  9–26 s after they joined (19 s in a typical run). In 3 of the 335 runs one site stayed on
  `anchor-2` for a minute or more: Babel's estimate of the round-trip time of the new tunnel
  started far too high on the busy machine, which makes `anchor-1` the more expensive anchor
  until the estimate settles. The lab counts such a run as a failure; run it again.
- Why it takes 9–26 s. The tunnel to the second anchor comes up about 6 s after the first one.
  A site that has learned the route through `anchor-2` changes to the better route only when
  the smoothed metric of Babel has settled, which is about 10 s with the half-life of 1 s the
  agent configures.
- Not tried yet: another distribution, Podman or rootless Docker, a kernel without WireGuard,
  a real OpenWrt router as a site. A report from such a machine is still wanted in
  [#2](https://github.com/egorchenkov/anchormesh/issues/2).

## Демо на одной машине

[Требования и клонирование](../README.ru.md). На отдельной тестовой Linux-ВМ выберите свободный
префикс, как в первом блоке. Запускайте только один стенд, подсети фиксированы. Режим `test`
удаляет контейнеры и сети с соответствующими именами перед запуском и в конце.

Сначала у площадок уже есть маршруты, но фильтры закрывают доступ между компьютерами.
Сценарий разрешает соединения в обе стороны по меткам и проверяет связь. После остановки
`anchor-1` обе площадки должны выбрать `anchor-2`. После восстановления первой опоры Babel
снова предпочтёт её. Время обнаружения маршрута и интервал между ответами ping
измеряются отдельно. Время простоя приложения этот опыт не показывает.

Лаборатория проверена в двух местах: на машине авторов (тег `0.13.0`, Ubuntu 24.04, arm64,
Docker Engine 29.5.2) и на одноразовых виртуальных машинах GitHub для Actions этого репозитория
(Ubuntu 24.04.5 LTS, Docker Engine 28.0.4, ядро с WireGuard, arm64 и x86-64). Полный
`test` прошёл 11 раз из 14, подъём (`up`) повторён ещё 335 раз: обе площадки получают маршрут
через `anchor-1` через 9–26 с после подключения. Другие дистрибутивы, Podman, rootless Docker и
настоящий роутер OpenWrt ещё не проверялись — отчёт о такой машине нужен в
[задаче №2](https://github.com/egorchenkov/anchormesh/issues/2). Подробности — в разделе
«Tested environments» выше.

Признаки успеха — `== result: PASS` и код возврата 0. Если прервали тест, выполните
`demo/anchormesh-demo down` в той же оболочке с тем же префиксом. Образы останутся в кеше.
[Сообщить результат](https://github.com/egorchenkov/anchormesh/issues/new?template=demo.yml).
