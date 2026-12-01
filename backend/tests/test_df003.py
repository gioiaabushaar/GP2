import struct, hashlib
from app.modules.forensics.df003 import generate, expected_flag, HINTS

def test_geometry(tmp_path):
    generate(tmp_path); b=(tmp_path/'usb31.dd').read_bytes(); assert len(b)==20*1024*1024 and b[510:512]==b'\x55\xaa'
    result=[]
    for i in range(2):
        e=446+16*i; start,total=struct.unpack_from('<II',b,e+8); o=start*512
        sec,spc,res,fats,roots,tot,media,fs=struct.unpack_from('<HBHBHHBH',b,o+11)
        assert total==tot and o+tot*sec<=len(b)
        count=(tot-res-fats*fs-(roots*32+sec-1)//sec)//spc
        result.append((b[e+4],12 if count<4085 else 16,start,struct.unpack_from('<I',b,o+39)[0],sec*spc))
    assert result==[(1,12,2048,0x12AB45CD,512),(7,16,8192,0x73A91C2E,1024)]
    assert hashlib.sha256(b).hexdigest() in (tmp_path/'acquisition.txt').read_text()

def test_root_and_flag(tmp_path):
    generate(tmp_path); b=(tmp_path/'usb31.dd').read_bytes(); root=(8192+129)*512; data=root+14*512
    assert b[root+32:root+43]==b'AUDIT   CSV'; assert b[root+128]==229
    c=struct.unpack_from('<H',b,root+64+26)[0]; n=struct.unpack_from('<I',b,root+64+28)[0]
    assert b'IR-7319' in b[data+(c-2)*1024:data+(c-2)*1024+n]
    assert expected_flag()=='NEXIS{2_FAT16_8192_73A91C2E_1024_IR-7319}' and all(expected_flag() not in h for h in HINTS)
