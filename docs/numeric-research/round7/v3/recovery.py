"""Opt-in, quota-bound recovery for a full, protected archive. No balance or drop changes."""

from journey import Journey, sha, Store


def recover(
    store: Store, revision: int, snapshot_hash: str, reserved_bytes: int, confirm=False
):
    """Use a storage reservation supplied by the caller. Does not invent free space.
    Atomic with respect to the research single-writer Store. One slot per pending UID.
    """
    if confirm is not True or type(reserved_bytes) is not int or reserved_bytes <= 0:
        return False

    def stage(a):
        if a.room() or not a.pending or a.fight_state or sha(a.save()) != snapshot_hash:
            return False
        ids = [x.uid for x in a.pending]
        before = a.cold_max
        a.cold_max += len(ids)
        a.record("reserved_cold", {}, [before, a.cold_max, ids, reserved_bytes])
        a.resume()
        blob = a.save()
        if len(blob.encode()) > reserved_bytes or a.pending:
            return False
        replay = Journey.load(blob)
        return replay.save() == blob and all(replay.get(i) == a.get(i) for i in ids)

    return store.transact(revision, stage)
