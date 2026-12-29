# -*- coding: utf-8 -*-
"""Regras de negocio compiladas da DSL declarativa (locais + cross-entidade)."""
from typing import Any, Dict, List, Optional, Tuple

RULES: List[Dict[str, Any]] = [{'type': 'validate', 'entity': 'Produto', 'field': 'estoque', 'op': '>=', 'value': 0, 'message': 'Estoque nao pode ser negativo'}, {'type': 'compute_if', 'entity': 'Pedido', 'when_field': 'total', 'op': '>', 'threshold': 500, 'target_field': 'desconto', 'formula': 'percent_of', 'source_field': 'total', 'factor': 0.1, 'else_value': 0.0}, {'type': 'derive', 'entity': 'Pedido', 'target_field': 'total_liquido', 'expr': 'sub', 'left': 'total', 'right': 'desconto'}, {'type': 'state_transition', 'entity': 'Pedido', 'field': 'status', 'initial': 'criado', 'transitions': {'criado': ['pago', 'cancelado'], 'pago': ['enviado'], 'enviado': [], 'cancelado': []}}, {'type': 'validate', 'entity': 'ItemPedido', 'field': 'qtd', 'op': '>', 'value': 0, 'message': 'Quantidade deve ser maior que zero'}, {'type': 'derive', 'entity': 'ItemPedido', 'target_field': 'subtotal', 'expr': 'mul', 'left': 'qtd', 'right': 'preco_unit'}, {'type': 'adjust_parent', 'entity': 'ItemPedido', 'fk_field': 'produto_id', 'parent_entity': 'Produto', 'parent_field': 'estoque', 'child_field': 'qtd', 'op': 'sub', 'min_after': 0, 'restore_on_delete': True, 'message': 'Estoque insuficiente no Produto'}, {'type': 'rollup', 'entity': 'ItemPedido', 'fk_field': 'pedido_id', 'parent_entity': 'Pedido', 'parent_field': 'total', 'child_field': 'subtotal', 'agg': 'sum'}]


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


def recompute_computed_fields(entity: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Recalcula compute_if + derive (usado no create e apos rollup no pai)."""
    out = dict(payload)
    for r in RULES:
        if r["type"] == "compute_if" and r["entity"] == entity:
            cond = _check_op(out.get(r["when_field"]), r["op"], r.get("threshold"))
            if cond:
                formula = r.get("formula", "set_value")
                if formula == "percent_of":
                    val = round(float(out[r["source_field"]]) * float(r["factor"]), 2)
                elif formula == "set_value":
                    val = r.get("then_value")
                else:
                    val = r.get("else_value", 0.0)
                out[r["target_field"]] = val
            else:
                out[r["target_field"]] = r.get("else_value", 0.0)

    for r in RULES:
        if r["type"] == "derive" and r["entity"] == entity:
            lv = float(out.get(r["left"], 0.0))
            rv = float(out.get(r["right"], 0.0))
            expr = r["expr"]
            if expr == "add":   res = lv + rv
            elif expr == "sub": res = lv - rv
            elif expr == "mul": res = lv * rv
            else:               res = 0.0
            out[r["target_field"]] = round(res, 2)
    return out


def apply_create_rules(entity: str, data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], List[str]]:
    payload = dict(data)
    errors: List[str] = []

    st = initial_state(entity)
    if st is not None:
        payload[st[0]] = st[1]

    for r in RULES:
        if r["type"] == "validate" and r["entity"] == entity:
            if not _check_op(payload.get(r["field"]), r["op"], r.get("value")):
                errors.append(r.get("message", f"Regra invalida em {r['field']}"))

    if errors:
        return False, payload, errors

    return True, recompute_computed_fields(entity, payload), []


def cross_rules_for(entity: str, rule_type: str) -> List[Dict[str, Any]]:
    return [r for r in RULES if r["type"] == rule_type and r["entity"] == entity]


def computed_field_names(entity: str) -> List[str]:
    names = []
    for r in RULES:
        if r["entity"] == entity and r["type"] in ("compute_if", "derive"):
            if r["target_field"] not in names:
                names.append(r["target_field"])
    return names


def validate_transition(entity: str, current: str, nxt: str) -> Tuple[bool, str]:
    info = state_field_info(entity)
    if not info:
        return False, "Entidade nao possui maquina de estados."
    allowed = info["transitions"].get(current, [])
    if nxt in allowed:
        return True, ""
    return False, f"Transicao invalida: {current!r} -> {nxt!r} (permitidas: {allowed})"
