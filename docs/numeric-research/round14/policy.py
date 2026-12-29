from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "round13"))
import careers as old
from experiment import teams
from careers import d
from arena import shares

POLICIES = ("AF", "AD", "AR", "BF", "BD", "BR")


def select(policy, actors, health, cap, shield, temp, scene, posture, sizes, price):
    if policy not in POLICIES:
        raise ValueError(policy)
    eligible = [
        i
        for i, h in enumerate(health)
        if h > 0
        and (
            h <= 0.7 * cap[i]
            if policy[0] == "A"
            else cap[i] - h >= price * actors[i].base.credit()
        )
    ]
    if not eligible:
        return None
    if policy[1] == "F":
        return min(eligible, key=lambda i: health[i] / cap[i])
    if policy[1] == "D":
        return max(
            eligible, key=lambda i: (cap[i] - health[i]) / actors[i].base.m(scene.mix)
        )
    w = shares(posture, health, sizes)
    return max(
        eligible,
        key=lambda i: (
            scene.incoming
            * 2
            * w[i]
            * actors[i].base.m(scene.mix)
            / (health[i] + shield[i] + temp[i])
        ),
    )
