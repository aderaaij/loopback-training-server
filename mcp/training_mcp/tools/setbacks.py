"""MCP tools for setbacks: the athlete's illnesses and injuries.

Advertised only to an athlete who shares `recovery` with the coach (see
training_mcp/consent.py), so the guidance lives here on the tools and not in
the server instructions, which every athlete's client reads.
"""

import logging
from typing import Annotated, Any, Literal

from training_mcp.router import Router
from pydantic import Field

from training_mcp.annotations import adds, reads, replaces
from training_mcp.services.api_client import client
from training_mcp.wire import text_result

logger = logging.getLogger(__name__)

setbacks_router = Router(name="Setback Tools")

SetbackKind = Literal["illness", "injury"]
SetbackSeverity = Literal["mild", "moderate", "severe"]
SetbackStatus = Literal["worse", "same", "better", "fine"]
PlanReturn = Literal["continue", "step_back", "keep"]


@setbacks_router.tool(**reads("Illnesses and injuries"))
@text_result
async def get_setbacks(active_only: bool = False, since: str | None = None) -> dict | list:
    """
    List the athlete's illnesses and injuries, with how they felt day by day.

    get_plan_context already hands you the open ones and the ones that ended
    in the last three weeks, so you rarely need this at the start of a
    conversation. Use it for the history: how often the athlete is set back,
    how long each one lasted, and how past ones compare with the current one.

    READING ONE AGAINST THE DATA. A setback gives you the dates; the effect is
    in the other tools. To see what an illness did, compare the days from
    `startDate` on with the two to four weeks before it: resting heart rate,
    HRV, respiratory rate, sleeping wrist temperature and sleep from
    get_health_metrics, and for the runs
    after it the heart rate at a given easy pace and the heart rate recovery
    from get_recent_runs and get_workout_detail. Raised resting heart rate and
    lowered HRV that have come back to the earlier range for a few days in a
    row, together with the athlete saying they feel fine, is what recovered
    looks like. For an injury the numbers say little: go by the daily status
    and by runs completed without pain. Say what you see and how sure you are;
    this is not a diagnosis.

    Args:
        active_only: Only setbacks that are still going on.
        since: Only setbacks still going on or ended on or after this day
               (YYYY-MM-DD).

    Returns:
        List of setbacks, open ones first, then the most recently started.
        Keys are camelCase:

        - id: pass to update_setback and log_setback_status.
        - kind: "illness" or "injury".
        - severity: "mild", "moderate" or "severe", the athlete's own call.
        - startDate / endDate: first and last day (YYYY-MM-DD, the athlete's
          local days). endDate is null while it is still going on.
        - active: true while there is no end date.
        - days: length in days, both ends counted; for an open one, through
          today.
        - bodyPart: injuries only, free text; may be null.
        - note: the athlete's description; may be null.
        - relapseOf: the id of the earlier setback this is a return of, else
          null. Several in a row on one body part is worth raising: the build
          back was too fast, or it needs a professional's look.
        - checkins: one entry per day the athlete (or you) recorded a status,
          oldest first: date, status ("worse", "same", "better", "fine"),
          note. Days without an entry were simply not recorded.
        - recovery: open setbacks only, else null. The server's own read of
          whether it looks over. `status` is "looks_recovered", "not_yet" or
          "insufficient_data"; `summary` says why in a sentence; `metrics`
          lists resting heart rate, HRV, breathing rate and sleeping wrist
          temperature (those the athlete has data for) with the
          athlete's `usual` (median of the four weeks before), the
          `tolerance` around it, the `latest` reading and its `state`
          ("normal", "off", "no_recent_data"). `basis` is "metrics" or
          "status" (the athlete said "fine" two days running, or a fresh
          "worse"/"same" is holding it back). It is a prompt to ask the
          athlete, never grounds to close a setback yourself. Injuries get
          no metrics: the numbers say little about them.
    """
    try:
        return await client.list_setbacks(active=True if active_only else None, since=since)
    except Exception as e:
        logger.exception(f"Error in get_setbacks: {e}")
        return {"error": str(e)}


