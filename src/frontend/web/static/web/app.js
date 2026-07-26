const readData=id=>{const n=document.getElementById(id);if(!n)return null;try{return JSON.parse(n.textContent)}catch{return null}}
const money=n=>`$${Math.round(Number(n)).toLocaleString()}`
const number=n=>Math.round(Number(n)).toLocaleString()
const svgEl=(name,attrs={})=>{const el=document.createElementNS("http://www.w3.org/2000/svg",name);Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v));return el}
const empty=node=>node.innerHTML='<div class="empty">No data available for this selection.</div>'

const renderBar=node=>{
    const rows=readData(node.dataset.source);if(!Array.isArray(rows)||!rows.length)return empty(node)
    const max=Math.max(...rows.map(r=>Number(r[node.dataset.value])||0),1),wrap=document.createElement("div");wrap.className="bar-chart"
    rows.forEach(r=>{const value=Number(r[node.dataset.value])||0,line=document.createElement("div");line.className="bar-row";line.innerHTML=`<span class="bar-label">${r[node.dataset.label]}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(2,value/max*100)}%"></div></div><span class="bar-value">${number(value)}</span>`;wrap.appendChild(line)})
    node.replaceChildren(wrap)
}

const lineFrame=(rows,xKey,yKey,moneyMode)=>{
    const width=820,height=320,left=66,right=20,top=20,bottom=46,ys=rows.map(r=>Number(r[yKey])).filter(Number.isFinite)
    if(ys.length<2)return null
    let min=Math.min(...ys),max=Math.max(...ys),pad=Math.max(1,(max-min)*.08);min=Math.max(0,min-pad);max+=pad
    const x=i=>left+i*(width-left-right)/Math.max(1,rows.length-1),y=v=>top+(max-v)*(height-top-bottom)/Math.max(1,max-min)
    const svg=svgEl("svg",{viewBox:`0 0 ${width} ${height}`})
    for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,yy=y(v);svg.appendChild(svgEl("line",{x1:left,x2:width-right,y1:yy,y2:yy,stroke:"#e2e7e4"}));const t=svgEl("text",{x:left-8,y:yy+4,"text-anchor":"end",fill:"#68746f","font-size":"11"});t.textContent=moneyMode?money(v):number(v);svg.appendChild(t)}
    const ticks=Math.min(7,rows.length);for(let t=0;t<ticks;t++){const i=Math.round(t*(rows.length-1)/Math.max(1,ticks-1)),label=svgEl("text",{x:x(i),y:height-16,"text-anchor":"middle",fill:"#68746f","font-size":"10"});label.textContent=rows[i][xKey];svg.appendChild(label)}
    return{svg,x,y,width,height,left,right,top,bottom}
}

const renderLine=node=>{
    const rows=readData(node.dataset.source);if(!Array.isArray(rows)||rows.length<2)return empty(node)
    const frame=lineFrame(rows,node.dataset.label,node.dataset.value,node.dataset.money==="1");if(!frame)return empty(node)
    frame.svg.appendChild(svgEl("polyline",{points:rows.map((r,i)=>`${frame.x(i)},${frame.y(Number(r[node.dataset.value]))}`).join(" "),fill:"none",stroke:"#2f6f5c","stroke-width":"3","stroke-linecap":"round","stroke-linejoin":"round"}))
    node.replaceChildren(frame.svg)
}

