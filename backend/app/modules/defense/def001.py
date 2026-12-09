TITLE = "DEF-001 - Operation Midnight Breach"
DESCRIPTION = "Investigate seven evidence files, correlate the compromised login, process and outbound destination. No Docker required."
KNOWLEDGE = "Start with failed and successful password logins. Correlate the session ID with process parent IDs. Compare DNS answers with outbound firewall records. Submit source_user_pid_destination inside NEXIS braces."
def expected_flag():
    return 'NEXIS{198.51.100.77_deploy_4317_203.0.113.91}'
