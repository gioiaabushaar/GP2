import { PageHeader } from "@/components/ui";

const resources = [
  {
    "title": "Digital Forensics Fundamentals",
    "category": "Digital Forensics",
    "room": "https://tryhackme.com/room/digitalforensicsfundamentals",
    "writeup": "https://medium.com/%40jonathan.sanfer/digital-forensics-fundamentals-phases-evidence-acquisition-and-metadata-analysis-ce4362940989"
  },
  {
    "title": "Windows Forensics 1",
    "category": "Digital Forensics",
    "room": "https://tryhackme.com/room/windowsforensics1",
    "writeup": "https://github.com/OsmanDhaqane/windows-forensics-1-tryhackme-writeup"
  },
  {
    "title": "Wireshark: The Basics",
    "category": "Digital Forensics",
    "room": "https://tryhackme.com/room/wiresharkthebasics",
    "writeup": "https://github.com/Cajac/TryHackMe-Writeups/blob/main/Walkthroughs/Easy/Wireshark_The_Basics.md"
  },
  {
    "title": "Reversing ELF",
    "category": "Assembly & Reverse Engineering",
    "room": "https://tryhackme.com/room/reverselfiles",
    "writeup": "https://medium.com/%40rayenhafsawy/reversing-elf-tryhackme-writeup-abccb7b788cc"
  },
  {
    "title": "Intro to x86-64",
    "category": "Assembly & Reverse Engineering",
    "room": "https://tryhackme.com/room/introtox8664",
    "writeup": "https://daniooo.medium.com/intro-to-x86-64-tryhackme-writeup-1af49688e537"
  },
  {
    "title": "Windows x64 Assembly",
    "category": "Assembly & Reverse Engineering",
    "room": "https://tryhackme.com/room/win64assembly",
    "writeup": "https://medium.com/%40emphay/tryhackme-windows-x64-assembly-walkthrough-aa31752c8195"
  },
  {
    "title": "Defensive Security Intro",
    "category": "Defense & Blue Team",
    "room": "https://tryhackme.com/room/defensivesecurityintro",
    "writeup": "https://github.com/nithiya-rajesh/Tryhackme-Writeups/blob/main/TryHackMe-Writeups-main/Walkthroughs/Easy/Defensive_Security_Intro.md"
  },
  {
    "title": "SOC Fundamentals",
    "category": "Defense & Blue Team",
    "room": "https://tryhackme.com/room/socfundamentals",
    "writeup": "https://cyberiumx.com/write-ups/tryhackme-answers-for-soc-fundamentals/"
  },
  {
    "title": "Incident Response Fundamentals",
    "category": "Defense & Blue Team",
    "room": "https://tryhackme.com/room/incidentresponsefundamentals",
    "writeup": "https://medium.com/%40jonathan.sanfer/incident-response-fundamentals-lifecycle-frameworks-and-alert-triage-b178c74a665d"
  },
  {
    "title": "Logs Fundamentals",
    "category": "Defense & Blue Team",
    "room": "https://tryhackme.com/room/logsfundamentals",
    "writeup": "https://medium.com/%40jonathan.sanfer/logs-fundamentals-log-types-windows-event-logs-and-web-access-log-analysis-f7c12b13eab0"
  }
];
const categories = Array.from(new Set(resources.map((r) => r.category)));

export default function ExternalResources() {
  return (
    <>
      <PageHeader title="External Learning Resources" subtitle="10 TryHackMe rooms and independent walkthroughs, curated by Gioia." />
      <p className="mb-6 text-sm text-muted">External links only. Rooms and walkthroughs belong to their respective creators. Access may require a subscription. Try the room before opening its solution.</p>
      {categories.map((category) => (
        <section key={category} className="mb-8">
          <h2 className="mb-4 text-lg font-semibold text-white">{category}</h2>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {resources.filter((r) => r.category === category).map((r) => (
              <article key={r.room} className="flex flex-col rounded-xl border border-line bg-card p-5">
                <h3 className="font-semibold text-white">{r.title}</h3>
                <p className="mt-2 text-sm font-bold text-red-500">Curated by: Gioia Abu Alshaar</p>
                <p className="mt-2 text-xs text-muted">External resource - TryHackMe</p>
                <div className="mt-5 flex flex-wrap gap-3">
                  <a className="rounded-lg border border-line px-3 py-2 text-sm text-accent hover:underline" href={r.room} target="_blank" rel="noopener noreferrer">Open Room</a>
                  <a className="rounded-lg border border-line px-3 py-2 text-sm text-white hover:underline" href={r.writeup} target="_blank" rel="noopener noreferrer">View Write-up</a>
                </div>
              </article>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}