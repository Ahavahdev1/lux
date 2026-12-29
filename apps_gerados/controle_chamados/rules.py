# -*- coding: utf-8 -*-
"""Regras de negocio compiladas da DSL declarativa (Zero-LLM, sem eval)."""
from typing import Any, Dict, List, Optional, Tuple

RULES: List[Dict[str, Any]] = [
  {
    "type": "state_transition",
    "entity": "Chamado",
    "field": "status",
    "initial": "aberto",
    "transitions": {
      "aberto": [
        "em_analise"
      ],
      "em_analise": [
        "fechado"
      ],
      "fechado": []
    }
  },
  {
    "type": "validate",
    "entity": "Chamado",
    "field": "prioridade",
    "op": ">",
    "value": 0,
    "message": "prioridade deve satisfazer > 0"
  }
]


def _check_op(actual: Any, op: str, expected: Any) -> bool:
    if op == "non_empty":
        return actual is not None and str(actual).strip() != ""
    if actual is None:
        return False
    if op == ">":  return actual > expected
    if op == ">=": return actual >= expected
    if op == "<":  return actual < expected
    if op == "<=": return actual <= expected
    if op == "==": return actual == expected
    if op == "!=": return actual != expected
    return False


def initial_state(entity: str) -> Optional[Tuple[str, str]]:
    for r in RULES:
        if r["type"] == "state_transition" and r["entity"] == entity:
            return r["field"], r["initial"]
    return None


def state_field_info(entity: str) -> Optional[Dict[str, Any]]:
    for r in RULES:
        if r["type"] == "state_transition" and r["entity"] == entity:
            return r
    return None


def apply_create_rules(entity: str, data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], List[str]]:
    payload = dict(data)
    errors: List[str] = []

    # 1) Estado inicial (state_transition)
    st = initial_state(entity)
    if st is not None:
        payload[st[0]] = st[1]

    # 2) Validacoes (validate)
    for r in RULES:
        if r["type"] == "validate" and r["entity"] == entity:
            if not _check_op(payload.get(r["field"]), r["op"], r.get("value")):
                errors.append(r.get("message", f"Regra invalida em {r['field']}"))

    if errors:
        return False, payload, errors

    # 3) Calculos condicionais (compute_if)
    for r in RULES:
        if r["type"] == "compute_if" and r["entity"] == entity:
            cond = _check_op(payload.get(r["when_field"]), r["op"], r.get("threshold"))
            if cond:
                formula = r.get("formula", "set_value")
                if formula == "percent_of":
                    val = round(float(payload[r["source_field"]]) * float(r["factor"]), 2)
                elif formula == "set_value":
                    val = r.get("then_value")
                else:
                    val = r.get("else_value", 0.0)
                payload[r["target_field"]] = val
            else:
                payload[r["target_field"]] = r.get("else_value", 0.0)

    # 4) Campos derivados (derive)
    for r in RULES:
        if r["type"] == "derive" and r["entity"] == entity:
            lv = float(payload.get(r["left"], 0.0))
            rv = float(payload.get(r["right"], 0.0))
            expr = r["expr"]
            if expr == "add":   res = lv + rv
            elif expr == "sub": res = lv - rv
            elif expr == "mul": res = lv * rv
            else:               res = 0.0
            payload[r["target_field"]] = round(res, 2)

    return True, payload, []


def validate_transition(entity: str, current: str, nxt: str) -> Tuple[bool, str]:
    info = state_field_info(entity)
    if not info:
        return False, "Entidade nao possui maquina de estados."
    allowed = info["transitions"].get(current, [])
    if nxt in allowed:
        return True, ""
    return False, f"Transicao invalida: {current!r} -> {nxt!r} (permitidas: {allowed})"
