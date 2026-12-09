export const code = ["mov ebx, 0x31", "add ebx, 0x29", "xor ecx, ecx", "xor edx, edx", "cmp len, 8", "jne fail", "loop: movzx eax, byte [input+ecx]", "push eax", "call transform", "cmp al, byte [target+ecx]", "jne fail", "pop eax", "imul eax, ecx+1", "add edx, eax", "inc ecx", "cmp ecx, 8", "jl loop", "cmp edx, 2462", "jne fail", "jmp success", "transform: xor al, bl", "rol al, 3", "add al, cl", "add al, 7", "ret", "fail: halt", "success: halt"];
export const target = [79, 120, 225, 210, 147, 199, 40, 30];
export const checksum = 2462;
export type CPU={pc:number;eax:number;ebx:number;ecx:number;edx:number;zf:boolean;sf:boolean;stack:number[];status:string;steps:number};
export const initial=():CPU=>({pc:0,eax:0,ebx:0,ecx:0,edx:0,zf:false,sf:false,stack:[],status:"running",steps:0});
export function step(s:CPU,input:string):CPU{
 if(s.status!=="running")return s;
 const n={...s,stack:[...s.stack],pc:s.pc+1,steps:s.steps+1};
 const cmp=(a:number,b:number)=>{n.zf=a===b;n.sf=a<b;};
 switch(s.pc){
 case 0:n.ebx=0x31;break;case 1:n.ebx+=0x29;break;case 2:n.ecx=0;break;case 3:n.edx=0;break;
 case 4:cmp(input.length,8);break;case 5:if(!s.zf)n.pc=25;break;
 case 6:n.eax=input.charCodeAt(s.ecx)&255;break;case 7:n.stack.push(s.eax);break;
 case 8:n.stack.push(9);n.pc=20;break;case 9:cmp(s.eax&255,target[s.ecx]);break;
 case 10:if(!s.zf)n.pc=25;break;case 11:n.eax=n.stack.pop()!;break;
 case 12:n.eax*=s.ecx+1;break;case 13:n.edx+=s.eax;break;case 14:n.ecx++;break;
 case 15:cmp(s.ecx,8);break;case 16:if(s.sf)n.pc=6;break;case 17:cmp(s.edx,checksum);break;
 case 18:if(!s.zf)n.pc=25;break;case 19:n.pc=26;break;
 case 20:n.eax=(s.eax^s.ebx)&255;break;case 21:n.eax=((s.eax<<3)|(s.eax>>>5))&255;break;
 case 22:n.eax=(s.eax+s.ecx)&255;break;case 23:n.eax=(s.eax+7)&255;break;case 24:n.pc=n.stack.pop()!;break;
 case 25:n.status="failure";n.pc=25;break;case 26:n.status="success";n.pc=26;break;
 }return n;
}
