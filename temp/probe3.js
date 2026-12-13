const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(){return{children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,classList:{add(){},remove(){},toggle(){}},appendChild(c){this.children.push(c)},addEventListener(){},focus(){},querySelector(){return{dataset:{mode:'study'},children:[]}},set innerHTML(v){this._html=v},get innerHTML(){return this._html}};}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl()),createElement:()=>fakeEl(),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,JSON,Math,Object,Int32Array,isNaN,Promise,localStorage:{store:{},getItem(k){return this.store[k]||null},setItem(k,v){this.store[k]=String(v)}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
const f=ctx.toneMark;
console.log('syl luv ->', JSON.stringify(f('luv',4)));
console.log('syl luve ->', JSON.stringify(f('luve',4)));
console.log('syl lv ->', JSON.stringify(f('lv',4)));
console.log('syl nv ->', JSON.stringify(f('nv',3)));
console.log('syl lve ->', JSON.stringify(f('lve',4)));
console.log('syl yi ->', JSON.stringify(f('yi',1)));
console.log('syl shi ->', JSON.stringify(f('shi',4)));
console.log('syl jiu ->', JSON.stringify(f('jiu',3)));
console.log('syl gui ->', JSON.stringify(f('gui',4)));
// 打印 dist 中 toneMark 源码片段
const src=appJs.slice(appJs.indexOf('function toneMark'), appJs.indexOf('function say'));
console.log('---- 源码 ----\n'+src);
