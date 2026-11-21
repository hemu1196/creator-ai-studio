"""Shared, deterministic branding geometry for editor PNG previews and FFmpeg."""
from pathlib import Path
import hashlib
import json
from PIL import Image, ImageDraw
from app.services.caption_generator import render_harfbuzz_caption_card, get_font_file_for_script, detect_script

DEFAULT_ENGAGEMENT = {
    'subscribe_enabled': True, 'like_enabled': True,
    'subscribe_text': 'SUBSCRIBE FOR MORE', 'like_text': 'LIKE',
    'subscribe_color': '#dc2626', 'like_color': '#172554',
    'text_color': '#ffffff', 'opacity': 0.95, 'scale': 1.0,
    'subscribe_x': 0.08, 'like_x': 0.66, 'y': 0.86,
}

def rgba(value, opacity=1):
    from PIL import ImageColor
    rgb = ImageColor.getrgb(value)
    return (*rgb[:3], round(max(0, min(1, opacity))*255))

def shaped_tile(text, size, color='#ffffff', max_width=900,font_choice='auto'):
    """Use the same HarfBuzz/FreeType renderer as multilingual captions."""
    text = str(text).strip()[:240]
    if not text:
        return Image.new('RGBA', (1, 1))
    preset = {'font_size': size, 'y_position': 80, 'text_color': rgba(color),
              'highlight_color': rgba(color), 'bg_color': (0,0,0,0)}
    script=detect_script(text)
    font=get_font_file_for_script(script if script!='latin' or font_choice not in ('noto_telugu','noto_devanagari') else 'telugu' if font_choice=='noto_telugu' else 'devanagari')
    img = render_harfbuzz_caption_card([text], -1,font,preset,video_w=8192,video_h=1024)
    box = img.getbbox()
    if not box:
        return Image.new('RGBA', (1,1))
    img = img.crop(box)
    if img.width > max_width:
        img = img.resize((max_width, max(1, round(img.height*max_width/img.width))), Image.Resampling.LANCZOS)
    return img

