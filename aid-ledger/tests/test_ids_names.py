from aid_ledger.ids import award_key, id_shape, keys_close
from aid_ledger.names import PartnerResolver, is_redacted, normalize, similarity


def test_award_key_strips_iati_prefix_and_punctuation():
    assert award_key("US-GOV-1-72099919IO00001") == "72099919IO00001"
    assert award_key("720-999-20-C-00002") == "72099920C00002"
    assert award_key(" aid-668-a-12-00004 ") == "AID668A1200004"


def test_award_key_rejects_placeholders():
    for raw in ("", "-NONE-", "N/A", "REDACTED", "12345", "ABCDEFGH"):
        assert award_key(raw) == ""


def test_keys_close():
    assert keys_close("72099920C00002", "72099920C00002001")  # task order embeds parent
    assert keys_close("72099920C00002", "72099920C0002")  # dropped zero
    assert not keys_close("72099917IO00009", "72099919IO00001")  # two different awards
    assert not keys_close("ABC123", "ABC123")  # identical is exact, not close


def test_id_shape():
    assert id_shape("720-999-20-C") == "999-999-99-A"


def test_normalize_and_aliases():
    assert normalize("Example Development Associates, Inc.") == "example development associates"
    assert normalize("Intl. Rescue Committee (IRC)") == "international rescue committee"
    r = PartnerResolver({"unicef": "united nations childrens fund"})
    assert r.canonical("UNICEF") == r.canonical("United Nations Children's Fund")


def test_redacted_is_not_blank():
    assert is_redacted("REDACTED DUE TO PL 117-103")
    assert is_redacted("Miscellaneous Foreign Awardees")
    assert not is_redacted("")
    assert PartnerResolver().canonical("Redacted") == ""


def test_similarity():
    assert similarity("sahel water partners", "sahel water partners") == 1.0
    assert similarity("sahel water partners", "nile health network") < 0.88
