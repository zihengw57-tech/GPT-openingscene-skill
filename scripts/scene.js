// Coordinates in the reference's 910×512 design grid. Positions are sampled from its cursor track.
function drawChat(cn, f, data, plate, greeting, xy) {
  const q=cn.getContext("2d"), R=cn.width/910, T=cn.height/512
  q.save(); q.setTransform(R,0,0,T,0,0)
  q.imageSmoothingEnabled=true
  try{ q.imageSmoothingQuality="high" }catch(e){}
  const clamp=a=>Math.min(1,Math.max(0,a)),lerp=(a,b,p)=>a+(b-a)*p
  const s=(a,b,t=f)=>clamp((t-a)/(b-a)), sm=(a,b,t=f)=>{let x=s(a,b,t);return x*x*(3-2*x)}
  const iso=(fn)=>{q.save();fn();q.restore()}, fade=(opacity,fn)=>{if(opacity>0)iso(()=>{q.globalAlpha*=clamp(opacity);fn()})}
  const around=(x,y,k,fn)=>iso(()=>{q.translate(x,y);q.scale(k,k);q.translate(-x,-y);fn()})
  function rect(x,y,w,h,r,fill,line,sw=1){
    r=Math.min(w/2,h/2,r)
    q.beginPath();q.moveTo(x+r,y);q.arcTo(x+w,y,x+w,y+h,r);q.arcTo(x+w,y+h,x,y+h,r)
    q.arcTo(x,y+h,x,y,r);q.arcTo(x,y,x+w,y,r);q.closePath()
    if(fill){q.fillStyle=fill;q.fill()} if(line){q.strokeStyle=line;q.lineWidth=sw;q.stroke()}
  }
  function line(points,c,sw=1.6,fill){
    q.beginPath();q.moveTo(points[0],points[1]);for(let k=2;k<points.length;k+=2)q.lineTo(points[k],points[k+1])
    if(fill){q.closePath();q.fillStyle=fill;q.fill()}
    if(c){q.lineWidth=sw;q.strokeStyle=c;q.lineJoin="round";q.lineCap="round";q.stroke()}
  }
  function font(size){q.font=size+'px MetroL, Arial, PolarSC, "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif';q.textBaseline='alphabetic';q.textAlign="left"}
  function width(t,sz){font(sz);return q.measureText(t).width}
  function label(t,x,y,z=25.3,color='#f5f6f9',align='left'){
    font(z);q.fillStyle=color;q.textAlign=align;q.fillText(t,x,y+z*.36)
  }
  function fit(msg,max=710,sz=25.3){return sz*Math.min(1,max/(width(msg,sz)||1))}
  function type(t,start,end){
    const chars=Array.from(t)
    const p=s(start,end)
    const pos=(p+0.0046*Math.sin(p*16.23)+0.003*Math.sin(p*44))*Math.max(0,chars.length-1)
    return f<start?"":f>=end?t:chars.slice(0,1+Math.floor(pos)).join('')
  }
  const text='#f6f7fb',asst='#f6f7f9',cue='#bfc0c4'
  q.drawImage(plate,0,0,910,512)
  const morph=sm(197.3,212)
  if(morph<1) {
    // Retain the original blank chat composer and gently slide its left edge.
    const offset=(1-morph)*32
    q.drawImage(plate,0,348,287,150,-offset,348,287,150)
    q.drawImage(plate,295,348,90,150,273-offset,348,90+offset,150)
    fade(1-sm(197.88,202.2),()=>q.drawImage(greeting,351,117-morph*50,208,52))
  }
  const xbar=61.2+32*morph
  const first=f<199.7, second=f>=268.5 && f<354
  const focused=first||second
  const msg=first?data.ask1:data.ask2
  const show=first?type(msg,151.8,186.8):type(msg,271,340.7)
  const size=fit(msg,first?662:664)
  if(focused){
    if(show)label(show,xbar,396.6,size,text)
    const x=xbar+width(show,size)+3.0
    q.fillStyle=text;q.fillRect(x,382.2,1.88,29.2)
  }else{
    label('和 Codex 一起工作',xbar,396.4,25.35,'#a2a3a7')
  }
  // Press and release the send button.
  const press=Math.max(0,(sm(196,199.5)-sm(200,206.5)),(sm(351,354)-sm(354,360)))
  if(focused&&show || press>0) {
    const active=focused&&show
    if(press>0){
      q.beginPath();q.arc(807.1,450.85,24.5,0,Math.PI*2);q.fillStyle='#2b2c2f';q.fill()
    }
    around(807.2,450.8,1-.116*press,()=>{
      rect(784.1,427.7,46.25,46.25,23.1,active?'#ffffff':'#97989b')
      line([797.5,450.3,807.2,440.8,817.0,450.3],'#131519',2.4)
      line([807.2,441.6,807.2,460.2],'#131519',2.4)
    })
  }
  // Scroll distances and button rise in reference frame units (30 Hz).
  const lift=48.3*sm(347,360.2)+29.6*sm(378.4,398.2)+69.9*sm(449,462.3)+44.2*sm(476,488.2)
  function bubble(str,mid,a,b,max) {
    const p=sm(a,b)
    if(p<=0)return
    const fontSize=fit(str,max),w=width(str,fontSize)+48
    const y=mid+93*(1-p),l=845.5-w,x=l+w/2
    fade(p,()=>around(x,y,.873+.127*p,()=>{
      rect(l,y-28.4,w,56.8,28.4,'#1a355a')
      label(str,l+24,y-.6,fontSize,'#edf4ff')
    }))
  }
  function answer(str,y,a,b) {
    if(f<a || y<-20)return
    const z=fit(str,751)
    fade(.55+.45*sm(a,a+2.1),()=>label(type(str,a,b),70,y+1.8*(1-sm(a,a+3)),z,asst))
  }
  let file=data.title+'.mp4'
  const sc=fit('打开 '+file,552,22.1)
  const cardWidth=width('打开 '+file,sc)+126.2
  const ptr=(j)=>xy[Math.min(517,Math.max(148,j))]
  let pos=ptr(Math.floor(f)).map((v,j)=>lerp(v,ptr(Math.ceil(f))[j],f-Math.floor(f)))
  pos[0]+=sm(490,511)*.5*(cardWidth-314)
  const hover=sm(0,15,69+cardWidth-pos[0])
  iso(()=>{
    q.beginPath();q.rect(0,0,910,350);q.clip()
    bubble(data.ask1,67.45-lift,201.4,209.6,662)
    fade(1-sm(453,457),()=>answer(data.reply1,154.5-lift,218.25,253.6))
    bubble(data.ask2,245.95-lift,355,364.2,664)
    answer(data.reply2,329.1-lift,372.4,408.7)
    answer(data.reply3,372.45-lift,416.5,439.7)
    const wait=sm(451,457),gen=sm(478.2,482.3)
    if(wait>0)fade(wait,()=>{
      let yy=430.7-lift
      rect(70.3,yy-7.6,19.2,15.1,2.7,null,'#c4c5c7',1.28)
      line([74.9,yy-3.35,78.3,yy,74.9,yy+3.3],'#c4c5c7',1.24);line([79.6,yy+3.2,84.1,yy+3.2],'#c4c5c7',1.2)
      let job='正在生成 ', status='已生成 '
      function running(title,alpha){
        let z=fit(title+file,705,19.65)
        fade(alpha,()=>{
          label(title,100.5,yy,z,'#bebfc3')
          label(file,100.5+width(title,z),yy,z,'#a8a9ad')
        })
      }
      running(job,1-gen);running(status,gen)
      if(gen<1){
        let g=q.createLinearGradient(102,0,355,0)
        const center=s(454,478)*1.32-.16
        for(const [k,alpha] of [[-.156,.002],[0,.78],[.156,.002]])g.addColorStop(clamp(center+k),'rgba(255,255,255,'+alpha+')')
        fade(1-gen,()=>label(job+file,100.5,yy,fit(job+file,705,19.65),g))
      }
    })
    const open=sm(479,487), down=sm(514.35,516.1)
    if(open>0)fade(open,()=>{
      let cx=68.4,cy=498.25-lift+3.8*(1-open)
      const w=cardWidth
      const anchor=cx+w/2
      around(anchor,cy,1-(1-open)*.055-.048*down,()=>{
        iso(()=>{
          q.shadowColor='rgba(0,0,0,.36)';q.shadowBlur=18*R;q.shadowOffsetY=5*R
          rect(cx,cy-33.6,w,67.2,17.9,'#212225','#363739',.9)
        })
        let gr=q.createLinearGradient(cx,0,cx+w,0)
        gr.addColorStop(0,'#252629');gr.addColorStop(1,'#202124')
        rect(cx,cy-33.6,w,67.2,17.9,gr,'#36373a',.9)
        fade(hover,()=>rect(cx,cy-33.6,w,67.2,17.9,'#333439','#4d4d51',.95))
        const x=cx+18.8,y=cy-16.9
        // Video document icon in the same position and blue as the reference.
        iso(()=>{
          q.shadowColor='rgba(60,118,230,.17)';q.shadowBlur=6*R
          line([x,y,x+16.9,y,x+26.3,y+9.5,x+26.3,y+33.7,x,y+33.7],null,0,'#b4cfff')
        })
        line([x+16.9,y,x+26.3,y+9.5,x+16.9,y+9.5],null,0,'#7896ce')
        line([x+9,y+12.55,x+9,y+24.8,x+19.2,y+18.75],null,0,'#284268')
        line([x+.8,y+32.2,x+25.5,y+32.2],'#7aa2ed',1.6)
        label('打开 '+file,cx+64.3,cy,sc,'#f7f8fa')
        const ax=cx+w-42.1
        line([ax,cy+8.2,ax+16.7,cy-8.4,ax+.2,cy-8.4],'#c4c5c9',1.86)
        line([ax+16.7,cy-8.4,ax+16.7,cy+8.2],'#c4c5c9',1.86)
      })
    })
    // Clip the passing bubbles into the background as they reach the edge.
    let g=q.createLinearGradient(0,0,0,33)
    g.addColorStop(0,'rgba(17,18,21,1)');g.addColorStop(1,'rgba(17,18,21,0)')
    q.fillStyle=g;q.fillRect(124,0,786,33)
    if(f>346 && f<451)q.drawImage(plate,0,0,130,37,0,0,130,37)
    let btm=q.createLinearGradient(0,332,0,350)
    btm.addColorStop(0,'rgba(16,17,20,0)');btm.addColorStop(1,'rgba(16,17,20,1)')
    q.fillStyle=btm;q.fillRect(0,332,910,18)
  })
  fade(sm(450,452),()=>label('已省略等待时间',883.5,24.6-9*sm(476,488.2),14.14,'#c7c8cc','right'))
  for(let event of [[149.2,128,387.5],[199.1,806.6,451],[268.4,202.1,387.6],[353.6,806.6,451],[515.3,pos[0],pos[1]]]){
    let p=s(event[0],event[0]+10)
    if(p>0&&p<1)fade((1-p)*.48,()=>{
      q.beginPath();q.arc(event[1],event[2],4+18*p,0,Math.PI*2);q.strokeStyle='#ffffff';q.lineWidth=1;q.stroke()
    })
  }
  // White reference pointer with the captured travels and press response.
  iso(()=>{
    q.translate(pos[0]-.35,pos[1]-.96)
    const k=1-.13*Math.max(sm(149,152)-sm(152,155),sm(196,200)-sm(200,204),sm(267,270)-sm(270,275),sm(350,354)-sm(354,359),sm(514,517))
    q.scale(k,k);q.shadowColor='#000000aa';q.shadowBlur=4*R;q.shadowOffsetY=2.7*R
    line([0,0,0,22.5,5.9,17.1,10.1,26.1,14.8,24.1,10.4,15.2,18.4,15.1],'#090b10',1.38,'#fbfcff')
  })
  q.restore()
}

if(typeof module !== 'undefined') module.exports = {drawChat}
