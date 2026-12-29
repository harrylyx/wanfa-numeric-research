from clockwork import *


def phase3():
    rows = []
    for tag, rank in product("MKS", [2, 4]):
        actor = Actor(0, node=tag, rank=rank)
        target = {
            "M": Scene("split", 3, 160, 0, 0),
            "K": Scene("plate", 1, 320, 90, 0),
            "S": Scene("surge", 1, 1800, 0, 20),
        }[tag]
        control = Scene("dummy", 1, 400, 0, 0)
        for scene in (target, control):
            x = fight((actor,), scene, False)
            y = fight((Actor(0),), scene, False)
            for label, r in [("skill", x), ("mute", y)]:
                rows.append(dict(tag=tag, rank=rank, scene=scene.name, arm=label, **r))
            if scene == control:
                assert x == y
            else:
                assert x["proc"] > 0 and not y["proc"]
                if tag == "S":
                    assert (
                        x["first_death_ms"] > y["first_death_ms"] and x["absorbed"] > 0
                    )
                else:
                    assert x["rate"] > y["rate"]
    return rows
