from pathlib import Path
import hashlib, struct
from app.modules.forensics.df002 import expected_flag, HINTS
P=Path(__file__).resolve().parents[2]/'frontend/public/forensics/df-002'
def test_disk():
    b=(P/'workstation.dd').read_bytes(); assert len(b)==8388608 and b[510:512]==b'\x55\xaa'
    root=129*512; files={}
    for o in range(root,root+512,32):
        if not b[o]: break
        name=b[o:o+8].decode().strip(); c=struct.unpack_from('<H',b,o+26)[0]; n=struct.unpack_from('<I',b,o+28)[0]; start=(161+c-2)*512; files[name]=b[start:start+n]
    assert b'TX-8427,no' in files['TICKETS'] and b'TX-8427' in files['AUDIT']
    digest=hashlib.sha256(b).hexdigest(); assert digest in (P/'acquisition.txt').read_text(); assert expected_flag().endswith(digest[:12]+'}')
def test_memory():
    b=(P/'volatile_snapshot.bin').read_bytes(); assert b'pid=2748 name=sync-helper job=TX-8427' in b and b'pid=2748 local=10.20.30.17:49172 remote=198.51.100.42:9000' in b
def test_pcap():
    b=(P/'traffic.pcap').read_bytes(); assert b[:4]==bytes.fromhex('d4c3b2a1'); o=24; frames=[]
    while o<len(b):
        _,_,n,m=struct.unpack_from('<IIII',b,o); assert n==m and o+16+n<=len(b); frames.append(b[o+16:o+16+n]); o+=16+n
    assert len(frames)==195 and any(b'TX-8427 STATUS=RECEIVED' in f for f in frames) and any(b'TX-8427 TYPE=TRANSFER' in f for f in frames)
def test_flag_and_hints():
    assert expected_flag().startswith('NEXIS{TX-8427_2748_198.51.100.42_') and all(expected_flag() not in h for h in HINTS)
