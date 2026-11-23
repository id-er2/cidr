import contextlib
import io
import ipaddress
import json
import random
import unittest

import cidr as c


class Info(unittest.TestCase):
    def test_ipv4(self):
        r=c.describe('192.0.2.42/24')
        self.assertEqual(r['network'],'192.0.2.0/24');self.assertTrue(r['input_normalized'])
        self.assertEqual(r['host_addresses'],254);self.assertEqual(r['first_host'],'192.0.2.1')
        self.assertEqual(r['last_host'],'192.0.2.254');self.assertEqual(r['broadcast'],'192.0.2.255')
        self.assertEqual(r['netmask'],'255.255.255.0');self.assertEqual(r['hostmask'],'0.0.0.255')

    def test_ipv4_small(self):
        for net,count,first,last in [('192.0.2.0/31',2,'192.0.2.0','192.0.2.1'),
                                     ('192.0.2.7/32',1,'192.0.2.7','192.0.2.7')]:
            r=c.describe(net);self.assertEqual(r['host_addresses'],count)
            self.assertEqual(r['first_host'],first);self.assertEqual(r['last_host'],last)

    def test_ipv6(self):
        r=c.describe('2001:db8::1/64')
        self.assertEqual(r['network'],'2001:db8::/64');self.assertIsNone(r['broadcast'])
        self.assertEqual(r['host_addresses'],2**64-1);self.assertEqual(r['first_host'],'2001:db8::1')
        self.assertEqual(r['last_host'],'2001:db8::ffff:ffff:ffff:ffff')

    def test_ipv6_small(self):
        for prefix,count in [(127,2),(128,1)]:
            r=c.describe(f'2001:db8::/{prefix}')
            self.assertEqual(r['host_addresses'],count);self.assertEqual(r['first_host'],'2001:db8::')

    def test_big_networks_no_enumeration(self):
        self.assertEqual(c.describe('::/0')['total_addresses'],2**128)
        self.assertEqual(c.describe('0.0.0.0/0')['host_addresses'],2**32-2)

    def test_all_prefixes(self):
        for version,maxp,base in [(4,32,'192.0.2.0'),(6,128,'2001:db8::')]:
            for prefix in range(maxp+1):
                n=ipaddress.ip_network(f'{base}/{prefix}',strict=False);r=c.describe(str(n))
                self.assertEqual(r['total_addresses'],n.num_addresses)
                self.assertLessEqual(int(ipaddress.ip_address(r['first_host'])),int(ipaddress.ip_address(r['last_host'])))
                self.assertIn(ipaddress.ip_address(r['first_host']),n)
                self.assertIn(ipaddress.ip_address(r['last_host']),n)
                if n.num_addresses<=256:
                    hosts=list(n.hosts())
                    self.assertEqual(len(hosts),r['host_addresses'])
                    self.assertEqual(str(hosts[0]),r['first_host']);self.assertEqual(str(hosts[-1]),r['last_host'])

    def test_invalid(self):
        for text in ['', 'example.com','192.168.999.1/24','10.0.0.1/33','::/129','fe80::1%eth0/64','1.2.3']:
            with self.subTest(text=text),self.assertRaises(c.CIDRError):c.describe(text)

    def test_dotted_mask(self):
        self.assertEqual(c.describe('192.0.2.1/255.255.255.0')['network'],'192.0.2.0/24')