const renderMultiLine=node=>{
    const rows=readData(node.dataset.source);if(!Array.isArray(rows)||!rows.length)return empty(node)
    const xKey=node.dataset.x,yKey=node.dataset.y,seriesKey=node.dataset.series,series=[...new Set(rows.map(r=>r[seriesKey]))],years=[...new Set(rows.map(r=>Number(r[xKey])))].sort((a,b)=>a-b)
    if(years.length<2)return empty(node)
    const dense=years.flatMap(year=>series.map(entity=>rows.find(r=>Number(r[xKey])===year&&r[seriesKey]===entity)).filter(Boolean)),frame=lineFrame(dense,xKey,yKey,true);if(!frame)return empty(node)
    const width=820,height=320,left=66,right=20,top=20,bottom=46,ys=rows.map(r=>Number(r[yKey])).filter(Number.isFinite);let min=Math.min(...ys),max=Math.max(...ys),pad=Math.max(1,(max-min)*.08);min=Math.max(0,min-pad);max+=pad
    const x=year=>left+(year-years[0])*(width-left-right)/Math.max(1,years.at(-1)-years[0]),y=v=>top+(max-v)*(height-top-bottom)/Math.max(1,max-min),colors=["#2f6f5c","#b77b42","#6f6b91"]
    const svg=svgEl("svg",{viewBox:`0 0 ${width} ${height}`})
    for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,yy=y(v);svg.appendChild(svgEl("line",{x1:left,x2:width-right,y1:yy,y2:yy,stroke:"#e2e7e4"}));const t=svgEl("text",{x:left-8,y:yy+4,"text-anchor":"end",fill:"#68746f","font-size":"11"});t.textContent=money(v);svg.appendChild(t)}
    series.forEach((entity,index)=>{const points=rows.filter(r=>r[seriesKey]===entity).sort((a,b)=>Number(a[xKey])-Number(b[xKey]));svg.appendChild(svgEl("polyline",{points:points.map(r=>`${x(Number(r[xKey]))},${y(Number(r[yKey]))}`).join(" "),fill:"none",stroke:colors[index%colors.length],"stroke-width":"3","stroke-linecap":"round","stroke-linejoin":"round"}));const label=svgEl("text",{x:left+index*210,y:13,fill:colors[index%colors.length],"font-size":"12","font-weight":"700"});label.textContent=entity;svg.appendChild(label)})
    const ticks=Math.min(8,years.length);for(let t=0;t<ticks;t++){const year=years[Math.round(t*(years.length-1)/Math.max(1,ticks-1))],label=svgEl("text",{x:x(year),y:height-16,"text-anchor":"middle",fill:"#68746f","font-size":"10"});label.textContent=year;svg.appendChild(label)}
    node.replaceChildren(svg)
}

