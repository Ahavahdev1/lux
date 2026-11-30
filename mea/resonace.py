# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v8.0 — RESSONÂNCIA HARMÔNICA E INTEGRIDADE DE FASE (resonance.py)
# ==============================================================================
import cmath
import math


def verificar_integridade_pi(
    amplitude_complexa: complex, alvo_rad: float = math.pi
) -> float:
  """Mede a proximidade da fase complexa em relação a um alvo geométrico (Pi ou Pi/2).

  Retorna um score normalizado entre 0.0 (antifase) e 1.0 (ressonância perfeita).
  """
  if abs(amplitude_complexa) == 0:
    return 0.0

  fase = cmath.phase(amplitude_complexa)
  distancia = abs(abs(fase) - alvo_rad)
  score = math.exp(-distancia)
  return round(score, 6)


def verificar_ressonancia_aurea(valor: float, tolerancia: float = 0.5) -> bool:
  """Verifica se uma latência ou métrica escalar ressoa com a Proporção Áurea (Phi).

  Calcula a distância modular circular considerando a proximidade de ambos os limites.
  """
  if valor <= 0:
    return False

  PHI = (1 + math.sqrt(5)) / 2
  resto = valor % PHI
  distancia_modular = min(resto, PHI - resto)

  return distancia_modular < tolerancia
