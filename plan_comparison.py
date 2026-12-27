"""Compare stored workout facts without regenerating either prescription or sequence."""
from __future__ import annotations

from collections import Counter, defaultdict

from history_review_source import PlannedCard, SavedWorkout, by_session_ids, count_int, planned_cards
from workout_analytics import number

PHASES = ("warm-up", "main", "cooldown")
MODES = frozenset({"stagger","block"})
SEQUENCE_LIMIT = 480
PRESCRIPTION_FIELDS = ("sets","reps","hold_seconds","work_seconds")


def shared_fraction(left: set, right: set) -> float | None:
    """Jaccard similarity. Two empty records provide no evidence of overlap."""
    union = left | right
    return round(len(left & right)/len(union),4) if union else None


def common_order_size(left, right) -> int:
    """Compute the longest common subsequence in linear space."""
    if len(left)<len(right):
        left,right=right,left
    previous=[0]*(len(right)+1)
    for item in left:
        current=[0]
        for j,other in enumerate(right,1):
            if item==other:
                current.append(previous[j-1]+1)
            else:
                current.append(max(previous[j],current[-1]))
        previous=current
    return previous[-1]


def _card_order(cards: tuple[PlannedCard,...]) -> dict[str,list[str]] | None:
    if not cards or any(card.phase not in PHASES for card in cards):
        return None
    return {phase:[card.exercise.token() for card in cards if card.phase==phase] for phase in PHASES}


def _saved_order(workout, cards: tuple[PlannedCard,...]) -> dict[str,list[tuple[str,int]]] | None:
    raw=(workout.snapshot or {}).get("sequence")
    if not isinstance(raw,list) or not raw or len(raw)>SEQUENCE_LIMIT or not cards:
        return None
    known={card.exercise.identifier:card for card in cards if card.exercise.identifier is not None}
    result={phase:[] for phase in PHASES}
    seen=set()
    last_phase=-1
    for position,step in enumerate(raw):
        if not isinstance(step,dict) or type(step.get("exercise_id")) is not int:
            return None
        card=known.get(step["exercise_id"])
        ordinal=count_int(step.get("set_number"))
        if card is None or not ordinal or card.phase not in result or card.phase!=step.get("phase"):
            return None
        token=(card.exercise.token(),ordinal)
        phase=PHASES.index(card.phase)
        if (token in seen or phase<last_phase or step.get("key")!=f"{token[0]}:{ordinal}"
                or ("position" in step and step["position"]!=position)
                or (ordinal>1 and (token[0],ordinal-1) not in seen)):
            return None
        result[card.phase].append(token)
        seen.add(token)
        last_phase=phase
    if any(card.sets is None or card.sets>SEQUENCE_LIMIT for card in cards):
        return None
    expected={(card.exercise.token(), ordinal) for card in cards for ordinal in range(1,card.sets+1)}
    return result if seen==expected else None


def _order_difference(left, right) -> dict | None:
    if left is None or right is None:
        return None
    rows=[]
    for phase in PHASES:
        first,second=left[phase],right[phase]
        in_order=common_order_size(first,second)
        shared=sum((Counter(first) & Counter(second)).values())
        rows.append(dict(phase=phase,before=len(first),after=len(second),
                         shared=shared,in_same_order=in_order,reordered=shared-in_order))
    return dict(phases=rows, identical=all(left[phase]==right[phase] for phase in PHASES))


def _equipment(cards: tuple[PlannedCard,...]) -> tuple[set[str],bool]:
    return ({item for card in cards for item in card.equipment or ()},
            bool(cards) and all(card.equipment is not None for card in cards))


def _items(workout: SavedWorkout, cards: tuple[PlannedCard,...]) -> dict:
    planned=defaultdict(list)
    recorded=defaultdict(list)
    for card in cards:
        planned[card.exercise.token()].append(card)
    for row in workout.recorded:
        recorded[row.exercise.token()].append(row)

    result={}
    for key in planned.keys() | recorded.keys():
        specs=planned[key]
        actual=recorded[key]
        row=actual[-1] if actual else specs[-1]
        planned_count=sum(card.sets for card in specs) if specs and all(card.sets is not None for card in specs) else None
        if actual:
            completed=sum(item.sets for item in actual) if all(item.sets is not None for item in actual) else None
        else:
            completed=0 if specs and workout.finished else None
        prescriptions=[]
        for card in specs:
            prescriptions.append(dict(phase=card.phase,
                                      **{field:getattr(card,field) for field in PRESCRIPTION_FIELDS}))
        phases=sorted({card.phase for card in specs if card.phase is not None})
        result[key]=dict(title=row.title,planned_sets=planned_count,completed_sets=completed,
                         prescriptions=prescriptions, phases=phases,
                         tracked=bool(actual), planned=bool(specs))
    return result


