"""Motor 3D: pinta una escena con luz de película (sombras, brillo, desenfoque y viñeta) usando solo el procesador."""
import math
import os
from typing import NamedTuple

import numpy as np

os.environ.setdefault("LP_NUM_THREADS", "1")  # el video ya reparte sus tramos entre los núcleos
os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")


class Ambiente(NamedTuple):
    """Luz y aire de una escena. Los colores están en luz lineal."""
    sol: tuple = (1., .6, .3)          # color de la luz que da sombra
    sol_dir: tuple = (-.5, .6, .5)     # hacia dónde está, si es exterior
    lampara: tuple | None = None       # posición de la lámpara, si es interior
    arriba: tuple = (.05, .07, .12)    # luz ambiente que baja del cielo
    abajo: tuple = (.03, .02, .015)    # y la que sube del suelo
    cielo: tuple = (.02, .04, .09)
    horizonte: tuple = (.5, .25, .1)
    niebla: tuple = (.2, .12, .07)
    densidad: float = .02
    estrellas: float = 0.
    nubes: float = .5
    exposicion: float = 1.
    puntos: tuple = ()                 # ((x, y, z), (r, g, b), alcance)


class Camara(NamedTuple):
    ojo: tuple
    mira: tuple
    campo: float = 38.                 # ángulo vertical en grados
    foco: float = 4.
    apertura: float = .5


class Nodo(NamedTuple):
    malla: object
    matriz: np.ndarray
    cerrado: bool = False   # figura sin huecos: no hace falta pintar sus caras de atrás


VERT = """#version 330
invariant gl_Position;
uniform mat4 vp, m, luz; in vec3 p; in vec3 n; in vec3 c; in vec2 e;
out vec3 P; out vec3 N; out vec3 C; out vec3 L; out vec4 S; flat out vec2 E;
void main(){ vec4 w=m*vec4(p,1); P=w.xyz; L=p; N=mat3(m)*n; C=c; E=e; S=luz*w; gl_Position=vp*w; }"""

CIELO = """
vec3 cielo(vec3 d){
  float h=clamp(d.y,0.,1.);
  vec3 c=mix(horizonte,arribac,pow(h,.45));
  float s=max(dot(d,normalize(sol_dir)),0.);
  if(interior<.5){
    c+=sol*(pow(s,400.)*2.5+pow(s,24.)*.18+pow(s,5.)*.07);
    if(d.y>.005){ vec2 q=d.xz/(d.y+.12)*.09; float n=texture(ruido,q+t*.0011).r*.6+texture(ruido,q*2.7-t*.0014).g*.4;
      float k=smoothstep(.44,.8,n)*nubes*smoothstep(.0,.16,d.y); c=mix(c,horizonte*.75+sol*.22*(.4+s),k*.85);
      vec3 e=floor(d*430.); float z=fract(sin(dot(e,vec3(12.9,78.2,37.7)))*43758.5);
      c+=estrellas*step(.9988,z)*1.4*(1.-k)*vec3(.7,.8,1.)*smoothstep(.05,.3,d.y);} }
  return c; }"""

UNIF = """uniform vec3 ojo, sol, sol_dir, lampara, arriba, abajo, arribac, horizonte, niebla;
uniform float densidad, estrellas, nubes, t; uniform sampler2D ruido;"""

