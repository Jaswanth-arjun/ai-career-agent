"""Guard against storing customers/testimonials as founders."""
from __future__ import annotations

from app.services.founders import is_leadership_designation, rank_designation


def test_customer_testimonial_designation_is_not_leadership():
    # Real false positive from callbook.ai: a quoted customer was stored as a founder.
    assert is_leadership_designation("Digital Strategy in Collections") is False
    assert is_leadership_designation("Operations Manager, Quipux") is False
    assert is_leadership_designation("") is False
    assert rank_designation("Digital Strategy in Collections") >= 8


def test_real_leadership_designations_pass():
    for designation in [
        "Co-founder and CEO",
        "Founder/CEO",
        "Co-CEO and co-founder",
        "CTO",
        "VP of Engineering",
        "Head of Engineering",
        "Hiring Manager",
        "Talent Partner",
    ]:
        assert is_leadership_designation(designation) is True, designation