def _duration(workout) -> dict:
    plan=workout.snapshot or {}
    minutes=number(plan.get("duration"))
    return dict(budget_seconds=minutes*60 if minutes is not None else None,
                estimate_seconds=number(plan.get("estimated_seconds")),
                elapsed_seconds=workout.elapsed_seconds)


def _delta(left, right):
    return round(right-left,2) if left is not None and right is not None else None


def _mode(source):
    saved=(source.snapshot or {}).get("structure_mode")
    return saved if isinstance(saved,str) and saved in MODES else None


def compare_workouts(before: SavedWorkout, after: SavedWorkout) -> dict:
    first_cards,second_cards=planned_cards(before.snapshot),planned_cards(after.snapshot)
    first,next_items=_items(before,first_cards),_items(after,second_cards)
    planned_basis=bool(first_cards and second_cards)
    flag="planned" if planned_basis else "tracked"
    first_keys={key for key,row in first.items() if row[flag]}
    after_keys={key for key,row in next_items.items() if row[flag]}
    shared=first_keys & after_keys
    moves=[]
    for key in first_keys | after_keys:
        left=first[key] if key in first_keys else None
        right=next_items[key] if key in after_keys else None
        planned_delta=_delta(left["planned_sets"],right["planned_sets"]) if left and right else None
        done_delta=_delta(left["completed_sets"],right["completed_sets"]) if left and right else None
        prescription_changed=(left["prescriptions"]!=right["prescriptions"]
                              if left and right and left["prescriptions"] and right["prescriptions"] else None)
        moves.append(dict(exercise=key,title=(right or left)["title"],before=left,after=right,
                          status="added" if left is None else "removed" if right is None else
                          "changed" if prescription_changed or planned_delta or done_delta else "shared",
                          planned_sets_delta=planned_delta,completed_sets_delta=done_delta,
                          prescription_changed=prescription_changed))
    order={"added":0,"removed":1,"changed":2,"shared":3}
    moves.sort(key=lambda row:(order[row["status"]],row["title"].casefold(),row["exercise"]))

    before_kit,before_known=_equipment(first_cards)
    after_kit,after_known=_equipment(second_cards)
    before_duration,after_duration=_duration(before),_duration(after)
    before_mode,after_mode=_mode(before),_mode(after)
    common=dict(changed=before_mode!=after_mode if before_mode and after_mode else None,
                before=before_mode,after=after_mode)
    return dict(
        before=dict(id=before.session_id,day=before.local_day.isoformat() if before.local_day else None,
                    goal=before.goal,sample=before.sample),
        after=dict(id=after.session_id,day=after.local_day.isoformat() if after.local_day else None,
                   goal=after.goal,sample=after.sample),
        overlap=dict(basis="planned" if planned_basis else "recorded",similarity=shared_fraction(first_keys,after_keys),
                     shared=len(shared),added=len(after_keys-first_keys),removed=len(first_keys-after_keys),
                     distinct_before=len(first_keys),distinct_after=len(after_keys)),
        equipment=dict(before=sorted(before_kit),after=sorted(after_kit),complete=before_known and after_known,
                       before_complete=before_known,after_complete=after_known,
                       added=sorted(after_kit-before_kit) if before_known and after_known else None,
                       removed=sorted(before_kit-after_kit) if before_known and after_known else None),
        durations=dict(before=before_duration,after=after_duration,
                       delta={key:_delta(before_duration[key],after_duration[key]) for key in before_duration}),
        structure=common,
        card_order=_order_difference(_card_order(first_cards),_card_order(second_cards)),
        execution_order=_order_difference(_saved_order(before,first_cards),_saved_order(after,second_cards)),
        exercises=moves,
    )


def lookup_comparison(target, owner: int, first, second, zone=None) -> dict | None:
    ids=(first,second)
    if any(not isinstance(value,str) or not value.strip() or len(value)>128
           or any(ord(character)<32 for character in value) for value in ids):
        raise ValueError("Choose two saved workouts.")
    if first==second:
        raise ValueError("Choose two different saved workouts.")
    saved=by_session_ids(target,owner,ids,zone)
    if len(saved)!=2:
        return None
    return compare_workouts(saved[first],saved[second])
