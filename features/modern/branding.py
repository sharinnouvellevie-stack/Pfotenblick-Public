"""Windows branding for the unsigned viewer. Only artwork and splash resources change."""
import ctypes
from ctypes import wintypes as W
from pathlib import Path
import io
import os
import shutil
import struct
import tempfile
from PIL import Image, ImageDraw
from resource_update import PE, TARGET, digest


def paw(size):
    im = Image.new('RGBA',(512,512))
    d = ImageDraw.Draw(im)
    for x,y,a in ((85,201,23),(197,108,10),(315,108,-10),(427,201,-23)):
        toe = Image.new('RGBA',(152,180))
        ImageDraw.Draw(toe).ellipse((22,12,130,168),fill='#d285ff')
        im.alpha_composite(toe.rotate(a,Image.Resampling.BICUBIC),(x-76,y-90))
    d.rounded_rectangle((154,213,358,446),radius=101,fill='#bd65fb')
    for x in (179,333):
        d.ellipse((x-89,302,x+89,480),fill='#bd65fb')
    d.polygon([(100,350),(173,254),(339,254),(412,350)],fill='#bd65fb')
    return im.resize((size,size),Image.Resampling.LANCZOS)


def windows_icon(out, old):
    data = io.BytesIO()
    paw(256).save(data,'ICO',sizes=[(n,n) for n in old['sizes']])
    blob = data.getvalue()
    sha = digest(blob)
    name = 'Pfotenblick-Katze-'+sha[:12]+'.ico'
    with Image.open(io.BytesIO(blob)) as image:
        if sorted(w for w,h in image.ico.sizes()) != old['sizes']:
            raise ValueError('Windows icon sizes')
    (out/name).write_bytes(blob)
    (out/old['file_name']).unlink()
    return dict(old, file_name=name, sha256=sha, artwork='violet-paw')


def splash(group):
    # The viewer sends WM_SETTEXT to control 666 throughout startup.
    pack = struct.pack
    def wide(s):
        return (s+'\0').encode('utf-16le')
    dlg = bytearray(pack('<IIHhhhh',0x900008c0,0,3,0,0,279,51))
    dlg.extend(b'\0'*4+wide('Pfotenblick')+pack('<H',10)+wide('Segoe UI'))
    def label(x,y,w,h,ident,value,style=0):
        dlg.extend(b'\0'*(-len(dlg)%4))
        dlg.extend(pack('<IIhhhhHHH',0x50000000|style,0,x,y,w,h,ident,65535,130))
        dlg.extend(value+b'\0\0')
    label(10,14,24,24,65535,pack('<HH',65535,group),3)
    label(41,7,229,13,65535,wide('Pfotenblick'))
    label(41,23,229,24,666,wide('…'))
    return bytes(dlg)


def resources(pe):
    changes = {}
    groups = [k for k in pe.resources if k[0]==14 and isinstance(k[1],int)]
    if not groups:
        raise ValueError('Viewer icon missing')
    for key, (_,data) in pe.resources.items():
        if key[:2]==TARGET:
            changes[key]=None
        if key[:2]==(5,'SPLASHSCREEN'):
            changes[key]=splash(min(g[1] for g in groups))
        if key in groups:
            group=bytearray(data)
            for i in range(struct.unpack_from('<H',data,4)[0]):
                off=6+i*14
                width,height,_,_,_,_,_,ident=struct.unpack_from('<BBBBHHIH',data,off)
                n=width or 256
                if width!=height:
                    raise ValueError('Non-square icon')
                buf=io.BytesIO()
                paw(n).save(buf,'PNG')
                icon=buf.getvalue()
                icons=[k for k in pe.resources if k[:2]==(3,ident)]
                if not icons:
                    raise ValueError('Missing group member')
                for k in icons:
                    changes[k]=icon
                struct.pack_into('<BBBBHHIH',group,off,width,height,0,0,1,32,len(icon),ident)
            changes[key]=bytes(group)
    if not any(k[:2]==TARGET for k in changes) or not any(k[:2]==(5,'SPLASHSCREEN') for k in changes):
        raise ValueError('Unexpected viewer resources')
    return changes


def rebrand(viewer, expected):
    before=PE(viewer.read_bytes())
    if before.certificate!=(0,0) or digest(before.data)!=expected:
        raise ValueError('Expected the verified unsigned Windows build')
    changes=resources(before)
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    begin=api.BeginUpdateResourceW
    begin.argtypes=[W.LPCWSTR,W.BOOL]
    begin.restype=W.HANDLE
    write=api.UpdateResourceW
    write.argtypes=[W.HANDLE,ctypes.c_void_p,ctypes.c_void_p,W.WORD,ctypes.c_void_p,W.DWORD]
    write.restype=W.BOOL
    end=api.EndUpdateResourceW
    end.argtypes=[W.HANDLE,W.BOOL]
    end.restype=W.BOOL
    with tempfile.TemporaryDirectory(dir=viewer.parent) as temp:
        dest=Path(temp)/viewer.name
        shutil.copyfile(viewer,dest)
        h=begin(str(dest),False)
        if not h:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            for (kind,name,lang),blob in changes.items():
                res=name if isinstance(name,int) else ctypes.create_unicode_buffer(name)
                buf=ctypes.create_string_buffer(blob) if blob else None
                if not write(h,kind,res,lang,buf,len(blob or b'')):
                    raise ctypes.WinError(ctypes.get_last_error())
        except BaseException:
            end(h,True)
            raise
        if not end(h,False):
            raise ctypes.WinError(ctypes.get_last_error())
        result=bytearray(dest.read_bytes())
        updated=PE(result)
        for k,pos in updated.resource_entries.items():
            struct.pack_into('<I',result,pos+8,before.resources[k][0])
        after=PE(bytes(result))
        expected_resources={k:(cp,changes.get(k,blob)) for k,(cp,blob) in before.resources.items()
                            if k[:2]!=TARGET}
        if after.resources!=expected_resources or after.certificate!=(0,0):
            raise ValueError('Resource comparison failed')
        if (before.code,before.identity,before.overlay)!=(after.code,after.identity,after.overlay):
            raise ValueError('Changes outside Windows resources')
        dest.write_bytes(result)
        os.replace(dest,viewer)
    return digest(result)
