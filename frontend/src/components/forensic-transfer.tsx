"use client";
import { useState } from "react";
import { Card, Button } from "./ui";
const base = "/forensics/df-002/";
const names = ["workstation.dd", "volatile_snapshot.bin", "traffic.pcap", "acquisition.txt", "incident.txt"];
const decoder = new TextDecoder();
export function ForensicTransfer() {
  const [output, setOutput] = useState("");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  async function inspect(kind: string) {
    setBusy(true); setOutput("");
    try {
      const name = kind === "memory" ? names[1] : kind === "pcap" ? names[2] : names[0];
      const response = await fetch(base + name); if (!response.ok) throw new Error("Evidence unavailable");
      const buf = await response.arrayBuffer(), v = new DataView(buf), b = new Uint8Array(buf);
      const filter = query.toLowerCase();
      let lines: string[] = [];
      if (kind === "hash") {
        const digest = await crypto.subtle.digest("SHA-256", buf);
        lines = ["SHA-256: " + Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2,"0")).join("")];
      } else if (kind === "disk") {
        const sector = v.getUint16(11,true), spc = b[13], reserved = v.getUint16(14,true), fats = b[16], count = v.getUint16(17,true), fatSize = v.getUint16(22,true);
        const root = (reserved + fats*fatSize)*sector, data = root + Math.ceil(count*32/sector)*sector;
        for (let i=0;i<count;i++) {
          const off=root+i*32; if (!b[off]) break; if (b[off]===229 || (b[off+11]&24)) continue;
          const name=decoder.decode(b.slice(off,off+8)).trim()+"."+decoder.decode(b.slice(off+8,off+11)).trim();
          const size=v.getUint32(off+28,true); let c=v.getUint16(off+26,true), left=size; const chunks: string[]=[]; const seen=new Set<number>();
          while (c>=2 && c<65528 && left>0 && !seen.has(c)) {seen.add(c); const start=data+(c-2)*sector*spc; const n=Math.min(left,sector*spc); chunks.push(decoder.decode(b.slice(start,start+n))); left-=n; c=v.getUint16(reserved*sector+c*2,true);}
          lines.push(name+" ("+size+" bytes)\n"+chunks.join(""));
        }
      } else if (kind === "memory") {
        if (!filter.trim()) throw new Error("Enter a search term for volatile strings.");
        const text=decoder.decode(b); lines=Array.from(text.matchAll(/[\x20-\x7e]{8,}/g), m=>"0x"+(m.index??0).toString(16)+"  "+m[0]).filter(x=>x.toLowerCase().includes(filter));
      } else {
        if (v.getUint32(0,true)!==0xa1b2c3d4 || v.getUint32(20,true)!==1) throw new Error("Unsupported PCAP format");
        const ip=(o:number)=>Array.from(b.slice(o,o+4)).join(".");
        for(let o=24,n=1;o+16<=b.length;n++) {
          const len=v.getUint32(o+8,true), start=o+16, end=start+len; if(end>b.length) throw new Error("Truncated packet"); o=end;
          if(len<42 || v.getUint16(start+12)!==0x0800 || b[start+23]!==17) continue;
          const u=start+14+(b[start+14]&15)*4; if(u+8>end) continue;
          const sp=v.getUint16(u),dp=v.getUint16(u+2); let payload=decoder.decode(b.slice(u+8,end)).replace(/[^\x20-\x7e]/g,".");
          if(dp===53 && u+20<end) { let pos=u+20; const labels:string[]=[]; while(pos<end && b[pos]>0 && b[pos]<=63 && pos+1+b[pos]<=end){const l=b[pos++];labels.push(decoder.decode(b.slice(pos,pos+l)));pos+=l;} payload="DNS query: "+labels.join("."); }
          lines.push(`#${n} UDP ${ip(start+26)}:${sp} -> ${ip(start+30)}:${dp} | ${payload}`);
        }
      }
      if (filter && kind!=="hash" && kind!=="memory") lines=lines.filter(x=>x.toLowerCase().includes(filter));
      setOutput(lines.length ? lines.join("\n\n") : "No matching records.");
    } catch(e) {setOutput(e instanceof Error ? e.message : "Analysis failed");} finally {setBusy(false);}
  }
  return <Card title="DF-002 | Digital Investigation Workbench">
    <p className="mb-3 text-sm text-muted">Case WS-17. Correlate disk, volatile records and network traffic. All tools read the supplied evidence without modifying it.</p>
    <div className="mb-4 grid gap-2 sm:grid-cols-2">{names.map(n=><a key={n} href={base+n} download className="rounded-lg border border-line p-3 text-sm text-accent underline">Download {n}</a>)}</div>
    <p className="mb-2 text-xs text-muted">FAT16 raw volume; synthetic volatile snapshot (not a native RAM dump); classic Ethernet PCAP. Use Wireshark for full packet inspection.</p>
    <input className="mb-3 w-full rounded-lg border border-line bg-bg p-2 text-sm" placeholder="Search job, PID, IP, file name or payload" value={query} onChange={e=>setQuery(e.target.value)}/>
    <div className="flex flex-wrap gap-2">{[["disk","Read FAT16 files"],["memory","Search memory strings"],["pcap","Inspect UDP / DNS"],["hash","Hash disk image"]].map(([k,label])=><Button key={k} disabled={busy} onClick={()=>inspect(k)}>{label}</Button>)}</div>
    <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap break-all rounded-lg border border-line bg-bg p-3 text-xs text-white">{busy?"Analyzing...":output||"Select an analysis tool."}</pre>
  </Card>;
}
