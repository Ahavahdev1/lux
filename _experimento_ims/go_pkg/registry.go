package main
func init() {
    cobolRegister("IMSPOST0", func(args ...interface{}) {
        var p0 string
        if len(args) > 0 && args[0] != nil { cobolCopyStruct(args[0], &p0) }
        var p1 int64
        if len(args) > 1 && args[1] != nil { cobolCopyStruct(args[1], &p1) }
        var p2 int64
        if len(args) > 2 && args[2] != nil { cobolCopyStruct(args[2], &p2) }
        var p3 int64
        if len(args) > 3 && args[3] != nil { cobolCopyStruct(args[3], &p3) }
        var p4 int64
        if len(args) > 4 && args[4] != nil { cobolCopyStruct(args[4], &p4) }
        var p5 string
        if len(args) > 5 && args[5] != nil { cobolCopyStruct(args[5], &p5) }
        Executar_Imspost0(&p0, &p1, &p2, &p3, &p4, &p5)
        if len(args) > 0 && args[0] != nil { cobolCopyStruct(&p0, args[0]) }
        if len(args) > 1 && args[1] != nil { cobolCopyStruct(&p1, args[1]) }
        if len(args) > 2 && args[2] != nil { cobolCopyStruct(&p2, args[2]) }
        if len(args) > 3 && args[3] != nil { cobolCopyStruct(&p3, args[3]) }
        if len(args) > 4 && args[4] != nil { cobolCopyStruct(&p4, args[4]) }
        if len(args) > 5 && args[5] != nil { cobolCopyStruct(&p5, args[5]) }
    })
}
