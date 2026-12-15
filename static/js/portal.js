const menu=document.getElementById('menu');
menu.onclick=()=>menu.setAttribute('aria-expanded',String(document.getElementById('nav').classList.toggle('open')));
const buscar=document.querySelector('#buscar');
const normalizar=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('_',' ').toLowerCase();
if(buscar)buscar.oninput=()=>{
 document.querySelectorAll('.empresa-logo').forEach(a=>a.hidden=!normalizar(a.querySelector('img').alt).includes(normalizar(buscar.value.trim())));
 document.querySelectorAll('.seccion-empresas').forEach(s=>s.hidden=!s.querySelector('.empresa-logo:not([hidden])'));
 document.getElementById('empty').hidden=!!document.querySelector('.empresa-logo:not([hidden])');
};
const navFicha=document.querySelector('#secciones');
if(navFicha)document.querySelectorAll('#dashboard > div').forEach((d,i)=>{
 const a=document.createElement('a');d.id='panel-'+i;a.href='#'+d.id;
 a.textContent=['Precio y volumen','Máximos y mínimos'][i] || (d.classList.contains('balances-section')?'Estados e indicadores':d.classList.contains('dividendos-section')?'Dividendos':'Comparativo');
 navFicha.append(a);
});
const modal=document.getElementById('zoom');
modal.querySelector('button').onclick=()=>modal.close();
document.querySelectorAll('main img:not(.logo,.logo-pequeño)').forEach(img=>{
 if(img.closest('a'))return;
 img.tabIndex=0;img.setAttribute('role','button');img.title='Ampliar cuadro';
 img.onclick=()=>{const grande=modal.querySelector('img');grande.src=img.src;grande.alt=img.alt;modal.showModal();modal.scrollTo(0,0)};
 img.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();img.click()}};
});
window.addEventListener('load',()=>{
 if(window.Plotly)document.querySelectorAll('.plotly-graph-div').forEach(g=>{
 if(!g.data)return;
 if(g.id==='serie-emisor'){iniciarFicha(g);return;}
 const compact=innerWidth<700;
 Plotly.relayout(g,{'paper_bgcolor':'white','plot_bgcolor':'#f5f9fc','font.color':'#173659','margin.l':52,'margin.r':54,'margin.t':compact?125:85,'margin.b':60,'legend.orientation':'h','legend.y':1.02,'legend.yanchor':'bottom','legend.x':0,'legend.font.size':compact?9:11,'title.text':'','autosize':true});
 });
});

