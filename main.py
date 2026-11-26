from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class ScholarshipCriteria:
    """Configuration defining eligibility thresholds and quota limits."""
    total_scholarships: int
    min_aggregate_percentage: float
    min_subject_score: float
    min_attendance_percentage: float
    max_annual_income: float


@dataclass
class Applicant:
    """Represents a university scholarship applicant."""
    student_id: str
    name: str
    subject_scores: Dict[str, float]
    attendance_percentage: float
    annual_family_income: float
    extracurricular_score: float = 0.0  # Optional tertiary tie-breaker (0 - 100)
    max_marks_per_subject: float = 100.0

    @property
    def aggregate_percentage(self) -> float:
        if not self.subject_scores:
            return 0.0
        total_obtained = sum(self.subject_scores.values())
        total_max = len(self.subject_scores) * self.max_marks_per_subject
        return round((total_obtained / total_max) * 100, 4)

    @property
    def lowest_subject_score(self) -> float:
        return min(self.subject_scores.values()) if self.subject_scores else 0.0


@dataclass
class EvaluationResult:
    """Tracks evaluation status, rank, and rejection reasons for an applicant."""
    applicant: Applicant
    is_eligible: bool
    rejection_reasons: List[str] = field(default_factory=list)
    rank: int | None = None
    awarded: bool = False


class ScholarshipAllocator:
    """Evaluates, ranks, tie-breaks, and allocates scholarships to applicants."""

    def __init__(self, criteria: ScholarshipCriteria):
        self.criteria = criteria

    def evaluate_eligibility(self, applicant: Applicant) -> EvaluationResult:
        """Checks an applicant against all hard eligibility constraints."""
        reasons = []

        if not applicant.subject_scores:
            reasons.append("No subject scores provided.")
        else:
            if applicant.aggregate_percentage < self.criteria.min_aggregate_percentage:
                reasons.append(
                    f"Aggregate {applicant.aggregate_percentage:.2f}% is below "
                    f"minimum {self.criteria.min_aggregate_percentage:.2f}%."
                )

            failed_subjects = {
                subj: score
                for subj, score in applicant.subject_scores.items()
                if score < self.criteria.min_subject_score
            }
            if failed_subjects:
                reasons.append(
                    f"Below minimum subject score ({self.criteria.min_subject_score}): "
                    f"{failed_subjects}."
                )

        if applicant.attendance_percentage < self.criteria.min_attendance_percentage:
            reasons.append(
                f"Attendance {applicant.attendance_percentage:.2f}% is below "
                f"minimum {self.criteria.min_attendance_percentage:.2f}%."
            )

        if applicant.annual_family_income > self.criteria.max_annual_income:
            reasons.append(
                f"Annual income {applicant.annual_family_income:,.2f} exceeds "
                f"ceiling {self.criteria.max_annual_income:,.2f}."
            )

        return EvaluationResult(
            applicant=applicant,
            is_eligible=len(reasons) == 0,
            rejection_reasons=reasons,
        )

    @staticmethod
    def _ranking_key(applicant: Applicant) -> Tuple:
        """
        Defines the primary sorting metric and deterministic tie-breaking hierarchy:
        1. Higher Aggregate Percentage (descending)
        2. Lower Annual Family Income (ascending - need-based priority)
        3. Higher Attendance Percentage (descending)
        4. Higher Lowest-Subject Score (descending - academic consistency)
        5. Higher Extracurricular Score (descending)
        6. Lexicographical Student ID (ascending - deterministic fallback)
        """
        return (
            -applicant.aggregate_percentage,
            applicant.annual_family_income,
            -applicant.attendance_percentage,
            -applicant.lowest_subject_score,
            -applicant.extracurricular_score,
            applicant.student_id,
        )

    def allocate(self, applicants: List[Applicant]) -> List[EvaluationResult]:
        """Runs the full pipeline: filter -> rank -> resolve ties -> award."""
        results = [self.evaluate_eligibility(app) for app in applicants]

        eligible_results = [r for r in results if r.is_eligible]
        ineligible_results = [r for r in results if not r.is_eligible]

        # Sort eligible applicants using the multi-tier ranking key
        eligible_results.sort(key=lambda r: self._ranking_key(r.applicant))

        # Assign ranks and allocate up to quota
        for index, result in enumerate(eligible_results, start=1):
            result.rank = index
            if index <= self.criteria.total_scholarships:
                result.awarded = True

        return eligible_results + ineligible_results


# --- Example Execution ---
if __name__ == "__main__":
    criteria = ScholarshipCriteria(
        total_scholarships=3,
        min_aggregate_percentage=75.0,
        min_subject_score=60.0,
        min_attendance_percentage=80.0,
        max_annual_income=500000.0,
    )

    applicants = [
        Applicant(
            student_id="STU001",
            name="Aarav Sharma",
            subject_scores={"Math": 92, "Physics": 88, "CS": 90},  # Agg: 90.0%
            attendance_percentage=91.0,
            annual_family_income=320000.0,
        ),
        Applicant(
            student_id="STU002",
            name="Diya Nair",
            subject_scores={"Math": 90, "Physics": 90, "CS": 90},  # Agg: 90.0% (Tie w/ STU001, lower income wins)
            attendance_percentage=88.0,
            annual_family_income=250000.0,
        ),
        Applicant(
            student_id="STU003",
            name="Rohan Verma",
            subject_scores={"Math": 95, "Physics": 58, "CS": 94},  # Ineligible: Physics < 60
            attendance_percentage=95.0,
            annual_family_income=180000.0,
        ),
        Applicant(
            student_id="STU004",
            name="Meera Iyer",
            subject_scores={"Math": 85, "Physics": 84, "CS": 86},  # Agg: 85.0%
            attendance_percentage=94.0,
            annual_family_income=200000.0,
        ),
        Applicant(
            student_id="STU005",
            name="Kabir Das",
            subject_scores={"Math": 85, "Physics": 85, "CS": 85},  # Agg: 85.0% (Tie w/ STU004, same income -> higher attendance wins)
            attendance_percentage=96.0,
            annual_family_income=200000.0,
        ),
        Applicant(
            student_id="STU006",
            name="Ananya Roy",
            subject_scores={"Math": 88, "Physics": 82, "CS": 85},  # Ineligible: Income > 500k
            attendance_percentage=89.0,
            annual_family_income=650000.0,
        ),
    ]

    allocator = ScholarshipAllocator(criteria)
    evaluations = allocator.allocate(applicants)

    print(f"{'RANK':<6} {'ID':<8} {'NAME':<15} {'AGG %':<8} {'INCOME':<12} {'ATT %':<8} {'STATUS'}")
    print("-" * 80)
    for res in evaluations:
        app = res.applicant
        rank_str = str(res.rank) if res.rank else "-"
        if res.awarded:
            status = "AWARDED"
        elif res.is_eligible:
            status = "WAITLISTED"
        else:
            status = f"REJECTED ({'; '.join(res.rejection_reasons)})"

        print(
            f"{rank_str:<6} {app.student_id:<8} {app.name:<15} "
            f"{app.aggregate_percentage:<8.2f} {app.annual_family_income:<12,.0f} "
            f"{app.attendance_percentage:<8.2f} {status}"
        )
