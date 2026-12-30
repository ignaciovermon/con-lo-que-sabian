"""Mallas 3D hechas con figuras simples. Medidas en metros: x a la derecha, y arriba, z hacia la cámara."""
import math

import numpy as np

# Cada material tiene su textura y su brillo en el sombreador (motor.py)
MATE, MADERA, MURO, BALDOSA, METAL, LUZ, AGUA, TIERRA, NIEVE, BARNIZ, HOJA, TELA, LADRILLO, HUMO = range(14)


def color(h):
    """De 0xRRGGBB a luz lineal."""
    return tuple(((h >> s & 255) / 255) ** 2.2 for s in (16, 8, 0))


def mover(x=0., y=0., z=0.):
    m = np.eye(4)
    m[:3, 3] = x, y, z
    return m


def girar(x=0., y=0., z=0.):
    """Giro en grados, primero en z, después en x y al final en y."""
    r = np.eye(4)
    for eje, g in ((1, y), (0, x), (2, z)):
        if g:
            c, s, m = math.cos(math.radians(g)), math.sin(math.radians(g)), np.eye(4)
            a, b = [(1, 2), (2, 0), (0, 1)][eje]
            m[a, a] = m[b, b] = c
            m[a, b], m[b, a] = -s, s
            r = r @ m
    return r


def escalar(x, y=None, z=None):
    return np.diag([x, x if y is None else y, x if z is None else z, 1.])