// 06. Precio y volumen en bandas separadas con el mismo eje de fechas.
function iniciarFicha(g) {
 const [linea,barras]=g.data;
 const dias=linea.x, precios=linea.y;
 const fechas=dias.map(d=>Date.parse(d+'T00:00:00Z'));
 const fin=fechas[fechas.length-1], dia=86400000;
 const iso=t=>new Date(t).toISOString().slice(0,10);
 const meses=['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
 const fecha=t=>{const d=new Date(t);return d.getUTCDate()+' '+meses[d.getUTCMonth()]+' '+d.getUTCFullYear()};
 const numero=(n,k=0)=>Number(n).toFixed(k).replace('.',',').replace(/\B(?=(\d{3})+(?!\d))/g,'.');
 const caja=document.createElement('div');
 caja.className='mv06';
 caja.innerHTML=`<style>
 #serie-emisor{height:415px!important}
 .mv06{font-variant-numeric:tabular-nums;color:#16395e}
 .mv06 .rangos,.mv06 .botones{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
 .mv06 .rangos{margin:20px 0 14px;gap:12px}
 .mv06 .periodo{font-size:14px;color:#48637c}
 .mv06 button{font:600 13px "Segoe UI",Arial,sans-serif;background:white;color:#17416b;border:1px solid #d4e1ed;border-radius:7px;min-width:42px;padding:9px 11px}
 .mv06 button:hover{background:#edf5ff}
 .mv06 button[aria-pressed=true]{background:#103b65;border-color:#103b65;color:white}
 .mv06 .lectura{display:grid;grid-template-columns:repeat(5,auto);gap:12px;padding:14px 18px;background:#f3f7fb;border-radius:10px}
 .mv06 .lectura span{display:block;font-size:13px;color:#50667c}
 .mv06 .lectura b{display:block;font-size:16px;margin-top:3px}
 .mv06 .lectura span i{display:inline-block;background:#07549c;width:10px;height:3px;margin-right:5px;vertical-align:middle}
 .mv06 .lectura div:nth-child(3) i{background:#70a9df;height:9px}
 .mv06 .pie06{display:flex;gap:12px;align-items:center;justify-content:space-between;color:#536a81;font-size:13px}
 .mv06 .pie06 button{white-space:nowrap}
 .mv06 .pie06 span{flex:1}
 @media(max-width:600px){.mv06 .pie06{flex-wrap:wrap}.mv06 .pie06 span{flex-basis:100%}}
 @media(max-width:780px){
 #serie-emisor{height:320px!important}
 .mv06 .botones{width:100%;gap:3px}
 .mv06 button{padding:10px 5px;min-width:0;flex:1}
 .mv06 .lectura{grid-template-columns:1fr 1fr;padding:12px;gap:9px}
 .mv06 .lectura div:first-child{grid-column:1/-1;display:flex;gap:10px;align-items:center}
 .mv06 .lectura b{font-size:14px;overflow-wrap:anywhere}
 .mv06 .lectura span,.mv06 .pie06{font-size:12px}
 .mv06 .pie06 button{flex:none;padding:8px}
 }
 </style>
 <div class="rangos"><span class="periodo"></span><div class="botones" role="group" aria-label="Período del gráfico"></div></div>
 <div class="lectura"><div><span>Fecha</span><b></b></div><div><span><i></i>Precio</span><b></b></div><div><span><i></i>Acciones</span><b></b></div><div><span>Efectivo diario</span><b></b></div><div><span>Operaciones</span><b></b></div></div>`;
 g.before(caja);
 const pie=document.createElement('div');
 pie.className='mv06';
 pie.innerHTML='<div class="pie06"><span>Precio de la operación con mayor valor efectivo. Volumen total de la jornada.</span><button type="button" class="descarga06">Descargar PNG</button><button type="button" class="reset06">Restablecer</button></div>';
 g.after(pie);
 const campos=caja.querySelectorAll('b'), periodo=caja.querySelector('.periodo');
 let ultimo=fechas.length-1;
 function leer(i){
  const extra=barras?.customdata[i];
  [fecha(fechas[i]),precios[i]==null?'—':'USD '+numero(precios[i],2),barras?numero(barras.y[i]):'—',extra?'USD '+numero(extra[0],2):'—',extra?numero(extra[1]):'—'].forEach((v,j)=>campos[j].textContent=v);
 }
 function inicio(m){
  if(!m)return fechas[0];
  const f=new Date(fin), y=f.getUTCFullYear(), mes=f.getUTCMonth()-m;
  return Math.max(fechas[0],Date.UTC(y,mes,Math.min(f.getUTCDate(),new Date(Date.UTC(y,mes+1,0)).getUTCDate())));
 }
 let activo=12;
 const botones=caja.querySelector('.botones');
 for(const [m,t] of [[1,'1M'],[3,'3M'],[6,'6M'],[12,'1A'],[36,'3A'],[0,'Todo']]){
  const btn=document.createElement('button');btn.type='button';btn.textContent=t;
  btn.dataset.m=m;btn.onclick=()=>cambiar(m);botones.append(btn);
 }
 function dibujar(a,b,fijar){
  const indices=[];let maxVol=0;
  fechas.forEach((t,i)=>{if(t>=a&&t<=b){indices.push(i);if(barras)maxVol=Math.max(maxVol,barras.y[i]);}});
  const vals=indices.map(i=>precios[i]).filter(Number.isFinite);
  periodo.textContent=fecha(a)+' – '+fecha(b);
  for(const btn of botones.children)btn.setAttribute('aria-pressed',String(+btn.dataset.m===activo));
  ultimo=indices.at(-1);
  if(ultimo!==undefined)leer(ultimo);else campos.forEach(c=>c.textContent='—');
  const ticks=[],labels=[],n=g.clientWidth<540?3:6;
  for(let j=0;j<n;j++){
   const t=Math.round((a+(b-a)*j/(n-1))/dia)*dia;
   if(ticks.at(-1)===iso(t))continue;
   const d=new Date(t);
   ticks.push(iso(t));labels.push((b-a<170*dia?d.getUTCDate()+' ':'')+meses[d.getUTCMonth()]+(b-a>=170*dia?' '+String(d.getUTCFullYear()):''));
  }
  const opts={'xaxis.tickmode':'array','xaxis.tickvals':ticks,'xaxis.ticktext':labels,
   'yaxis2.range':[0,Math.max(1,maxVol*1.1)],'yaxis2.nticks':3,
   'margin.r':30,'margin.l':g.clientWidth<540?48:60,'height':g.clientWidth<540?320:415,
   'xaxis.tickfont.size':11,'annotations':indices.length?[]:[{text:'Sin operaciones en este período',showarrow:false,xref:'paper',yref:'paper',x:0.5,y:0.6}]};
  if(vals.length){
   const min=Math.min(...vals),max=Math.max(...vals),pad=Math.max((max-min)*.12,.01,max*.002);
   opts['yaxis.range']=[Math.max(0,min-pad),max+pad];
   opts['yaxis.tickformat']=max-min<.04?',.3f':',.2f';
  }
  if(fijar)opts['xaxis.range']=[a-dia*.5,b+dia*.5].map(v=>new Date(v).toISOString().slice(0,19));
  return Plotly.relayout(g,opts);
 }
 function cambiar(m){activo=m;return dibujar(inicio(m),fin,true)}
 function mostrarPunto(e){
  const i=e.points[0]?.pointNumber;
  if(Number.isInteger(i))leer(i);
 }
 g.on('plotly_hover',mostrarPunto);
 g.on('plotly_click',mostrarPunto);
 g.on('plotly_unhover',()=>{if(ultimo!==undefined)leer(ultimo)});
 g.on('plotly_relayout',c=>{
  if(!Object.keys(c).some(k=>k.startsWith('xaxis.range')))return;
  const [a,b]=g._fullLayout.xaxis.range.map(x=>Date.parse(String(x).replace(' ','T')+'Z'));
  if(!Number.isFinite(a)||!Number.isFinite(b))return;
  const izq=Math.ceil(a/dia)*dia,der=Math.floor(b/dia)*dia;
  if(izq>der)return;
  if(activo!==null&&izq===inicio(activo)&&der===fin)return;
  activo=null;dibujar(izq,der,false);
 });
 pie.querySelector('.reset06').onclick=()=>cambiar(12);
 pie.querySelector('.descarga06').onclick=()=>Plotly.downloadImage(g,{format:'png',scale:2,filename:'Metrovalores-'+document.querySelector('main h1').textContent.trim()+'-'+iso(fin)});
 cambiar(12);
}
