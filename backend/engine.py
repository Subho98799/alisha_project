"""Rule-based diagnostic evaluation, knowledge-gap detection, recommendation, and learning path engine."""

from __future__ import annotations

from collections import defaultdict
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import NEEDS_IMPROVEMENT_THRESHOLD, STRONG_THRESHOLD
from backend.models import (
    LearningOutcome,
    Progress,
    Resource,
    ResourceCompletion,
    Topic,
)
from backend.schemas import (
    LearningPathStepOut,
    OutcomeGapItemOut,
    ResourceRecommendationOut,
)

MASTERY_LABELS = {
    "strong": "Strong understanding",
    "needs_improvement": "Needs improvement",
    "not_understood": "Not yet understood",
}


def classify_mastery(accuracy_percent: float) -> str:
    """Classify concept-level accuracy into the three PRD Section 5.2 categories."""
    if accuracy_percent >= STRONG_THRESHOLD:
        return "strong"
    if accuracy_percent >= NEEDS_IMPROVEMENT_THRESHOLD:
        return "needs_improvement"
    return "not_understood"


def build_recommendation_reason(
    outcome: LearningOutcome,
    mastery_status: str,
    accuracy_percent: float,
    missed_count: int | None = None,
    total_count: int | None = None,
) -> str:
    """Produce a human-readable, traceable explanation for why a resource is recommended (FR-06)."""
    label = MASTERY_LABELS.get(mastery_status, "Needs improvement")
    if missed_count is not None and total_count is not None and total_count > 0:
        return (
            f"Recommended because you scored {accuracy_percent:.0f}% "
            f"({total_count - missed_count}/{total_count} correct) on {outcome.code} ({outcome.title}), "
            f"categorized as '{label}'."
        )
    return (
        f"Recommended because your current mastery for {outcome.code} ({outcome.title}) "
        f"is '{label}' ({accuracy_percent:.0f}%)."
    )


def get_approved_resources_for_gap(
    db: Session,
    student_id: int,
    outcome: LearningOutcome,
    mastery_status: str,
    accuracy_percent: float,
    missed_count: int | None = None,
    total_count: int | None = None,
) -> list[ResourceRecommendationOut]:
    """Return teacher-approved resources for a gap outcome, ordered by difficulty fit."""
    if mastery_status == "strong":
        return []

    approved = db.scalars(
        select(Resource)
        .where(Resource.outcome_id == outcome.id, Resource.review_status == "approved")
        .order_by(Resource.id)
    ).all()

    if not approved:
        return []

    completed_ids = set(
        db.scalars(
            select(ResourceCompletion.resource_id).where(ResourceCompletion.student_id == student_id)
        ).all()
    )

    # Rule-based ordering: prioritize Beginner resources first when 'not_understood'
    difficulty_rank = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}
    if mastery_status == "needs_improvement":
        difficulty_rank = {"Intermediate": 0, "Beginner": 1, "Advanced": 2}

    ordered = sorted(approved, key=lambda r: (difficulty_rank.get(r.difficulty_level, 9), r.estimated_minutes))
    reason = build_recommendation_reason(outcome, mastery_status, accuracy_percent, missed_count, total_count)

    return [
        ResourceRecommendationOut(
            resource_id=res.id,
            outcome_id=outcome.id,
            outcome_code=outcome.code,
            outcome_title=outcome.title,
            title=res.title,
            resource_type=res.resource_type,
            resource_link=res.resource_link,
            source=res.source,
            difficulty_level=res.difficulty_level,
            estimated_minutes=res.estimated_minutes,
            summary=res.summary,
            recommendation_reason=reason,
            is_completed=res.id in completed_ids,
        )
        for res in ordered
    ]


