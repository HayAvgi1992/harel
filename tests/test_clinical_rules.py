import pytest

from priorauth import config
from priorauth.clinical_rules import ClinicalRulesError, load_clinical_rules


@pytest.fixture
def edited_rules(tmp_path):
    """Write a copy of the real rules file with one piece of text replaced."""

    def edit(old, new):
        text = config.ClinicalRules.RULES_FILE.read_text(encoding="utf-8")
        assert old in text
        path = tmp_path / "rules.toml"
        path.write_text(text.replace(old, new), encoding="utf-8")
        return path

    return edit


def test_packaged_rules_load():
    rules = load_clinical_rules()

    assert rules.lung_rads.suspicious_categories == ["4A", "4B", "4X"]
    assert "ACR" in rules.lung_rads.source
    assert rules.procedure.biopsy_cpt_code == "31629"
    assert len(rules.document_types) == 6
    assert [test.name for test in rules.required_tests] == ["coagulation", "lung function"]


def test_pet_ct_is_a_known_document_type_but_not_required():
    rules = load_clinical_rules()

    assert "pet_ct_report" in rules.document_types
    assert "pet_ct_report" not in {test.document_type for test in rules.required_tests}


def test_a_lab_test_can_be_added_in_config_alone(edited_rules):
    path = edited_rules(
        '[[required_tests]]\nname = "lung function"',
        "[[required_tests]]\n"
        'name = "platelets"\n'
        'document_type = "laboratory_results"\n'
        'ok_when = "within_reference_range"\n'
        'lab_tests = ["Platelet Count"]\n\n'
        '[[required_tests]]\nname = "lung function"',
    )

    assert "platelets" in [test.name for test in load_clinical_rules(path).required_tests]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            'document_type = "laboratory_results"',
            'document_type = "blood_work"',
            "required test 'coagulation' uses unknown document type 'blood_work'",
        ),
        ('ok_when = "report_conclusion"', 'ok_when = "looks_fine"', "looks_fine"),
        ('["fev1_percent"]', '["fev1"]', "unknown facts: fev1"),
        ('["4A", "4B", "4X"]', "[]", "lung_rads.suspicious_categories"),
        ('["PT", "INR", "PTT"]', "[]", "lab_tests"),
        ('["31629", "31632", "77012"]', '["31632"]', "31629 is missing from expected_cpt_codes"),
        ("[lung_rads]", "[lung_rads", "cannot read clinical rules"),
    ],
)
def test_invalid_rules_are_rejected_with_a_clear_message(edited_rules, old, new, message):
    with pytest.raises(ClinicalRulesError) as error:
        load_clinical_rules(edited_rules(old, new))

    assert message in str(error.value)


def test_missing_rules_file_is_rejected(tmp_path):
    with pytest.raises(ClinicalRulesError, match="cannot read clinical rules"):
        load_clinical_rules(tmp_path / "missing.toml")
