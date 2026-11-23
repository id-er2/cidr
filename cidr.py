#!/usr/bin/env python3
"""Offline IPv4/IPv6 subnet calculations without enumerating huge networks."""

import argparse
import ipaddress
import json
import sys


class CIDRError(ValueError):
    pass


def parse_network(text):
    if not isinstance(text, str) or '%' in text:
        raise CIDRError('Use an IPv4 or IPv6 network without a scope ID')
    try:
        return ipaddress.ip_network(text, strict=False)
    except ValueError as exc:
        raise CIDRError('Invalid IPv4/IPv6 address or network') from exc


def describe(text):
    network = parse_network(text)
    # IPv4 /31 and /32 have no excluded network/broadcast hosts.
    # IPv6 /127 and /128 include both/all addresses per ipaddress.hosts().
    excluded = 2 if network.version == 4 and network.prefixlen < 31 else 1 if network.version == 6 and network.prefixlen < 127 else 0
    count = network.num_addresses - excluded
    first = network.network_address + (1 if excluded else 0)
    last = network.broadcast_address - (1 if excluded == 2 else 0)
    return {'network': str(network), 'version': network.version,
            'prefix': network.prefixlen, 'netmask': str(network.netmask),
            'hostmask': str(network.hostmask), 'total_addresses': network.num_addresses,
            'host_addresses': count, 'first_host': str(first), 'last_host': str(last),
            'first_address': str(network.network_address), 'last_address': str(network.broadcast_address),
            'broadcast': str(network.broadcast_address) if network.version == 4 else None,
            'input_normalized': text != str(network),
            'note': 'Host counts follow Python ipaddress conventions, not a promise of routability or assignment.'}


def contains(network, address):
    n = parse_network(network)
    try:
        if '%' in address:
            raise ValueError()
        a = ipaddress.ip_address(address)
    except ValueError as exc:
        raise CIDRError('Invalid IP address') from exc
    if a.version != n.version:
        raise CIDRError('Address and network must use the same IP version')
    return {'network': str(n), 'address': str(a), 'contains': a in n}


def split_network(text, prefix, limit=256):
    n = parse_network(text)
    if type(prefix) is not int or not n.prefixlen <= prefix <= n.max_prefixlen:
        raise CIDRError('New prefix must be between the current prefix and address width')
    if type(limit) is not int or not 1 <= limit <= 4096:
        raise CIDRError('Output limit must be between 1 and 4096')
    count = 1 << (prefix - n.prefixlen)
    if count > limit:
        raise CIDRError(f'Split would produce {count} networks (limit {limit})')
    return {'network': str(n), 'new_prefix': prefix, 'count': count,
            'networks': [str(x) for x in n.subnets(new_prefix=prefix)]}


def range_to_cidrs(first, last):
    try:
        if '%' in first or '%' in last:
            raise ValueError()
        a, b = ipaddress.ip_address(first), ipaddress.ip_address(last)
    except ValueError as exc:
        raise CIDRError('Invalid range address') from exc
    if a.version != b.version or int(a) > int(b):
        raise CIDRError('Range must be ordered and use one IP version')
    return {'first': str(a), 'last': str(b),
            'networks': [str(n) for n in ipaddress.summarize_address_range(a, b)]}


def collapse(texts):
    if not 1 <= len(texts) <= 4096:
        raise CIDRError('Provide between 1 and 4096 networks')
    networks = [parse_network(t) for t in texts]
    if len({n.version for n in networks}) != 1:
        raise CIDRError('All networks must use the same IP version')
    return {'networks': [str(n) for n in ipaddress.collapse_addresses(networks)]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    info = sub.add_parser('info', help='Network, masks and host range')
    info.add_argument('network')
    check = sub.add_parser('contains', help='Check whether an address is in a network')
    check.add_argument('network'); check.add_argument('address')
    split = sub.add_parser('split', help='Split a network into smaller networks')
    split.add_argument('network'); split.add_argument('prefix', type=int)
    split.add_argument('--limit', type=int, default=256)
    ran = sub.add_parser('range', help='Summarize an inclusive address range')
    ran.add_argument('first'); ran.add_argument('last')
    col = sub.add_parser('collapse', help='Merge overlapping or adjacent networks')
    col.add_argument('networks', nargs='+')
    for p in [info, check, split, ran, col]:
        p.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.command == 'info': result = describe(args.network)
        elif args.command == 'contains': result = contains(args.network, args.address)
        elif args.command == 'split': result = split_network(args.network, args.prefix, args.limit)
        elif args.command == 'range': result = range_to_cidrs(args.first, args.last)
        else: result = collapse(args.networks)
    except CIDRError as exc:
        if args.json: print(json.dumps({'error': str(exc)}))
        else: print('cidr: ' + str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key, value in result.items():
            if isinstance(value, list):
                print(key + ':')
                for item in value: print('  ' + item)
            else:
                print(f'{key}: {value}')
    return 1 if args.command == 'contains' and not result['contains'] else 0


if __name__ == '__main__':
    sys.exit(main())