class Operations(unittest.TestCase):
    def test_contains(self):
        self.assertTrue(c.contains('192.0.2.0/24','192.0.2.0')['contains'])
        self.assertTrue(c.contains('192.0.2.0/24','192.0.2.255')['contains'])
        self.assertFalse(c.contains('192.0.2.0/24','192.0.3.1')['contains'])
        self.assertTrue(c.contains('2001:db8::/32','2001:db8::1')['contains'])

    def test_contains_bad(self):
        for addr in ['::1','not-an-ip','fe80::1%eth0']:
            with self.subTest(addr=addr),self.assertRaises(c.CIDRError):c.contains('192.0.2.0/24',addr)

    def test_split(self):
        r=c.split_network('192.0.2.1/24',26)
        self.assertEqual(r['count'],4)
        self.assertEqual(r['networks'],['192.0.2.0/26','192.0.2.64/26','192.0.2.128/26','192.0.2.192/26'])

    def test_split_same(self):
        self.assertEqual(c.split_network('::/0',0)['networks'],['::/0'])

    def test_split_ipv6(self):
        self.assertEqual(c.split_network('2001:db8::/126',128)['count'],4)

    def test_split_limits(self):
        for prefix,limit in [(-1,256),(33,256),(23,256),(32,1),(32,0),(32,4097),(True,256)]:
            with self.subTest(prefix=prefix,limit=limit),self.assertRaises(c.CIDRError):
                c.split_network('192.0.2.0/24',prefix,limit)
        with self.assertRaises(c.CIDRError):c.split_network('::/0',128)

    def test_range(self):
        self.assertEqual(c.range_to_cidrs('192.0.2.0','192.0.2.255')['networks'],['192.0.2.0/24'])
        self.assertEqual(c.range_to_cidrs('2001:db8::','2001:db8::3')['networks'],['2001:db8::/126'])

    def test_range_single(self):
        self.assertEqual(c.range_to_cidrs('192.0.2.1','192.0.2.1')['networks'],['192.0.2.1/32'])

    def test_range_bad(self):
        for a,b in [('192.0.2.2','192.0.2.1'),('::1','192.0.2.1'),('bad','::1'),('fe80::1%eth0','fe80::2')]:
            with self.subTest(a=a,b=b),self.assertRaises(c.CIDRError):c.range_to_cidrs(a,b)

    def test_range_random_coverage(self):
        rng=random.Random(12)
        for _ in range(100):
            first=rng.randrange(2**32-5000);last=first+rng.randrange(5000)
            r=c.range_to_cidrs(str(ipaddress.IPv4Address(first)),str(ipaddress.IPv4Address(last)))
            ns=[ipaddress.ip_network(x) for x in r['networks']]
            self.assertEqual(int(ns[0].network_address),first);self.assertEqual(int(ns[-1].broadcast_address),last)
            self.assertEqual(sum(n.num_addresses for n in ns),last-first+1)

    def test_collapse(self):
        self.assertEqual(c.collapse(['192.0.2.128/25','192.0.2.0/25','192.0.2.0/25'])['networks'],['192.0.2.0/24'])
        self.assertEqual(c.collapse(['2001:db8::/127','2001:db8::2/127'])['networks'],['2001:db8::/126'])

    def test_collapse_bad(self):
        for ns in [[],['::/0','0.0.0.0/0'],['bad'],['::1']*4097]:
            with self.subTest(size=len(ns)),self.assertRaises(c.CIDRError):c.collapse(ns)


class CLI(unittest.TestCase):
    def run_cli(self,args):
        out,err=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):code=c.main(args)
        return code,out.getvalue(),err.getvalue()

    def test_info(self):
        code,out,_=self.run_cli(['info','192.0.2.1/24','--json']);self.assertEqual(code,0)
        self.assertEqual(json.loads(out)['network'],'192.0.2.0/24')

    def test_contains_exit(self):
        self.assertEqual(self.run_cli(['contains','192.0.2.0/24','192.0.3.1'])[0],1)
        self.assertEqual(self.run_cli(['contains','192.0.2.0/24','192.0.2.1'])[0],0)

    def test_split(self):
        code,out,_=self.run_cli(['split','192.0.2.0/24','25']);self.assertEqual(code,0);self.assertIn('192.0.2.128/25',out)

    def test_range(self):
        code,out,_=self.run_cli(['range','::','::3','--json']);self.assertEqual(code,0);self.assertEqual(json.loads(out)['networks'],['::/126'])

    def test_collapse(self):
        code,out,_=self.run_cli(['collapse','192.0.2.0/25','192.0.2.128/25','--json'])
        self.assertEqual(code,0);self.assertEqual(json.loads(out)['networks'],['192.0.2.0/24'])

    def test_error(self):
        code,out,_=self.run_cli(['info','bad','--json']);self.assertEqual(code,2);self.assertIn('error',json.loads(out))
        code,_,err=self.run_cli(['info','bad']);self.assertEqual(code,2);self.assertIn('cidr:',err)


if __name__=='__main__':unittest.main()
