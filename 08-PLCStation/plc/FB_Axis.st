FUNCTION_BLOCK FB_Axis
VAR_INPUT
    Target : INT; (* 0..1000, per mille stroke *)
    Hold : BOOL;
    Blocked : BOOL;
END_VAR
VAR_OUTPUT
    Pos : INT;
    Vel : INT; (* stroke units per scan *)
END_VAR
VAR
    Dist, Speed, Brake : INT;
END_VAR
(* BODY *)
Dist := ABS(Target - Pos);
IF Hold OR Blocked OR (Dist = 0) THEN
    Vel := 0;
ELSE
    Speed := ABS(Vel);
    IF ((Target < Pos) AND (Vel > 0)) OR ((Target > Pos) AND (Vel < 0)) THEN
        Speed := 0;
    END_IF;
    Brake := (Speed * (Speed + 10)) / 20;
    IF Dist <= Brake THEN
        Speed := MAX(10, Speed - 10);
    ELSE
        Speed := MIN(60, Speed + 10);
    END_IF;
    Vel := MIN(Speed, Dist);
    IF Target < Pos THEN Vel := -Vel; END_IF;
    Pos := Pos + Vel;
END_IF;
