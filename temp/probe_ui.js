// 用 jsdom 之类不可用，这里用最小 DOM 桩检查渲染出来的提示面板与状态栏
const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','dist','index.html'),'utf8');
const jsonText=html.match(/<script id="bundle" type="application\/json">([\s\S]*?)<\/script>/)[1];
const appJs=html.match(/<script>\s*\n?([\s\S]*?)<\/script>/g).map(s=>s.replace(/^<script[^>]*>|<\/script>$/g,'')).filter(s=>s.includes('byStart')).pop();
function fakeEl(id){return{id,children:[],_html:'',textContent:'',hidden:false,disabled:false,value:'',className:'',dataset:{},onclick:null,style:{},checked:true,
 classList:{_s:new Set(),add(c){this._s.add(c)},remove(c){this._s.delete(c)},toggle(c,v){v?this._s.add(c):this._s.delete(c)},contains(c){return this._s.has(c)}},
 appendChild(c){this.children.push(c)},addEventListener(){},focus(){},select(){},
 querySelector(){return{dataset:{mode:'study'},children:[]}},
 set innerHTML(v){this._html=v;this.children=[]},get innerHTML(){return this._html}}}
const reg={};
const document={getElementById:id=>id==='bundle'?{textContent:jsonText}:(reg[id]=reg[id]||fakeEl(id)),createElement:()=>fakeEl('x'),body:{scrollHeight:0}};
const ctx={document,window:{scrollTo(){}},console,setTimeout,clearTimeout,JSON,Math,Object,Int32Array,Float64Array,isNaN,Promise,localStorage:{getItem:()=>null,setItem:()=>{}}};
vm.createContext(ctx);vm.runInContext(appJs,ctx);
ctx.init();
const el=id=>reg[id];
console.log('提示面板 hidden =', el('hintpanel').hidden);
console.log('提示按钮 on 类 =', el('btn-hint').classList.contains('on'));
ctx.userPlay('一心一意');
ctx.botTurn();
console.log('接了一手后 hidden =', el('hintpanel').hidden);
console.log('状态栏 =', el('status').innerHTML.replace(/<[^>]+>/g,''));
// 手动开提示
ctx.G.showHint=true; ctx.renderHints();
console.log('手动开启后 hidden =', el('hintpanel').hidden, ' 子元素 =', el('hintpanel').children.length);

// 打完一局后状态栏应带上画像那行
ctx.acct.name='测试员';
ctx.pfFinish(23);
ctx.resetGame();
ctx.userPlay('一心一意');
ctx.botTurn();
console.log('带画像的状态栏 =', reg['status'].innerHTML.replace(/<[^>]+>/g,''));
console.log('pfLine 有内容 =', ctx.pfLine().length>0, ctx.pfLine().replace(/<[^>]+>/g,''));
