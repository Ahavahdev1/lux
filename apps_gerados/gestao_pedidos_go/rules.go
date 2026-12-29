package main

import (
    "fmt"
    "math"
    "strconv"
    "strings"
)

func asFloat(v any) (float64, bool) {
    switch x := v.(type) {
    case float64:
        return x, true
    case int:
        return float64(x), true
    case int64:
        return float64(x), true
    case string:
        f, err := strconv.ParseFloat(strings.TrimSpace(x), 64)
        return f, err == nil
    default:
        return 0, false
    }
}

func checkOp(actual any, op string, expected any) bool {
    if op == "non_empty" {
        if actual == nil {
            return false
        }
        return strings.TrimSpace(fmt.Sprint(actual)) != ""
    }
    if actual == nil {
        return false
    }
    af, aOk := asFloat(actual)
    ef, eOk := asFloat(expected)
    if aOk && eOk {
        switch op {
        case ">":
            return af > ef
        case ">=":
            return af >= ef
        case "<":
            return af < ef
        case "<=":
            return af <= ef
        case "==":
            return af == ef
        case "!=":
            return af != ef
        }
    }
    as := fmt.Sprint(actual)
    es := fmt.Sprint(expected)
    switch op {
    case "==":
        return as == es
    case "!=":
        return as != es
    }
    return false
}

func round2(v float64) float64 {
    return math.Round(v*100) / 100
}

func initialState(bp *Blueprint, entity string) (string, string, bool) {
    for _, r := range bp.Rules {
        if r.Type == "state_transition" && r.Entity == entity {
            return r.Field, r.Initial, true
        }
    }
    return "", "", false
}

func stateFieldRule(bp *Blueprint, entity string) *RuleSpec {
    for i := range bp.Rules {
        r := &bp.Rules[i]
        if r.Type == "state_transition" && r.Entity == entity {
            return r
        }
    }
    return nil
}

func applyCreateRules(bp *Blueprint, entity string, data map[string]any) (bool, map[string]any, []string) {
    payload := make(map[string]any, len(data))
    for k, v := range data {
        payload[k] = v
    }
    var errs []string

    // 1) Estado inicial (state_transition)
    if sf, initVal, ok := initialState(bp, entity); ok {
        payload[sf] = initVal
    }

    // 2) Validacoes (validate)
    for _, r := range bp.Rules {
        if r.Type == "validate" && r.Entity == entity {
            if !checkOp(payload[r.Field], r.Op, r.Value) {
                msg := r.Message
                if msg == "" {
                    msg = fmt.Sprintf("Regra invalida em %s", r.Field)
                }
                errs = append(errs, msg)
            }
        }
    }
    if len(errs) > 0 {
        return false, payload, errs
    }

    // 3) Calculos condicionais (compute_if)
    for _, r := range bp.Rules {
        if r.Type == "compute_if" && r.Entity == entity {
            cond := checkOp(payload[r.WhenField], r.Op, r.Threshold)
            if cond {
                switch r.Formula {
                case "percent_of":
                    sf, _ := asFloat(payload[r.SourceField])
                    payload[r.TargetField] = round2(sf * r.Factor)
                case "set_value":
                    payload[r.TargetField] = r.ThenValue
                default:
                    payload[r.TargetField] = r.ElseValue
                }
            } else {
                payload[r.TargetField] = r.ElseValue
            }
        }
    }

    // 4) Campos derivados (derive)
    for _, r := range bp.Rules {
        if r.Type == "derive" && r.Entity == entity {
            lv, _ := asFloat(payload[r.Left])
            rv, _ := asFloat(payload[r.Right])
            var res float64
            switch r.Expr {
            case "add":
                res = lv + rv
            case "sub":
                res = lv - rv
            case "mul":
                res = lv * rv
            }
            payload[r.TargetField] = round2(res)
        }
    }

    return true, payload, nil
}

func validateTransition(bp *Blueprint, entity, current, nxt string) (bool, string) {
    info := stateFieldRule(bp, entity)
    if info == nil {
        return false, "Entidade nao possui maquina de estados."
    }
    allowed := info.Transitions[current]
    for _, a := range allowed {
        if a == nxt {
            return true, ""
        }
    }
    return false, fmt.Sprintf("Transicao invalida: %q -> %q (permitidas: %v)", current, nxt, allowed)
}
