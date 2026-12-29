package main

import (
    "fmt"
    "os"
)

func main() {
    cases := []struct {
        card   string
        valid  string
        expCode string
    }{
        {"4532015112830366", "Y", "E0000"}, // Visa Valido
        {"4532015112830367", "N", "E0099"}, // Digito corrompido
        {"5425233430109903", "Y", "E0000"}, // Master Valido
        {"5425233430109904", "N", "E0099"}, // Master Invalido
        {"4000000000000002", "Y", "E0000"}, // Valido
        {"4000000000000001", "N", "E0099"}, // Invalido
        {"4992739871600000", "Y", "E0000"}, // Valido
        {"4992739871600001", "N", "E0099"}, // Invalido
    }

    pass := 0
    for idx, c := range cases {
        var card string = c.card
        var isValid string
        var resCode string
        Executar_Luhnchk0(&card, &isValid, &resCode)
        if isValid == c.valid && resCode == c.expCode {
            pass++
        } else {
            fmt.Printf("FAIL case %d: card=%s got valid=%s code=%s expected valid=%s code=%s\n", 
                idx+1, c.card, isValid, resCode, c.valid, c.expCode)
        }
    }
    fmt.Printf("ORACLE_RESULTS: %d/%d PASSED\n", pass, len(cases))
    if pass < len(cases) {
        os.Exit(1)
    }
}