FRAG = """#version 330
// MATERIAL, INTERIOR y PUNTOS se fijan al compilar: sin tarjeta gráfica, un `if` por píxel cuesta todas sus ramas
const int m=MATERIAL, np=PUNTOS; const float interior=INTERIOR;
in vec3 P; in vec3 N; in vec3 C; in vec3 L; in vec4 S; flat in vec2 E; out vec4 f;
""" + UNIF + """
uniform sampler2DShadow sombra; uniform vec3 pp[4], pc[4]; uniform float pa[4];
""" + CIELO + """
float rz(vec2 q){ return texture(ruido,q).r; }
float tapa(vec3 n, vec3 l){
  vec3 q=S.xyz/S.w*.5+.5; if(q.x<0.||q.x>1.||q.y<0.||q.y>1.||q.z>1.) return 1.;
  float b=interior>.5?.0006:.0012, r=interior>.5?.0032:.0011; q.z-=b*(1.+3.*(1.-max(dot(n,l),0.)));
  float a=fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584))))*6.28, s=0.;
  vec2 u=vec2(cos(a),sin(a))*r, v=vec2(-u.y,u.x);
  s+=texture(sombra,vec3(q.xy+u,q.z))+texture(sombra,vec3(q.xy-u,q.z))+texture(sombra,vec3(q.xy+v*.6,q.z))+texture(sombra,vec3(q.xy-v*.6,q.z));
  return s*.25; }
void main(){
  vec3 n=normalize(N), v=ojo-P; float dist=length(v); v/=dist; if(dot(n,v)<0.) n=-n;
  vec3 a=abs(normalize(N)), al=C; vec2 q=a.y>.6?L.xz:(a.x>.6?L.zy:L.xy); vec2 w=a.y>.6?P.xz:(a.x>.6?P.zy:P.xy);
  float r=.75, F=.04, g;
  if(m==5){ f=vec4(C*E.y,dist); f.rgb=mix(niebla,f.rgb,exp(-dist*densidad*.6)); return; }
  if(m==0){ al*=.9+.2*rz(q*1.7); }
  else if(m==1||m==9){ g=rz(vec2(q.x*.35,q.y*3.1))*.6+rz(vec2(q.x*.9,q.y*9.))*.4; al*=.45+1.05*g; r=m==9?.22:.6; if(m==9)F=.06; }
  else if(m==2){ g=rz(w*.23)*.65+rz(w*1.3)*.35; al*=.62+.72*g; r=.9; n=normalize(n+(texture(ruido,w*2.1).rgb-.5)*.12); }
  else if(m==3){ vec2 k=w/.42; float d=mod(floor(k.x)+floor(k.y),2.); vec2 b=abs(fract(k)-.5); al=mix(al,al*.13+.004,d)*(.6+.75*rz(w*.55)); al*=1.-.5*smoothstep(.475,.495,max(b.x,b.y)); r=.32+.3*rz(w*.9); }
  else if(m==4){ r=.34+.25*rz(q*1.9); F=.45; al*=.75+.4*rz(q*.8); }
  else if(m==6){ vec2 o=P.xz*.045; vec3 z=texture(ruido,o+t*vec2(.006,.009)).rgb+texture(ruido,o*2.7-t*vec2(.011,.007)).rgb*.6+texture(ruido,o*7.+t*.015).rgb*.25-.92;
    n=normalize(vec3(z.r*E.y,1.,z.g*E.y)); vec3 R=reflect(-v,n); R.y=abs(R.y); float k=.03+.97*pow(1.-max(dot(n,v),0.),5.);
    vec3 l=interior>.5?normalize(lampara-P):normalize(sol_dir); float s=pow(max(dot(R,l),0.),140.);
    vec3 c=al*(arriba*2.+sol*.10*max(l.y,0.))+cielo(R)*k+sol*s*3.; c+=smoothstep(.62,.95,z.r+z.g*.6)*.06*(arriba*4.+sol*.3);
    f=vec4(mix(niebla,c,exp(-dist*densidad)),dist); return; }
  else if(m==7){ g=rz(w*.11)*.5+rz(w*.63)*.3+rz(w*2.9)*.2; al*=.45+1.1*g; r=.95; vec3 z=texture(ruido,w*1.1).rgb-.5; n=normalize(n+vec3(z.r,0.,z.g)*.75); }
  else if(m==8){ g=rz(w*.3); al*=.85+.2*g; r=.5; vec3 z=texture(ruido,w*.5).rgb-.5; n=normalize(n+vec3(z.r,0.,z.g)*.35); }
  else if(m==10){ g=rz(q*2.3); al*=.4+1.2*g; r=.9; n=normalize(n+(texture(ruido,q*3.1).rgb-.5)*1.1); }
  else if(m==11){ g=rz(q*vec2(.7,.7)); float h=.5+.5*sin(q.x*900.)*sin(q.y*900.); al*=.72+.5*g; r=1.; n=normalize(n+(texture(ruido,q*2.).rgb-.5)*.22); }
  else if(m==12){ vec2 k=w/vec2(.42,.17); k.x+=.5*mod(floor(k.y),2.); vec2 b=abs(fract(k)-.5); al*=.6+.6*fract(sin(dot(floor(k),vec2(12.9,78.2)))*437.5)*.6+.3*rz(w); al*=1.-.55*smoothstep(.42,.49,max(b.x*.98,b.y)); }
  vec3 l; float at=1.;
  if(interior>.5){ l=lampara-P; float d2=dot(l,l); l/=sqrt(d2); at=9./(d2+1.2); } else l=normalize(sol_dir);
  float nl=max(dot(n,l),0.), s=nl>0.?tapa(n,l):0.;
  vec3 h=normalize(l+v); float ar=r*r, nh=max(dot(n,h),0.), D=ar*ar/(3.14*pow(nh*nh*(ar*ar-1.)+1.,2.)+1e-5);
  float K=F+(1.-F)*pow(1.-max(dot(h,v),0.),5.);
  vec3 esp=m==4?C*1.6+.1:vec3(1.);
  vec3 c=al*mix(abajo,arriba,n.y*.5+.5)*(.75+.25*max(dot(n,v),0.));
  c+=sol*at*s*nl*(al*(m==4?.35:1.)+esp*min(K*D*.35,4.));
  for(int i=0;i<np;i++){ vec3 o=pp[i]-P; float d2=dot(o,o), k=pa[i]*pa[i]/(d2+.12*pa[i]*pa[i]+.05); k*=max(0.,1.-d2/(pa[i]*pa[i]*30.)); o/=sqrt(d2);
    float z=max(dot(n,o),0.); vec3 hh=normalize(o+v); c+=pc[i]*k*.12*(al*(z*.85+.15)+esp*F*4.*z*pow(max(dot(n,hh),0.),2./(ar*ar+.002)*.5+2.)); }
  float borde=pow(1.-max(dot(n,v),0.),3.); c+=borde*(interior>.5?arriba*.5:horizonte*.10+arriba*.4)*(.4+al);
  if(m==4) c+=C*mix(abajo,horizonte*(interior>.5?.12:.35),smoothstep(-.3,.6,reflect(-v,n).y))*.8;
  c+=C*E.y;
  f=vec4(mix(niebla,c,exp(-max(dist-2.,0.)*densidad)),dist); }"""

