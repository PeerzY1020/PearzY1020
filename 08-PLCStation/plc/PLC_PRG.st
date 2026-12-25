PROGRAM PLC_PRG
VAR
    (* 50 ms cyclic task. All signals are local to this simulation. *)
    Cmd, LastCmd, CmdStatus, State, StepTicks, SourceState : INT;
    Tick, CmdSeq, PartNo, Good, Bad, Aborted, LastNo : DINT;
    Inject, Alarm, FaultStep, ProfileID, CurrentProfile : INT;
    Paused, Continuous, Occupied, Present, Closed, Opened, Docked, Home : BOOL;
    ClampCmd, DockCmd, TestRequest, Valid, Passed, OKGate, NGGate : BOOL;
    ClampAxis, DockAxis : FB_Axis;
    Permit : FB_Permit;
    ClampTarget, DockTarget, Tx, ER, Errors, Reason, LastReason : INT;
    LastTx, LastER, LastErrors, LastTicks, CycleTicks, Route : INT;
    RequestID, ReplyID : DINT;
    Accepted, Locked, FeedHold : BOOL;
END_VAR
(* BODY *)
Tick := Tick + 1;
IF Cmd <> 0 THEN
    LastCmd := Cmd; Cmd := 0; CmdSeq := CmdSeq + 1;
    Accepted := FALSE;
    CASE LastCmd OF
        1,2: IF (State = 10) AND (Alarm = 0) AND NOT Occupied THEN
            Continuous := LastCmd = 2; State := 15; StepTicks := 0; CycleTicks := 0;
            Accepted := TRUE;
        END_IF;
        3: IF (State >= 15) AND (State <= 80) AND NOT Paused THEN
            Paused := TRUE; Accepted := TRUE;
        END_IF;
        4: IF Paused AND (Alarm = 0) THEN Paused := FALSE; Accepted := TRUE; END_IF;
        5: IF Continuous THEN Continuous := FALSE; Accepted := TRUE; END_IF;
        6: IF (State = 90) AND (Inject = 0) THEN
            Alarm := 0; State := 95; StepTicks := 0; Accepted := TRUE;
        END_IF;
        7: Inject := 0; Accepted := TRUE;
        11..18: IF (State >= 10) AND (State <= 70) THEN
            Inject := LastCmd - 10; Accepted := TRUE;
        END_IF;
        21..24: ProfileID := LastCmd - 21; Accepted := TRUE;
        31: FeedHold := NOT FeedHold; Accepted := TRUE;
    END_CASE;
    IF Accepted THEN CmdStatus := 1; ELSE CmdStatus := 2; END_IF;
END_IF;

(* Virtual sensors and fault supervision also run during pause. *)
Present := Occupied AND (Inject <> 1);
Closed := ClampAxis.Pos = 1000;
Opened := (ClampAxis.Pos = 0) AND NOT ((Inject = 8) AND ((State = 75) OR (State = 96)));
Docked := DockAxis.Pos = 1000;
Home := (DockAxis.Pos = 0) AND NOT ((Inject = 6) AND ((State = 60) OR (State = 95)));
SourceState := State;
IF (State >= 20) AND (State <= 70) THEN
    IF NOT Present THEN Alarm := 101;
    ELSIF (State >= 30) AND NOT Closed THEN Alarm := 102;
    ELSIF ((State = 40) OR (State = 50)) AND NOT Docked THEN Alarm := 103;
    END_IF;
END_IF;

