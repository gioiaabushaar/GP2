TITLE = "DF-002 - Operation Silent Transfer"
DESCRIPTION = """Investigate a suspected unauthorized transfer from WS-17. Download the FAT16 image, synthetic volatile snapshot, PCAP and acquisition notes. Identify the unapproved job ID from the disk, correlate its process PID and destination IP in volatile evidence, and confirm the matching transfer and receipt in the PCAP. Verify the image SHA-256. Submit NEXIS{job_pid_destinationIP_first12SHA256} (uppercase job ID, decimal PID, dotted IP, lowercase digest prefix). No Docker required. Use the workbench or Wireshark and a forensic image reader."""
HINTS = ("Start with the disk audit and approval records; identify the job that has no approval.", "Search the volatile snapshot for the job ID and correlate its process and socket records.", "Filter the PCAP by the destination IP and inspect UDP payloads for matching job and receipt. Verify the disk digest before assembling the flag.")
KNOWLEDGE = " ".join(HINTS) + " A DNS lookup alone is not proof of transfer. A synthetic snapshot is not a native memory capture."
def expected_flag():
    return "NEXIS{TX-8427_2748_198.51.100.42_a8a83a67cac5}"