@setbacks_router.tool(**adds("Log an illness or injury"))
@text_result
async def log_setback(
    kind: SetbackKind,
    start_date: str,
    severity: SetbackSeverity = "moderate",
    end_date: str | None = None,
    body_part: Annotated[str | None, Field(max_length=80)] = None,
    note: Annotated[str | None, Field(max_length=2000)] = None,
    relapse_of: str | None = None,
) -> dict | list:
    """
    Record that the athlete is, or was, ill or injured.

    Call this WITHOUT BEING ASKED when the athlete tells you they are sick or
    hurt, or that they were on days you had no setback for ("I had the flu
    last weekend", "my calf has been sore since Tuesday's intervals"). This is
    what makes the next conversation start out knowing it. Check the
    `setbacks` in get_plan_context first: if the same one is already open,
    use update_setback or log_setback_status on it. The server refuses a
    second open illness, and a second open injury to the same body part.

    WHEN ONE COMES BACK after the athlete was over it, log a new one with
    `relapse_of`, also after a few good days. Do not reopen the old one: the
    days in between were healthy ones, and the plan may have moved on from it.

    Ordinary training soreness that fades within two days is not a setback.
    Tell the athlete you have logged it, in one short sentence.

    Args:
        kind: "illness" (cold, flu, stomach bug, covid) or "injury".
        start_date: First day affected, YYYY-MM-DD. Ask if it is unclear;
            it is the anchor every before/after comparison uses.
        severity: "mild" (could have trained easy), "moderate" (no training)
            or "severe" (in bed, or cannot walk without pain). Ask rather
            than guess when the athlete's words do not settle it.
        end_date: Last day affected, YYYY-MM-DD. Leave out while it is still
            going on, and while the athlete is "better but not right yet".
        body_part: Injuries only, in the athlete's words ("left calf").
        note: Symptoms and anything that explains it, in a line or two.
        relapse_of: Id of the earlier setback this is a return of. Same kind,
            and it has to have ended.

    Returns:
        The setback, in the shape get_setbacks lists.
    """
    try:
        body: dict[str, Any] = {"kind": kind, "startDate": start_date, "severity": severity}
        if end_date is not None:
            body["endDate"] = end_date
        if body_part is not None:
            body["bodyPart"] = body_part
        if note is not None:
            body["note"] = note
        if relapse_of is not None:
            body["relapseOf"] = relapse_of
        return await client.create_setback(body)
    except Exception as e:
        logger.exception(f"Error in log_setback: {e}")
        return {"error": str(e)}


@setbacks_router.tool(**replaces("Change an illness or injury", repeatable=True))
@text_result
async def update_setback(
    setback_id: str,
    end_date: str | None = None,
    reopen: bool = False,
    severity: SetbackSeverity | None = None,
    start_date: str | None = None,
    kind: SetbackKind | None = None,
    body_part: Annotated[str | None, Field(max_length=80)] = None,
    note: Annotated[str | None, Field(max_length=2000)] = None,
    relapse_of: str | None = None,
) -> dict | list:
    """
    Change a setback: close it, reopen it, or correct what was recorded.
    Only what you pass changes.

    CLOSING. Set `end_date` when the athlete says they are recovered. Their
    word decides it, not the numbers: if the metrics look normal but they
    still feel off, it stays open, and if they say they are fine while resting
    heart rate is still raised, close it and say what you see. After closing,
    the plan still needs a gradual build back (coaching playbook, return to
    running), and its weeks kept counting: get_plan_return_options.

    Args:
        setback_id: The setback's id, from get_plan_context or get_setbacks.
        end_date: Last day affected, YYYY-MM-DD. Closes the setback.
        reopen: True to clear the end date, when it was closed by mistake and
            never really over. When it came back, use log_setback with
            `relapse_of` instead.
        severity: "mild", "moderate" or "severe".
        start_date: Corrected first day, YYYY-MM-DD.
        kind: "illness" or "injury".
        body_part: Injuries only.
        note: Replaces the note. Include what was there if it still holds.
        relapse_of: Id of the earlier setback this turned out to be a return
            of.

    Returns:
        The setback after the change.
    """
    try:
        if reopen and end_date is not None:
            return {"error": "Pass either end_date or reopen, not both."}
        changes: dict[str, Any] = {}
        if reopen:
            changes["endDate"] = None
        if end_date is not None:
            changes["endDate"] = end_date
        if severity is not None:
            changes["severity"] = severity
        if start_date is not None:
            changes["startDate"] = start_date
        if kind is not None:
            changes["kind"] = kind
        if body_part is not None:
            changes["bodyPart"] = body_part
        if note is not None:
            changes["note"] = note
        if relapse_of is not None:
            changes["relapseOf"] = relapse_of
        if not changes:
            return {"error": "Nothing to change: pass at least one field."}
        return await client.update_setback(setback_id, changes)
    except Exception as e:
        logger.exception(f"Error in update_setback: {e}")
        return {"error": str(e)}