FONDO_V = "#version 330\nin vec2 p; out vec2 u; void main(){ u=p; gl_Position=vec4(p,.99999,1); }"
FONDO_F = "#version 330\nin vec2 u; out vec4 f; uniform mat4 inv;" + UNIF + "\nuniform float interior;" + CIELO + """
void main(){ vec4 a=inv*vec4(u,1,1); vec3 d=normalize(a.xyz/a.w-ojo); f=vec4(mix(cielo(d),niebla,clamp(densidad*14.*(1.-smoothstep(-.02,.22,d.y)),0.,.9)),200.); }"""

SOMBRA_V = "#version 330\ninvariant gl_Position;\nuniform mat4 luz, m; in vec3 p; void main(){ vec4 w=m*vec4(p,1); gl_Position=luz*w; }"
SOMBRA_F = "#version 330\nvoid main(){}"

AIRE_V = """#version 330
uniform mat4 vp; uniform float alto; in vec4 p; in vec4 c; out vec4 C; out float D;
void main(){ gl_Position=vp*vec4(p.xyz,1); D=gl_Position.w; gl_PointSize=clamp(p.w*alto/max(D,.2),1.5,alto*.9); C=c; }"""
AIRE_F = """#version 330
in vec4 C; in float D; out vec4 f; void main(){ float r=length(gl_PointCoord-.5)*2.; float a=C.a*smoothstep(1.,.0,r)*smoothstep(.15,1.2,D); f=vec4(C.rgb*a,a); }"""

