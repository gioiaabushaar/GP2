#!/bin/sh
# Serve a bash shell as "student" in the browser on :7681.
# -W = writable (student can type); credential gate handled by the NEXIS lab manager.
exec ttyd -p 7681 -W -t fontSize=15 -t 'theme={"background":"#0b1021"}' \
     su - student
