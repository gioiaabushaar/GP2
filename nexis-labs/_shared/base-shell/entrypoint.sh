#!/bin/sh
# Start cron only for labs that need it (marker file created in the lab image).
[ -f /etc/nexis-start-cron ] && cron
exec ttyd -p 7681 -W -t fontSize=15 -t 'theme={"background":"#0b1021"}' su - student
