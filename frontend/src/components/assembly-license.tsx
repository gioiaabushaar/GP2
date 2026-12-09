"use client";
import {useState} from "react";
import {Card,Button} from "./ui";
import {code,target,checksum,initial,step} from "./assembly-license-machine";
export function AssemblyLicense(){
 const [input,setInput]=useState("");const [cpu,setCPU]=useState(initial);const [bp,setBP]=useState(-1);const [trace,setTrace]=useState<string[]>([]);
 const hex=(n:number)=>"0x"+n.toString(16).toUpperCase().padStart(2,"0");
 function execute(run:boolean){let s=cpu;const log:string[]=[];for(let i=0;i<(run?500:1)&&s.status==="running";i++){const old=s;s=step(s,input);log.push(`${old.pc}: ${code[old.pc]} | EAX=${hex(s.eax)} EDX=${hex(s.edx)} SP=${s.stack.length}`);if(run&&s.pc===bp)break;}setCPU(s);setTrace(t=>[...t,...log].slice(-500));}
 function reset(){setCPU(initial());setTrace([]);}
 return <Card title="ASM-002 | License Investigation Workbench">
 <p className="text-sm mb-3">Recover the license using five analysis stages: registers, stack, memory, byte transformations and checksum. Educational x86-style simulator; pseudo instructions are not native machine code.</p>
 <a className="underline" href="/assembly/asm-002/license.asm" download>Download disassembly</a>
 <div className="my-3 rounded border border-line p-3"><label>Candidate license (ASCII)<input className="block w-full bg-bg border border-line rounded p-2" value={input} maxLength={32} onChange={e=>{setInput(e.target.value.replace(/[^ -~]/g,""));reset();}}/></label><div className="flex flex-wrap gap-2 mt-2"><Button onClick={()=>execute(false)}>Step</Button><Button onClick={()=>execute(true)}>Run / Continue</Button><Button onClick={reset}>Reset</Button></div><p className="mt-2">Status: {cpu.status} | Instructions: {cpu.steps} | Breakpoint: {bp<0?"none":bp}</p></div>
 <div className="grid gap-3 lg:grid-cols-2"><div className="border border-line rounded p-2 max-h-96 overflow-auto"><h3>Disassembly (click to toggle breakpoint)</h3>{code.map((line,i)=><button type="button" key={i} onClick={()=>setBP(bp===i?-1:i)} className={`block w-full text-left font-mono text-xs p-1 ${cpu.pc===i?"bg-accent/20 text-accent":""}`}>{bp===i?"●":"○"} {i.toString().padStart(2,"0")} {line}</button>)}</div><div className="space-y-3"><div className="border border-line rounded p-3 font-mono text-sm"><h3>Registers</h3>{Object.entries({EAX:cpu.eax,EBX:cpu.ebx,ECX:cpu.ecx,EDX:cpu.edx,EIP:cpu.pc,ZF:Number(cpu.zf),SF:Number(cpu.sf)}).map(([k,v])=><p key={k}>{k}: {hex(v)}</p>)}</div><div className="border border-line rounded p-3"><h3>Stack (top first)</h3><pre>{[...cpu.stack].reverse().map(hex).join("\n")||"Empty"}</pre></div></div></div>
 <div className="border border-line rounded p-3 my-3"><h3>Memory inspector</h3><table className="w-full text-xs font-mono"><thead><tr><th>Offset</th><th>Input</th><th>Target</th></tr></thead><tbody>{target.map((v,i)=><tr key={i} className={cpu.ecx===i?"bg-accent/20":""}><td>{hex(i)}</td><td>{i<input.length?hex(input.charCodeAt(i)):"--"}</td><td>{hex(v)}</td></tr>)}</tbody></table><p>Expected checksum: {checksum} | Current: {cpu.edx}</p></div>
 <div className="border border-line rounded p-3"><h3>Execution trace</h3><pre className="max-h-64 overflow-auto text-xs">{trace.join("\n")||"No instructions executed."}</pre></div>
 </Card>;
}
