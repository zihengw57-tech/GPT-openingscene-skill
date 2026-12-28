"""Frame source for the fixed 5.00–17.25 s conversation. Never evaluate dialogue as code."""
import base64
import json
import os
import shutil
import subprocess as sp
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / 'assets'

def font(family, env):
    if os.getenv(env):
        p = Path(os.environ[env]).expanduser().resolve(strict=True)
        return str(p), int(os.getenv(env+'_INDEX','0'))
    if shutil.which('fc-match'):
        query = 'Noto Sans CJK SC:lang=zh-cn' if family == 'zh' else 'Liberation Sans'
        result = sp.check_output(['fc-match', '-f', '%{file}|%{index}|%{family}', query], text=True)
        if '|' in result:
            file, index, name = result.split('|',2)
            if family != 'zh' or any(k in name for k in ['CJK','Hei','SimSun','WenQuan','Source Han','YaHei','Droid Sans Fallback','PingFang','宋','黑','楷','汉']):
                if Path(file).is_file():
                    return file,int(index or '0')
    names = (['C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/simhei.ttf',
              '/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
            if family=='zh' else ['C:/Windows/Fonts/arial.ttf','/System/Library/Fonts/Supplemental/Arial.ttf',
              '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'])
    for f in names:
        if Path(f).is_file():
            return f, 2 if 'NotoSansCJK' in f else 0
    if family=='zh':
        raise RuntimeError('找不到中文字体。请将 INTRO_CJK 指向可用的中文 OTF、TTF 或 TTC 字体。')
    return '',0

def fonts(tmp, payload):
    cjk, index = font('zh','INTRO_CJK')
    latin = font('en','INTRO_LATIN')[0]
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return cjk,latin
    tt=TTFont(cjk, fontNumber=index, lazy=True)
    cmap=tt.getBestCmap() or {}
    chars=''.join(payload.values())+'已省略等待时间正在生成打开和一起工作'
    missing=sorted(set(c for c in chars if ord(c)>127 and ord(c) not in cmap))
    if missing:
        raise ValueError('请改写以下字体不支持的字符或设置 INTRO_CJK 选择其他字体：'+''.join(missing))
    tt.close()
    if Path(cjk).suffix.lower() in ('.ttc','.otc'):
        # Keep the font outlines lazy. A loaded CFF table would be needlessly recompiled.
        tt=TTFont(cjk, fontNumber=index, lazy=True)
        for rec in tt['name'].names:
            if rec.nameID in (1,4,6,16):
                rec.string=('PolarSC-Regular' if rec.nameID==6 else 'Polar SC').encode(rec.getEncoding())
        p=tmp/('sc.otf' if 'CFF ' in tt else 'sc.ttf')
        tt.save(p)
        cjk=str(p)
        tt.close()
    return cjk,latin

def browser_pipe(pipe, payload, fontfiles):
    # Optional offline route for hosts with Playwright but no Node canvas.
    from playwright.sync_api import sync_playwright
    def uri(p,media):
        return 'data:'+media+';base64,'+base64.b64encode(Path(p).read_bytes()).decode('ascii')
    with sync_playwright() as pw:
        executable=os.getenv('INTRO_CHROMIUM','')
        if not executable and not Path(pw.chromium.executable_path).is_file():
            executable=shutil.which('chromium') or shutil.which('google-chrome')
        browser=pw.chromium.launch(headless=True,executable_path=executable or None)
        try:
            page=browser.new_page()
            page.context.set_offline(True)
            page.set_content('<canvas width="1920" height="1080"></canvas>')
            page.add_script_tag(path=str(HERE/'scene.js'))
            p={'data':payload,'xy':json.loads((ASSETS/'cursor.json').read_text('utf-8')),
               'images':[uri(ASSETS/x,'image/png') for x in ('plate.png','greeting.png')],
               'fonts':[[n,uri(path,'application/octet-stream')] for n,path in zip(('PolarSC','MetroL'),fontfiles) if path]}
            page.evaluate("""async p=>{
                const imgs=await Promise.all(p.images.map(async url=>{let img=new Image(); img.src=url;await img.decode();return img}))
                for(const [name,url] of p.fonts){const f=new FontFace(name,'url('+url+')');document.fonts.add(await f.load())}
                const cn=document.querySelector('canvas')
                window.frame=n=>{drawChat(cn,n*1.25,p.data,...imgs,p.xy);return cn.toDataURL('image/png').split(',')[1]}
            }""",p)
            for n in range(120,414):
                pipe.write(base64.b64decode(page.evaluate('n=>window.frame(n)',n)))
        finally:
            browser.close()

def render(tmp, payload, command):
    ff=fonts(tmp,payload)
    prompt=tmp/'chat.json'
    prompt.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    node=shutil.which('node')
    script=str(HERE/'frames.cjs')
    via_node=node and not sp.run([node,script,'--check'],stderr=sp.DEVNULL).returncode
    if via_node:
        spec=['-f','rawvideo','-pix_fmt','rgba','-s','1920x1080']
    else:
        spec=['-f','image2pipe','-vcodec','png']
    cmd=command[:1]+['-v','error','-nostdin']+spec+['-framerate','24','-i','pipe:0']+command[1:]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        try:
            with enc.stdin as pipe:
                if via_node:
                    sp.run([node,script,str(prompt),*ff],stdout=pipe,check=True)
                else:
                    browser_pipe(pipe,payload,ff)
        except Exception:
            enc.kill()
            raise
        if enc.wait():
            raise RuntimeError('对话动画编码失败。')
