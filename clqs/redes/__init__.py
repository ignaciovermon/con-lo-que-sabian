class PublicacionDudosa(RuntimeError):
    """No se sabe si la red llegó a publicar. No se reintenta sola, para no duplicar el video."""
