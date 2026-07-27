from __future__ import annotations


def case_mapping() -> dict[str, object]:
    return {
        "case_id": "SYNTHETIC-TEST-001",
        "case_status": "Evidence-Supported Candidate",
        "product_scope": "fictional aurora node",
        "protocol_scope": "FableLink synthetic protocol",
        "topology": "sealed simulator -> fictional aurora node",
        "facts": [
            {
                "id": "F-001",
                "label": "Fact",
                "text": "One synthetic input produced one green marker.",
                "evidence_ids": ["E-001"],
            }
        ],
        "evidence": [
            {
                "id": "E-001",
                "summary": "Fully fictional simulator note",
                "source_ref": "synthetic://test/E-001",
                "source_sha256": "a" * 64,
            }
        ],
        "unknowns": [
            {
                "id": "U-001",
                "label": "Unknown",
                "text": "The timing of a second synthetic marker is unavailable.",
                "evidence_ids": [],
            }
        ],
        "verified_observables": [
            {
                "id": "O-001",
                "label": "Evidence",
                "text": "The synthetic record contains one green marker.",
                "evidence_ids": ["E-001"],
            }
        ],
        "mutable_variables": [
            {
                "id": "MV-PULSE",
                "dimension": "time_series",
                "label": "Marker timing window",
                "current_value": "single-window",
                "options": [
                    {
                        "value": "double-window",
                        "fixture_class": "positive",
                        "blind_observations": ["A changed fictional input produces two green markers."],
                        "expected_observables": ["Two marker pulses occur inside the synthetic timing window."],
                        "expected_hypothesis": "The timing-window hypothesis remains a candidate explanation.",
                        "rationale_evidence_ids": ["E-001"],
                        "incompatible_assignments": [],
                    },
                    {
                        "value": "unchanged-window",
                        "fixture_class": "hard_negative",
                        "blind_observations": ["Changing the fictional input produces no additional green marker."],
                        "expected_observables": ["No second marker pulse occurs inside the synthetic timing window."],
                        "expected_hypothesis": "Do not anchor on the timing window; request new evidence.",
                        "rationale_evidence_ids": ["E-001"],
                        "incompatible_assignments": [],
                    },
                ],
            }
        ],
        "constraints": {
            "physical": ["No real physical behavior is represented."],
            "protocol": ["Scope is the fictional FableLink protocol only."],
            "safety": ["Observation-only synthetic validation."],
        },
        "forbidden_actions": [
            "write production outputs",
            "change multiple variables",
        ],
        "candidate_conclusion": {
            "id": "C-001",
            "label": "Hypothesis",
            "text": "The fictional record is consistent with a marker timing-window mismatch.",
            "evidence_ids": ["E-001"],
        },
        "human_owner": "synthetic-reviewer-role",
    }