def hacia(a, b):
    """Matriz que lleva el eje y unitario al segmento a-b."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    largo = np.linalg.norm(d) or 1e-6
    y = d / largo
    x = np.cross(y, (0, 0, 1) if abs(y[2]) < .9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, d, np.cross(x, y), a
    return m


def curva(puntos, n=4):
    """Suaviza un perfil: pasa por todos los puntos sin esquinas."""
    p = np.array([puntos[0], *puntos, puntos[-1]], float)
    r = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.arange(n) / n:
            r.append(b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a))))
    r = np.array(r + [p[-1]])
    r[:, 0] = np.maximum(r[:, 0], 0)
    return r


class Malla:
    """Triángulos sueltos: posición, normal, color, material y brillo propio."""

    def __init__(self):
        self.trozos = []

    def _poner(self, p, n, idx, tinte, mat, brillo, m=None):
        p, n = np.asarray(p, float), np.asarray(n, float)
        if m is not None:
            p = p @ m[:3, :3].T + m[:3, 3]
            n = n @ np.linalg.inv(m[:3, :3])
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        c = np.broadcast_to(color(tinte) if isinstance(tinte, int) else tinte, p.shape)
        idx = np.asarray(idx).reshape(-1)
        self.trozos.append(np.hstack([p[idx], n[idx], c[idx], np.full((len(idx), 1), mat), np.full((len(idx), 1), brillo)]).astype("f4"))
        return self

    @property
    def datos(self):
        return np.concatenate(self.trozos) if self.trozos else np.zeros((0, 11), "f4")

    def sumar(self, otra, m=None):
        """Agrega otra malla, movida por la matriz `m`."""
        d = otra.datos.astype(float)
        if m is not None:
            d[:, :3] = d[:, :3] @ m[:3, :3].T + m[:3, 3]
            n = d[:, 3:6] @ np.linalg.inv(m[:3, :3])
            d[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        self.trozos.append(d.astype("f4"))
        return self

    def limites(self):
        p = self.datos[:, :3]
        return p.min(0), p.max(0)

    def caja(self, x, y, z, w, h, d, tinte, mat=MATE, giro=(0, 0, 0), brillo=0., bisel=.012):
        """Caja apoyada en `y`, centrada en x, z. Las aristas van biseladas para que atrapen la luz."""
        b = min(bisel, w / 3, h / 3, d / 3)
        ejes = np.array([w, h, d]) / 2
        p, n, t = [], [], []
        for e in range(3):
            u, v = (e + 1) % 3, (e + 2) % 3
            for s in (-1, 1):
                base = len(p)
                for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = np.zeros(3)
                    q[e], q[u], q[v] = s * ejes[e], su * (ejes[u] - b), sv * (ejes[v] - b)
                    p.append(q)
                    n.append(np.eye(3)[e] * s)
                t += [base, base + 1, base + 2, base, base + 2, base + 3]
        for e in range(3):  # aristas paralelas al eje e
            u, v = (e + 1) % 3, (e + 2) % 3
            for su in (-1, 1):
                for sv in (-1, 1):
                    base = len(p)
                    for se in (-1, 1):
                        for k in (0, 1):
                            q, m = np.zeros(3), np.zeros(3)
                            q[e] = se * (ejes[e] - b)
                            q[u], q[v] = su * (ejes[u] - b * k), sv * (ejes[v] - b * (1 - k))
                            m[u], m[v] = su * (.35 if k else 1), sv * (1 if k else .35)
                            p.append(q)
                            n.append(m)
                    t += [base, base + 1, base + 3, base, base + 3, base + 2]
        return self._poner(np.array(p) + (0, h / 2, 0), n, t, tinte, mat, brillo, mover(x, y, z) @ girar(*giro))

    def torno(self, x, y, z, perfil, tinte, mat=MATE, fondo=1., giro=(0, 0, 0), brillo=0., n=18, m=None):
        """Gira un perfil [(radio, altura)] sobre el eje y. `fondo` aplasta en z."""
        q = np.array(perfil, float)
        d = np.diff(q, axis=0)
        largo = np.maximum(np.hypot(*d.T), 1e-9)
        nor = np.stack([d[:, 1] / largo, -d[:, 0] / largo], 1)
        # Donde el perfil quiebra mucho, la arista queda marcada
        r, alt, nr, ny, filas = [], [], [], [], []
        for i in range(len(d)):
            for j, vecino in ((i, i - 1), (i + 1, i + 1)):
                v = nor[i]
                if 0 <= vecino < len(d) and nor[i] @ nor[vecino] > .55:
                    v = nor[i] + nor[vecino]
                r.append(q[j, 0]), alt.append(q[j, 1]), nr.append(v[0]), ny.append(v[1])
            filas.append((2 * i, 2 * i + 1))
        a = np.linspace(0, 2 * math.pi, n + 1)
        c, s = np.cos(a), np.sin(a)
        r, alt, nr, ny = map(np.array, (r, alt, nr, ny))
        p = np.stack([np.outer(r, c), np.outer(alt, np.ones(n + 1)), np.outer(r, s) * fondo], -1).reshape(-1, 3)
        no = np.stack([np.outer(nr, c), np.outer(ny, np.ones(n + 1)), np.outer(nr, s) / fondo], -1).reshape(-1, 3)
        k = np.arange(n)
        t = []
        for f, g in filas:
            f0, g0 = f * (n + 1) + k, g * (n + 1) + k
            t.append(np.stack([f0, g0, g0 + 1, f0, g0 + 1, f0 + 1], 1))
        return self._poner(p, no, np.concatenate(t), tinte, mat, brillo, mover(x, y, z) @ girar(*giro) if m is None else m)

    def bola(self, x, y, z, rx, ry=None, rz=None, tinte=0xFFFFFF, mat=MATE, giro=(0, 0, 0), brillo=0., desde=-90, hasta=90, n=16):
        """Elipsoide centrado en (x, y, z). `desde` y `hasta` son latitudes, para hacer cúpulas."""
        ry, rz = rx if ry is None else ry, rx if rz is None else rz
        a = np.radians(np.linspace(desde, hasta, max(4, n * 5 // 9)))
        return self.torno(0, 0, 0, np.stack([np.cos(a), np.sin(a)], 1), tinte, mat, brillo=brillo, n=n,
                          m=mover(x, y, z) @ girar(*giro) @ escalar(rx, ry, rz))

    def tubo(self, a, b, r, r2=None, tinte=0xFFFFFF, mat=MATE, brillo=0., n=9):
        """Cilindro o cono entre dos puntos, con tapas."""
        r2 = r if r2 is None else r2
        largo = float(np.linalg.norm(np.array(b, float) - a))
        m = hacia(a, b) @ escalar(1, 1 / max(largo, 1e-6), 1)
        return self.torno(0, 0, 0, [(0, 0), (r, 0), (r2, largo), (0, largo)], tinte, mat, brillo=brillo, n=n, m=m)

    def capsula(self, a, b, r, r2=None, tinte=0xFFFFFF, mat=MATE, brillo=0., n=12):
        """Tubo de puntas redondas."""
        r2 = r if r2 is None else r2
        largo = float(np.linalg.norm(np.array(b, float) - a))
        g = np.radians(np.linspace(-90, 0, 2 if max(r, r2) < .012 else 3 if max(r, r2) < .03 else 4))
        perfil = [(r * math.cos(x), r * math.sin(x)) for x in g] + [(r2 * math.cos(x), largo - r2 * math.sin(x)) for x in g[::-1]]
        return self.torno(0, 0, 0, perfil, tinte, mat, brillo=brillo, n=n, m=hacia(a, b) @ escalar(1, 1 / max(largo, 1e-6), 1))

    def camino(self, puntos, r, tinte, mat=MATE, brillo=0.):
        for a, b in zip(puntos, puntos[1:]):
            self.capsula(a, b, r, tinte=tinte, mat=mat, brillo=brillo, n=5 if r < .02 else 7)
        return self

    def placa(self, puntos, grosor, tinte, mat=MATE, m=None, brillo=0.):
        """Polígono convexo [(x, y)] en el plano xy, con grosor en z."""
        q = np.array(puntos, float)
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, 0))) < 0:
            q = q[::-1]
        k, p, n, t = len(q), [], [], []
        for s in (-1, 1):
            base = len(p)
            p += [(x, y, s * grosor / 2) for x, y in q]
            n += [(0, 0, s)] * k
            t += [i for j in range(1, k - 1) for i in (base, base + j, base + j + 1)]
        for a, b in zip(q, np.roll(q, -1, 0)):
            base = len(p)
            no = (b[1] - a[1], a[0] - b[0], 0)
            p += [(*a, -grosor / 2), (*b, -grosor / 2), (*b, grosor / 2), (*a, grosor / 2)]
            n += [no] * 4
            t += [base, base + 1, base + 2, base, base + 2, base + 3]
        return self._poner(p, n, t, tinte, mat, brillo, m)

    def prisma(self, puntos, x, y, z, largo, tinte, mat=MATE, giro=(0, 0, 0)):
        """Perfil convexo [(x, y)] estirado a lo largo de z: techos, cascos, rampas."""
        return self.placa(puntos, largo, tinte, mat, mover(x, y, z) @ girar(*giro))

    def relieve(self, f, x0, x1, z0, z1, nx, nz, tinte, mat=TIERRA):
        """Terreno y = f(x, z). `tinte` es un color o una función (x, y, z) que da un arreglo (n, 3)."""
        x, z = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(z0, z1, nz))
        y = np.broadcast_to(f(x, z), x.shape)
        gz, gx = np.gradient(y, np.linspace(z0, z1, nz), np.linspace(x0, x1, nx))
        i = (np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)).reshape(-1)
        t = np.stack([i, i + nx, i + 1, i + 1, i + nx, i + nx + 1], 1)
        p = np.stack([x, y, z], -1).reshape(-1, 3)
        return self._poner(p, np.stack([-gx, np.ones_like(y), -gz], -1).reshape(-1, 3), t, tinte(*p.T) if callable(tinte) else tinte, mat, 0.)


def ruido(x, z, semilla=0, octavas=4):
    """Relieve suave y repetible, entre 0 y 1."""
    r, amp, total = 0., 1., 0.
    azar = np.random.default_rng(semilla)
    for _ in range(octavas):
        t = azar.random((64, 64))
        i, j = np.floor(x).astype(int), np.floor(z).astype(int)
        u, v = x - i, z - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        g = lambda a, b: t[a % 64, b % 64]
        r = r + amp * ((g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v)
        total += amp
        amp *= .5
        x, z = x * 2.03 + 7, z * 2.03 + 3
    return r / total
