"""Synthetic, deterministic MBR/FAT evidence for file system identification."""
import struct
from pathlib import Path
TITLE = 'DF-003 - The Hidden Partition'
DESCRIPTION = ('Case USB-31: a seized disk has two partitions. One MBR type code is misleading. '
 'Inspect the MBR, then independently identify each file system using its BPB and data-cluster count. '
 'Identify the mismatched partition, its start LBA, volume serial (8 uppercase hex digits), cluster size in bytes, '
 'and the case reference in its root directory. Inspect deleted directory entries as supporting evidence. '
 'Submit NEXIS{partitionNumber_actualFATtype_startLBA_serial_clusterBytes_caseReference}. '
 'Use FAT12 or FAT16 as the actualFATtype. Raw synthetic disk; no Docker required.')
HINTS = ('MBR entries begin at byte 446. A partition type code is a claim, not proof of the actual file system.',
 'Read the boot sector at start LBA times 512. Subtract reserved, FAT and root directory sectors from total sectors; divide by sectors per cluster. FAT12 has fewer than 4085 clusters; FAT16 has fewer than 65525.',
 'For FAT12/16 the serial is at boot offset 39, and the root directory follows the FAT copies. Inspect the mismatched volume root and distinguish deleted entries (first byte E5) from active ones.')
KNOWLEDGE = ' '.join(HINTS) + ' Raw disk images are not E01 containers. A whole-image hash covers the raw image bytes.'
def expected_flag():
    return 'NEXIS{2_FAT16_8192_73A91C2E_1024_IR-7319}'
def volume(total, spc, fatsz, bits, serial, label, files):
    b=bytearray(total*512); b[:3]=b'\xeb\x3c\x90'; b[3:11]=b'MSDOS5.0'
    struct.pack_into('<HBHBHHBHHHII',b,11,512,spc,1,2,224,total,0xf8,fatsz,32,64,0,0)
    b[36:39]=bytes([0x80,0,0x29]); struct.pack_into('<I',b,39,serial)
    b[43:54]=label.encode().ljust(11); b[54:62]=f'FAT{bits}'.encode().ljust(8); b[510:512]=b'\x55\xaa'
    fat=bytearray(fatsz*512)
    def entry(c,val):
        if bits==16: struct.pack_into('<H',fat,c*2,val)
        else:
            o=c+c//2; old=struct.unpack_from('<H',fat,o)[0]; struct.pack_into('<H',fat,o,(old&15)|(val<<4) if c%2 else (old&0xf000)|val)
    entry(0,0xff8 if bits==12 else 0xfff8); entry(1,0xfff if bits==12 else 0xffff)
    root=(1+2*fatsz)*512; data=root+14*512
    b[root:root+11]=label.encode().ljust(11); b[root+11]=8
    for i,(name,content,deleted) in enumerate(files,1):
        stem,ext=name.split('.'); raw=stem.encode().ljust(8)+ext.encode().ljust(3); off=root+i*32; c=i+1
        payload=content.encode(); assert len(payload)<=spc*512
        b[off:off+11]=raw; b[off+11]=32; struct.pack_into('<HHI',b,off+24,0x5d61,c,len(payload))
        b[data+(c-2)*spc*512:data+(c-2)*spc*512+len(payload)]=payload
        if deleted: b[off]=0xe5
        else: entry(c,0xfff if bits==12 else 0xffff)
    b[512:512+len(fat)]=fat; b[512+len(fat):512+2*len(fat)]=fat
    return b

def generate(path):
    import hashlib
    path=Path(path); path.mkdir(parents=True,exist_ok=True)
    disk=bytearray(40960*512); disk[510:512]=b'\x55\xaa'
    specs=[(1,2048,2880,1,9,12,0x12AB45CD,'PUBLIC', [('README.TXT','Public kiosk export. Case IR-1102 closed.',False),('INDEX.CSV','id,status\nIR-1102,closed\nIR-2811,archived',False)]),(7,8192,32768,2,64,16,0x73A91C2E,'ARCHIVE', [('AUDIT.CSV','date,case,status\n2026-11-28,IR-7319,open\n2026-11-27,IR-5220,closed',False),('CASE.TXT','Active investigation reference: IR-7319\nEvidence USB-31\nPreserve original image.',False),('NOTES.TXT','Partition inventory was manually edited before seizure.',False),('OLDCASE.TXT','Historical reference IR-5220; superseded.',True)])]
    for i,(typ,start,total,spc,fs,bits,serial,label,files) in enumerate(specs):
        struct.pack_into('<B3sB3sII',disk,446+i*16,0,b'\xfe\xff\xff',typ,b'\xfe\xff\xff',start,total)
        v=volume(total,spc,fs,bits,serial,label,files); struct.pack_into('<I',v,28,start); disk[start*512:(start+total)*512]=v
    (path/'usb31.dd').write_bytes(disk)
    (path/'acquisition.txt').write_text('Case USB-31\nSynthetic raw MBR disk image\nLogical sector: 512 bytes\nSHA-256: '+hashlib.sha256(disk).hexdigest()+'\n',encoding='ascii')
    (path/'incident.txt').write_text('The inventory claims both partitions match their MBR type codes. Verify independently. Identify the mismatched partition and its active case reference. Deleted records may refer to older cases. Do not mount writable.\n',encoding='ascii')
if __name__=='__main__':
    generate(Path(__file__).resolve().parents[4]/'frontend/public/forensics/df-003')
