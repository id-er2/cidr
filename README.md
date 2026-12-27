# cidr

Offline IPv4 and IPv6 subnet calculations. Python 3.9 or newer, standard
library only. No network requests, scanning or saved history.

## Usage

> **Windows:** type `python` where these examples say `python3`. The Python
> installer puts `python` and `py` on PATH, not `python3`.

```
git clone https://github.com/id-er2/cidr.git
cd cidr
python3 cidr.py info 192.0.2.42/24
python3 cidr.py info 2001:db8::1/64 --json
python3 cidr.py contains 192.0.2.0/24 192.0.2.12
python3 cidr.py split 192.0.2.0/24 26
python3 cidr.py range 192.0.2.10 192.0.2.100
python3 cidr.py collapse 192.0.2.0/25 192.0.2.128/25
```

Each subcommand accepts `--json`. The example ranges above are for
documentation, not targets to scan.

### info

Shows the normalized network, version, prefix, netmask, hostmask, total
address count and host range. Host bits are cleared: `192.0.2.42/24`
becomes `192.0.2.0/24`. `input_normalized` tells you the displayed network
differs from your input. Dotted IPv4 masks work too.

IPv4 networks normally exclude the network and broadcast addresses from
the host count. A /31 includes both addresses; a /32 includes its one
address. IPv6 normally excludes the subnet-router anycast address from
the host range; /127 and /128 include all their addresses. These are
Python `ipaddress.hosts()` conventions, not a guarantee every address can
be assigned or routed on your network.

`first_address` and `last_address` always cover the full network. The
`broadcast` field is null for IPv6, which has no broadcast address.
Huge networks, including `::/0`, are calculated arithmetically, never
enumerated address by address.

### contains

Checks membership, including network and broadcast addresses. An IP and
network must use the same address family. A membership result says
nothing about reachability, permission or whether that IP is assigned.

### split

Splits a network into subnets with the given longer prefix. The default
output cap is 256 networks. Use `--limit` to choose 1 through 4096. The
count is checked before creating the list, so a request to split `::/0`
into /128s fails without trying to allocate the output.

### range

Returns a minimal set of CIDRs covering an inclusive, ordered IP range.
Both endpoints must use the same address family.

### collapse

Combines duplicate, overlapping and adjacent networks where they can be
represented by fewer CIDRs. Accepts up to 4096 inputs of one IP version.
Input networks are normalized before merging.

## Sample output

    $ python3 cidr.py info 192.0.2.42/24
    network: 192.0.2.0/24
    version: 4
    prefix: 24
    netmask: 255.255.255.0
    hostmask: 0.0.0.255
    total_addresses: 256
    host_addresses: 254
    first_host: 192.0.2.1
    last_host: 192.0.2.254
    first_address: 192.0.2.0
    last_address: 192.0.2.255
    broadcast: 192.0.2.255
    input_normalized: True
    note: Host counts follow Python ipaddress conventions, not a promise of routability or assignment.

    $ python3 cidr.py split 192.0.2.0/24 26
    network: 192.0.2.0/24
    new_prefix: 26
    count: 4
    networks:
      192.0.2.0/26
      192.0.2.64/26
      192.0.2.128/26
      192.0.2.192/26

## Exit codes

- `0`: calculation succeeded, or membership is true
- `1`: membership is false
- `2`: invalid input or output limit exceeded

With `--json`, runtime errors have an `error` field. Argument syntax
errors use argparse's normal usage output. IPv6 scope IDs are refused.
No files are written, but your shell may retain commands and output.

## Tests

```
python3 -m unittest -v test_cidr
```

The suite checks every IPv4 and IPv6 prefix length, /31, /32, /127 and
/128 edge cases, range coverage, normalization, membership, merging,
output limits and CLI exit codes. Random range tests use a fixed seed.

## License

MIT. See [LICENSE](LICENSE).
