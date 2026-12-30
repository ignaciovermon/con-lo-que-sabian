class PublicacionDudosa(RuntimeError):
    """No se sabe si la red llegó a publicar. No se reintenta sola, para no duplicar el video."""


from .buffer import facebook, tiktok  # noqa: E402,F401  (necesitan la clase de arriba)