PANT_V = "#version 330\nin vec2 p; out vec2 u; void main(){ u=p*.5+.5; gl_Position=vec4(p,0,1); }"
BAJA_F = """#version 330
in vec2 u; out vec4 f; uniform sampler2D a; uniform vec2 px; void main(){
 vec4 s=vec4(0); for(int i=-1;i<2;i+=2) for(int j=-1;j<2;j+=2) s+=texture(a,u+px*vec2(i,j)); s*=.25; f=vec4(min(s.rgb,vec3(6.)),s.a); }"""
BORRA_F = """#version 330
in vec2 u; out vec4 f; uniform sampler2D a; uniform vec2 px; void main(){
 vec4 s=texture(a,u)*.227; float o[2]=float[](1.385,3.231), k[2]=float[](.316,.0703);
 for(int i=0;i<2;i++) s+=(texture(a,u+px*o[i])+texture(a,u-px*o[i]))*k[i]; f=s; }"""
FIN_F = """#version 330
in vec2 u; out vec4 f; uniform sampler2D a, medio, brillo, halo; uniform float foco, apertura, exposicion, t, aspecto;
vec3 aces(vec3 x){ return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  vec4 s=texture(a,u); vec4 b=texture(medio,u);
  float d=s.a, k=clamp(abs(1.-foco/max(d,.1))*apertura*2.2-.12,0.,1.), kb=clamp(abs(1.-foco/max(b.a,.1))*apertura*2.2-.12,0.,1.);
  k=max(k,(b.a<d?1.:0.)*kb*.9);
  vec3 c=mix(s.rgb,b.rgb,min(k*2.,1.)); c=mix(c,texture(brillo,u).rgb,clamp(k*2.-1.,0.,.8));
  c+=max(texture(brillo,u).rgb-.5,0.)*.20+max(texture(halo,u).rgb-.22,0.)*.32;
  vec2 q=(u-.5)*vec2(min(aspecto,1.)*1.25,1.02); c*=mix(1.,.22,smoothstep(.28,.82,length(q)));
  c=aces(c*exposicion); c=mix(vec3(dot(c,vec3(.3,.6,.1))),c,1.08); c=pow(c,vec3(1./2.2));
  float g=fract(sin(dot(gl_FragCoord.xy+fract(t)*61.,vec2(12.9898,78.233)))*43758.5453); c+=(g-.5)*.018;
  f=vec4(c,1); }"""


def _mirar(ojo, mira, arriba=(0, 1, 0)):
    ojo, mira = np.array(ojo, float), np.array(mira, float)
    z = ojo - mira
    z /= np.linalg.norm(z)
    x = np.cross(arriba, z)
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = x, np.cross(z, x), z
    m[:3, 3] = -m[:3, :3] @ ojo
    return m


