"""Convert authoritative workout outcomes into messages for the planner."""

from recommendation import EQUIPMENT_LABELS, equipment_availability, phase_pools


def feedback(status, message="", *, severity="info", title="", reason=None,
             recoverable=False, suggested_action=None, **details):
    return dict(status=status, severity=severity, title=title, message=message,
                reason=reason or status, recoverable=recoverable,
                suggested_action=suggested_action, **details)


def equipment_names(items):
    names = [EQUIPMENT_LABELS[item] for item in items]
    if len(names) < 3:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def plan_feedback(plan, coverage):
    """Choose one visible explanation while preserving detailed equipment reasons."""
    selected = coverage["requested_equipment"]
    used = coverage["equipment_used"]
    missing = [item for item in selected if item not in used]
    groups = {reason: [item for item in missing if coverage["items"][item]["reason"] == reason]
              for reason in ("unavailable", "duration_constrained", "search_inconclusive")}
    catalog, timed, inconclusive = groups.values()
    bodyweight = bool(plan) and all(not exercise.get("equipment") for exercise in plan)
    details = dict(selected_equipment=selected, used_equipment=used, unavailable_equipment=catalog,
                   missing_equipment=missing, bodyweight_fallback=bool(selected) and bodyweight)
    if not selected or not missing:
        # A shortfall in the number of movements is separate from missing an
        # equipment type. Keep the per-item counts without a redundant banner.
        return feedback(coverage["status"], **details)

    if timed:
        status = "duration_constrained"
        title = "Limited equipment coverage"
    elif used:
        status = "partial"
        title = "Partial equipment match"
    elif catalog == missing:
        status = "bodyweight_fallback" if bodyweight else "unavailable"
        title = "Equipment unavailable"
    else:
        status = "search_inconclusive"
        title = "Equipment coverage unconfirmed"

    messages = []
    if used:
        messages.append(f"Your workout includes exercises using {equipment_names(used)}.")
    if timed:
        messages.append("Some selected equipment could not be included within your chosen workout duration."
                        if timed == missing else f"{equipment_names(timed)} could not fit within your chosen workout duration.")
    if catalog:
        messages.append(f"No suitable exercises using {equipment_names(catalog)} are available for your selected goal and level."
                        if len(catalog) > 1 else
                        f"No suitable {equipment_names(catalog)} exercises are available for your selected goal and level.")
    if inconclusive:
        messages.append(f"This plan could not confirm a fit for {equipment_names(inconclusive)}.")
    if bodyweight:
        messages.append("Your workout uses bodyweight exercises instead.")
    reason = ("catalog_shortage" if catalog == missing else
              "mixed_equipment_limits" if sum(bool(group) for group in groups.values()) > 1 else status)
    return feedback(status, " ".join(messages), title=title,
                    severity="warning" if not used and catalog == missing else "info",
                    reason=reason, **details)


def no_workout_feedback(goal, level, equipment):
    pools = phase_pools(goal, level, tuple(sorted(equipment)))
    reason = ("no_eligible_main" if not pools["main"] else "missing_workout_phase"
              if not pools["warm-up"] or not pools["cooldown"] else "no_complete_plan_found")
    return feedback("no_valid_plan", "Try adjusting your goal, duration, or equipment selection.",
                    title="No matching workout found", reason=reason, recoverable=True,
                    suggested_action="edit_preferences", selected_equipment=equipment, used_equipment=[])


def saved_plan_feedback(workout):
    """Older saved sessions may lack the preference data used for coverage."""
    try:
        duration = workout.get("duration")
        if type(duration) is not int or duration <= 0:
            return None
        plan = workout["exercises"]
        coverage = equipment_availability(plan, workout["goal"], workout["level"], workout["equipment"], duration)
        return plan_feedback(plan, coverage)
    except (KeyError, TypeError, ValueError):
        return None


def request_feedback(status, message, *, swap=False, reason=None):
    if status == "no_swap_alternative":
        text, action = "No suitable alternative available.", None
    elif status == "stale_revision":
        text, action = message, "refresh_workout"
    elif status == "server_failure":
        text = "Couldn't swap this exercise. Please try again." if swap else "Couldn't load your workout. Please try again."
        action = "retry"
    else:
        text, action = message, "edit_preferences"
    return feedback(status, text, severity="error", reason=reason,
                    recoverable=action is not None, suggested_action=action)
