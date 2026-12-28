'use strict'
// Reuse the approved canvas choreography. All prompt inputs stay in JSON.
const fs = require('node:fs')
const path = require('node:path')
const {once} = require('node:events')
const {drawChat} = require('./scene.js')
const root = path.resolve(__dirname, '..', 'assets')
const read = name => JSON.parse(fs.readFileSync(name, 'utf8'))
const asset = name => path.join(root, name)
const xy = read(asset('cursor.json'))
const native = (() => {
  for (const name of ['@napi-rs/canvas','canvas']) {
    try { return require(name) } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') console.error(e.message) }
  }
  return null
})()
async function main(){
  if(!native)throw Error('Node 需要 @napi-rs/canvas 或 canvas。请检查 NODE_PATH 或使用浏览器渲染路径。')
  if(process.argv[2]==='--check')return
  const [fn,cnPath,latinPath]=process.argv.slice(2)
  const config=read(fn)
  function installFont(file,alias){
    if(!file)return
    if(native.GlobalFonts){
      if(!native.GlobalFonts.registerFromPath(file,alias))throw Error('无法载入字体 '+alias)
    } else native.registerFont(file,{family:alias})
  }
  installFont(cnPath,'PolarSC')
  installFont(latinPath,'MetroL')
  const [plate,greeting]=await Promise.all(['plate.png','greeting.png'].map(x=>native.loadImage(asset(x))))
  const canvas=native.createCanvas(1920,1080)
  const ctx=canvas.getContext('2d')
  for(let n=120;n<414;n++){
    drawChat(canvas,n*1.25,config,plate,greeting,xy)
    let pixels=native.GlobalFonts ? canvas.data() : Buffer.from(ctx.getImageData(0,0,1920,1080).data.buffer)
    if(!process.stdout.write(pixels))await once(process.stdout,'drain')
  }
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