const addMonths=(month,step)=>{const[y,m]=month.split("-").map(Number),i=y*12+m-1+step;return`${Math.floor(i/12).toString().padStart(4,"0")}-${(i%12+1).toString().padStart(2,"0")}`}
const forecast=(rows,alpha,horizon=6)=>{
    const values=rows.map(r=>Number(r.avg_price_usd)),smooth=[values[0]];for(const value of values.slice(1))smooth.push(alpha*value+(1-alpha)*smooth.at(-1))
    const recent=smooth.slice(-Math.min(6,smooth.length)),deltas=recent.slice(1).map((v,i)=>v-recent[i]),trend=deltas.length?deltas.reduce((a,b)=>a+b,0)/deltas.length:0,residuals=values.map((v,i)=>v-smooth[i]),mean=residuals.reduce((a,b)=>a+b,0)/residuals.length,variance=residuals.length>1?residuals.reduce((a,b)=>a+(b-mean)**2,0)/(residuals.length-1):0,sigma=Math.sqrt(variance),last=smooth.at(-1)
    return{mean:values.reduce((a,b)=>a+b,0)/values.length,history:rows.map((r,i)=>({month:r.month,actual:values[i],ewma:smooth[i]})),future:Array.from({length:horizon},(_,i)=>{const step=i+1,estimate=Math.max(0,last+trend*step),width=1.96*sigma*Math.sqrt(step);return{month:addMonths(rows.at(-1).month,step),forecast:estimate,lower:Math.max(0,estimate-width),upper:estimate+width}})}
}
const renderForecast=(node,alpha)=>{
    const rows=readData(node.dataset.source);if(!Array.isArray(rows)||rows.length<4)return empty(node)
    const data=forecast(rows,alpha),labels=[...data.history.map(x=>x.month),...data.future.map(x=>x.month)],values=[...data.history.flatMap(x=>[x.actual,x.ewma]),...data.future.flatMap(x=>[x.lower,x.upper,x.forecast])],width=900,height=360,left=66,right=20,top=22,bottom=48
    let min=Math.min(...values),max=Math.max(...values),pad=Math.max(1,(max-min)*.08);min=Math.max(0,min-pad);max+=pad
    const x=i=>left+i*(width-left-right)/Math.max(1,labels.length-1),y=v=>top+(max-v)*(height-top-bottom)/Math.max(1,max-min),svg=svgEl("svg",{viewBox:`0 0 ${width} ${height}`})
    for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,yy=y(v);svg.appendChild(svgEl("line",{x1:left,x2:width-right,y1:yy,y2:yy,stroke:"#e2e7e4"}));const t=svgEl("text",{x:left-8,y:yy+4,"text-anchor":"end",fill:"#68746f","font-size":"11"});t.textContent=money(v);svg.appendChild(t)}
    const start=data.history.length-1,upper=[{upper:data.history.at(-1).ewma},...data.future].map((p,i)=>`${x(start+i)},${y(p.upper)}`),lower=[{lower:data.history.at(-1).ewma},...data.future].map((p,i)=>`${x(start+i)},${y(p.lower)}`).reverse();svg.appendChild(svgEl("polygon",{points:[...upper,...lower].join(" "),fill:"rgba(111,107,145,.14)"}))
    const meanY=y(data.mean);svg.appendChild(svgEl("line",{x1:left,x2:width-right,y1:meanY,y2:meanY,stroke:"#9aa39e","stroke-width":"1.5","stroke-dasharray":"4 5"}))
    svg.appendChild(svgEl("polyline",{points:data.history.map((p,i)=>`${x(i)},${y(p.actual)}`).join(" "),fill:"none",stroke:"#2f6f5c","stroke-width":"2.6"}))
    svg.appendChild(svgEl("polyline",{points:data.history.map((p,i)=>`${x(i)},${y(p.ewma)}`).join(" "),fill:"none",stroke:"#b77b42","stroke-width":"2.4"}))
    svg.appendChild(svgEl("polyline",{points:[{forecast:data.history.at(-1).ewma},...data.future].map((p,i)=>`${x(start+i)},${y(p.forecast)}`).join(" "),fill:"none",stroke:"#6f6b91","stroke-width":"2.6","stroke-dasharray":"7 5"}))
    const ticks=Math.min(8,labels.length);for(let t=0;t<ticks;t++){const i=Math.round(t*(labels.length-1)/Math.max(1,ticks-1)),label=svgEl("text",{x:x(i),y:height-16,"text-anchor":"middle",fill:"#68746f","font-size":"10"});label.textContent=labels[i];svg.appendChild(label)}
    node.replaceChildren(svg)
}

const initAlpha=()=>{const wrap=document.querySelector("[data-alpha-control]"),node=document.querySelector('[data-chart="forecast-live"]');if(!wrap||!node)return;const range=wrap.querySelector("[data-alpha-range]"),numberInput=wrap.querySelector("[data-alpha-number]");const apply=value=>{const n=Math.min(1,Math.max(0,Number(value)));if(!Number.isFinite(n))return;range.value=n;numberInput.value=n;renderForecast(node,n)};range.addEventListener("input",()=>apply(range.value));numberInput.addEventListener("input",()=>{if(numberInput.value!=="")apply(numberInput.value)});apply(node.dataset.alpha||.35)}

document.addEventListener("DOMContentLoaded",()=>{document.querySelectorAll("[data-chart]").forEach(node=>{if(node.dataset.chart==="bar")renderBar(node);if(node.dataset.chart==="line")renderLine(node);if(node.dataset.chart==="multi-line")renderMultiLine(node);if(node.dataset.chart==="forecast-live")renderForecast(node,Number(node.dataset.alpha||.35))});initAlpha()})
