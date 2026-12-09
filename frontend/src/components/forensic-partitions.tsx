"use client";
import { useState } from "react";
import { Card, Button } from "./ui";
const base="/forensics/df-003/";
const decoder=new TextDecoder();
export function ForensicPartitions(){
 const [output,setOutput]=useState(""); const [part,setPart]=useState("1"); const [offset,setOffset]=useState("0"); const [busy,setBusy]=useState(false);
 async function inspect(kind:string){setBusy(true);try{
 const r=await fetch(base+"usb31.dd"); if(!r.ok)throw Error("Evidence unavailable"); const buf=await r.arrayBuffer(), v=new DataView(buf), b=new Uint8Array(buf);
 const u16=(o:number)=>v.getUint16(o,true),u32=(o:number)=>v.getUint32(o,true),hex=(n:number,w=2)=>n.toString(16).toUpperCase().padStart(w,"0"),txt=(o:number,n:number)=>decoder.decode(b.slice(o,o+n)).trim();
 if(u16(510)!==0xaa55)throw Error("Invalid MBR signature");
 const lines:string[]=[];
 if(kind==="mbr") {for(let i=0;i<4;i++){const o=446+i*16;if(b[o+4])lines.push(`Partition ${i+1}: type 0x${hex(b[o+4])} | start LBA ${u32(o+8)} | sectors ${u32(o+12)}`);}}
 else if(kind==="hex"){const start=Number(offset);if(!Number.isSafeInteger(start)||start<0||start>=b.length)throw Error("Invalid byte offset (decimal or 0x hex)");for(let o=start;o<Math.min(start+512,b.length);o+=16){const chunk=Array.from(b.slice(o,o+16));lines.push(`${hex(o,8)}  ${chunk.map(x=>hex(x)).join(" ")}  ${chunk.map(x=>x>=32&&x<=126?String.fromCharCode(x):".").join("")}`);}}
 else if(kind==="hash"){const d=await crypto.subtle.digest("SHA-256",buf);lines.push(Array.from(new Uint8Array(d),x=>hex(x)).join("").toLowerCase());}
 else {const e=446+(Number(part)-1)*16, start=u32(e+8)*512, sec=u16(start+11),spc=b[start+13],reserved=u16(start+14),fats=b[start+16],roots=u16(start+17),total=u16(start+19)||u32(start+32),fat=u16(start+22),rootS=Math.ceil(roots*32/sec),clusters=Math.floor((total-reserved-fats*fat-rootS)/spc);
 if(sec!==512||!spc||!fat||start+total*sec>b.length||u16(start+510)!==0xaa55)throw Error("Invalid or unsupported BPB");
 if(kind==="bpb")lines.push(`Bytes/sector: ${sec}`,`Sectors/cluster: ${spc}`,`Reserved sectors: ${reserved}`,`FAT copies: ${fats}`,`Sectors/FAT: ${fat}`,`Root entries: ${roots}`,`Root sectors: ${rootS}`,`Total sectors: ${total}`,`Data clusters: ${clusters}`,`Volume serial: ${hex(u32(start+39),8)}`,`Volume label: ${txt(start+43,11)}`,`Boot text (not authoritative): ${txt(start+54,8)}`);
 else {const root=start+(reserved+fats*fat)*sec,data=root+rootS*sec;for(let i=0;i<roots;i++){const o=root+i*32;if(!b[o])break;if(b[o+11]&24)continue;const deleted=b[o]===229,name=(deleted?"?"+txt(o+1,7):txt(o,8))+"."+txt(o+8,3),size=u32(o+28),c=u16(o+26),pos=data+(c-2)*spc*sec;lines.push(`${deleted?"DELETED":"ACTIVE"} ${name} | cluster ${c} | ${size} bytes`);if(c>=2&&size<=spc*sec&&pos+size<=b.length)lines.push(txt(pos,size));else lines.push("Content not supported by this single-cluster reader");}}
 }setOutput(lines.join("\n"));}catch(e){setOutput(e instanceof Error?e.message:"Analysis failed");}finally{setBusy(false);}}
 return <Card title="DF-003 | Partition Investigation Workbench"><p className="mb-3 text-sm text-muted">Compare partition claims with boot-sector geometry. All analysis is read-only.</p><div className="mb-3 flex flex-wrap gap-3">{["usb31.dd","acquisition.txt","incident.txt"].map(n=><a key={n} href={base+n} download className="text-accent underline">Download {n}</a>)}</div><div className="mb-3 flex flex-wrap gap-2"><Button disabled={busy} onClick={()=>inspect("mbr")}>Read MBR</Button><Button disabled={busy} onClick={()=>inspect("hash")}>SHA-256</Button><select aria-label="Partition" className="rounded border border-line bg-bg p-2" value={part} onChange={e=>setPart(e.target.value)}><option value="1">Partition 1</option><option value="2">Partition 2</option></select><Button disabled={busy} onClick={()=>inspect("bpb")}>Inspect BPB</Button><Button disabled={busy} onClick={()=>inspect("root")}>Root directory</Button></div><div className="flex gap-2"><input aria-label="Byte offset" className="rounded border border-line bg-bg p-2" value={offset} onChange={e=>setOffset(e.target.value)}/><Button disabled={busy} onClick={()=>inspect("hex")}>Hex view (512 bytes)</Button></div><pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap rounded border border-line bg-bg p-3 text-xs">{busy?"Analyzing...":output||"Choose an analysis tool."}</pre></Card>;
}
