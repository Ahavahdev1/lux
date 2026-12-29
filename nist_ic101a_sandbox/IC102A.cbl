000100 IDENTIFICATION DIVISION.                                         IC1024.2
000200 PROGRAM-ID. IC102A.                                              IC1024.2
000300 ENVIRONMENT DIVISION.                                            IC1024.2
000400 DATA DIVISION.                                                   IC1024.2
000500 WORKING-STORAGE SECTION.                                         IC1024.2
000600 01  CALL-COUNT   PIC 99 VALUE 0.                                 IC1024.2
000700 LINKAGE SECTION.                                                 IC1024.2
000800 01  DN-LINK      PIC 9.                                          IC1024.2
000900 PROCEDURE DIVISION USING DN-LINK.                                IC1024.2
001000 MAIN-PARA.                                                       IC1024.2
001100     ADD 1 TO CALL-COUNT.                                         IC1024.2
001200     MOVE CALL-COUNT TO DN-LINK.                                  IC1024.2
001300     EXIT PROGRAM.                                                IC1024.2
