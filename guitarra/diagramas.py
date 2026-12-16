"""Posiciones de acordes para guitarra (de la 6ª cuerda, Mi grave, a la 1ª). -1 = no se toca."""

FORMAS = {
    (0, ""): [-1, 3, 2, 0, 1, 0],      # C
    (1, ""): [-1, 4, 6, 6, 6, 4],      # C#
    (2, ""): [-1, -1, 0, 2, 3, 2],     # D
    (3, ""): [-1, 6, 8, 8, 8, 6],      # D#
    (4, ""): [0, 2, 2, 1, 0, 0],       # E
    (5, ""): [1, 3, 3, 2, 1, 1],       # F
    (6, ""): [2, 4, 4, 3, 2, 2],       # F#
    (7, ""): [3, 2, 0, 0, 0, 3],       # G
    (8, ""): [4, 6, 6, 5, 4, 4],       # G#
    (9, ""): [-1, 0, 2, 2, 2, 0],      # A
    (10, ""): [-1, 1, 3, 3, 3, 1],     # A#
    (11, ""): [-1, 2, 4, 4, 4, 2],     # B
    (0, "m"): [-1, 3, 5, 5, 4, 3],     # Cm
    (1, "m"): [-1, 4, 6, 6, 5, 4],     # C#m
    (2, "m"): [-1, -1, 0, 2, 3, 1],    # Dm
    (3, "m"): [-1, 6, 8, 8, 7, 6],     # D#m
    (4, "m"): [0, 2, 2, 0, 0, 0],      # Em
    (5, "m"): [1, 3, 3, 1, 1, 1],      # Fm
    (6, "m"): [2, 4, 4, 2, 2, 2],      # F#m
    (7, "m"): [3, 5, 5, 3, 3, 3],      # Gm
    (8, "m"): [4, 6, 6, 4, 4, 4],      # G#m
    (9, "m"): [-1, 0, 2, 2, 1, 0],     # Am
    (10, "m"): [-1, 1, 3, 3, 2, 1],    # A#m
    (11, "m"): [-1, 2, 4, 4, 3, 2],    # Bm
}


def cejilla_de_forma(trastes: list[int]) -> int | None:
    """Traste de la cejilla si la forma la usa (varias cuerdas en el traste mínimo)."""
    pisados = [t for t in trastes if t > 0]
    if not pisados or 0 in trastes:
        return None
    menor = min(pisados)
    return menor if pisados.count(menor) >= 2 else None
