TITLE = "DEF-002 - Race Against Time"
DESCRIPTION = "Contain a simulated ransomware incident, preserve critical services and restore a clean backup. No Docker required."
KNOWLEDGE = "Correlate EDR and file events to identify the initial endpoint. Isolate it before advancing time. Restrict workstation SMB without blocking critical services. Stop the suspicious process, then restore the latest verified clean backup."
def expected_flag():
    return "NEXIS{CONTAINED_WS17_BK03}"
