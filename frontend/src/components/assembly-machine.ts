export const target = [121, 114, 111, 98, 100, 0];
export const code = ["cmp len, 6", "jne failure", "mov ecx, 0", "movzx eax, byte [input+ecx]", "xor eax, 0x37", "cmp al, byte [target+ecx]", "jne failure", "inc ecx", "cmp ecx, 6", "jl loop", "jmp success", "failure: ret", "success: ret"];
export type CPU = {pc:number; eax:number; ecx:number; zf:boolean; sf:boolean; status:"running"|"success"|"failure"};
export const initial = ():CPU => ({pc:0,eax:0,ecx:0,zf:false,sf:false,status:"running"});
export function step(s:CPU,input:string):CPU {
 if(s.status!=="running") return s;
 const n={...s,pc:s.pc+1};
 const cmp=(a:number,b:number)=>{n.zf=a===b;n.sf=a<b;};
 switch(s.pc){
 case 0: cmp(input.length,6);break;
 case 1: if(!s.zf)n.pc=11;break;
 case 2: n.ecx=0;break;
 case 3: n.eax=input.charCodeAt(s.ecx)&255;break;
 case 4: n.eax=s.eax^0x37;n.zf=n.eax===0;n.sf=false;break;
 case 5: cmp(s.eax&255,target[s.ecx]);break;
 case 6: if(!s.zf)n.pc=11;break;
 case 7: n.ecx=s.ecx+1;n.zf=n.ecx===0;n.sf=false;break;
 case 8: cmp(s.ecx,6);break;
 case 9: if(s.sf)n.pc=3;break;
 case 10:n.pc=12;break;
 case 11:n.status="failure";n.pc=11;break;
 case 12:n.status="success";n.pc=12;break;
 }
 return n;
}
export function run(s:CPU,input:string):CPU {for(let i=0;i<100 && s.status==="running";i++)s=step(s,input);return s;}
