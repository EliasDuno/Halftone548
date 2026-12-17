"""Motor local de semitonos para Halftone 548.
No realiza conexiones de red ni modifica archivos de origen.
"""
from __future__ import annotations
import math, random
from PIL import Image, ImageDraw

def hex_to_rgb(value: str) -> tuple[int,int,int]:
    value=value.strip().lstrip("#")
    if len(value)!=6: raise ValueError("El color debe tener formato HEX, por ejemplo #111111.")
    try: return tuple(int(value[i:i+2],16) for i in (0,2,4))
    except ValueError as exc: raise ValueError("El color HEX contiene caracteres no válidos.") from exc

def _distance_rgb(a,b):
    vals=[]
    for x,y in zip(a,b):
        x=x/255.0; y=y/255.0
        x=x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4
        y=y/12.92 if y<=0.04045 else ((y+0.055)/1.055)**2.4
        vals.append((x-y)**2)
    return math.sqrt(sum(vals)/3.0)*255.0

def _smoothstep(edge0,edge1,value):
    if edge1<=edge0: return 1.0 if value>=edge1 else 0.0
    t=max(0.0,min(1.0,(value-edge0)/(edge1-edge0)))
    return t*t*(3.0-2.0*t)

def _draw_point(draw,x,y,radius,color,shape):
    r=max(0.55,float(radius))
    bounds=(int(round(x-r)),int(round(y-r)),int(round(x+r)),int(round(y+r)))
    if shape=="Cuadrado": draw.rectangle(bounds,fill=(*color,255))
    else: draw.ellipse(bounds,fill=(*color,255))

def make_halftone(image,shirt_rgb=(17,17,17),shape="Circular",size=8,method="Tamaño variable",contrast=60,angle=45,tolerance=35,mode="integrado"):
    if image is None: raise ValueError("No se recibió ninguna imagen.")
    if shape not in ("Circular","Cuadrado"): raise ValueError("Forma de punto no reconocida.")
    if mode not in ("integrado","eliminar"): raise ValueError("Modo de procesamiento no reconocido.")
    src=image.convert("RGBA"); w,h=src.size
    if w<1 or h<1: raise ValueError("La imagen no tiene dimensiones válidas.")
    pixels=src.load(); cell=max(4,int(round(float(size)*2.2))); max_radius=max(1.0,float(size)*0.5)
    tolerance=max(1.0,float(tolerance)); contrast_factor=max(0.25,min(2.0,float(contrast)/50.0))
    shirt=tuple(int(max(0,min(255,c))) for c in shirt_rgb)
    out=Image.new("RGBA",(w,h),(0,0,0,0)); draw=ImageDraw.Draw(out); rng=random.Random(548)
    rad=math.radians(float(angle)); ca,sa=math.cos(rad),math.sin(rad); cx,cy=w/2.0,h/2.0
    extent=int(math.hypot(w,h)/2)+cell; sample_step=max(1,cell//5)
    for gy in range(-extent,extent+cell,cell):
      for gx in range(-extent,extent+cell,cell):
        x=int(round(cx+gx*ca-gy*sa)); y=int(round(cy+gx*sa+gy*ca))
        if x<0 or y<0 or x>=w or y>=h: continue
        x0,x1=max(0,x-cell//2),min(w,x+cell//2+1); y0,y1=max(0,y-cell//2),min(h,y+cell//2+1)
        sr=sg=sb=alpha_sum=color_weight=0.0
        for yy in range(y0,y1,sample_step):
          for xx in range(x0,x1,sample_step):
            r,g,b,a=pixels[xx,yy]
            if a<=0: continue
            weight=a/255.0; sr+=r*weight; sg+=g*weight; sb+=b*weight; alpha_sum+=a; color_weight+=weight
        if color_weight<=0: continue
        color=(int(round(sr/color_weight)),int(round(sg/color_weight)),int(round(sb/color_weight)))
        mean_alpha=min(1.0,alpha_sum/max(1,((x1-x0+sample_step-1)//sample_step)*((y1-y0+sample_step-1)//sample_step)*255.0))
        distance=_distance_rgb(color,shirt)
        pixel_luma=(0.2126*color[0]+0.7152*color[1]+0.0722*color[2])/255.0
        shirt_luma=(0.2126*shirt[0]+0.7152*shirt[1]+0.0722*shirt[2])/255.0
        tonal_separation=min(1.0,abs(pixel_luma-shirt_luma)*1.6)
        low,high=(max(0.0,tolerance*0.45),tolerance*2.0) if mode=="integrado" else (tolerance*0.75,tolerance*1.35)
        color_coverage=_smoothstep(low,high,distance)
        coverage=mean_alpha*color_coverage*(0.20+0.80*tonal_separation)
        coverage=max(0.0,min(1.0,(coverage-0.5)*contrast_factor+0.5))
        if coverage<0.035: continue
        if method=="Tamaño variable":
          radius=max_radius*math.sqrt(coverage)
          if radius>=0.55: _draw_point(draw,x,y,radius,color,shape)
        else:
          radius=max(0.7,max_radius*0.48); slots=4; positions=[(ix,iy) for iy in range(slots) for ix in range(slots)]
          rng.shuffle(positions); count=int(round(coverage*len(positions))); offset=cell*0.29
          for ix,iy in positions[:count]:
            px=int(round(x+(ix-1.5)*offset)); py=int(round(y+(iy-1.5)*offset))
            if 0<=px<w and 0<=py<h: _draw_point(draw,px,py,radius,color,shape)
    return out