def watermark_tile(config, w=1080, h=1920):
    kind = config.get('type', 'none')
    if kind == 'none':
        return None
    padding = max(4, round(float(config.get('padding', 16))*w/1080))
    max_w = int(w * float(config.get('max_width', 0.84)))
    max_h = int(h * float(config.get('max_height', 0.13)))
    parts = []
    if kind in ('logo','both') and config.get('logo_path'):
        logo = Image.open(config['logo_path']).convert('RGBA')
        logo.thumbnail((int(w*float(config.get('scale',0.18))), max_h-2*padding), Image.Resampling.LANCZOS)
        parts.append(logo)
    if kind in ('text','both') and config.get('text','').strip():
        size = max(16, round(w*float(config.get('scale',0.18))*0.23))
        parts.append(shaped_tile(config['text'],size,config.get('color','#ffffff'),max_w-2*padding,config.get('font','auto')))
    if not parts:
        return None
    gap = padding if len(parts)>1 else 0
    tile_w = sum(p.width for p in parts)+gap+padding*2
    tile_h = max(p.height for p in parts)+padding*2
    tile = Image.new('RGBA',(tile_w,tile_h))
    draw = ImageDraw.Draw(tile)
    bg = config.get('background_color','#111827')
    bg_alpha = float(config.get('background_opacity',0.55))
    border = config.get('border_color','#ffffff')
    bw = max(0, round(float(config.get('border_width',0))*w/1080))
    draw.rounded_rectangle((0,0,tile_w-1,tile_h-1),radius=round(float(config.get('radius',24))*w/1080),
        fill=rgba(bg,bg_alpha),outline=rgba(border) if bw else None,width=bw)
    x=padding
    for part in parts:
        tile.alpha_composite(part,(x,(tile_h-part.height)//2));x+=part.width+gap
    tile.thumbnail((max_w,max_h),Image.Resampling.LANCZOS)
    if config.get('shadow'):
        from PIL import ImageFilter
        shadow = Image.new('RGBA', (tile.width+16, tile.height+16))
        mask=Image.new('L',shadow.size);mask.paste(tile.getchannel('A'),(8,10))
        mask=mask.filter(ImageFilter.GaussianBlur(5)).point(lambda a:round(a*float(config.get('shadow_opacity',0.4))))
        shadow.putalpha(mask);shadow.alpha_composite(tile,(8,4));tile=shadow
        tile.thumbnail((max_w,max_h),Image.Resampling.LANCZOS)
    tile.putalpha(tile.getchannel('A').point(lambda a: round(a*float(config.get('opacity',0.85)))))
    return tile

def watermark_rect(config, tile, w, h):
    mx,my=round(w*0.04),round(h*float(config.get('top_margin',0.045)))
    position=config.get('position','top_center')
    x = mx if 'left' in position else w-mx-tile.width if 'right' in position else (w-tile.width)//2
    y = h-round(h*0.12)-tile.height if 'bottom' in position else (h-tile.height)//2 if 'middle' in position or position=='center' else my
    if position=='custom':
        x=round(float(config.get('pos_x',0.5))*w-tile.width/2)
        y=round(float(config.get('pos_y',0.045))*h)
    x+=round(float(config.get('offset_x',0))*w)
    y+=round(float(config.get('offset_y',0))*h)
    x=max(mx,min(w-mx-tile.width,x));y=max(my,min(h-round(h*0.1)-tile.height,y))
    # Caption band and bottom CTA strip are reserved: resolve collisions deterministically.
    if y+tile.height > h*0.70 and y < h*0.93:
        y=my
    return (x,y,tile.width,tile.height)

def engagement_layer(config=None,w=1080,h=1920):
    config={**DEFAULT_ENGAGEMENT,**(config or {})}
    layer=Image.new('RGBA',(w,h));rects={}
    scale=float(config['scale']);gap=round(w*0.025)
    y=round(h*float(config['y']))
    height=round(h*0.044*scale)
    height=max(40, min(round(h*.065),height))
    widths=[round(w*.53*scale),round(w*.25*scale)]
    total=sum(widths)+gap
    if total>w*.86:
        widths=[round(a*(w*.86-gap)/sum(widths)) for a in widths]
    x1=max(round(w*.04),min(w-round(w*.04)-widths[0],round(w*float(config['subscribe_x']))))
    x2=max(round(w*.04),min(w-round(w*.04)-widths[1],round(w*float(config['like_x']))))
    if x1< x2+widths[1]+gap and x1+widths[0]+gap>x2:
        x1=(w-sum(widths)-gap)//2;x2=x1+widths[0]+gap
    y=max(round(h*.84),min(round(h*.91)-height,y))
    for i,(name,label,enabled,color) in enumerate([
        ('subscribe',config['subscribe_text'],config['subscribe_enabled'],config['subscribe_color']),
        ('like',config['like_text'],config['like_enabled'],config['like_color'])]):
        if not enabled:continue
        tw=widths[i];x=x1 if i==0 else x2
        tile=Image.new('RGBA',(tw,height));d=ImageDraw.Draw(tile)
        d.rounded_rectangle((0,0,tw-1,height-1),radius=height//4,fill=rgba(color))
        icon=round(height*.5);ix=round(height*.22);iy=(height-icon)//2
        if i==0:
            d.polygon([(ix,iy),(ix,iy+icon),(ix+icon,iy+icon//2)],fill=rgba(config['text_color']))
        else:
            # Original geometric thumbs-up, drawn locally; no external image licence needed.
            points=[(ix,iy+icon*.45),(ix+icon*.32,iy+icon*.45),(ix+icon*.5,iy),
                (ix+icon*.7,iy),(ix+icon*.65,iy+icon*.4),(ix+icon,iy+icon*.4),
                (ix+icon*.9,iy+icon),(ix+icon*.3,iy+icon),(ix,iy+icon)]
            d.polygon(points,fill=rgba(config['text_color']))
        tx=ix+icon+round(height*.16)
        text=shaped_tile(label,round(height*.36),config['text_color'],max(1,tw-tx-ix))
        text.thumbnail((tw-tx-ix,height-round(height*.2)),Image.Resampling.LANCZOS)
        tile.alpha_composite(text,(tx,(height-text.height)//2))
        tile.putalpha(tile.getchannel('A').point(lambda a:round(a*float(config['opacity']))))
        layer.alpha_composite(tile,(x,y));rects[name]=[x,y,tw,height]
    return layer,rects

def compose_branding(watermark, engagement=None,w=1080,h=1920):
    layer,rects=engagement_layer(engagement,w,h)
    tile=watermark_tile(watermark,w,h)
    if tile:
        rect=watermark_rect(watermark,tile,w,h)
        layer.alpha_composite(tile,rect[:2]);rects['watermark']=list(rect)
    return layer,{'canvas':[w,h],'rects':rects,'caption_safe_zone':[int(w*.06),int(h*.70),int(w*.88),int(h*.12)],
        'timeline':'engagement overlays cover [0, video duration]; watermark uses selected timing (entire by default)'}