IF (Alarm = 0) AND NOT Paused THEN
    IF State <> 10 THEN StepTicks := StepTicks + 1; END_IF;
    IF (State >= 15) AND (State <= 80) THEN CycleTicks := MIN(30000, CycleTicks + 1); END_IF;
    CASE State OF
        0: IF Home AND Opened AND NOT Occupied AND (StepTicks >= 10) THEN State := 10; END_IF;
        10: StepTicks := 0;
        15: (* Automatic feed; an empty station waits without timing out. *)
            IF NOT FeedHold AND (StepTicks >= 16) THEN
                Occupied := TRUE; PartNo := PartNo + 1; CurrentProfile := ProfileID;
                Tx := 0; ER := 0; Errors := 0; Reason := 0; Passed := FALSE;
                State := 18;
            ELSIF FeedHold THEN StepTicks := 0; CycleTicks := 0; END_IF;
        18: IF Present AND (StepTicks >= 8) THEN State := 20;
            ELSIF StepTicks >= 32 THEN Alarm := 101; END_IF;
        20: IF Closed THEN State := 30; ELSIF StepTicks >= 48 THEN Alarm := 102; END_IF;
        30: IF Docked THEN
                State := 40; RequestID := RequestID + 1; ReplyID := 0;
            ELSIF StepTicks >= 48 THEN Alarm := 103; END_IF;
        40: (* Virtual ATE; stale IDs must not be used. Units 0.01 dBm / 0.01 dB. *)
            IF (StepTicks >= 40) AND (Inject <> 3) THEN
                ReplyID := RequestID;
                IF Inject = 5 THEN ReplyID := RequestID - 1; END_IF;
                IF ReplyID = RequestID THEN
                    Tx := -145 + DINT_TO_INT((PartNo * 17) MOD 51) - 25;
                    ER := 425 + DINT_TO_INT((PartNo * 11) MOD 43);
                    IF (CurrentProfile = 2) OR ((CurrentProfile = 0) AND ((PartNo MOD 4) = 0)) THEN
                        Tx := -356;
                    ELSIF CurrentProfile = 3 THEN Errors := 7; END_IF;
                    State := 50;
                END_IF;
            END_IF;
            IF (State = 40) AND (StepTicks >= 80) THEN
                IF Inject = 5 THEN Alarm := 105; ELSE Alarm := 104; END_IF;
            END_IF;
        50: IF StepTicks >= 12 THEN
                IF (Tx < -300) OR (Tx > 0) THEN Reason := 1;
                ELSIF ER < 350 THEN Reason := 2;
                ELSIF Errors > 0 THEN Reason := 3;
                ELSE Reason := 0; END_IF;
                Valid := TRUE; Passed := Reason = 0; State := 60;
            END_IF;
        60: IF Home THEN State := 70; ELSIF StepTicks >= 48 THEN Alarm := 106; END_IF;
        70: (* Select a chute first. Only release the part after docking axis is home. *)
            IF (StepTicks >= 12) AND (OKGate XOR NGGate) THEN
                IF OKGate THEN Route := 1; ELSE Route := 2; END_IF;
                State := 75;
            ELSIF StepTicks >= 32 THEN Alarm := 107; END_IF;
        75: IF Opened THEN State := 80; ELSIF StepTicks >= 48 THEN Alarm := 108; END_IF;
        80: IF StepTicks >= 16 THEN
                IF (Route = 1) AND Valid AND Passed THEN Good := Good + 1;
                ELSIF (Route = 2) AND Valid AND NOT Passed THEN Bad := Bad + 1;
                ELSE Alarm := 107; END_IF;
                IF Alarm = 0 THEN
                    LastNo := PartNo; LastTx := Tx; LastER := ER; LastErrors := Errors;
                    LastReason := Reason; LastTicks := CycleTicks;
                    Occupied := FALSE; Valid := FALSE; Route := 0; Passed := FALSE;
                    CycleTicks := 0;
                    IF Continuous THEN State := 15; ELSE State := 10; END_IF;
                END_IF;
            END_IF;
        95: IF Home THEN State := 96; ELSIF StepTicks >= 48 THEN Alarm := 106; END_IF;
        96: IF Opened THEN
                IF Occupied THEN Aborted := Aborted + 1; END_IF;
                Occupied := FALSE; State := 0; CycleTicks := 0;
            ELSIF StepTicks >= 48 THEN Alarm := 108; END_IF;
        ELSE Alarm := 199;
    END_CASE;
END_IF;

IF (Alarm <> 0) AND (State <> 90) THEN
    FaultStep := SourceState; State := 90;
    Valid := FALSE; Passed := FALSE; Continuous := FALSE; Paused := FALSE; Route := 0;
END_IF;
IF State <> SourceState THEN StepTicks := 0; END_IF;
Locked := Paused OR (Alarm <> 0);
Permit(PartHere:=Present, Clamped:=Closed, Coupled:=Docked, Healthy:=Alarm=0,
       Paused:=Paused, AtHome:=Home, Valid:=Valid, Pass:=Passed);
TestRequest := (State = 40) AND Permit.CanTest;
OKGate := (State = 70) AND Permit.ToOK AND (Inject <> 7);
NGGate := (State = 70) AND Permit.ToNG AND (Inject <> 7);
IF NOT Locked THEN
    IF State <> 95 THEN ClampCmd := (State >= 20) AND (State <= 70); END_IF;
    DockCmd := (State >= 30) AND (State <= 50) AND Closed;
END_IF;
IF ClampCmd THEN ClampTarget := 1000; ELSE ClampTarget := 0; END_IF;
IF DockCmd THEN DockTarget := 1000; ELSE DockTarget := 0; END_IF;
ClampAxis(Target:=ClampTarget, Hold:=Locked, Blocked:=(Inject=2) AND ClampCmd);
DockAxis(Target:=DockTarget, Hold:=Locked, Blocked:=(Inject=4) AND DockCmd);
