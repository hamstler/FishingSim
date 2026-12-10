"""Game GLB (three levels of detail) of a reel of the second build session: cad/family_game.py, unchanged, with the
pivot names of the new families added to its group table:

    python -I cad/closed_game.py PARTS_DIR OUT.glb --spec SPEC

    ButtonPivot   -> Button     (spincast thumb button: shift along ButtonAxis by ButtonTravel)
    TriggerPivot  -> Trigger    (underspin trigger, ice free-fall lever: about TriggerAxis by TriggerThrowDeg)
    DragDialPivot -> DragDial   (spincast drag dial: about X)
Everything else (Body, Spool, Rotor, Crank with its knob, Star) as family_game, which then writes the grip points
(cad/reel_grip.py, extended for these families by cad/closed_grip.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad import family_game as FG  # noqa: E402
from cad import closed_grip  # noqa: E402,F401  (extends reel_grip, which family_game calls after the GLB)

FG.GROUP_NAME.update({"ButtonPivot": "Button", "TriggerPivot": "Trigger", "DragDialPivot": "DragDial"})
MERGE = FG.MERGE

if __name__ == "__main__":
    FG.main()