@setbacks_router.tool(**replaces("Log how a setback feels", repeatable=True))
@text_result
async def log_setback_status(
    setback_id: str,
    status: SetbackStatus,
    date: str | None = None,
    note: Annotated[str | None, Field(max_length=2000)] = None,
) -> dict | list:
    """
    Record how the athlete felt on one day of a setback.

    While a setback is open, ask how they are today when the conversation
    starts and record the answer here, unless today already has an entry. One
    entry per day; logging the same day again replaces it. These entries are
    the subjective side of the recovery curve, and for an injury they are most
    of it.

    "fine" does not close the setback. When the athlete says "fine", ask
    whether they consider themselves recovered, and close it with
    update_setback if they do.

    Args:
        setback_id: The setback's id.
        status: "worse", "same" or "better" compared with the day before, or
            "fine" when they feel normal again.
        date: The day it describes, YYYY-MM-DD. Defaults to today; pass it
            when the athlete is describing an earlier day.
        note: Their words, shortened ("fever gone, still coughing").

    Returns:
        The setback with its check-ins.
    """
    try:
        day = date or (await client.athlete_today()).isoformat()
        body: dict[str, Any] = {"status": status}
        if note is not None:
            body["note"] = note
        return await client.put_setback_checkin(setback_id, day, body)
    except Exception as e:
        logger.exception(f"Error in log_setback_status: {e}")
        return {"error": str(e)}


@setbacks_router.tool(**reads("Ways back into the plan"))
@text_result
async def get_plan_return_options(setback_id: str) -> dict | list:
    """
    How the running plan can go on after a setback, and what each choice
    would do to it. Read-only.

    A plan's weeks count from its start date, so they pass while the athlete
    is out: after two weeks ill the calendar says week 7 while they stopped
    in week 5. Use this once a setback is closed, tell the athlete the
    choices in plain words with the dates, and carry out theirs with
    return_to_plan. The app offers the same choice when the athlete marks
    themselves recovered, so `planReturn` on the setback may already hold it.

    Args:
        setback_id: The setback's id. It has to be closed.

    Returns:
        - planId, planName: the plan. Null, with no options, when the setback
          is still open, no plan was running, or the plan was already moved.
        - suggested: "continue" after a week or more out, else "keep".
        - race: a race still ahead (name, date). The plan is then not moved
          whatever is chosen: the choice is recorded, and you rework the
          weeks to the race with the athlete.
        - options, each with: choice; fromWeek, the plan week (from 1) that
          comes again; resumesOn, the day it starts again; easyWeeks, whole
          empty weeks kept before it for easy running; weeksMoved, how far
          the plan moves on; endDate, the plan's last day after it.
    """
    try:
        return await client.get_plan_return(setback_id)
    except Exception as e:
        logger.exception(f"Error in get_plan_return_options: {e}")
        return {"error": str(e)}


@setbacks_router.tool(**replaces("Go on with the plan after a setback", repeatable=True))
@text_result
async def return_to_plan(setback_id: str, choice: PlanReturn) -> dict | list:
    """
    Pick the plan up again after a setback, the way the athlete chose.

    ONLY AFTER THE ATHLETE CHOSE. It moves their plan and their watch
    schedule, once per setback, and there is no undo. Show them
    get_plan_return_options first. Use this rather than update_plan: a new
    start_date renumbers the weeks already run.

    What it does for "continue" and "step_back": the phases, goals' by_week,
    end date and sessions from the chosen week on move whole weeks later. The
    lost weeks' sessions are planned again on their new dates, and the ones
    that were not run read as skipped. The start date and the weeks before
    stay as they are. A strength plan is not touched: move its sessions with
    move_strength_session.

    AFTERWARDS the days until the week that comes again are empty. Plan easy
    runs there (coaching playbook, return to running), then run
    validate_plan. With a race ahead nothing was moved (weeksMoved 0) and the
    rework is yours to propose.

    Args:
        setback_id: The setback's id. It has to be closed.
        choice: "continue" (the week they fell ill in comes again),
            "step_back" (the week before it comes again first) or "keep"
            (the plan keeps its dates).

    Returns:
        The setback, with what was done under `planReturn`: the chosen
        option's fields, sessionsMoved, sessionsRepeated, previousEndDate,
        and overlapsPlan when the plan now runs into the next one.
    """
    try:
        return await client.choose_plan_return(setback_id, choice)
    except Exception as e:
        logger.exception(f"Error in return_to_plan: {e}")
        return {"error": str(e)}