def _perspectiva(campo, aspecto, cerca, lejos):
    f = 1 / math.tan(math.radians(campo) / 2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = f / aspecto, f
    m[2, 2], m[2, 3], m[3, 2] = (lejos + cerca) / (cerca - lejos), 2 * lejos * cerca / (cerca - lejos), -1
    return m


def proyeccion(cam, aspecto):
    """Matriz que lleva del mundo a la pantalla."""
    return _perspectiva(cam.campo, aspecto, .08, 400.) @ _mirar(cam.ojo, cam.mira)


def proyectar(cam, aspecto, puntos):
    """Puntos (n, 3) a pantalla: x e y de -1 a 1, con y hacia arriba, y la distancia."""
    p = np.hstack([np.atleast_2d(puntos), np.ones((len(np.atleast_2d(puntos)), 1))]) @ proyeccion(cam, aspecto).T
    w = np.maximum(p[:, 3:], 1e-6)
    return np.hstack([p[:, :2] / w, p[:, 3:]])


def _ruido(n=256):
    """Textura que se repite sin costura: tres mezclas de ondas de distinto tamaño."""
    azar = np.random.default_rng(7)
    f = np.fft.fftfreq(n) * n
    r = np.hypot(*np.meshgrid(f, f))
    capas = []
    for _ in range(3):
        e = np.fft.fft2(azar.standard_normal((n, n))) / np.maximum(r, 2) ** 1.15
        e[0, 0] = 0
        x = np.fft.ifft2(e).real
        orden = np.empty(n * n)
        orden[np.argsort(x, axis=None)] = np.linspace(0, 1, n * n)
        capas.append(orden.reshape(n, n) * .7 + (x - x.min()) / np.ptp(x) * .3)
    return (np.stack(capas, -1) * 255).astype("u1")


class Motor:
    """Un contexto de dibujo con su tamaño fijo. Crear uno por proceso."""

    SOMBRA = 1536

    def __init__(self, w, h, muestras=4):
        import moderngl as gl
        self.gl, self.w, self.h = gl, w, h
        self.c = c = gl.create_standalone_context(backend="egl")
        self.programas = {}
        self.ps = c.program(vertex_shader=SOMBRA_V, fragment_shader=SOMBRA_F)
        self.pf = c.program(vertex_shader=FONDO_V, fragment_shader=FONDO_F)
        self.pa = c.program(vertex_shader=AIRE_V, fragment_shader=AIRE_F)
        cuadrado = c.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4").tobytes())
        self.fondo = c.vertex_array(self.pf, [(cuadrado, "2f", "p")])
        self.baja, self.borra, self.fin = (c.vertex_array(c.program(vertex_shader=PANT_V, fragment_shader=s), [(cuadrado, "2f", "p")])
                                           for s in (BAJA_F, BORRA_F, FIN_F))
        n = _ruido()
        self.ruido = c.texture((n.shape[1], n.shape[0]), 4, np.dstack([n, n[..., :1]]).tobytes())  # con cuatro canales se lee mucho más rápido
        self.ruido.build_mipmaps()
        self.ruido.filter = (gl.LINEAR_MIPMAP_NEAREST, gl.LINEAR)
        self.prof = c.depth_texture((self.SOMBRA, self.SOMBRA))
        self.prof.compare_func = "<="
        self.prof.filter = (gl.LINEAR, gl.LINEAR)
        self.fsombra = c.framebuffer(depth_attachment=self.prof)
        self.fms = c.framebuffer([c.renderbuffer((w, h), 4, samples=muestras, dtype="f2")], c.depth_renderbuffer((w, h), samples=muestras))
        self.tex = {}
        self.f = {}
        for nombre, d in (("todo", 1), ("medio", 2), ("medio2", 2), ("brillo", 6), ("brillo2", 6), ("halo", 24), ("halo2", 24)):
            x = c.texture((max(1, w // d), max(1, h // d)), 4, dtype="f2")
            x.filter = (gl.LINEAR, gl.LINEAR)
            x.repeat_x = x.repeat_y = False
            self.tex[nombre], self.f[nombre] = x, c.framebuffer([x])
        self.final = {}
        self.mallas = {}

    def _programa(self, material, interior, puntos):
        clave = material, interior, puntos
        if clave not in self.programas:
            f = FRAG.replace("MATERIAL,", f"{material},").replace("=PUNTOS", f"={puntos}").replace("=INTERIOR", f"={int(interior)}.")
            self.programas[clave] = self.c.program(vertex_shader=VERT, fragment_shader=f)
        return self.programas[clave]

    def _malla(self, m):
        """La malla en memoria: (figura para la profundidad, vértices, [(material, desde, cuántos)], figuras por programa)."""
        if id(m) not in self.mallas:
            q = m.datos.copy().reshape(-1, 3, 11)  # todos los triángulos miran hacia donde apunta su normal
            al_reves = (np.cross(q[:, 1, :3] - q[:, 0, :3], q[:, 2, :3] - q[:, 0, :3]) * q[:, :, 3:6].sum(1)).sum(1) < 0
            q[al_reves] = q[al_reves][:, ::-1]
            tipo = (q[:, 2, 9] + .5).astype(int)
            q, tipo = q[np.argsort(tipo, kind="stable")], np.sort(tipo)
            partes = [(int(k), int(np.searchsorted(tipo, k)) * 3, int((tipo == k).sum()) * 3) for k in np.unique(tipo)]
            b = self.c.buffer(q.tobytes()) if len(q) else None
            self.mallas[id(m)] = m, b and self.c.vertex_array(self.ps, [(b, "3f 32x", "p")]), b, partes, {}
        return self.mallas[id(m)][1:]

    def _figura(self, prog, b):
        """Une los vértices con un programa. Los que no usan algún dato lo saltan."""
        campos = [(x, t) for x, t in (("p", 3), ("n", 3), ("c", 3), ("e", 2))]
        return self.c.vertex_array(prog, [(b, " ".join(f"{t}f" if x in prog else f"{t * 4}x" for x, t in campos), *(x for x, _ in campos if x in prog))])

    def olvidar(self):
        """Suelta las mallas de la escena anterior."""
        with self.c:
            for _, forma, b, _, figuras in self.mallas.values():
                for x in (forma, *figuras.values(), b):
                    if x:
                        x.release()
        self.mallas = {}

    def _luz(self, amb, cam):
        if amb.lampara:
            ojo = np.array(amb.lampara, float)
            mira = ojo * (.35, 0, .35) + (0, .2, -.4)
            return _perspectiva(118, 1, .15, 14) @ _mirar(ojo, mira, (0, 0, -1))
        centro = np.array(cam.mira, float) * (1, 0, 1)
        d = np.array(amb.sol_dir, float)
        d /= np.linalg.norm(d)
        lejos = float(np.linalg.norm(np.array(cam.ojo) - cam.mira))
        r = min(30, max(4.5, lejos * 1.15))
        m = np.diag([1 / r, 1 / r, -1 / 45, 1.])
        return m @ _mirar(centro + d * 45, centro)

    @staticmethod
    def _dar(prog, **k):
        for n, v in k.items():
            if n in prog:
                x = np.asarray(v, "f4")
                if x.ndim == 2 and x.shape == (4, 4):
                    x = x.T
                prog[n].write(x.tobytes()) if x.ndim else setattr(prog[n], "value", v)

    def pintar(self, nodos, amb, cam, t=0., aire=(), salida=None):
        """Devuelve la imagen (alto, ancho, 4) en uint8. `aire` son partículas (n, 8): posición, tamaño, color y opacidad."""
        with self.c:  # cada formato tiene su contexto: hay que activar el propio
            return self._pintar(nodos, amb, cam, t, aire, salida)

    def _pintar(self, nodos, amb, cam, t, aire, salida):
        c, gl, asp = self.c, self.gl, self.w / self.h
        vp, luz = proyeccion(cam, asp), self._luz(amb, cam)
        c.enable(gl.DEPTH_TEST)
        c.disable(gl.BLEND)
        self.fsombra.use()
        self.fsombra.clear(depth=1.)
        self._dar(self.ps, luz=luz)
        for n in nodos:
            if v := self._malla(n.malla)[0]:
                self._dar(self.ps, m=n.matriz)
                (c.enable if n.cerrado else c.disable)(gl.CULL_FACE)
                v.render()
        comun = dict(ojo=cam.ojo, sol=amb.sol, sol_dir=amb.sol_dir, lampara=amb.lampara or (0, 3, 0), arriba=amb.arriba, abajo=amb.abajo,
                     arribac=amb.cielo, horizonte=amb.horizonte, niebla=amb.niebla, densidad=float(amb.densidad), estrellas=float(amb.estrellas),
                     nubes=float(amb.nubes), t=float(t))
        self.fms.use()
        self.fms.clear(*amb.niebla, 200., depth=1.)
        self.ruido.use(0)
        self.prof.use(1)
        interior, luces = amb.lampara is not None, min(4, len(amb.puntos))
        ps = amb.puntos[:4]
        usados = {k: self._programa(k, interior, luces) for n in nodos for k, *_ in self._malla(n.malla)[2]}
        for prog in (*usados.values(), self.pf):
            self._dar(prog, **comun, interior=float(interior))
            for nombre, sitio in (("ruido", 0), ("sombra", 1)):
                if nombre in prog:
                    prog[nombre].value = sitio
            if prog is not self.pf:
                self._dar(prog, vp=vp, luz=luz)
                for nombre, valores in zip(("pp", "pc", "pa"), zip(*ps)):
                    if nombre in prog:  # el compilador recorta la lista a las luces que se usan
                        u = prog[nombre]
                        u.write(np.resize(np.asarray(valores, "f4"), (u.array_length, u.dimension)).tobytes())
        # Primero solo la profundidad: así cada punto se ilumina una vez
        self.fms.color_mask = False, False, False, False
        self._dar(self.ps, luz=vp)
        for n in nodos:
            if v := self._malla(n.malla)[0]:
                self._dar(self.ps, m=n.matriz)
                (c.enable if n.cerrado else c.disable)(gl.CULL_FACE)
                v.render()
        self.fms.color_mask = True, True, True, True
        c.depth_func = "<="
        for n in nodos:
            _, b, partes, figuras = self._malla(n.malla)
            (c.enable if n.cerrado else c.disable)(gl.CULL_FACE)
            for k, desde, cuantos in partes:
                prog = usados[k]
                if prog not in figuras:
                    figuras[prog] = self._figura(prog, b)
                self._dar(prog, m=n.matriz)
                figuras[prog].render(vertices=cuantos, first=desde)
        c.disable(gl.CULL_FACE)
        self._dar(self.pf, inv=np.linalg.inv(vp))
        c.depth_func = "<="
        self.fondo.render()
        if len(aire):
            c.enable(gl.BLEND | gl.PROGRAM_POINT_SIZE)
            c.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE
            self.fms.depth_mask = False
            b = c.buffer(np.asarray(aire, "f4").tobytes())
            v = c.vertex_array(self.pa, [(b, "4f 4f", "p", "c")])
            self._dar(self.pa, vp=vp, alto=float(self.h))
            v.render(gl.POINTS)
            v.release(), b.release()
            self.fms.depth_mask = True
            c.disable(gl.BLEND)
        c.disable(gl.DEPTH_TEST)
        c.copy_framebuffer(self.f["todo"], self.fms)
        self._pasar("todo", "medio", self.baja, 1.)
        for _ in range(2):
            self._borrar("medio")
        self._pasar("medio", "brillo", self.baja, 1.5)
        self._borrar("brillo")
        self._pasar("brillo", "halo", self.baja, 2.)
        for _ in range(2):
            self._borrar("halo")
        w, h = salida or (self.w, self.h)
        if (w, h) not in self.final:
            self.final[w, h] = c.framebuffer([c.renderbuffer((w, h), 4)])
        fb = self.final[w, h]
        fb.use()
        for i, n in enumerate(("todo", "medio", "brillo", "halo")):
            self.tex[n].use(i)
        pr = self.fin.program
        for i, n in enumerate(("a", "medio", "brillo", "halo")):
            pr[n].value = i
        self._dar(pr, foco=float(cam.foco), apertura=float(cam.apertura), exposicion=float(amb.exposicion), t=float(t), aspecto=asp)
        self.fin.render()
        return np.frombuffer(fb.read(components=4), "u1").reshape(h, w, 4)[::-1]

    def _pasar(self, de, a, prog, paso):
        self.f[a].use()
        self.tex[de].use(0)
        prog.program["a"].value = 0
        prog.program["px"].value = paso / self.tex[de].width, paso / self.tex[de].height
        prog.render()

    def _borrar(self, n):
        for a, b, d in ((n, n + "2", (1, 0)), (n + "2", n, (0, 1))):
            self.f[b].use()
            self.tex[a].use(0)
            self.borra.program["a"].value = 0
            self.borra.program["px"].value = d[0] / self.tex[a].width, d[1] / self.tex[a].height
            self.borra.render()
