import numpy as np, moderngl as gl
from actor import norm
def look(eye,at):
    eye=np.array(eye);z=norm(eye-at);x=norm(np.cross([0.,1.,0.],z));y=np.cross(z,x);a=np.eye(4);a[:3,:3]=np.stack([x,y,z]);a[:3,3]=-a[:3,:3]@eye;return a
def proj(fov,asp):
    f=1/np.tan(np.deg2rad(fov)/2);n=.025;z=85;return np.array([[f/asp,0,0,0],[0,f,0,0],[0,0,(z+n)/(n-z),2*z*n/(n-z)],[0,0,-1,0]])
def matval(p,n,m):
    if n in p:p[n].write(np.asarray(m.T,dtype='f').tobytes())
def uvtex(ctx,img):
    img=img.convert('RGBA');tex=ctx.texture(img.size,4,img.tobytes(),alignment=1);tex.build_mipmaps();tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR);tex.anisotropy=4;return tex
VERT='''#version 330
in vec3 pos;in vec3 normal;in vec2 tex;in vec3 colour;in vec3 params;
uniform mat4 vp;uniform mat4 lightvp; uniform vec3 offset; uniform float scale;
out vec3 P;out vec3 N;out vec2 uv;out vec3 base;out vec3 prop;out vec4 shadowPos;
void main(){P=pos*scale+offset;N=normal;uv=tex;base=colour;prop=params;shadowPos=lightvp*vec4(P,1);gl_Position=vp*vec4(P,1);}
'''
FRAG='''#version 330
in vec3 P;in vec3 N;in vec2 uv;in vec3 base;in vec3 prop;in vec4 shadowPos;out vec4 frag;
uniform sampler2D diffuse;uniform sampler2D normalmap;uniform sampler2DShadow shade;uniform vec3 eye;uniform int mode;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
void main(){
 vec3 n=normalize(N);vec3 c=base;float r=prop.y;float metal=prop.x;float kind=prop.z;
 if(mode>0){vec4 s=texture(diffuse,uv);if(s.a<.42)discard;c=s.rgb;
 if(mode==1){vec3 t=normalize(dFdx(P)*dFdy(uv).y-dFdy(P)*dFdx(uv).y);vec3 b=normalize(-dFdx(P)*dFdy(uv).x+dFdy(P)*dFdx(uv).x);vec3 bump=texture(normalmap,uv).xyz*2.-1.;if(dot(t,t)>.5&&dot(b,b)>.5)n=normalize(n+.23*(t*bump.x+b*bump.y));}}
 else if(kind>.5&&kind<1.5){c=mix(texture(diffuse,uv).rgb*vec3(1.06,1.0,.90),base,.13);}
 else if(kind>1.5&&kind<2.5){float cord=sin(P.y*587.+P.x*37.)*sin(P.x*670.);c*=.98+.029*cord;}
 else if(kind>2.5&&kind<3.5){c*=.96+.04*hash(floor(P.xz*1520.+P.yy*650.));}
 if(mode==1 && kind<-.5){c=vec3(.37,.43,.42)*(.95+.04*sin(P.x*720.)*sin(P.z*620.));metal=0.;r=.94;}
 vec3 v=normalize(eye-P); if(dot(n,v)<-.05)n=-n;
 vec3 l=normalize(vec3(-.62,.94,.83));vec3 halfv=normalize(v+l);float nl=max(0.,dot(n,l)),nv=max(.0,dot(n,v));
 vec3 sp=shadowPos.xyz/shadowPos.w*.5+.5;float shadow=1.;
 if(all(greaterThan(sp,vec3(.002)))&&all(lessThan(sp,vec3(.998)))){
 float bias=.00038+.00065*(1.-nl);vec2 stepv=1./vec2(textureSize(shade,0));shadow=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)shadow+=texture(shade,vec3(sp.xy+vec2(i,j)*stepv*1.25,sp.z-bias))/9.;
 }
 vec3 linear=pow(max(c,vec3(.001)),vec3(2.2));vec3 ambient=mix(vec3(.31,.28,.23),vec3(.64,.74,.82),.5+.5*n.y);
 float area=max(0.,dot(n,normalize(vec3(.60,.45,-.8))));
 vec3 lighting=ambient+vec3(1.60,1.34,1.08)*nl*shadow+vec3(.17,.22,.23)*area;
 vec3 F0=mix(vec3(.038),linear,metal);float rough=clamp(r,.17,.98);float a=rough*rough;float a2=a*a;float nh=max(dot(n,halfv),0.);float den=nh*nh*(a2-1.)+1.;
 float D=a2/(3.14159*den*den+.001);float k=(rough+1.)*(rough+1.)/8.;
 float G=nv/(nv*(1.-k)+k+.001)*nl/(nl*(1.-k)+k+.001);
 vec3 spec=F0*D*G/max(4.*nv*nl,.01)*nl*shadow;vec3 result=linear*lighting*(1.-.52*metal)+spec*1.8;
 result+=F0*(.05+.28*pow(1.-nv,3.))*(.5+.5*n.y);if(kind>3.5)result+=.48*linear;
 result=(result*(2.51*result+.03))/(result*(2.43*result+.59)+.14);
 frag=vec4(pow(clamp(result,0.,1.),vec3(1./2.2)),1);}
'''
SHVERT='''#version 330
in vec3 pos;in vec2 tex;uniform mat4 vp;uniform vec3 offset;uniform float scale;out vec2 uv;
void main(){uv=tex;gl_Position=vp*vec4(pos*scale+offset,1);}
'''
SHFRAG='''#version 330
in vec2 uv;uniform sampler2D diffuse;uniform int mask;void main(){if(mask==1&&texture(diffuse,uv).a<.5)discard;}
'''
SKYV='''#version 330
in vec2 xy;out vec2 pos;void main(){pos=xy;gl_Position=vec4(xy,1,1);}
'''
SKYF='''#version 330
in vec2 pos;out vec4 frag;uniform mat4 inverseVP;uniform vec3 eye;uniform sampler2D sky;
void main(){vec4 w=inverseVP*vec4(pos,1,1);vec3 d=normalize(w.xyz/w.w-eye);vec2 uv=vec2(.49+atan(d.z,d.x)/6.2831853,.5-asin(d.y)/3.14159265);vec3 c=texture(sky,uv).rgb;frag=vec4(mix(c,vec3(.80,.84,.82),.115),1);}
'''
POST='''#version 330
in vec2 pos;out vec4 frag;uniform sampler2D source;uniform sampler2D depths;uniform vec2 pixel;uniform float focus;uniform float aperture;
float depthAt(vec2 uv){float z=texture(depths,uv).r*2.-1.;return 2.*.025*85./(85.+.025-z*(85.-.025));}
void main(){vec2 uv=pos*.5+.5;float depth=depthAt(uv);float coc=clamp(abs(1.-focus/max(depth,.075))*aperture,.0,3.4);
 vec3 c=texture(source,uv).rgb;vec3 b=c*2.;
 for(int k=0;k<8;k++){float a=(float(k)+.5)*.785398;vec2 d=vec2(cos(a),sin(a))*(.32+coc)*pixel;b+=texture(source,uv+d).rgb;}
 c=mix(c,b*.1,clamp(.35+.60*coc,0.,.95));float vignette=1.-.065*dot(pos*vec2(.75,.68),pos*vec2(.75,.68));
 frag=vec4(c*vignette,1.);}
'''
