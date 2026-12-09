"use client";
import {useState} from "react";
import {Card,Button} from "./ui";
import {code,target,initial,step,run} from "./assembly-machine";
export function AssemblyWorkbench(){
 const [input,setInput]=useState("");const [cpu,setCPU]=useState(initial);
 const hex=(n:number)=>"0x"+n.toString(16).toUpperCase().padStart(2,"0");
 return <Card title="ASM-001 | Assembly Workbench">
 <p className="mb-3 text-sm text-muted">Trace a simplified x86 password checker. ASCII input only. This is a bounded educational simulator, not a native debugger.</p>
 <a className="text-accent underline" href="/assembly/asm-001/checker.asm" download>Download checker.asm</a>
 <p className="my-3 font-mono text-sm">target: {target.map(hex).join(" ")}</p>
 <input aria-label="Candidate password" className="w-full rounded border border-line bg-bg p-2" value={input} maxLength={32} onChange={e=>{setInput(e.target.value.replace(/[^ -~]/g,""));setCPU(initial());}} placeholder="Candidate password"/>
 <div className="my-3 flex flex-wrap gap-2"><Button disabled={cpu.status!=="running"} onClick={()=>setCPU(s=>step(s,input))}>Step</Button><Button disabled={cpu.status!=="running"} onClick={()=>setCPU(s=>run(s,input))}>Run</Button><Button onClick={()=>setCPU(initial())}>Reset</Button></div>
 <div className="grid gap-3 sm:grid-cols-2"><pre className="overflow-auto rounded border border-line bg-bg p-3 text-xs">{code.map((line,i)=><div key={i} className={cpu.pc===i?"bg-accent/20 text-accent":""}>{cpu.pc===i?"> ":"  "}{i.toString().padStart(2,"0")} {line}</div>)}</pre>
 <div className="space-y-2 rounded border border-line p-3 font-mono text-sm"><p>EAX: {hex(cpu.eax)}</p><p>ECX: {cpu.ecx}</p><p>ZF: {Number(cpu.zf)}</p><p>SF: {Number(cpu.sf)}</p><p>Instruction: {cpu.pc}</p><p role="status">Result: {cpu.status}</p></div></div>
 </Card>;
}
