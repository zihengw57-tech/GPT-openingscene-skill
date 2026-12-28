#!/usr/bin/env python3
"""Render an approved GPT conversation and optionally prepend it to a local film."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess as sp
import sys
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import frames

A = frames.ASSETS
UI = A / 'interface.flac'
DURATION = F(69,4)
FF = ['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-xerror','-y']
TAG = 'GPT-Intro/v1'
ENC = ['-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
       '-c:v','libx264','-preset','medium','-crf','12','-threads','4','-g','48',
       '-x264-params','aq-mode=3:aq-strength=0.88:deblock=-1,-1','-movflags','+faststart']
SCALE = 'flags=lanczos+accurate_rnd+full_chroma_int'
TYPES = {'title':22,'ask1':34,'reply1':32,'ask2':34,'reply2':32,'reply3':32}

def seconds(v):
    return '%.9f'%float(v)

def run(args,**kw):
    sp.run([str(a) for a in args], check=True, **kw)

def probe(path):
    obj=json.loads(sp.check_output(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
            '-show_streams','-show_format','-of','json',str(path)]))
    videos=[s for s in obj['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')]
    if not videos:
        raise ValueError('请选择含画面的正片。')
    return (videos[0],next((s for s in obj['streams'] if s['codec_type']=='audio'),None),obj['format'])

def read_prompt(path):
    p=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(p,dict) or set(p)!=set(TYPES):
        raise ValueError('请按模板提供且仅提供 '+'、'.join(TYPES))
    for key,n in TYPES.items():
        value=p[key]
        if not isinstance(value,str):
            raise ValueError(key+' 必须是字符串。')
        value=' '.join(value.split())
        if key=='title':
            value=re.sub(r'(?i)\.mp4$','',value).strip()
            if re.search(r'[/\\:*?"<>|]',value):
                raise ValueError('请用简短片名，不带路径或非法文件名符号。')
        if not value or len(value)>n or any(ord(c)<32 for c in value):
            raise ValueError('%s 请改写为 1 至 %s 个字符，不要截断原句。'%(key,n))
        p[key]=value
    return p

def destination(p):
    p=p.expanduser().absolute()
    if p.suffix.lower()!='.mp4':
        raise ValueError('输出路径应以 .mp4 结尾。')
    if p.exists() or p.is_symlink():
        raise ValueError('保留已有文件，请改用新的输出名。')
    p.parent.mkdir(parents=True,exist_ok=True)
    return p

def publish(src,dst):
    # Publish each fully checked result only to a new file.
    with src.open('rb') as source, dst.open('xb') as handle:
        try:
            shutil.copyfileobj(source,handle,2**20)
        except Exception:
            dst.unlink(missing_ok=True)
            raise

def local(src,dst):
    try:
        dst.symlink_to(src.resolve(strict=True))
    except OSError:
        shutil.copyfile(src,dst)

def concat(tmp,files,out):
    # FFmpeg sees only fixed local names. No user text inside the manifest.
    manifest=tmp/'inputs.ffconcat'
    lines=['ffconcat version 1.0']
    for name,sec in files:
        lines.append('file '+name)
        if sec is not None: lines.append('duration '+seconds(sec))
    manifest.write_text('\n'.join(lines)+'\n',encoding='ascii')
    run(FF+['-protocol_whitelist','file,pipe','-f','concat','-safe','1','-auto_convert','1',
           '-i',manifest,'-map','0:v:0','-an','-c:v','copy','-map_metadata','-1',out])

def intro(tmp,p):
    local(A/'start.mp4',tmp/'start.mp4')
    vfilter='scale=1280:720:out_color_matrix=bt709:out_range=tv:'+SCALE+',format=yuv420p,setsar=1'
    frames.render(tmp,p,['ffmpeg','-filter_threads','3','-vf',vfilter]+ENC+[str(tmp/'chat.mp4')])
    plate=tmp/'prologue.mp4'
    concat(tmp,[('start.mp4',5),('chat.mp4',12.25)],plate)
    v,_,_=probe(plate)
    if int(v['nb_frames'])!=414 or F(v['duration'])!=DURATION:
        raise ValueError('片头未完整渲染。')
    return plate

def dur(v,fmt):
    if 'duration_ts' in v: return F(v['duration_ts'])*F(v['time_base'])
    return F(v.get('duration') or fmt['duration'])

def rotation(v):
    return int(float(next((i['rotation'] for i in v.get('side_data_list',[]) if 'rotation' in i),
                           v.get('tags',{}).get('rotate','0'))))%360

def frame_rate(v):
    for k in ('avg_frame_rate','r_frame_rate'):
        try:
            r=F(v[k])
            if 1<=r<=240: return r
        except (KeyError,ZeroDivisionError,ValueError): pass
    return F(24)

def geom(v):
    w,h=int(v['width']),int(v['height'])
    if rotation(v) in (90,270):w,h=h,w
    return w+w%2,h+h%2

def preflight(src):
    v,a,fmt=probe(src)
    if TAG in fmt.get('tags',{}).get('comment',''):
        raise ValueError('该版本已含 GPT 片头。请改用未加片头的正片。')
    if v.get('color_transfer') in ('smpte2084','arib-std-b67'):
        raise ValueError('HDR 正片需要先匹配片头的色彩空间，未更改原片。')
    if v.get('sample_aspect_ratio','1:1') not in ('1:1','0:1','N/A'):
        raise ValueError('正片使用非方形像素，请按显示宽高比转换为方形像素后再合成。')
    if dur(v,fmt)<=0:raise ValueError('正片缺少有效时长。')
    # A robust second guard for previous 16:9 renders whose comment tag was removed.
    if dur(v,fmt)>=DURATION and not rotation(v):
        w,h=geom(v)
        def thumb(path,stamp):
            return sp.check_output(FF+['-ss',str(stamp),'-i',str(path),'-map','0:V:0','-frames:v','1',
                    '-vf','scale=160:90:force_original_aspect_ratio=decrease,pad=160:90:(ow-iw)/2:(oh-ih)/2,format=gray',
                    '-f','rawvideo','-'])
        if abs(w/h-16/9)<.01:
            def same(t):
                x=thumb(src,t);y=thumb(A/'start.mp4',t)
                return len(x)==len(y)==14400 and sum(abs(i-j) for i,j in zip(x,y))/len(x)<4.0
            if same(1.7) and same(3.77):
                raise ValueError('检测到同款模型选择和滑杆镜头。请使用无片头正片，避免重复。')
    return v,a,fmt

def hashes(file):
    # Hash the decoded planes, ignoring container headers, timestamps and audio.
    result=sp.check_output(FF+['-threads','3','-i',str(file),'-map','0:V:0','-an',
             '-fps_mode','passthrough','-f','framemd5','-'],text=True)
    return [s.split(',')[-1].strip() for s in result.splitlines() if s and not s.startswith('#')]

def normal_fps(src,v):
    fps=frame_rate(v)
    if v.get('avg_frame_rate')!=v.get('r_frame_rate'):
        try: fps=F(v['r_frame_rate'])
        except (KeyError,ValueError,ZeroDivisionError): fps=F(24)
    return fps if 10<=fps<=120 else F(24)

def sized_intro(plate,tmp,w,h,fps,timescale,frames_count):
    dest=tmp/'sized.mp4'
    if (w,h,fps,timescale)==(1280,720,F(24),12288):
        local(plate,dest)
    else:
        # Fit the whole UI. Only the opening gets margins on a non-widescreen master.
        vf=('fps='+str(fps)+',scale=%d:%d:force_original_aspect_ratio=decrease:force_divisible_by=2:'%(w,h)
            +SCALE+',setsar=1,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=0x101114,format=yuv420p,'% (w,h)
            +'tpad=stop_mode=clone:stop_duration=1')
        run(FF+['-i',plate,'-filter_threads','3','-vf',vf,'-frames:v',str(frames_count),
                '-video_track_timescale',str(timescale),'-an']+ENC+[dest])
    return dest

def video_join(tmp,plate,src,v,fmt):
    w,h=geom(v); fps=normal_fps(src,v)
    count=math.floor(DURATION*fps+F(1,2))
    cut=F(count)/fps
    tb=F(v['time_base'])
    source_frames=int(v.get('nb_frames') or 0)
    if not source_frames:source_frames=len(hashes(src))
    joined=tmp/'joined.mp4'
    fine=(v['codec_name']=='h264' and v.get('pix_fmt')=='yuv420p' and v.get('is_avc')=='true'
          and v['index']==0 and 'mp4' in fmt['format_name'] and not rotation(v) and
          F(v.get('start_time','0'))==0 and v.get('has_b_frames')==2 and tb.numerator==1 and
          (F(1)/fps/tb).denominator==1 and frame_rate(v)==fps and
          abs(dur(v,fmt)-F(source_frames)/fps)<F(1,10000) and (w,h)==(v['width'],v['height']))
    if fine:
        try:
            local(src,tmp/'body.mp4')
            sized_intro(plate,tmp,w,h,fps,tb.denominator,count)
            concat(tmp,[('sized.mp4',cut),('body.mp4',None)],joined)
            candidate,_,_=probe(joined)
            if (int(candidate['nb_frames'])==source_frames+count and
                abs(dur(candidate,{})-cut-dur(v,fmt))<=F(1,1000) and
                hashes(joined)[count:]==hashes(src)):
                return joined,count,cut,source_frames,'copy-verified'
        except (sp.CalledProcessError,KeyError,ValueError,OSError):
            pass
    # Preserve frame cadence for variable-rate, rotated, other codec, or incompatible masters.
    if not (tmp/'sized.mp4').is_file():
        sized_intro(plate,tmp,w,h,fps,120000,count)
    graph=('[0:v:0]settb=AVTB,setpts=PTS-STARTPTS,setsar=1[head];'
           '[1:V:0]settb=AVTB,setpts=PTS-STARTPTS,pad=%d:%d:0:0,setsar=1,format=yuv420p[film];'
           '[head][film]concat=n=2:v=1:a=0[all]')%(w,h)
    run(FF+['-i',tmp/'sized.mp4','-i',src,'-filter_complex_threads','3','-filter_complex',graph,
            '-map','[all]','-fps_mode','passthrough','-enc_time_base','1:120000','-video_track_timescale','120000',
            '-an','-c:v','libx264','-threads','4','-preset','fast','-crf','13','-pix_fmt','yuv420p',joined])
    return joined,count,cut,source_frames,'re-encoded'

def finish(tmp,video,title,cut,intro_frames,src=None,v=None,a=None,fmt=None,body_frames=0,mode='intro',mute=False):
    outfile=tmp/('complete.mp4' if src else 'opening.mp4')
    total=cut+(dur(v,fmt) if src else F(0))
    opts=FF+['-i',video]
    if not mute:
        opts+=['-i',UI]
        first=('[1:a]aresample=48000,aformat=channel_layouts=stereo,'
              'apad,atrim=end_sample=%d,asetpts=PTS-STARTPTS[ui]')%round(cut*48000)
        if src and a:
            start=F(a.get('start_time','0'))-F(v.get('start_time','0'))
            offset=round(abs(start)*48000)
            delay=('adelay=%dS:all=1,'%offset if start>=0 else 'atrim=start_sample=%d,'%offset)
            opts+=['-i',src]
            af=first+';[2:a:0]aresample=48000,aformat=channel_layouts=stereo,'+delay
            af+='asetpts=PTS-STARTPTS,apad,atrim=end_sample=%d[body];[ui][body]concat=n=2:v=0:a=1[mix]'%round(dur(v,fmt)*48000)
        else:
            af=first+';[ui]apad,atrim=end_sample=%d[mix]'%round(total*48000)
        opts+=['-filter_complex',af,'-map','0:v:0','-map','[mix]','-c:a','aac','-b:a','320k' if src else '240k','-ar','48000','-ac','2']
    else:
        opts+=['-map','0:v:0','-an']
    opts+=['-map_metadata','-1','-map_chapters','-1','-c:v','copy','-movflags','+faststart',
           '-metadata','title='+title,'-metadata','comment='+TAG+' frames='+str(intro_frames),outfile]
    run(opts)
    ov,oa,of=probe(outfile)
    expected=body_frames+intro_frames
    if int(ov['nb_frames'])!=expected:
        raise RuntimeError('总帧数校验失败。检查源片帧率和转场。')
    if abs(dur(ov,of)-total)>max(.055,1.5/float(frame_rate(ov))):
        raise RuntimeError('成片时长与输入不符，检查源片的时间戳。')
    if mute and oa or not mute and (not oa or abs(dur(oa,of)-total)>.04):
        raise RuntimeError('音轨校验失败。')
    run(FF+['-threads','3','-i',outfile,'-map','0:v:0','-map','0:a?','-f','null','-'])
    print(json.dumps(dict(kind=mode,width=ov['width'],height=ov['height'],cut=float(cut),
          duration=float(of['duration']),frames=expected,body_frames=body_frames,
          audio=oa['codec_name'] if oa else None),ensure_ascii=False))
    return outfile

def main():
    parser=argparse.ArgumentParser(description='Render the GPT intro and optionally prepend it to the current video.')
    parser.add_argument('chat',type=Path,help='UTF-8 dialogue JSON')
    parser.add_argument('output',type=Path,help='new combined .mp4, or standalone opening if --film is omitted')
    parser.add_argument('--film',type=Path,help='clean local source movie')
    parser.add_argument('--also-intro',type=Path,help='optional second output, standalone 17.25 s MP4')
    parser.add_argument('--mute',action='store_true',help='omit all audio, including interface sounds')
    args=parser.parse_args()
    payload=read_prompt(args.chat)
    target=destination(args.output)
    source=args.film.resolve(strict=True) if args.film else None
    extra=destination(args.also_intro) if args.also_intro else None
    if extra and (not source or extra.resolve()==target.resolve()):
        raise ValueError('--also-intro 只用于带正片的任务，两个输出路径必须不同。')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise RuntimeError('需要 ffmpeg 和 ffprobe。')
    if source:v,a,fmt=preflight(source)
    with TemporaryDirectory(prefix='.gpt-intro-',dir=target.parent) as folder:
        tmp=Path(folder)
        plate=intro(tmp,payload)
        if not source or extra:
            result=finish(tmp,plate,payload['title']+' · 对话片头',DURATION,414,mute=args.mute)
            if extra:publish(result,extra)
        if source:
            joined,count,cut,bn,mode=video_join(tmp,plate,source,v,fmt)
            result=finish(tmp,joined,payload['title'],cut,count,source,v,a,fmt,bn,mode,args.mute)
        publish(result,target)
    print(target)

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,RuntimeError,ImportError,sp.CalledProcessError) as exc:
        sys.exit(str(exc))