def build_learning_path(db: Session, student_id: int, subject_id: int) -> tuple[bool, bool, list[int], list[LearningPathStepOut]]:
    """
    Build a personalized learning sequence prioritizing foundational concepts and prerequisite order (PRD 5.4).
    Returns: (has_diagnostic, needs_reassessment, gap_outcome_ids, ordered_steps)
    """
    topics = db.scalars(
        select(Topic).where(Topic.subject_id == subject_id).order_by(Topic.sequence_order, Topic.id)
    ).all()
    topic_map = {t.id: t for t in topics}

    outcomes = db.scalars(
        select(LearningOutcome)
        .join(Topic, LearningOutcome.topic_id == Topic.id)
        .where(Topic.subject_id == subject_id)
        .order_by(Topic.sequence_order, LearningOutcome.sequence_order, LearningOutcome.id)
    ).all()
    outcome_by_id = {o.id: o for o in outcomes}

    progress_rows = db.scalars(select(Progress).where(Progress.student_id == student_id)).all()
    progress_by_outcome = {p.outcome_id: p for p in progress_rows}

    has_diagnostic = len(progress_rows) > 0
    if not has_diagnostic:
        return False, False, [], []

    completed_resource_ids = set(
        db.scalars(select(ResourceCompletion.resource_id).where(ResourceCompletion.student_id == student_id)).all()
    )

    # Identify gap outcomes and prioritize:
    # 1. Foundational topics first (is_foundational=True)
    # 2. Topic sequence order & outcome sequence order (respecting prerequisites)
    # 3. Within same tier, 'not_understood' before 'needs_improvement'
    gap_entries: list[tuple[LearningOutcome, Progress, Topic]] = []
    for outcome in outcomes:
        prog = progress_by_outcome.get(outcome.id)
        if not prog:
            continue
        if prog.mastery_status in ("not_understood", "needs_improvement"):
            gap_entries.append((outcome, prog, topic_map[outcome.topic_id]))

    # Include prerequisite outcomes if a downstream outcome is a gap and prerequisite isn't strong
    gap_ids = {o.id for o, _, _ in gap_entries}
    for outcome, _, _ in list(gap_entries):
        prereq_id = outcome.prerequisite_outcome_id
        while prereq_id and prereq_id in outcome_by_id and prereq_id not in gap_ids:
            prereq_prog = progress_by_outcome.get(prereq_id)
            if prereq_prog and prereq_prog.mastery_status != "strong":
                prereq_outcome = outcome_by_id[prereq_id]
                gap_entries.append((prereq_outcome, prereq_prog, topic_map[prereq_outcome.topic_id]))
                gap_ids.add(prereq_id)
            prereq_id = outcome_by_id[prereq_id].prerequisite_outcome_id

    gap_entries.sort(
        key=lambda item: (
            0 if item[2].is_foundational else 1,
            item[2].sequence_order,
            item[0].sequence_order,
            0 if item[1].mastery_status == "not_understood" else 1,
        )
    )

    steps: list[LearningPathStepOut] = []
    any_resource_completed = False
    for idx, (outcome, prog, topic) in enumerate(gap_entries, start=1):
        recs = get_approved_resources_for_gap(
            db=db,
            student_id=student_id,
            outcome=outcome,
            mastery_status=prog.mastery_status,
            accuracy_percent=prog.accuracy_percent,
        )
        if any(r.resource_id in completed_resource_ids for r in recs):
            any_resource_completed = True

        prereq_code = (
            outcome_by_id[outcome.prerequisite_outcome_id].code
            if outcome.prerequisite_outcome_id and outcome.prerequisite_outcome_id in outcome_by_id
            else None
        )
        tier_label = "Foundational concept" if topic.is_foundational else "Applied concept"
        status_label = MASTERY_LABELS[prog.mastery_status]
        prereq_note = f" Builds foundation before {outcome.code}." if prereq_code is None and topic.is_foundational else (
            f" Requires {prereq_code} mastery." if prereq_code else ""
        )
        priority_reason = (
            f"{tier_label} in '{topic.name}' — currently '{status_label}' ({prog.accuracy_percent:.0f}%).{prereq_note}"
        )

        steps.append(
            LearningPathStepOut(
                step_number=idx,
                outcome_id=outcome.id,
                outcome_code=outcome.code,
                outcome_title=outcome.title,
                outcome_description=outcome.description,
                topic_id=topic.id,
                topic_name=topic.name,
                is_foundational=topic.is_foundational,
                prerequisite_outcome_code=prereq_code,
                mastery_status=prog.mastery_status,
                mastery_label=status_label,
                accuracy_percent=prog.accuracy_percent,
                priority_reason=priority_reason,
                recommended_resources=recs,
            )
        )

    gap_outcome_ids = [s.outcome_id for s in steps]
    needs_reassessment = bool(gap_outcome_ids) and any_resource_completed
    return True, needs_reassessment, gap_outcome_ids, steps


def build_outcome_gap_items(
    outcomes: list[LearningOutcome],
    topics_by_id: dict[int, Topic],
    counts_by_outcome: dict[int, tuple[int, int]],
) -> list[OutcomeGapItemOut]:
    """Convert outcome-level correct/total counts into sorted OutcomeGapItemOut entries."""
    items: list[OutcomeGapItemOut] = []
    for outcome in outcomes:
        if outcome.id not in counts_by_outcome:
            continue
        correct_count, total_count = counts_by_outcome[outcome.id]
        accuracy = (correct_count / total_count * 100.0) if total_count > 0 else 0.0
        status = classify_mastery(accuracy)
        topic = topics_by_id[outcome.topic_id]
        items.append(
            OutcomeGapItemOut(
                outcome_id=outcome.id,
                outcome_code=outcome.code,
                outcome_title=outcome.title,
                outcome_description=outcome.description,
                topic_id=topic.id,
                topic_name=topic.name,
                is_foundational=topic.is_foundational,
                correct_count=correct_count,
                total_count=total_count,
                accuracy_percent=round(accuracy, 1),
                mastery_status=status,
                mastery_label=MASTERY_LABELS[status],
            )
        )
    return items
